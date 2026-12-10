# RQ2 follow-up results (2026-12-10)

Design: `docs/rq2_followup_design.md` (version 2, fixed before any valid run). Runs: result root
`/home/claude/rq2fu2` (not in the repository; 21,600 `fdev` + 720 `ftest` + 3,960 `fnew` units, simulator version 6).
Selection: `configs/rq2_followup_selected.json` (dev seeds only, `fdev` digest 072c49684f98d985, committed in 681e558
before the test files were read). Analysis: `PYTHONPATH=src python experiments/analyze_rq2_followup.py --root
/home/claude/rq2fu2 --out docs/evidence/rq2_followup_2026-12-10`, which wrote the CSV files here.

## Reproducibility check (design section 5)

The re-run of the frozen ACC on the test seeds reproduces the stored RQ2 test cell table. The largest absolute
difference over the 8 loaded cells is 1.4e-14 (`check_reproducibility.csv`).

## F1: adaptive baselines (original 8 loaded cells)

None of the 540 adaptive configurations was feasible in all 8 loaded cells on the dev seeds: Gradient 0 of 270,
Vegas 0 of 243, overload-only AIMD 0 of 27. ACC had 56 of 243. Each family's closest-to-feasible configuration
was therefore taken.

| Family (selected) | Feasible cells, dev / test | Test score | ACC − family (95% CI) | Holm p |
|---|---|---|---|---|
| Gradient (`grad_t1_s0.2_L200_q2_n32`) | 4 / 4 of 8 | 0.867 | +0.080 (0.079, 0.081) | 0.0059 |
| Vegas (`vegas_a3_b6_s1_p30_n16`) | 5 / 5 of 8 | 0.908 | +0.039 (0.032, 0.046) | 0.0059 |
| Overload-only AIMD (`aimd_b0.5_i1_n8`) | 3 / 3 of 8 | 0.863 | +0.084 (0.082, 0.086) | 0.0059 |
| ACC (frozen) | 8 / 8 of 8 | 0.947 | | |

- The worst-cell SLO violation was 64.5% for Gradient, 62.6% for Vegas and 34.1% for AIMD, against ACC's 3.5%.
- Gradient's mean call success was 92.4% (it ignores overload responses).
- The p-values are the smallest attainable with 10 seeds after Holm over 3: the raw two-sided p is 2/1024.
- `f1_adaptive_baselines.csv`, `f1_test_descriptive.csv`.

## F2: four new regimes (fresh seeds 200–209, 8 loaded cells)

| Method | Feasible new cells | Score | Worst-cell overload |
|---|---|---|---|
| ACC (frozen) | 7 of 8 | 0.964 | 10.9% |
| ACC + half, ACC + limited | 7 of 8 | 0.964 | 10.9% |
| Vegas (selected) | 6 of 8 | 0.968 | 11.9% |
| Gradient (selected) | 4 of 8 | 0.950 | 68.3% |
| Overload-only AIMD (selected) | 4 of 8 | 0.832 | 4.2% (worst-cell SLO violation 20.8%) |
| Fixed W = 12 | 6 of 8 | 0.898 | 62.3% |
| Token bucket 50/s | 8 of 8 | 0.807 | 4.6% |
| Fixed W = 8 | 8 of 8 | 0.632 | 0.0% |

- ACC's failing cell is N-RATE-low at M = 96: overload 10.86% against the 10% limit. At M = 32 it was 9.90%, just
  inside. This is the same rate-limit behaviour as in RATE-steady: AIMD finds a rate limit by exceeding it.
- Unlike the original regimes, several static limits were feasible in all 8 new cells: every fixed window of 8 or
  less and every token-bucket rate up to 33/s, plus 50/s (40/s: 6 of 8) (`f2_new_regimes_methods.csv`). They scored lower (at best 0.807).
- The best fixed window differs per cell (8, 12, 16 or 20; `f2_new_regimes_cells.csv`).
- These regimes are milder than the original ones; N-CAP-ramp is a CAP-drop variant.
- Descriptive; no tests.

## F3: window validation

CAP-drop, M = 32, event window, ACC + validation − ACC, 10 test seeds (pre-specified tests on the overload rate,
Holm over 2):

| Variant | Overload in event | Diff. (95% CI) | Holm p | SLO violation in event |
|---|---|---|---|---|
| ACC | 13.7% | | | 9.9% |
| ACC + half | 9.1% | −4.6 pp (−4.9, −4.4) | 0.0039 | 7.2% |
| ACC + limited | 4.6% | −9.1 pp (−9.4, −8.8) | 0.0039 | 5.0% |

- In the CAP-burst event (M = 32, descriptive), overload went from 5.3% to 1.6% (half) and 0.0% (limited); the SLO
  violation from 5.1% to 4.2% and 1.2%.
- Feasibility was unchanged: 8 of 8 original and 7 of 8 new loaded cells for all three.
- The original-cell scores were 0.947, 0.947 and 0.948.
- In CAP-drop at M = 32, the mean window over the run fell from 57.7 to 41.0 (half) and 25.0 (limited), and the
  per-run maximum (whole run, mean over seeds) from 125 to 59 and 31. The SLO violation in the event window is
  descriptive. The median recovery time was
  9 s for all three, and all 10 seeds recovered.
- `f3_validation_tests.csv`, `f3_validation_summary.csv`.
