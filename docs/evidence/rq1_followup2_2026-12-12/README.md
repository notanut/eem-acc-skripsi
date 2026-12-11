# RQ1 follow-up 2: the charged-lookup arm DRC (2026-12-12)

Design: `docs/rq1_followup2_design.md` (r4, approved 2026-12-11). Runs: notebook 08 at commit 105f46b, 14/14 units,
0 failed, platform epoch 0, about 2.3 GPU-hours (campaign total 60.6). Export: `fu_drc_export.zip`.

Analysis: `PYTHONPATH=src python experiments/analyze_rq1_followup2.py --t <S3.5 T export> --s <S3.5 S export>
--dr docs/evidence/rq1_followup_2026-12-11/fu_dr_export.zip --drc fu_drc_export.zip --out .` → the four CSVs here.

## Checks (all passed; any failure would have stopped the analysis)

- Identity: all 14 stored C0 test units and all 14 stored DR units replayed exactly at 105f46b (28/28).
- Stamps: every DRC unit's LLM stamp equals its paired C0 unit's; lookup-thought sha256 as in the code.
- Prefix: DRC's step records before its first forced lookup equal C0's in every stream.
- Mechanism: every forced lookup follows a qualifying failure of the same operation, once per operation per task,
  with the envelope and the current documentation in the history; every qualifying first failure got a lookup except
  on a task's last step (19 such triggers).
- Provenance: the plan's sha256 of the design, the analysis script and `step_budget.csv` match; the imported DR
  analysis matches the DR plan's pin.

## Pre-specified test (`drc_tests.csv`)

**H-DRC1, DRC > C0: not supported.** DRC solved 73 of 280 tasks, C0 60: +0.93 tasks per stream (success +0.046),
95% CI −0.24 to +2.09 tasks per stream, exact one-sided sign-flip p = 0.071 (14 untied streams; α = 0.025). By the
pre-stated reading rule this is inconclusive, not evidence that DRC equals C0.

Descriptive, no claim (two-sided p shown only for size):

| Comparison | Tasks per stream | 95% CI | p (two-sided) |
|---|---|---|---|
| DRC − DR | −1.64 | −2.94 to −0.35 | 0.025 |
| DRC − C2 | +1.79 | +0.58 to +2.99 | 0.0024 |

## Descriptive (`drc_descriptive.csv`, `drc_lead_lost.csv`, `drc_budget_counterfactual.csv`)

| | DRC | DR (free) | C0 | C2 |
|---|---|---|---|---|
| Solved (of 280) | 73 | 96 | 60 | 48 |
| Ran out of steps | 65.4% | 51.1% | 63.9% | 76.4% |
| Forced lookups / refreshes per task | 2.41 | 5.39 | – | – |
| Agent-made lookups per task | 0.39 | 0.68 | 1.04 | 0.34 |
| API calls per task | 9.98 | 9.09 | 9.76 | 10.01 |
| Failed repeat exposures | 99.0% | 99.1% | 99.3% | 81.5% |
| LLM calls per solved task | 30.4 | 27.9 | 47.3 | 104.5 |

- Forced lookups inside solved tasks per solved task: 1.88 (DR's refreshes: 2.44).
- Share of DR's lead over C0 lost to the charge: (96 − 73) / (96 − 60) = 64%. This mixes the cost in steps with the
  once-per-operation policy and the history form (design section 5).
- DR's budget-only counterfactual was 69 of 280; DRC solved 73 (per stream in `drc_budget_counterfactual.csv`; no
  test, neither bound).
- On the 5 streams with the oracle arm R: DRC 22 of 100, C0 21, DR 34, R 67.

## Reading

With the lookup charged, the documentation still solved more tasks than C0 (73 vs 60), but the difference is not
significant at the pre-specified level. Charging the lookup, together with its once-per-operation rule and history
form, removed about two thirds of DR's lead (descriptive; the three cannot be separated here). DRC still solved more
than C2 (descriptive).

## Copied thought text (exploratory, post hoc; `copied_thought.py`)

Of DRC's 108 own documentation lookups, 88 (81%) reused the automatic thought text word for word; none of its other
2,108 agent steps did. So the model imitated the forced lookups, and its "own" lookups per task (0.39) partly reflect
that copying (design section 5).

Not part of the blinded RQ1 phase: same 14 test streams after unblinding; pre-specified but data-suggested.
