# RQ1 follow-up results: the documentation-refresh arm DR (2026-12-11)

Design: `docs/rq1_followup_design.md`, fixed before the runs. Runs: notebook 07 on Colab T4 at commit 2134dcd.
Results: 14 of 14 DR units, 0 failed. The campaign total is now 58.3 GPU-hours.

Export: `fu_dr_export.zip` (this folder), which holds the unit files, `plan.json` and `session.json`.

Analysis command:

```
PYTHONPATH=src python experiments/analyze_rq1_followup.py --t <S3.5 T export> --s <S3.5 S export> --dr fu_dr_export.zip --out docs/evidence/rq1_followup_2026-12-11
```

The S3.5 T and S exports are the stored test-phase exports, not in the repository. The command wrote
`dr_tests.csv` and `dr_descriptive.csv`.

## Checks (design section 3): all passed

- Platform epoch 0 for all 14 units.
- Every DR unit's LLM stamp equals its paired C0 unit's on these fields:
  - model, wheel, load parameters, sampling;
  - template, platform fingerprint;
  - prompt hash, prompt and parser versions, embedder;
  - parameters and stream (spec hash).
- Prefix check: DR's steps up to and including its first refreshed step equal the stored C0 unit's.
- Identity check in the notebook: the stored C0 unit `s35-T-b01-rq1-s2000-C0-p666ada3c` replayed exactly at commit
  2134dcd. This is the same commit as the DR units.
- The plan's sha256 of the design and of the analysis script match the committed files.

## Pre-specified test

| Comparison | Mean diff. per stream (tasks) | 95% CI (tasks) | Untied | p | Result |
|---|---|---|---|---|---|
| H-DR1: DR > C0 (one-sided) | +2.57 | +1.20 to +3.94 | 13 of 14 | 0.0013 | **supported** |
| DR − C2 (descriptive, two-sided) | +3.43 | +2.24 to +4.62 | 12 of 14 | 0.0005 | no claim |

## Descriptive (all 14 streams; R on streams 2000–2004)

| | DR | C0 | C2 | R (5 streams) |
|---|---|---|---|---|
| Tasks solved | 96 of 280 (34.3%) | 60 (21.4%) | 48 (17.1%) | 67 of 100 (67%) |
| Failed repeat exposures | 99.1% | 99.3% | 81.5% | 10.8% |
| Drift errors per task | 3.47 | 4.01 | 4.43 | 0.54 |
| API calls per task | 9.09 | 9.76 | 10.01 | 5.97 |
| Documentation-tool calls per task | 0.68 | 1.04 | 0.34 | 0.23 |
| Refreshes per task | 5.39 | – | – | – |
| Tasks out of steps | 51.1% | 63.9% | 76.4% | 13% |
| Context overflows | 0 | 0 | 0 | 0 |
| LLM calls per solved task | 27.9 | 47.3 | 104.5 | 10.2 |
| Input tokens per solved task | 42,155 | 66,384 | 110,705 | 13,621 |

## Reading

- **Showing the current documentation after each failure helped.** DR solved 96 tasks against C0's 60 and EEM's 48.
- **DR does not prevent the first failure.** On a repeat exposure, its first call still failed as often as C0's
  (99.1%). It recovers within the task instead: fewer drift errors, fewer tasks out of steps, and about 40% fewer LLM
  calls per solved task than C0.
- **EEM worked the other way, and that did not pay off.** EEM cut first-call failures (81.5%), but that did not turn
  into solved tasks.
- **DR stays far below the oracle R** (34% against 67% on the five streams where R ran).
- **The refresh is free here:** no step, no LLM call, and no documentation request is counted. A real system would
  pay one documentation request per failure, about 5.4 per task.
- These are post-review follow-up runs at a later commit, tied to the original platform and behaviour by the checks
  above. They are not part of the blinded RQ1 phase: DR reused the same 14 test streams after unblinding, and the idea
  came from the post hoc documentation-lookup analysis of those streams. The test was pre-specified, but the
  hypothesis was suggested by the test data.

## Free steps (exploratory, post hoc; `step_budget.py` → `step_budget.csv`)

Asked by a reviewer. DR's refreshes cost no step: 5.39 per task, 2.44 per solved task. The step budget allows six
steps beyond the minimum, and C0 spends one step on each documentation lookup (1.04 per task).

If each refresh had cost one step and the trajectory had stayed the same, **69 of DR's 96 solved tasks would still
have fit the budget**, against C0's 60 solved tasks. DR's lead over C0 would shrink from 36 to 9 tasks, so up to about three
quarters of it may come from free steps rather than from the information. This is a rough estimate, not a run: a charged refresh would also change later
prompts and actions.

DR against C2 is the cleaner comparison, since EEM's notes are also free, but it is descriptive.
