# IV. RESULTS — RQ2 part (draft r2)

<!-- Draft for the user's review. Numbers come from experiments/analyze_rq2.py on the RQ2 v2 dev and test results,
reproduced in the sandbox on 2026-12-08 (see "Provenance" at the end). The RQ1/RQ3 parts of Chapter IV come from the
S3.5 test phase and are written separately. Sub-section letters are provisional. -->

## A. RQ2 Experimental Setup

RQ2 asks whether ACC protects a shared API under concurrency. It is evaluated in a discrete-event simulation of
the API gateway of Section III-C, without an LLM: $M$ closed-loop agents each start at a uniform random time in [0, 1) s and then
repeatedly think (exponential, mean 0.1 s) and issue one call, which the gateway dispatches under the method being evaluated. Every method uses the same
gateway and the same retry policy (at most $r_{\max} = 6$ retries, truncated exponential backoff with jitter, base
0.1 s, cap 4 s, honouring `Retry-After`; client timeout $T_{\text{out}} = 1.0$ s), so differences between methods
come from the dispatch limit alone.

**Simulated server.** The server has a capacity $c$ and a hard cap of $2c$ in-flight calls. A call admitted while
$n$ calls are in flight takes a lognormal time (median 0.2 s, $\sigma = 0.25$) multiplied by
$1 + 1.5\max(0, n/c - 1)$, fixed at admission, so throughput falls when the server is driven beyond its capacity. At the hard cap the
server answers 503; an optional rate limit answers 429 with `Retry-After: 0.5`; both take 0.02 s. The SLO is a p95
server latency of $L_{\text{target}} = 0.45$ s; the *SLO violation rate* is the share of latency samples (HTTP 200
attempts and timed-out attempts) above it, so a timeout always counts as a violation. $T_{\text{out}} = 1.0$ s is about
$2.2\,L_{\text{target}}$ and 3.3 times the unloaded p95 latency (0.303 s), so it fires only under heavy overload or
in rare latency tails, and it is well below the backoff cap (4 s) and the length of a full retry chain (about 15 s),
so a timed-out call can still succeed on a retry. A fixed client timeout is the common setting of HTTP clients
(TCP's retransmission timeout, by contrast, is adaptive). *Call success* is measured over the calls requested before
$T - 20$ s, because a closed-loop agent almost always has a call in flight at the end of the run; 20 s exceeds the
longest retry chain.

**Scenarios.** Four server regimes (Table I) at $M \in \{8, 32, 96\}$ give 12 cells. Each run lasts 120 s of
simulated time. A cell is *loaded* if its offered demand exceeds a server limit by at least 20% at some time,
computed from the parameters alone before any run; 8 of the 12 cells are loaded, and selection and scoring use only
those. The light cells are reported as sanity checks.

*Table I. RQ2 scenarios (capacity / hard cap; loaded cells).*

| Scenario | Server | Event | Loaded at $M$ |
|---|---|---|---|
| CAP-steady | 4 / 8 | none | 8, 32, 96 |
| RATE-steady | 48 / 96, rate limit 100/s (burst 20) | none | 96 |
| CAP-drop | 24 / 48 | capacity and hard cap ×1/3 during [40, 80) s | 32, 96 |
| CAP-burst | 24 / 48 | open-loop Poisson burst of 80 extra calls/s during [40, 60) s | 32, 96 |

**Methods and tuning budget.** ACC (Section III-C) starts at $W_0 = 8$ with $W_{\min} = 1$, $W_{\max} = 128$; its
five parameters were tuned on a grid of 243 configurations ($\alpha, \beta \in \{0.25, 0.5, 0.75\}$,
$\epsilon \in \{0.05, 0.1, 0.2\}$, $n_c \in \{8, 16, 32\}$, $\kappa \in \{0.8, 0.9, 1.0\}$). The baselines are
fixed windows (12 values from 1 to 96) and a token bucket with backoff (15 rates from 10 to 130 calls/s, burst 1).
ACC thus had a larger tuning budget than either baseline (243 against 12 and 15 configurations); the comparisons
that do not favour ACC by construction are stated below.

**Selection (development seeds 0–4).** A configuration is *feasible* if, in every loaded cell (averaged over seeds),
its SLO violation rate is at most 5%, its call success at least 99% and its overload rate (429, 503, 504 and
timeouts per attempt) at most 10%. Its *score* is the mean over loaded cells of its goodput (successful calls per
second) divided by the best goodput of any method feasible in that cell; these denominators are frozen with the
configuration. In each family the feasible configuration with the highest score is chosen; candidates within 0.5% of the best score are treated as tied, and
among them the one with the lowest mean SLO violation is chosen (then the lowest overload rate). If no candidate of a
family is feasible, the *closest-to-feasible* one is used instead, i.e. the one feasible in the most loaded cells, then
with the highest score (applied only to the global static baselines). The selected configuration, the denominators
and the analysis were committed before any test seed was run.

**Test phase (seeds 100–109) and statistics.** Two primary comparisons were pre-registered with their expected
direction. P1 compares ACC with the selected *global* (one value for all scenarios) fixed window and token-bucket rate on the
score (expected: ACC
higher). P2 compares ACC with the best fixed window *of each scenario*, an oracle that knows the scenario (expected:
ACC lower in CAP-steady and CAP-burst, about equal goodput with a lower overload rate in RATE-steady, higher in
CAP-drop). Primary endpoints use a paired exact sign-flip test over the 10 test seeds (all 1,024 sign patterns),
Holm-corrected; the "about equal" endpoint is an equivalence test (TOST, margin ±0.05 normalised goodput). Effect
sizes are reported with paired 95% $t$ intervals. Per-cell results are descriptive. Results that contradict the
expected direction are reported as such.

**Disclosure.** An earlier scenario set (v1) was never run as an experiment, but its calibration on development
seeds showed a fixed window of 8 beating ACC almost everywhere, because every v1 regime had the same best window.
The scenarios above were redesigned after seeing this. To keep the comparison fair, the expected direction of every
comparison was stated in advance, ACC is compared with the per-scenario best fixed window (where it is expected to
lose in two scenarios), and the selection is repeated leaving one scenario out (Section IV-B4). The v1 calibration
evidence (432 development-seed runs) and the v2 calibration table are given in Appendix [X].

## B. RQ2 Results

**1) Selection outcome.** On the development seeds, 56 of the 243 ACC configurations were feasible, all with
$\kappa = 0.8$, the lowest value of the grid. The selected configuration is $\alpha = 0.25$, $\beta = 0.25$,
$\epsilon = 0.05$, $n_c = 32$, $\kappa = 0.8$. It is fifth by score: the five best feasible configurations score
within 0.5% of each other (0.952–0.948), so they are tied, and it has the lowest mean SLO violation among them (1.8%).
It lies on the edge of the grid in all five dimensions. The value $\kappa = 0.8$ was itself first seen in a
calibration run before the grid was fixed; the configurations with $\kappa = 0.9$ fail mainly in CAP-steady. Its tolerance band lies within the SLO:
$\kappa(1+\epsilon) = 0.84 \le 1$. No fixed window and no token-bucket rate was feasible in all loaded cells: small
values keep the SLO in CAP-steady but leave a large backlog in CAP-burst, and larger values break the SLO in
CAP-steady. The global baselines of P1 are therefore the closest-to-feasible values, a fixed window of 4 and a token
bucket of 15 calls/s, each infeasible on development seeds in 2 of the 8 loaded cells. The best-scoring fixed window
on development seeds, $W = 24$ (score 0.934 against 0.948 for ACC), is infeasible in 6 of 8 loaded cells (mean SLO
violation 21.7%, mean overload rate 33.2%).

**2) Primary comparisons (test seeds).** Table II lists the pre-registered endpoints. Six of the seven primary
endpoints came out in the expected direction; in RATE-steady, ACC's overload rate is *higher* than that of the
best fixed window for that scenario, not lower.

*Table II. Pre-registered primary comparisons (10 paired test seeds). Difference = ACC minus baseline, in normalised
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
there (score 0.934, 2 of 8 loaded cells feasible). With 10 seeds the smallest possible two-sided sign-flip $p$ value is $2/1024 \approx 0.002$, which every
two-sided endpoint reached (all 10 paired differences had the same sign). The paired-$t$ TOST agrees with the
sign-flip TOST for RATE-steady (90% CI [0.006, 0.010], inside ±0.05). Two secondary comparisons with the
closest-to-feasible values counted per scenario (fixed $W = 12$ and 33 calls/s, each infeasible only in CAP-steady
on development seeds) also favour ACC: +0.288 [0.287, 0.289] and +0.430 [0.428, 0.431].

P1 is close to certain by construction: to be feasible in CAP-steady (capacity 4), a single global window must be
about 4 and a single rate about 14–15 calls/s, which wastes most of the capacity in the other scenarios. P2, which
compares ACC with an oracle that knows the scenario, and the leave-one-scenario-out analysis (Section IV-B4) are the
informative comparisons. In P2, ACC lost 0.068 and 0.063 normalised goodput where a single small window is optimal
(CAP-steady) or where the optimal window is known in advance (CAP-burst), gained 0.350 where the capacity changes
during the run (CAP-drop), and matched the oracle's goodput where a rate limit binds (RATE-steady).

The contradicted endpoint is consistent with how AIMD finds a limit it does not know. The oracle window $W = 20$
sits at the rate limit (20 calls in flight at about 0.2 s per call is about 100 calls/s; measured goodput 96.6 calls/s)
and received no 429 response. ACC's window in RATE-steady at $M = 96$ ranged from its start value 8 up to 26 (mean
20.8 over the run), so it spent part of each run above the oracle's window, where 429 responses occur: 7.3% of its attempts were
429 responses, within the 10% overload limit but above the oracle's 0%. Avoiding 429 responses entirely requires
knowing the limit; AIMD probes for it at the cost of a bounded overload rate.

**3) Feasibility and client-side cost.** Table III summarises each key method by scenario on the test seeds. The
frozen ACC met all three limits in every loaded cell (worst cell: SLO violation 3.48% in CAP-steady, $M = 96$; call
success at least 99.98% in every loaded cell; overload rate at most 7.3%). It was the only tested method feasible in
all four scenarios. Every static method failed in at least one: the small global values in CAP-burst (call success
below 99% because the burst backlog is never cleared), the larger values in CAP-steady (worst-cell SLO violation up to 67%).

*Table III. Test seeds, mean over the loaded cells of each scenario. First column per scenario: normalised goodput /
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
meet the SLO by moving the wait to the client. The client-side cost is reported with every SLO figure: in the
capacity-limited scenarios ACC's end-to-end p95 latency (unfinished calls censored at the end of the run) and its
mean gateway queue length are close to those of the oracle window: in CAP-steady at $M = 96$, 5.56 s and 89.0 calls
for ACC against 5.10 s and 89.6 calls for $W = 4$; in CAP-burst at $M = 96$, 2.91 s and 93.8 calls against 2.45 s
and 90.8 calls for $W = 24$. When $M$ agents share a server that can serve 4 calls at a time, any method that
respects the capacity must queue the rest; ACC does not meet the SLO by queueing substantially more than the oracle
does. Windows that are too small do: in CAP-burst at $M = 32$, $W = 4$ has a mean queue of 508 calls over the run and
an end-to-end p95 of 61 s.

**4) Leave-one-scenario-out (development seeds).** When the selection is repeated without one scenario, the ACC
configuration chosen on the other three is feasible on the left-out scenario in all four folds (always with
$\kappa = 0.8$; worst case SLO violation 3.6% when CAP-steady is left out). The static baselines chosen the same way
fail on the left-out scenario when CAP-steady or CAP-burst is left out (for example, the window chosen without
CAP-steady, $W = 12$, has 52.6% SLO violation on it). When CAP-drop or RATE-steady is left out they pass on it, at a
low normalised goodput (0.15–0.24), but in those two folds no static value was feasible on the three training
scenarios, so the closest-to-feasible value was used. A configuration tuned without seeing a regime thus transferred
to it in every fold for ACC, and for the static methods only in the two folds whose training set already forced the
smallest values.

**5) Behaviour during events.** Fig. 1 shows one test seed (100) at $M = 32$; the numbers below are means over the
10 test seeds unless stated. When the capacity drops to a third in CAP-drop, ACC's window falls to about 10 within about
8 s in Fig. 1; over the event window its SLO violation is 9.9%, most of it at the start of the drop, against
16.0% for the oracle $W = 12$ and 59.2% for $W = 24$, and it keeps
slightly more than the oracle's goodput during the drop (35.6 against 33.3 calls/s) while serving 68% more calls
before and after it (103.5 and 91.3 against 58.2 and 57.8 calls/s). Two costs are visible. First, *window inflation*: when demand does
not fill the window, every interval is healthy and the window keeps growing, up to $W_{\max} = 128$ at $M = 32$
(mean window 57.7 in CAP-drop and 76.1 in CAP-burst at $M = 32$). The window then does not constrain anything, and
after a sudden change it needs several intervals to come down. This is the likely reason for the short p95 latency
spike at the start of each event in Fig. 1 (about 0.76 s in CAP-drop and 0.71 s in CAP-burst, seed 100). In CAP-burst at $M = 32$ the server's
concurrency reached its hard cap of 48 calls. Second, *slow recovery*: after the capacity returns, ACC
grows back additively (recovery times are measured on a trailing 5-s window and include up to 5 s of that lag for
every method) and recovers in a median of 9 s ($M = 32$) and 10 s ($M = 96$), against 4.5–5 s for the fixed
windows, whose limit never changed. In CAP-burst, ACC recovers as fast as the oracle (median 5 s against 5 s at
$M = 32$; 6.5 s against 6 s at $M = 96$), while $W = 4$ and the 15 calls/s token bucket do not recover before the end
of the run at $M = 32$.

**6) Ablations and $\kappa$.** Each branch of the update rule protects against a different failure (Table IV).
Without the latency branch, ACC grows the window until it no longer limits dispatch (503 responses appear only where
$M$ exceeds the hard cap) and violates the SLO in 7 of the 8 loaded cells (up to 52%; in CAP-steady at $M = 8$ it
behaves exactly like a fixed window of 8 or more): the latency signal is what keeps the SLO when the server slows
down before it rejects. In
that ablation an interval without a latency sample grows the window, because it has no latency rule to hold on.
Without the overload branch (it ignores 429, 503, 504 and timeouts), ACC is as good as the full controller in the
capacity-limited scenarios, where latency rises before the server rejects, but in RATE-steady half of its attempts
(50.3%) are 429 responses, because a rate limit rejects calls without slowing them down. With additive changes
only, no loaded cell is feasible. The controller target margin matters as much as the branches: the same
configuration with $\kappa = 1$ violates the SLO in CAP-steady (10.4%), as Section III-C predicts for a tolerance band
above the SLO, and the best $\kappa = 1$ configuration re-tuned on the development seeds is still infeasible in
CAP-steady on the test seeds (8.9%). A boundary check on the development seeds moved each parameter of the frozen
configuration one step beyond the grid edge it sits on ($\alpha = 0.125$, $\beta = 0.125$, $\epsilon = 0.025$,
$n_c = 64$, $\kappa = 0.7$); no variant scored higher (0.927–0.947 against 0.948), and $\beta = 0.125$ was infeasible in
one cell. No better configuration lies one step past the edge in any single dimension; $\kappa = 0.7$ trades
score (0.934) for a lower SLO violation (1.0%).

*Table IV. Ablations on the test seeds (8 loaded cells).*

| Variant | Score | Feasible cells | Mean / worst SLO violation | Mean overload rate | Mean e2e p95 / queue |
|---|---|---|---|---|---|
| ACC (frozen) | 0.947 | 8 / 8 | 1.8% / 3.5% | 1.4% | 2.15 s / 45.0 |
| No overload branch | 0.948 | 7 / 8 | 1.7% / 3.5% | 7.1% | 2.36 s / 38.0 |
| No latency branch | 0.874 | 1 / 8 | 31.2% / 52.2% | 8.4% | 3.53 s / 43.0 |
| Additive only | 0.887 | 0 / 8 | 25.5% / 66.7% | 16.7% | 2.65 s / 30.9 |
| $\kappa = 1$ (same configuration) | 0.917 | 3 / 8 | 6.1% / 11.0% | 1.5% | 2.32 s / 44.6 |
| Best $\kappa = 1$ (re-tuned on dev) | 0.915 | 5 / 8 | 4.8% / 9.2% | 0.9% | 2.55 s / 47.8 |

**7) Light cells and the objective $J$.** In the four light cells, where demand does not exceed any server limit,
ACC reached at least 98% of the goodput of the best of the fixed windows 4, 12, 20, 24 and 64 (for example 97.6
against 99.6 calls/s in RATE-steady at $M = 32$) with SLO violation below 1%, so it did not hurt where no control is
needed. The reported objective $J$ of Eq. (1) has no throughput term: in the loaded CAP-drop and RATE-steady cells,
$W = 4$ has $J = 1.000$, above ACC (0.964–0.996), although its goodput there is a quarter or less of ACC's (19.3
against 76–97 calls/s). In RQ2 there are no tasks, so the
success term of Eq. (1) is call success, and $W = 4$ reaches $J = 1.000$ because every call succeeds without latency excess or
overload signals. The
variants agree: over the loaded cells ACC has $J = 0.991$ with $\lambda = \gamma = 0.5$, 0.991 with the latency
excess over successful attempts only, and 0.983 with $\lambda = \gamma = 1$ (fixed $W = 4$: 0.973 in all three).
$J$ is therefore reported next to goodput, never alone.

**8) Limitations of RQ2.** The server is simulated, with one latency model and four regimes; the results show how
the controller behaves under these regimes, not how a particular production API behaves. Client timeouts were rare
(5,027 of 23.4 million test attempts), so RQ2 says little about timeout handling. ACC had a larger tuning budget than
the static baselines (243 configurations against 12 and 15), and the selected $\kappa$ lies at the lowest grid value;
the oracle comparison (P2), the re-tuned $\kappa = 1$ configuration and the boundary check are the parts of the
evaluation that do not favour ACC by construction.

*Fig. 1.* One test seed (100), $M = 32$: frozen ACC, the scenario's best fixed window and the global fixed window
$W = 4$. Top: window limit at dispatch (2-s mean); middle: successful calls per second; bottom: p95 server latency
of HTTP 200 attempts and timeouts per 2-s bin, with the SLO (0.45 s) dashed. Shaded: the event.
(`fig_rq2_timeseries`)

*Fig. 2.* All test methods: score against the worst loaded-cell SLO violation (log scale). Filled marker: feasible
in every loaded cell. (`fig_rq2_frontier`)

*Fig. 3.* Normalised goodput of the key methods per scenario on the test seeds; hatched cells violate a limit in
some loaded cell of that scenario. (`fig_rq2_robustness`)

## Provenance (not part of the paper text)

- Development results: the user's archive `rq2_v2_dev_results.tar.gz` (16,200 runs, seeds 0–4, SIM_VERSION 6).
  Re-running 5,725 of them in the sandbox on 2026-12-08 gave identical metrics (only the numpy version and source
  hash in the metadata differ). `--phase select` on these results reproduced `configs/rq2_frozen.json`
  byte-for-byte (dev digest `9994e60265900428`).
- Test results: re-run on 2026-12-08 from the frozen configuration (3,960 runs, seeds 100–109, no errors); boundary
  check 300 runs (development seeds). `experiments/analyze_rq2.py` output is stored in
  `docs/evidence/rq2_v2_analysis_2026-12-08/` (CSV tables, `rq2_tables.md`, figures as PDF). Every value above
  matches the values recorded on 2026-11-14 (HANDOFF section 8).
- Values computed outside `analyze_rq2.py` (from the stored test units, same seeds): light-cell goodput and SLO,
  maximum server concurrency, ACC window range and means, the fixed $W = 20$ goodput in RATE-steady, and the mean
$J$ over loaded cells; the script used is in the same
  folder (`extra_facts.py`).

## Review record (not part of the paper text)

- Fresh-context check of r1 (2026-12-08): 2 High, 8 Medium, 7 Low, all applied in r2. High: the selection rule
  (the frozen configuration is fifth by score and won the pre-registered tie rule; checked in `configs/rq2_frozen.json`)
  and the client-side cost next to every SLO number (Tables III and IV now carry e2e p95 and queue). Medium: T_out
  justification, J variants and the call-success term, P1 wording and W = 24 next to P1a, the no-latency-branch
  mechanism, the RATE-steady mechanism stated as consistent with the data (window 8-26, mean 20.8, checked in the
  stored units), Fig. 1 seed vs 10-seed means, kappa disclosure, definitions (SLO violation, call success over
  T - 20 s, recovery lag). Low: LOSO wording, "up to 67%", queue wording, "not substantially more", 99.98%, boundary
  wording, style.
