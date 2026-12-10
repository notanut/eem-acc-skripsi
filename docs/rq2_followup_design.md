# RQ2 follow-up design: adaptive baselines, window validation, new regimes (2026-12-10)

**Status: pre-specified before any valid follow-up run.** Version 1 was committed before an `fdev` run started (commit
7d8dd3a). That run was stopped after about 3,600 of 20,520 units and discarded, because the code review
(`reviews/2026-12-10-rq2-followup-code-review-record.md`) found fidelity problems in the Vegas and Gradient baselines.
**Version 2 (this text)** fixes them and, by the user's decision (2026-12-10), widens the Gradient and Vegas grids and
moves the N-CAP-ramp steps earlier; all runs use a new result root. No version-1 result is used. Asked for by the
user ("just do it in order", 2026-12-10) after the strict review's W1/W2 points. This is a follow-up to the
published RQ2 analysis, not part of the original pre-registration: everything here is reported as a pre-specified
follow-up, and the original RQ2 results stay as they are.

## 1. Questions

- **F1 (adaptive baselines).** With a tuning budget equal to ACC's, is any established adaptive concurrency
  limiter feasible in all 8 original loaded cells, and how does it score against ACC?
- **F2 (new regimes).** On four regimes that played no part in the design of the scenarios or the grid, evaluated
  on fresh seeds, in how many loaded cells is each method feasible (same three limits)?
- **F3 (window validation).** Does growing the window only when it is in use reduce ACC's overload during the
  CAP-drop event (M = 32) without losing feasibility in the original or the new loaded cells?

## 2. Methods

All share the gateway, the retry policy and the control interval of n_c finished attempts; W0 = 8, Wmin = 1,
Wmax = 128 for every adaptive method. Latency samples are HTTP 200 attempts and client timeouts (at T_out), as for
ACC. "Drop" = any overload signal (429, 503, 504, timeout) in the interval. `inflight` = the largest number of slots
in use at a grant during the interval. Implementations: `src/eem_acc/acc/baselines.py`.

| Family | Source | Rule (per interval) | Grid (configurations) |
|---|---|---|---|
| Gradient | Netflix concurrency-limits Gradient2Limit [48] | longRtt = the library's ExpAvgMeasurement of the interval mean RTT (mean of the first 10 samples, then factor 2/(long_window+1); ×0.95 if longRtt/shortRtt > 2); hold if inflight < limit/2; gradient = clamp(tolerance·longRtt/shortRtt, 0.5, 1); limit ← (1−s)·limit + s·(gradient·limit + queue), queue √ = max(1, ⌊√⌊limit⌋⌋). Drops ignored, as in the library. | tolerance {1.0, 1.1, 1.25, 1.5, 2.0} × smoothing {0.1, 0.2, 0.5} × long_window {10, 50, 200} × queue {2, √limit} × n_c {8, 16, 32} = 270 |
| Vegas | Netflix VegasLimit [48] | rtt = interval mean; rtt_noload = minimum (re-probed every probe_multiplier·limit intervals); on a drop limit − lg (also in an interval with only overload responses: a deliberate choice, since the library's per-request and windowed paths differ here; it never favours Vegas); hold if inflight·2 < limit; queue = ⌈limit·(1 − noload/rtt)⌉; ≤ lg → + β; < α → + lg; > β → − lg; smoothing. lg = max(1, ⌊log10⌊limit⌋⌋) (integer, as the library), α = ⌊a·lg⌋, β = ⌊b·lg⌋. | a {1, 2, 3} × b {3, 4, 6} × smoothing {0.2, 0.5, 1} × probe_multiplier {10, 30, 100} × n_c {8, 16, 32} = 243 |
| Overload-only AIMD | Netflix AIMDLimit; client-side 429 limiter (ATB-like [17]) | drop → ⌊limit·backoff⌋; else if inflight·2 ≥ limit → + increase | backoff {0.5, 0.75, 0.9} × increase {1, 2, 4} × n_c {8, 16, 32} = 27 (all combinations of its parameters) |
| ACC + validation | RFC 7661 [47] | ACC (frozen parameters, not retuned); the additive increase is applied only if the window was in use: `half` = peak in-use ≥ W/2 or the window was limiting (RFC 7661's validated phase); `limited` = a grant filled the window or a call waited for a slot | 2 variants |

Simplifications against the libraries (stated in the paper if used): interval statistics instead of per-request
samples; no probe jitter; an interval without a latency sample holds the limit (as ACC). The Vegas grid has the
size of ACC's (243), the Gradient grid 270 (five tolerances, from 1.0, below the SLO-to-base-latency ratio of about
1.49, to 2.0); the overload-only AIMD has 3 parameters, so its full 3×3×3 grid is used. Gradient and Vegas do not know
the SLO: with grids that start too high they could not pass the small-capacity cells, which is why the grids were
widened (version 2).

## 3. Phases, seeds and selection

| Phase | Cells | Seeds | Methods |
|---|---|---|---|
| fdev | the 8 original loaded cells | dev 0–4 | 540 follow-up configurations (21,600 units) |
| fselect | — | — | per family: ACC's rule (feasible in all 8 loaded cells, best score with the **frozen** dev denominators of `configs/rq2_frozen.json`, ties within 0.5% → lowest mean SLO violation, overload, larger n_c, tag); if none is feasible, closest-to-feasible (most feasible cells, score, SLO violation, tag) |
| (all) | results carry the configuration hash and a hash of the controller code; a resume or `fselect` refuses results from other code, and `fselect` requires a complete `fdev` | | |
| ftest | all 12 original cells | test 100–109 | frozen ACC (re-run: must reproduce the stored test cell table), ACC + `half`, ACC + `limited`, the three selected configurations |
| fnew | the 12 cells of the new regimes | fresh 200–209 | ftest methods + all 12 fixed windows + all 15 token-bucket rates of the original dev grid |

**New regimes** (defined before any run; loaded cells by the original offered-load rule, 8 loaded):

| Scenario | Server (capacity / hard cap, rate limit) | Event | Loaded at M |
|---|---|---|---|
| N-CAP-mid | 12 / 24 | none | 32, 96 |
| N-RATE-low | 48 / 96, 50/s (burst 10) | none | 32, 96 |
| N-CAP-ramp | 24 / 48 | capacity and cap ×2/3 at 30 s, ×1/3 at 45 s, ×2/3 at 60 s, ×1 at 75 s (windows pre 10–30, during 30–75, post 75–95 s) | 32, 96 |
| N-mixed | 16 / 32, 60/s (burst 12) | none | 32, 96 |

Denominators for the new cells: the best goodput of any method feasible in that cell on the fresh seeds (there is
no dev phase for the new regimes); a cell without a feasible method is unscored. The per-cell best fixed window is
reported as an oracle.

## 4. Outcomes and analysis (descriptive; the few tests are stated here)

- F1: per family, the number of feasible configurations on dev, the selected configuration, its dev and test
  feasibility (cells feasible of 8) and score; ACC's for comparison. Paired difference in score ACC − family on the
  10 test seeds with an exact two-sided sign-flip test and a 95% t interval (one test per family, Holm over 3).
- F2: per method, loaded new cells feasible (of 8), worst-cell SLO violation, overload rate and call success,
  score, end-to-end p95. No test (fresh regimes, descriptive).
- F3: CAP-drop M = 32 event-window ("during") overload rate, ACC + validation − ACC, paired over the 10 test
  seeds, exact two-sided sign-flip test (one test per variant, Holm over 2: the only F3 tests); the SLO violation in
  that window is descriptive; feasibility in the 8 original and 8 new
  loaded cells; recovery time; mean window. Same for CAP-burst M = 32 descriptively.
- Everything else is descriptive. Thresholds are the original ones (SLO 5%, success 99%, overload 10%).

## 5. Reproducibility check

The ftest re-run of the frozen ACC must reproduce `docs/evidence/rq2_v2_analysis_2026-12-08/cell_table.csv`
(goodput, SLO violation, overload, success per cell; tolerance 1e-9; 10 seeds per cell; a missing value counts as a
mismatch). A mismatch stops the analysis, as do incomplete phases or results from other code. The selection file
records a digest of the `fdev` results it was made from; `ftest`, `fnew` and the analysis check it.

## 6. What this cannot show

N-CAP-ramp uses the same server and the same 1/3 trough as CAP-drop; it is a CAP-drop variant with a stepped ramp,
not an independent regime.

The scripted closed-loop clients are the same as in RQ2, so this still tests generic API clients, not LLM agents.
The new regimes use the same latency model and server; "fresh" means unseen by the design, not real.
