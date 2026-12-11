# Review record: RQ1 follow-up 2 (charged lookup, DRC) design (2026-12-11)

Spec: `docs/rq1_followup2_design.md`. Fresh-context subagent review of draft r1 (no files changed by the reviewer).

## Findings and actions

High (all applied in r2):
1. No analysis script, notebook or session names; the pinned `analyze_rq1_followup.py` cannot read DRC units and
   cuts its prefix at `docs_refresh`. → New `experiments/analyze_rq1_followup2.py`, `tools/make_nb08.py`,
   `fu_drc.json`, phase `fu2-DRC`, `fu_drc_export.zip`; prefix range = records before the first `forced_lookup`.
2. "No re-pin" clashes with DR's hash pins in `tests/test_s35_chain.py`. → DR pins become a historical check at
   2134dcd; a new pin set covers the DRC-touched functions.
3. One-unit identity checks too weak; CPU golden test skips DR. → Golden test against 2134dcd for C0–C3, R and DR on
   several seeds, both scripted modes; notebook replays all 14 C0 and all 14 DR units; DRC unit-test list.

Medium (applied):
4. Envelope = `json.dumps({...})` with default separators and key order (checked against all 190 agent-made lookups).
5. Unstated choices written down: retrieval state after the forced step, no overflow check on it, log record fields,
   `lookup_due` marker, placeholder/scrub/echo on the failed call only, lookup of `canonical_op` asserted to succeed.
6. Prefix check holds (k is an idempotency key; error styles fixed per operation; drift by task index; no run-time
   RNG). Added a mechanism check in the analysis.
7. Ties (smallest p 2^-u; u ≤ 5 cannot succeed), reading rules and the (DR − DRC)/(DR − C0) share stated in advance;
   no correction across the two follow-up families stated.
8. The 69 counterfactual: neither bound; reported per stream without a test; sha256 of `step_budget.csv` pinned.

Low (applied): cost about 2.5–3.5 GPU-h (DR units took 10–13 min); DRC added to `CONDITIONS`/`make_memory`, not to
`REFRESH_CONDITIONS`; `lookup_thought_sha256` stamped.

Decisions put to the user (answered 2026-12-11):
- A. Trigger policy → once per operation per task.
- B. Thought text → marked automatic: "[automatic] documentation lookup after the error".

Default chosen by me, flagged to the user: only forced lookups count toward "once" (an agent-made lookup of the same
operation does not suppress the forced one).

Section 5 additions applied: budget dependence, policy shaping the cost, rendering/thought text, same streams,
no multiplicity correction.
