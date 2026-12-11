# Code review record: RQ1 follow-up 2 arm DRC (2026-12-11)

Scope: `agent/loop.py` (LOOKUP_*, `lookup_envelope`, forced-lookup step, trigger, stamp), `agent/memory.py`,
`tools/make_nb08.py` + notebook 08, `experiments/analyze_rq1_followup2.py`, tests, study guide. Fresh-context
subagent review (read-only; experiments in /tmp).

## Own checks before the review

- 15 DRC unit tests incl. a golden comparison of C0–C3, R and DR (both scripted modes, two seeds) with commit 2134dcd.
- Mutation checks: dropping the API-call charge, ignoring "once per operation", and disabling the forced step each
  made a test fail.
- `tests/test_s35_chain.py`: DR's pins now checked at 2134dcd; new DRC pins; nothing else in stage3/ changed.

## Findings and actions

High:
1. Mechanism check counted forced history entries by the "[automatic]" text prefix; a model that copies the thought
   would stop the analysis. → Matched by position (every step record except a context-overflow event adds one
   history entry); envelope and observation compared exactly; tests for copied thoughts on a lookup and on an
   operation.

Medium:
2. Identity results in notebook 08 had no commit, so after an interrupted check and a re-pin, stale results could
   count. → Stored as {ok, commit}; results from another commit are re-checked; `repins` exported; the analysis
   requires 28 passed checks, one per stored unit, all at the DRC units' commit.
3. Parts of the frozen analysis untested. → Tests for seven mechanism edge cases (last-step trigger, lookup on the
   last step, repeat failure, agent lookup first, format errors, copied thoughts), `unserved`, `forced` vs
   `agent_lookups`, and an end-to-end `main()` run on scripted 14-seed exports (passes; a tampered unit stops it).

Low (applied): the analysis now also checks that the imported DR analysis matches the DR plan's sha256 (5);
"forced lookups per solved task" defined as forced lookups inside solved tasks per solved task, as DR's 2.44 (6,
spec updated); the forced step's missing context check stated in the spec's section 5 (7); spec status set to
approved, r4 (8).

Kept (4): `qualifying()` uses `truth.kind != "ok"`; the stored records have no body, and in the DR export this
matches DR's refresh trigger exactly (all 1,509 qualifying failures had a refresh).

Verified correct by the reviewer: trigger and once-per-operation logic, forced-step cost, history rendering, summary
metrics (a forced step's canonical_op is `get_api_docs`, so first-call and repeat-exposure measures ignore it), RQ3
unaffected, notebook order (epoch → 28 identity checks → units), prefix-check cut, budget table (69).
