# 04. RQ2: the simulator and the experiment

> Level: intermediate. Code: `env/server.py`, `agent/scripted.py`, `sim.py`, `scenarios.py`, `metrics.py`,
> `analysis.py`, `rq2_report.py`, `rq2_figures.py`, `experiments/run_rq2.py`, `experiments/analyze_rq2.py`.
> Design: `docs/rq2_design_v2.md` (decisions D16-D38).

## 1. Why simulate?

RQ2 asks only "does ACC protect the server?". The agents' intelligence is irrelevant, so they are **scripted loops**
(think -> call -> repeat). With virtual time, one 120-second run takes well under a second, so the dev phase could
try 16,200 runs and the test phase 3,960 runs on an ordinary CPU (the test phase took 28 minutes).

## 2. The mock server (`env/server.py`)

Every request is checked in this order:
1. **Rate limit** (token bucket, `rate_limit` tokens/s, size `burst`): no token -> **429** with `Retry-After`.
2. **Hard cap**: in-flight >= `hard_cap` -> **503**.
3. **Service**: latency = `base_latency x noise x (1 + degradation x max(0, inflight/capacity - 1))`,
   where noise is lognormal (`latency_sigma = 0.25`) and keyed for CRN.

Optional **capacity events** scale capacity and hard_cap at given times (the mid-run drop).
Simplification (documented): latency is fixed at arrival from the load at that moment.

| Regime | capacity | hard_cap | rate limit | Exercises |
|--------|----------|----------|------------|-----------|
| CAP_SMALL | 4 | 8 | 1000/s (non-binding) | latency and 503 |
| RATE | 48 | 96 | 100/s, burst 20 | 429 |
| CAP_LARGE | 24 | 48 | 1000/s | drop / burst events |

Common: base latency 0.2 s, degradation 1.5, error latency 0.02 s, Retry-After 0.5 s.

## 3. Scenarios, loads and seeds (`scenarios.py`)

| Scenario | Regime | Event |
|----------|--------|-------|
| CAP-steady | CAP_SMALL | none |
| RATE-steady | RATE | none |
| CAP-drop | CAP_LARGE | capacity x 1/3 at 40 s, back to x 1 at 80 s |
| CAP-burst | CAP_LARGE | open-loop extra arrivals, 80 calls/s during [40, 60) s |

- Agents M in {8, 32, 96}; think time exponential with mean 0.1 s; start jitter 1 s; **horizon T = 120 s**
  (calls unfinished at T count as not successful); client timeout 1.0 s; 6 retries, backoff 0.1-4 s.
- **Loaded cells** are fixed *a priori* from the offered load (offered concurrency
  `M x 0.2/(0.2+0.1)` plus burst, vs capacity and rate limit with margin 1.2): **8 of the 12 cells**
  (CAP-steady 8/32/96, RATE-steady 96, CAP-drop 32/96, CAP-burst 32/96). Unloaded cells cannot discriminate methods.
- Seeds: **dev 0-4**, **test 100-109** (never used for tuning).

## 4. Methods compared

| Family | Variants |
|--------|----------|
| ACC | grid alpha, beta in {.25, .5, .75}, epsilon in {.05, .1, .2}, n_c in {8, 16, 32}, kappa in {.8, .9, 1.0} = **243 configs**; W0 = 8, W_min = 1, W_max = 128 |
| Fixed window | W in {1, 2, 4, 8, 12, 16, 20, 24, 32, 48, 64, 96} on dev; 4, 16, 64 always reported |
| Token bucket (client pacer) | 15 rates from 10 to 130 /s, burst 1 |
| Ablations | no-429 branch, no-latency branch, no decrease (labelled "additive only" in code) |

## 5. Metrics (`metrics.py`)

Per run: goodput (successful calls / horizon T = 120 s), call success rate (over calls requested before T - 20 s, D28),
overload ("throttle") rate, p50/p95/p99 server latency, **SLO violation rate** (share of 200s and timeouts slower than
0.45 s), end-to-end latency (includes gateway queue), queue length, window statistics, J of Eq. (1), and per-event
windows plus recovery time for CAP-drop/CAP-burst.

`J = success - lambda x mean latency excess - gamma x overload rate` is **reported, never optimised**: it has no
throughput term, so tuning on J alone would shrink the window to almost nothing (D15).

## 6. The protocol: dev -> select -> freeze -> test

```mermaid
flowchart LR
  D[dev: 5 seeds x all methods x 12 cells<br/>16,200 runs] --> S[select: feasible in EVERY loaded cell<br/>SLO <= 5%, success >= 99%, overload <= 10%<br/>maximise mean normalised goodput]
  S --> F[freeze configs/rq2_frozen.json<br/>commit BEFORE any test seed]
  F --> T[test: 10 seeds x 33 methods<br/>3,960 runs]
  T --> A[analysis: paired sign-flip tests,<br/>Holm, TOST, figures]
```

- **Normalised goodput** in a cell = goodput / best goodput of any *feasible* method in that cell (D19).
- Ties within 0.5% of the best score are broken by lower SLO violation, then lower overload, then a family-specific
  order.
- `experiments/run_rq2.py --phase dev|select|test` is resumable; `select` refuses if dev is incomplete, `test` refuses
  without a frozen config.

Selected: **alpha 0.25, beta 0.25, epsilon 0.05, kappa 0.8, n_c 32**.

## 7. Results (test seeds, from `HANDOFF.md` section 8)

- The frozen ACC is feasible in **all 8** loaded test cells (tightest: CAP-steady M = 96, SLO violation 3.48% vs 5%).
  No fixed window and no token-bucket rate is feasible in all 8 (best: 6 of 8).
- Primary comparisons (ACC minus baseline, 10 paired seeds; normalised goodput unless stated; exact sign-flip
  p = 0.002, Holm-adjusted 0.0117, unless noted in `HANDOFF.md`):
  - vs fixed W = 4: **+0.444**; vs token bucket 15/s: **+0.558**;
  - CAP-steady vs W = 4: -0.068 and CAP-burst vs W = 24: -0.063 (ACC lower, **as pre-specified**: a fixed window tuned
    for one regime can beat ACC in that regime);
  - CAP-drop vs W = 12: **+0.350** (adaptation pays off when capacity changes);
  - RATE-steady goodput vs W = 20: +0.008, equivalent within +-0.05 (TOST);
  - RATE-steady overload rate vs W = 20: **+0.073, ACC higher. This contradicts the pre-specified expectation** and
    is reported as such.
- Ablations (feasible loaded cells of 8): no-429 branch 7, best kappa = 1 config 5, frozen config with kappa = 1 3,
  no-latency branch 1, no decrease 0. The latency branch and *some* decrease are essential (the "no decrease"
  variant cannot show that the decrease must be multiplicative; Chapter IV r3 limits the claim to that).
- Findings for Chapter IV: window inflation (when demand does not fill W, ACC grows it up to 128, so after a capacity
  drop it needs several intervals to shrink: a p95 spike of about 0.76 s); recovery after CAP-drop is slower than for
  fixed windows (median 9-10 s vs about 5 s) because growth is additive.
- **Client-side cost** (the SLO is judged on server latency, which excludes the gateway queue): ACC's mean queue is
  within 6% of the oracle window's in CAP-steady and CAP-burst, but its end-to-end p95 is 10-22% higher in the
  capacity-limited scenarios and 76% higher in RATE-steady (each 429 waits out its Retry-After). Full write-up:
  `docs/chapter4_c_rq2.md` (Chapter IV, Section C; setup in `chapter4_a_setup.md`); evidence in `docs/evidence/rq2_v2_analysis_2026-12-08/`.

**Lesson for your defence:** ACC is not "always best". It is the only method that stays feasible across *all*
regimes without knowing the regime in advance; a fixed window tuned for one regime can beat it there and fail elsewhere
(the robustness matrix in `analysis.robustness_matrix`).

## 8. Try it (illustration, dev seed 0, not a thesis result)

```bash
PYTHONPATH=src python -c "
import json
from eem_acc import scenarios as S
from eem_acc.sim import run_scenario
fz = json.load(open('configs/rq2_frozen.json'))['acc']
for m in [S.acc_method(**fz), S.fixed_method(4), S.fixed_method(128)]:
    r = run_scenario(S.build('CAP-steady', 32, m, 0))['metrics']
    print(S.method_tag(m), round(r['goodput'], 1), r['call_success_rate'], round(r['slo_violation_rate'], 3),
          r['throttle_rate'], r['window_mean'])"
```

Output at commit 6fafd2d:

| Method | goodput (calls/s) | call success | SLO violation | overload rate | mean W |
|--------|------|------|------|------|------|
| ACC (frozen) | 18.1 | 1.000 | 0.028 | 0.00 | 4.6 |
| fixed W = 4 | 19.3 | 1.000 | 0.001 | 0.00 | 4.0 |
| fixed W = 128 ("no window") | 15.3 | 0.856 | 0.605 | 0.75 | 128 |

Read it like this: without a window, 75% of attempts are 503s, 3.4 attempts per call, and 60% of served calls break
the SLO. ACC finds a window near 4-5 on its own; W = 4 is slightly better *here* because it is the oracle for this
regime.

## 9. The RQ2 follow-up (after the simulated conference reviews)

A strict (simulated) reviewer said ACC was only compared with *static* limits, tuned on the same scenarios. The follow-up
(`docs/rq2_followup_design.md`, fixed before any valid run) asks three things:

- **F1, adaptive baselines.** Three published client-side limiters, re-implemented in `acc/baselines.py` from the
  Netflix concurrency-limits library: *Gradient2* (compares a short-term RTT with a long-term average; does not look
  at 429/503), *Vegas* (estimates the queue from RTT / minimum RTT; cuts on a drop) and an *overload-only AIMD*
  (halves on 429/503/504/timeout, grows by a step otherwise, like a client-side 429 limiter). Each is tuned on the dev
  seeds with about ACC's budget and selected with ACC's rule.
- **F2, new regimes.** Four server set-ups not used to design the scenarios (a mid-size server, a low rate limit, a
  stepped capacity ramp, a mixed server), on fresh seeds 200-209.
- **F3, window validation.** ACC's window inflates when demand does not fill it (Section 7). RFC 7661's idea: grow
  only if the window was actually in use. `ACCConfig.validation = "half"` grows only if at least half of the window
  was used (or a call had to wait); `"limited"` only if the window was full.

Two safety habits in the runner: every result carries a hash of the configuration *and* of the controller code, so a
resume never mixes results from different code; and the selection file records a digest of the dev results it was
made from.

Results (F1: no adaptive limiter feasible in all 8 cells; F2: ACC 7 of 8 new cells; F3: event overload 13.7% ->
9.1% / 4.6%): [chapter 10 section 6.4](10-results.md).

## 10. Self-check

1. Why are only 8 of 12 cells "loaded", and why decide that before running?
2. Why normalise goodput per cell instead of averaging raw goodput?
3. Why must the frozen config be committed before the first test seed?
4. What does "ACC higher overload in RATE-steady" mean for the paper's claims?
5. Why can an SLO-unaware limiter like Gradient2 not be feasible in CAP-steady, however long it runs?

Next: [05. EEM](05-eem.md).
