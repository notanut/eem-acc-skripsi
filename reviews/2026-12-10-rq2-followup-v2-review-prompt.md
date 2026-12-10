# Review prompt: RQ2 follow-up, design version 2 and fixes (2026-12-10)

You are a skeptical reviewer with fresh context. The repository (https://github.com/notanut/eem-acc-skripsi) is a
thesis on LLM agents that call APIs. Its RQ2 compares an AIMD adaptive concurrency controller (ACC) with static limits
in a virtual-time server simulator. After two conference reviews, a pre-specified follow-up adds adaptive baselines,
ACC window validation (RFC 7661 idea) and four new regimes.

Read, in order:
1. `docs/rq2_followup_design.md` (version 2): questions F1–F3, methods and grids, phases, seeds, selection, analysis.
2. `src/eem_acc/acc/baselines.py`: re-implementations of Netflix concurrency-limits Gradient2Limit, VegasLimit and
   AIMDLimit on per-interval statistics.
3. `src/eem_acc/acc/controller.py` (`validation`, `observe_grant`, `_may_grow`), `src/eem_acc/scenarios.py` (the
   follow-up section at the end), `experiments/run_rq2_followup.py`, `experiments/analyze_rq2_followup.py`.
4. Tests: `tests/test_rq2_followup.py`, `tests/test_analyze_rq2_followup.py`.
5. Review records: `reviews/2026-12-10-rq2-followup-code-review-record.md` (version 1 findings and fixes).

Check:
1. **Fidelity and fairness.** Do the three baselines follow the library (`Log10RootFunction` integer thresholds,
   `ExpAvgMeasurement(window, 10)` warm-up and factor 2/(window+1), app-limited holds, drop handling)? Is anything
   unfair to a baseline or to ACC (grids, budget: Gradient 270, Vegas 243, AIMD 27 vs ACC 243; shared retry policy,
   control interval, W0/Wmin/Wmax)? Gradient and Vegas do not know the SLO; is that stated clearly enough?
2. **Window validation.** Does `half` match RFC 7661's validated phase as described, and can it ever block a decrease?
3. **Original RQ2 untouched.** Can anything change the original RQ2 results or their spec hashes?
4. **Runner integrity.** Results carry the configuration hash, a code hash (computed once per process) and the
   source hash; `check_results` refuses stale or foreign results; `fselect` requires a complete `fdev` and records a
   digest that `ftest`, `fnew` and the analysis check. Any hole?
5. **Analysis.** Does `analyze_rq2_followup.py` implement section 4–5 of the design (reproducibility check against
   `docs/evidence/rq2_v2_analysis_2026-12-08/cell_table.csv`; F1 paired per-seed score with frozen denominators, Holm
   over 3; F2 per-cell best-feasible denominators; F3 CAP-drop M = 32 "during"-window overload tests, Holm over 2)?
6. **Design.** Is anything in version 2 a results-driven change? (Version 1's run was stopped after ~3,600 dev units
   for code fixes; no test or fresh seed had been run by the runner; a reviewer's in-memory spot check touched one test
   and one fresh seed and was not used.) Can the planned phases answer F1–F3?

Output: findings tagged BUG / UNFAIR / DESIGN / MINOR with file:line, evidence and a concrete fix. Do not edit files.
