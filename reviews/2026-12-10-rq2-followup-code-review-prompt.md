# Review prompt: RQ2 follow-up code and design (2026-12-10)

Fresh-context, skeptical review of commit 7d8dd3a ("RQ2 follow-up: pre-specified design + adaptive baselines ...").
Read `docs/rq2_followup_design.md` first, then the diff `git show 7d8dd3a`.

Check:
1. **Faithfulness.** Do `GradientController`, `VegasController` and `AIMDDropController`
   (`src/eem_acc/acc/baselines.py`) implement the rules stated in the design table, and are those rules a fair
   rendering of Netflix concurrency-limits Gradient2Limit, VegasLimit and AIMDLimit? Flag any deviation that would
   handicap a baseline unfairly (e.g. a wrong sign, a clamp, units, an app-limited check that never lets it grow,
   a drop that is never seen).
2. **Window validation.** `ACCConfig.validation` and `ACCController.observe_grant/_may_grow`: does `half` match
   RFC 7661's validated/non-validated rule as described, does `limited` do what it says, and are the per-interval
   flags reset correctly? Can validation ever block a decrease?
3. **No change to the original RQ2.** Gateway hook `observe_grant`, the new `Scenario.baseline` field, the
   `spec_hash` change in `experiments/run_rq2.py`, `analysis.FAMILY_ORDER` additions: can any of these change the
   results or hashes of the original RQ2 methods? (Tests pin three hashes and compare runs with/without the hook.)
4. **Runner.** `experiments/run_rq2_followup.py`: unit lists per phase match the design table; selection uses the
   frozen denominators and the stated rule and fallback; the parameter types written to
   `configs/rq2_followup_selected.json` round-trip into `S.build` (ints stay ints); resumability.
5. **New regimes.** Loaded cells and analysis windows of `NEW_SCENARIOS`; `offered_load` with several capacity
   events (N-CAP-ramp).
6. **Design.** Anything in the pre-specified design that is unfair to ACC or to the baselines, or that cannot be
   answered by the planned phases.

Run `PYTHONPATH=src python -m pytest -q tests/test_rq2_followup.py` if useful. Do not edit files or commit.
Output: findings tagged BUG / UNFAIR / DESIGN / MINOR with file:line, evidence and a concrete fix.
