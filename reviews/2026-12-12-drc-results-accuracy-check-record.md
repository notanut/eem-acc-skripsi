# Accuracy check record: DRC results write-up (2026-12-12)

Input: `fu_drc_export.zip` (notebook 08, commit 105f46b, 14/14 units). Analysis run unchanged
(`experiments/analyze_rq1_followup2.py`); all checks passed. Fresh-context subagent checked every DRC number and claim
in the IEEE paper, full draft (IV-B items 7–8, abstract/conclusion, limitations), response letter and evidence README.

No wrong numbers. Findings and actions:
1. Overclaim "free steps were a large part of DR's gain" (paper, README, letter): the 64% share mixes the step cost,
   the once-per-operation rule and the history form. → "Charging the lookup, with its once-per-operation rule and
   history form, removed 64% of DR's lead (descriptive)".
2. The 6-page paper did not say DRC reuses the unblinded streams and is data-suggested. → Added.
3. 64% share not labelled descriptive in the paper. → Added.
4. Thesis conclusion (chapter 5) still described only the free refresh. → Sentence on DRC added.
5. "close to DRC's 73" interpreted the budget counterfactual. → "no test; no bound".
6. Letter did not say the step-budget estimate and the "cleaner comparison" remark moved to the full version. → Added.
7. p-values lost "one-sided". → Restored.
8. Stale abstract word-count note. → Updated (about 420 words).
9. Optional finding: 88 of DRC's 108 own lookups (81%) reused the automatic thought verbatim; none of its other 2,108
   steps did. → Verified with `docs/evidence/rq1_followup2_2026-12-12/copied_thought.py`; reported as exploratory in
   the README and full draft.

IEEE paper 6 pages, abstract within limit; build tests pass.
