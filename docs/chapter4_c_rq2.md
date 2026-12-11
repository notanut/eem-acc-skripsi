# IV. RESULTS — part C (draft r4)

## C. RQ2 Results

**1) Selection outcome.** On the development seeds, 56 of the 243 ACC configurations were feasible, all with
$\kappa = 0.8$, the lowest value of the grid. The selected configuration is $\alpha = 0.25$, $\beta = 0.25$,
$\epsilon = 0.05$, $n_c = 32$, $\kappa = 0.8$. It is fifth by score: the five best feasible configurations score
within 0.5% of each other (0.952–0.948), so they are tied, and it has the lowest mean SLO violation among them (1.8%).
It lies on the edge of the grid in all five dimensions. The value $\kappa = 0.8$ was itself first seen in a
calibration run before the grid was fixed. None of the 81 configurations with $\kappa = 0.9$ was feasible; 240 of
their 270 failing cells are in CAP-steady. The selected configuration's tolerance band lies within the SLO:
$\kappa(1+\epsilon) = 0.84 \le 1$. No fixed window and no token-bucket rate was feasible in all loaded cells: small
values keep the SLO in CAP-steady but leave a large backlog in CAP-burst, and larger values break the SLO in
CAP-steady. The global baselines of P1 are therefore the closest-to-feasible values, a fixed window of 4 and a token
bucket of 15 calls/s, each infeasible on development seeds in 2 of the 8 loaded cells. The best-scoring fixed window
on development seeds, $W = 24$ (score 0.934 against 0.948 for ACC), is infeasible in 6 of 8 loaded cells (mean SLO
violation 21.7%, mean overload rate 33.2%).

**2) Primary comparisons (test seeds).** Table VI lists the pre-specified endpoints. Six of the seven primary
endpoints came out in the expected direction; in RATE-steady, ACC's overload rate is *higher* than that of the
best fixed window for that scenario, not lower.

*Table VI. Pre-specified primary comparisons (10 paired test seeds). Difference = ACC minus baseline, in normalised
goodput unless stated; exact sign-flip test, Holm-corrected over the seven primary endpoints.*

| Endpoint | Expected | Difference [95% CI] | $p_{\text{Holm}}$ | Outcome |
|---|---|---|---|---|
| P1a: vs global fixed $W = 4$ (closest to feasible) | ACC higher | +0.444 [0.443, 0.445] | 0.012 | as expected |
| P1b: vs token bucket 15/s (closest to feasible) | ACC higher | +0.558 [0.556, 0.559] | 0.012 | as expected |
| P2 CAP-steady: vs $W = 4$ | ACC lower | −0.068 [−0.071, −0.066] | 0.012 | as expected |
| P2 CAP-burst: vs $W = 24$ | ACC lower | −0.063 [−0.064, −0.061] | 0.012 | as expected |
| P2 CAP-drop: vs $W = 12$ | ACC higher | +0.350 [0.348, 0.352] | 0.012 | as expected |
| P2 RATE-steady: vs $W = 20$ | about equal (±0.05) | +0.008 [0.005, 0.011] | 0.007 (TOST) | equivalent |
| P2 RATE-steady overload rate: vs $W = 20$ | ACC lower | +0.073 [0.071, 0.075] | 0.012 | **contradicts** |

For reference next to P1a: the best-scoring fixed window on the development seeds, $W = 24$, is infeasible
there (Section IV-C1). With 10 seeds the smallest possible two-sided sign-flip $p$ value is $2/1024 \approx 0.002$, which every
two-sided endpoint reached (all 10 paired differences had the same sign). The paired-$t$ TOST agrees with the
sign-flip TOST for RATE-steady (90% CI [0.006, 0.010], inside ±0.05). Two secondary comparisons with the
closest-to-feasible values counted per scenario (fixed $W = 12$ and 33 calls/s, each infeasible only in CAP-steady
on development seeds) also favour ACC: +0.288 [0.287, 0.289] and +0.430 [0.428, 0.431].

P1 is close to certain by construction: to be feasible in CAP-steady (capacity 4), a single global window must be
about 4 and a single rate about 14–15 calls/s, which wastes most of the capacity in the other scenarios. P2, which
compares ACC with an oracle that knows the scenario, and the leave-one-scenario-out analysis (Section IV-C4) are the
informative comparisons. In P2, ACC lost 0.068 and 0.063 normalised goodput where a single small window is optimal
(CAP-steady) or where the optimal window is known in advance (CAP-burst), gained 0.350 where the capacity changes
during the run (CAP-drop), and matched the oracle's goodput where a rate limit binds (RATE-steady).

The contradicted endpoint is consistent with how AIMD finds a limit it does not know. The oracle window $W = 20$
sits at the rate limit (20 calls in flight at about 0.2 s per call is about 100 calls/s; measured goodput 96.6 calls/s)
and received no 429 response. ACC's window in RATE-steady at $M = 96$ ranged from its start value 8 up to 26 (mean
20.8 over the run), so it spent part of each run above the oracle's window, where 429 responses occur. A fixed window
avoids 429 responses only if it is set below the limit; AIMD finds the limit by exceeding it, here at an overload
rate of 7.3% (within the 10% limit; the rate depends on $\beta$, $n_c$ and Retry-After) and an end-to-end p95
latency 76% above the oracle's (1.76 s against 1.00 s), because each 429 waits out its Retry-After before the
retry.

**3) Feasibility and client-side cost.** Fig. 2 places every tested method by score and worst-cell SLO violation, and
Table VII and Fig. 3 summarise each key method by scenario on the test seeds. The
frozen ACC met all three limits in every loaded cell (worst cell: SLO violation 3.48% in CAP-steady, $M = 96$; call
success at least 99.98% in every loaded cell; overload rate at most 7.3%). It was the only tested method feasible in
all four scenarios. Every static method failed in at least one: the small global values in CAP-burst (call success
below 99% because the burst backlog is never cleared), the larger values in CAP-steady (worst-cell SLO violation up to 67%).

*Table VII. Test seeds, mean over the loaded cells of each scenario. First column per scenario: normalised goodput /
SLO violation / overload rate (✗ = violates a limit in some loaded cell of the scenario); second column: client-side
cost, end-to-end p95 latency (unfinished calls censored at the end of the run) / mean gateway queue length (calls).
For the paper the two halves may be split into two tables.*

| Method | CAP-steady | client | RATE-steady | client | CAP-drop | client | CAP-burst | client |
|---|---|---|---|---|---|---|---|---|
| ACC (frozen) | 0.931 / 3.1% / 0.0% | 2.66 s / 38.7 | 0.977 / 0.1% / 7.3% | 1.76 s / 61.7 | 0.967 / 1.5% / 1.6% | 1.71 s / 37.2 | 0.937 / 1.0% / 0.5% | 2.02 s / 54.2 |
| Fixed $W = 4$ (global) | 1.000 / 0.1% / 0.0% | 2.42 s / 39.2 | 0.194 / 0.1% / 0.0% | 5.10 s / 89.6 | 0.240 / 0.1% / 0.0% | 3.41 s / 57.8 | 0.175 / 0.1% / 0.0% ✗ | 61.66 s / 568.8 |
| Token bucket 15/s (global) | 0.775 / 1.2% / 0.0% | 3.08 s / 40.3 | 0.150 / 0.1% / 0.0% | 6.43 s / 90.9 | 0.186 / 0.1% / 0.0% | 4.30 s / 59.1 | 0.136 / 0.1% / 0.0% ✗ | 65.82 s / 675.8 |
| Fixed $W = 12$ (best for CAP-drop) | 0.803 / 53.3% / 54.9% ✗ | 3.89 s / 0.3 | 0.582 / 0.1% / 0.0% | 1.68 s / 77.8 | 0.617 / 3.6% / 0.0% | 1.91 s / 46.8 | 0.525 / 0.1% / 0.0% | 11.41 s / 154.6 |
| Fixed $W = 20$ (best for RATE-steady) | 0.802 / 53.1% / 55.0% ✗ | 3.88 s / 0.0 | 0.968 / 0.1% / 0.0% | 1.00 s / 66.0 | 0.922 / 8.7% / 27.1% ✗ | 2.36 s / 22.9 | 0.869 / 0.1% / 0.0% | 2.89 s / 68.3 |
| Fixed $W = 24$ (best for CAP-burst) | 0.803 / 53.0% / 54.9% ✗ | 3.88 s / 0.0 | 1.002 / 0.1% / 51.0% ✗ | 2.60 s / 3.6 | 1.033 / 7.8% / 25.1% ✗ | 1.87 s / 19.9 | 0.999 / 0.1% / 0.0% | 1.66 s / 51.1 |
| ACC, $\kappa = 1$ (ablation) | 0.882 / 10.4% / 0.0% ✗ | 2.79 s / 38.0 | 0.978 / 0.1% / 7.4% | 1.77 s / 61.7 | 0.949 / 4.6% / 1.7% ✗ | 1.81 s / 35.3 | 0.909 / 4.4% / 0.5% ✗ | 2.40 s / 55.5 |

Normalised goodput can exceed 1 because the denominators are the best goodput of a method that was feasible on the
development seeds; a method that overloads the server can exceed it while violating a limit.

The SLO is judged on server latency, which excludes the time a call waits in the gateway queue. ACC could therefore
meet the SLO by moving the wait to the client, so every table reports the client-side cost next to the SLO. ACC
holds back about as many calls as the oracle: its mean gateway queue is within 6% of the oracle window's in
CAP-steady and CAP-burst (38.7 against 39.2 and 54.2 against 51.1 calls, Table VII) and lower in CAP-drop. Its
end-to-end p95 latency (unfinished calls censored at the end of the run) is 10–22% higher in the capacity-limited
scenarios (2.66 against 2.42 s in CAP-steady, 2.02 against 1.66 s in CAP-burst), in line with its 6–7% lower
goodput there, and 76% higher in RATE-steady because of the 429 retries. When $M$ agents share a server that can
serve 4 calls at a time, any method that respects the capacity must queue the rest. Windows that are too small do: in CAP-burst at $M = 32$, $W = 4$ has a mean queue of 508 calls over the run and
an end-to-end p95 of 61 s.

*Sensitivity to the limits (exploratory, post hoc, not pre-specified).* Judged on the worst
loaded cell, for the 14 key methods of the RQ2 cell table: with an overload limit of 5%, no key method is feasible
(ACC's worst cell: 7.29%), and with an SLO limit of 3% none is either (ACC's worst cell: 3.48%); since tightening a
limit can only remove methods, no tested method is feasible then. With an SLO limit of 5% and an overload limit
between 7.5% and 15%, the frozen ACC is the only feasible key method. With an SLO limit of 10%, the closest-to-feasible
$\kappa = 1$ configuration of Table VIII is feasible too. Feasibility is also a whole-run average: over the CAP-drop
event window at $M = 32$ ACC exceeded both limits, and over the CAP-burst window at $M = 32$ its SLO violation (5.1%)
was just above the limit (Section IV-C5); at $M = 96$ it stayed within both limits in both event windows.

**4) Leave-one-scenario-out (development seeds).** When the selection is repeated without one scenario, the ACC
configuration chosen on the other three is feasible on the left-out scenario in all four folds (always with
$\kappa = 0.8$; worst case SLO violation 3.6% when CAP-steady is left out). The static baselines chosen the same way
fail on the left-out scenario when CAP-steady or CAP-burst is left out (for example, the window chosen without
CAP-steady, $W = 12$, has 52.6% SLO violation on it). When CAP-drop or RATE-steady is left out they pass on it, at a
low normalised goodput (0.15–0.24), but in those two folds no static value was feasible on the three training
scenarios, so the closest-to-feasible value was used. A configuration tuned without seeing a regime thus transferred
to it in every fold for ACC, and for the static methods only in the two folds whose training set already forced the
smallest values. The grid itself, in particular $\kappa = 0.8$, was set after calibration runs that included every
regime, so the leave-one-scenario-out analysis tests the selection step, not the design of the grid.

**5) Behaviour during events.** Fig. 4 shows one test seed (100) at $M = 32$; the numbers below are means over the
10 test seeds unless stated. When the capacity drops to a third in CAP-drop, ACC's window in Fig. 4 falls from about 120 to about 9 within
10 s, and its p95 latency stays above the SLO for about 8 s after the drop. Over the event window (10-seed means) its
SLO violation is 9.9%, against 16.0% for the oracle $W = 12$ and 59.2% for $W = 24$, and its overload rate is 13.7%,
against 0.0% for $W = 12$ and 57.0% for $W = 24$. It keeps slightly more than the oracle's goodput during the drop
(35.6 against 33.3 calls/s; end-to-end p95 0.97 against 1.06 s) while serving 68% more calls before and after it
(103.5 and 91.3 against 58.2 and 57.8 calls/s). During the burst in CAP-burst at $M = 32$, ACC has 5.1% SLO
violation and 5.3% overload rate, against 0.0% and 0.0% for the oracle $W = 24$, at 106.8 against 116.3 calls/s. Two costs are visible. First, *window inflation*: when demand does
not fill the window, every interval is healthy and the window keeps growing, up to $W_{\max} = 128$ at $M = 32$
(mean window 57.7 in CAP-drop and 76.1 in CAP-burst at $M = 32$). The window then does not constrain anything, and
after a sudden change it needs several intervals to come down. TCP has the same problem with application-limited senders, where the window should not grow while it is not in use [47]. The event-window overload rates are consistent with
this: an inflated window lets all 32 agents' calls reach a server whose hard cap has fallen to 16, which answers
503, whereas $W = 12$ cannot reach that cap. Any window above the new capacity (8) sees a latency spike at the drop
($W = 12$ has 16% violation); inflation makes the spike larger rather than causing it (in Fig. 4 the p95 latency
peaks at about 0.76 s in CAP-drop and 0.71 s in CAP-burst). In CAP-burst at $M = 32$ the server's concurrency reached
its hard cap of 48 calls. Second, *slow recovery*: after the capacity returns, ACC
grows back additively (a method has recovered at the first time after the event from which five consecutive 1-s grid
points are good: in the trailing 5-s window its goodput is at least 90% of its pre-event goodput, the p95 latency of its
successful attempts at most the larger of the SLO and its pre-event p95, and its end-to-end p95 at most twice the
pre-event value; recovery times therefore include up to 5 s of lag for every method) and recovers in a median of 9 s ($M = 32$) and 10 s ($M = 96$), against 4.5–5 s for the fixed
windows that degraded (their limit never changed; $W = 4$ and the 15 calls/s token bucket never degraded in
CAP-drop). In CAP-burst, ACC recovers as fast as the oracle (median 5 s against 5 s at
$M = 32$; 6.5 s against 6 s at $M = 96$), while $W = 4$ and the 15 calls/s token bucket do not recover before the end
of the run at $M = 32$.

**6) Ablations and $\kappa$.** Each branch of the update rule protects against a different failure (Table VIII).
Without the latency branch, ACC grows the window until it no longer limits dispatch (503 responses appear only where the
calls in flight can exceed the hard cap: $M$ above it, or the open-loop burst) and violates the SLO in 7 of the 8 loaded cells (up to 52%; in CAP-steady at $M = 8$ it
behaves exactly like a fixed window of 8 or more): the latency signal is what keeps the SLO when the server slows
down before it rejects. In
that ablation an interval without a latency sample grows the window, because it has no latency rule to hold on.
Without the overload branch (it ignores 429, 503, 504 and timeouts), ACC is as good as the full controller in the
capacity-limited scenarios, where latency rises before the server rejects, but in RATE-steady half of its attempts
(50.3%) are 429 responses, because a rate limit rejects calls without slowing them down. The third
ablation never decreases the window (it only grows or holds; in CAP-steady at $M = 8$ it is identical to a fixed
window of 8): without any decrease, no loaded cell is feasible. This shows that decreases are needed; it says nothing
about multiplicative against additive decrease. The target margin $\kappa$ also matters: the same configuration with
$\kappa = 1$ violates the SLO in CAP-steady (10.4%), as Section III-C predicts for a tolerance band above the SLO.
The $\kappa = 1$ configuration closest to feasible on the development seeds (feasible in 5 of 8 cells there, score
0.919) is again infeasible in CAP-steady on the test seeds (8.9%). A boundary check on the development seeds moved each parameter of the frozen
configuration one step beyond the grid edge it sits on ($\alpha = 0.125$, $\beta = 0.125$, $\epsilon = 0.025$,
$n_c = 64$, $\kappa = 0.7$); no variant scored higher (0.927–0.947 against 0.948), and $\beta = 0.125$ was infeasible in
one cell. No better configuration lies one step past the edge in any single dimension; $\kappa = 0.7$ trades
score (0.934) for a lower SLO violation (1.0%).

*Table VIII. Ablations on the test seeds (8 loaded cells).*

| Variant | Score | Feasible cells | Mean / worst SLO violation | Mean overload rate | Mean e2e p95 / queue |
|---|---|---|---|---|---|
| ACC (frozen) | 0.947 | 8 / 8 | 1.8% / 3.5% | 1.4% | 2.15 s / 45.0 |
| No overload branch | 0.948 | 7 / 8 | 1.7% / 3.5% | 7.1% | 2.36 s / 38.0 |
| No latency branch | 0.874 | 1 / 8 | 31.2% / 52.2% | 8.4% | 3.53 s / 43.0 |
| No decrease (window only grows or holds) | 0.887 | 0 / 8 | 25.5% / 66.7% | 16.7% | 2.65 s / 30.9 |
| $\kappa = 1$ (same configuration) | 0.917 | 3 / 8 | 6.1% / 11.0% | 1.5% | 2.32 s / 44.6 |
| $\kappa = 1$, closest to feasible on dev (5/8 there) | 0.915 | 5 / 8 | 4.8% / 9.2% | 0.9% | 2.55 s / 47.8 |

**7) Light cells and the objective $J$.** In the four light cells, where demand does not exceed any server limit,
ACC reached 98.0–100% of the goodput of the best fixed window of the cell, over all 12 fixed windows run on the test
seeds (lowest: 97.6 against 99.6 calls/s in RATE-steady at $M = 32$), with SLO violation below 1%, so it did not hurt where no control is
needed. The reported objective $J$ of Eq. (1) has no throughput term: in the loaded CAP-drop and RATE-steady cells,
$W = 4$ has $J = 1.000$, above ACC (0.964–0.996), although its goodput there is about a quarter or less of ACC's (19.3
against 76–97 calls/s). The primary $J$ averages the latency excess over all attempts, as in Eq. (1) (429 and 503 attempts contribute about zero). In RQ2 there are no tasks, so the
success term of Eq. (1) is call success, and $W = 4$ reaches $J = 1.000$ because every call succeeds without latency excess or
overload signals. The
variants agree: over the loaded cells ACC has $J = 0.991$ with $\lambda = \gamma = 0.5$, 0.991 with the latency
excess over successful attempts only, and 0.983 with $\lambda = \gamma = 1$ (fixed $W = 4$: 0.973 in all three).
$J$ is therefore reported next to goodput, never alone.

**8) Follow-up after the conference reviews (pre-specified, run after the main analysis).** A follow-up
(`docs/rq2_followup_design.md`, version 2, revised after a discarded partial development run; no test or new-regime
data had been seen) asked three questions; the original results above are unchanged,
and the frozen ACC re-run reproduced them (largest difference $1.4 \times 10^{-14}$).

- *Adaptive baselines.* Re-implementations of three published client-side limiters from Netflix's concurrency-limits
  library [51] (the gradient idea is described in [48], Vegas in [50]) were tuned on the development seeds: Vegas with ACC's 243 configurations, Gradient2 with 270 and an
  overload-only AIMD (ATB-like) with its full grid of 27. They are simplified to ACC's per-interval statistics (no
  probe jitter). Gradient2 ignores 429/503 responses, Vegas also decreases its limit on overload responses, and the overload-only AIMD reacts only
  to them; none of them is given the SLO, while ACC's latency target sits below it. None of the 540 configurations was feasible in all 8 loaded cells
  (ACC: 56 of 243). The closest-to-feasible configuration of each was feasible in 4 (Gradient), 5 (Vegas) and 3 (AIMD)
  of the 8 loaded cells on the test seeds, with worst-cell SLO violations of 64.5%, 62.6% and 34.1%. ACC's score was
  higher than each (+0.080, +0.039 and +0.084, Holm-adjusted $p = 0.0059$, the smallest attainable). All three failed
  the three CAP-steady cells on the SLO (Gradient and Vegas do not use the SLO); Gradient also failed RATE-steady on
  overload (its mean call success over the loaded cells was 92.4%). Among the tested variants (with the ablations), only ACC, which has both a
  latency target below the SLO and an overload branch, was feasible; the SLO-unaware limiters were expected to fail
  the SLO criterion.
- *New regimes.* On four regimes not used in the design, on the same simulator (a mid-size server, a low rate limit, a stepped capacity ramp
  that is a CAP-drop variant, a mixed server; fresh seeds 200–209), ACC was feasible in 7 of 8 loaded cells. It failed the low-rate-limit cell at
  $M = 96$ on overload (10.86% against the 10% limit), the rate-limit behaviour seen in RATE-steady. Unlike the
  original regimes, these milder ones let several static limits pass every loaded cell (fixed windows of 8 or less,
  token buckets up to 33 calls/s and 50 calls/s), at lower scores (at best 0.807 against ACC's 0.964), and the best
  fixed window differed by cell (8 to 20). The selected Vegas was feasible in 6 of 8 at a similar score (0.968),
  failing the same two rate-limited cells on overload; Gradient and the overload-only AIMD in 4 of 8 each. So ACC's
  unique feasibility in Section IV-C3 is a property of the original regimes, not a general one. Descriptive.
- *Window validation.* Growing the window only when it is in use (RFC 7661 [47]: grow only if at least half of the
  window, or all of it, was in use) cut ACC's overload rate during the
  CAP-drop event at $M = 32$ from 13.7% to 9.1% (half-window rule) and 4.6% (grow only when the window was full),
  Holm-adjusted $p = 0.0039$ each, and its SLO violation there from 9.9% to 7.2% and 5.0% (descriptive; the stricter rule brings it to just above the 5% limit, 5.04%). In that cell
  the mean window over the run fell from 57.7 to 41.0 and 25.0, and the per-run maximum from 125 to 59 and 31;
  feasibility, score (0.947 to 0.948) and the median recovery time (9 s) did not change.

*Fig. 2.* All test methods: score against the worst loaded-cell SLO violation (log scale). Filled marker: feasible
in every loaded cell. (`fig_rq2_frontier`)

*Fig. 3.* Normalised goodput of the key methods per scenario on the test seeds; hatched cells violate a limit in
some loaded cell of that scenario. (`fig_rq2_robustness`)

*Fig. 4.* One test seed (100), $M = 32$: frozen ACC, the scenario's best fixed window and the global fixed window
$W = 4$. Top: window limit at dispatch (2-s mean); middle: successful calls per second; bottom: p95 server latency
of HTTP 200 attempts and timeouts per 2-s bin, with the SLO (0.45 s) dashed. Shaded: the event.
(`fig_rq2_timeseries`)

## Provenance (not part of the paper text)

The post hoc threshold analysis in IV-C3 (2026-12-10) is in `docs/evidence/review_analyses_2026-12-10/` (`analyses.py`, `rq2_threshold_sensitivity_key_methods.csv`).

Moved here from `chapter4_rq2.md (B)` when Chapter IV was reordered to RQ1 first (2026-12-09); the earlier provenance and review
records, with the old section, table and figure numbers, are in `docs/chapter4_notes.md`.
