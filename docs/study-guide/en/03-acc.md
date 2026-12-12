# 03. ACC: the AIMD concurrency controller

> Level: intermediate. Code: `src/eem_acc/acc/controller.py` (about 150 lines), `src/eem_acc/agent/gateway.py`.
> Paper: Section III-C, Algorithm 2 (`docs/section3_revised.md`).

## 1. The idea

All M agents share **one window W**: at most W attempts may be outstanding (sent and not yet answered or timed out).
Every `n_c` finished attempts form a **control interval**. At the end of each interval the controller looks only at
that interval's attempts and updates W:

```mermaid
flowchart TD
    S[Interval of n_c attempts ended] --> F{F > 0 ?<br/>any 429/503/504/timeout}
    F -- yes --> MD1["W = max(W_min, floor(W (1 - beta F)))<br/>(overload: multiplicative decrease)"]
    F -- no --> N{any latency sample?<br/>200 or timeout}
    N -- no --> H1[hold W]
    N -- yes --> L{dL > epsilon ?}
    L -- yes --> MD2["W = max(W_min, floor(W (1 - alpha dL)))<br/>(slow: multiplicative decrease)"]
    L -- no --> G{dL <= 0 ?}
    G -- yes --> AI["W = min(W + 1, W_max)<br/>(healthy: additive increase)"]
    G -- no --> H2["hold W (tolerance band 0 < dL <= epsilon)"]
```

## 2. The two signals

- **Overload rate** `F = (number of attempts in the interval with status in OVERLOAD) / n_c`.
- **Latency degradation** `dL = (p95 of the interval's latency samples - L_ctrl) / L_ctrl`, where the latency samples
  are HTTP 200 attempts and client timeouts (counted at `T_out`), and `L_ctrl = kappa x L_target`.

Why `kappa < 1` (D22)? Three reasons, all in the paper:
1. With kappa = 1 the tolerance band (L_target, (1+epsilon) L_target] lies *above* the SLO: the controller would
   happily hold W while violating it.
2. A p95 estimated from only 8-32 values is biased low (for n_c = 16 at least 1/17 = 5.9% of attempts exceed the
   sample p95 on average), so aiming the estimate at the SLO does not keep violations at 5%.
3. Additive increase probes past the server's capacity knee and the interval that detects it partly consists of older
   attempts.

So the controller aims a bit *below* the SLO, like an SRE keeping an internal target tighter than the external one.

## 3. The code, line by line

```python
def next_window(self, w, f, dl):
    c = self.cfg
    if c.use_throttle_branch and f > 0:                              # 1. overload
        if not c.multiplicative_decrease:
            return w                                                 #    ("no decrease" ablation)
        return max(c.w_min, math.floor(w * (1.0 - c.beta * f) + _FLOOR_EPS))
    if c.use_latency_branch and dl is None:                          # 2. no latency sample: hold
        return w
    if c.use_latency_branch and dl > c.epsilon:                      # 3. too slow
        if not c.multiplicative_decrease:
            return w
        return max(c.w_min, math.floor(w * (1.0 - c.alpha * dl) + _FLOOR_EPS))
    if (not c.use_latency_branch) or dl <= 0:                        # 4. healthy
        return min(w + 1, c.w_max) if self._may_grow(w) else w   # _may_grow: always True unless validation is on
    return w                                                         # 5. tolerance band
```

Things worth noticing:
- **`_FLOOR_EPS = 1e-9`**: `12 * (1 - 0.5 * 25/30)` is mathematically 7 but evaluates to `6.999999999999999`;
  without the epsilon `floor` would give 6.
- **Flags implement the baselines and ablations with one class**: `use_throttle_branch=False` (no-429 ablation),
  `use_latency_branch=False` (no-latency ablation), `multiplicative_decrease=False` (the "no decrease" ablation: both decrease branches hold W, so the window only
  grows or holds; it was called "additive only" until 2026-12-09 and `rq2_report.py` still uses that label),
  `frozen=True` (fixed window W = w0), and since the RQ2 follow-up `validation="half"` / `"limited"` (grow only if
  the window was really in use; chapter 04 section 9; default `"none"` keeps the frozen behaviour).
- **No default hyperparameters**: `ACCConfig` forces you to pass alpha, beta, epsilon, n_c, w0, w_min, w_max and
  l_target, because they are experimental decisions.
- `record(status, latency, now)` appends to the interval buffer; when the buffer has `n_c` entries it computes F and
  dL, updates W (unless frozen), clears the buffer and appends `(t, W, F, dL)` to `trace`.
- `state_dict()` / `load_state_dict()` make the controller checkpointable.

## 4. Worked example (the frozen configuration)

The configuration chosen on dev seeds and frozen before any RQ2 test seed (`configs/rq2_frozen.json`):
alpha = 0.25, beta = 0.25, epsilon = 0.05, kappa = 0.8, n_c = 32; fixed W0 = 8, W_min = 1, W_max = 128;
L_target = 0.45 s, so **L_ctrl = 0.36 s**. Start from W = 20:

| Interval | F | p95 | dL = (p95 - 0.36)/0.36 | Branch | New W |
|----------|---|-----|------------------------|--------|-------|
| 4 of 32 attempts were 503 | 0.125 | any | - | overload: floor(20 x (1 - 0.25 x 0.125)) = floor(19.375) | **19** |
| no overload | 0 | 0.45 s | 0.25 > 0.05 | slow: floor(20 x (1 - 0.25 x 0.25)) = floor(18.75) | **18** |
| no overload | 0 | 0.37 s | 0.028 (in (0, 0.05]) | tolerance band | **20** |
| no overload | 0 | 0.30 s | -0.167 | healthy | **21** |
| only 4xx errors | 0 | none | None | no evidence | **20** |

You can check these numbers yourself:

```bash
PYTHONPATH=src python -c "
from eem_acc.acc.controller import ACCConfig, ACCController
c = ACCController(ACCConfig(alpha=.25, beta=.25, epsilon=.05, kappa=.8, n_c=32,
                            w0=20, w_min=1, w_max=128, l_target=.45))
print(c.next_window(20, 4/32, 0.1), c.next_window(20, 0, 0.25),
      c.next_window(20, 0, (0.37-0.36)/0.36), c.next_window(20, 0, (0.30-0.36)/0.36), c.next_window(20, 0, None))"
# -> 19 18 20 21 20
```

## 5. The gateway: where the window is enforced

`src/eem_acc/agent/gateway.py` implements Algorithm 2 (`DispatchWithRetry`).

- **`SlotPool`**: a counting semaphore whose limit can change at run time. Waiters are served FIFO. `acquire()`
  returns the limit and occupancy *at grant time* (logged per attempt). Lowering the limit does not cancel outstanding
  attempts; it only stops new grants until enough finish.
- **`Gateway.call(request)`**, per logical call:
  1. wait for a slot (and, for the token-bucket baseline, for the pacer);
  2. send with the client timeout `T_out` (1.0 s in RQ2). On timeout the client gives up, the server keeps working
     (the task is "abandoned" and cancelled at the end of the run);
  3. log the attempt and call `controller.record(...)`; if W changed, `slots.set_limit(W)`;
  4. **then** release the slot. The order matters: the shrink takes effect for the very slot being released
     (otherwise it would be re-granted at the old limit). Since asyncio only switches at `await`, steps 3-4 are atomic,
     which makes the shared interval buffer safe without locks;
  5. if the status is not in `RETRYABLE`, return to the agent; if retries are left, sleep
     `max(Retry-After, backoff)` **without holding a slot**, then retry.
- **Backoff**: `min(cap, base x 2^k) x (0.5 + 0.5 u)` with u a keyed uniform draw (jitter). RQ2:
  6 retries, base 0.1 s, cap 4 s.
- **`TokenBucketPacer`** (GCRA): the client-side token-bucket baseline: at most `rate` attempts per second.

## 6. Design decisions you should be able to defend

| Question a reviewer may ask | Answer (decision) |
|----|----|
| Why are timeouts overload signals? | A timeout, like 429/503, says the server could not serve in time; TCP also treats a retransmission timeout as congestion (D21, RFC 5681). |
| Why is 504 an overload signal but not a latency sample? | 504 is a proxy saying the upstream timed out (D38); its latency is the proxy's timeout, not a server measurement. |
| Why hold W when an interval has no latency sample? | No evidence either way; before D30 such intervals grew W. |
| Why non-overlapping intervals? | Each attempt is counted once; no double counting. |
| Why one multiplicative decrease per interval at most? | AIMD stability; the overload branch has priority over the latency branch. |
| Why W_max = 128 in RQ2? | Large enough to be "unconstrained" for M <= 96 agents (`UNCONSTRAINED_W` in `scenarios.py`); RQ3's "no window" cell is a fixed W = 128 (`rq3.method_for`). |

## 7. Self-check

1. With beta = 0.25, what is the largest possible one-step overload decrease? (F = 1 -> W x 0.75.)
2. Why does the latency branch use `>` epsilon but the healthy branch `<=` 0?
3. Explain why releasing the slot *after* `set_limit` matters.
4. Which flag combination gives the "fixed W = 16" baseline? (`frozen=True, w0=16`.)

Next: [04. RQ2 simulation](04-rq2-simulation.md).
