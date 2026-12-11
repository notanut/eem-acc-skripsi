# Review record: second-round revision (2026-12-11)

Input: two re-reviews pasted by the user (R1 regional: accept; R2 strict: borderline). Scope: text changes and one
exploratory log analysis (no new runs). Fresh-context accuracy check by a subagent on the uncommitted diff.

## Verified before writing

- Step budget: MaxSteps = min_calls + 1 (finish) + 6 (`apisuite/oracle.py`), documentation lookups cost a step.
- Free-step estimate (`docs/evidence/rq1_followup_2026-12-11/step_budget.py`): DR 96 of 280 solved; 69 would still
  fit if each refresh cost one step on the same trajectory; 2.44 refreshes per solved task (5.39 per task).
- Holm over all seven RQ2 endpoints (`analysis.py`): TOST raw 1/1024 → 0.007; directional raw 2/1024 → 6 × 2/1024 = 0.012.
- Commits: 8988ece (14 Nov. 2026, frozen RQ2 configuration), fa00421 (same day, final pre-test analysis), 22caee6
  (30 Nov. 2026, tag s35-freeze).
- TCP Vegas reference (IEEE JSAC 13(8):1465–1480, Oct. 1995); concurrency-limits repository URL.

## Findings of the fresh-context check and what was done

Clear errors (all fixed):
1. "92.4% call success under a rate limit" — 92.4% is Gradient's mean over all loaded test cells. Now "mean call
   success 92.4% over the loaded cells" (paper, full draft, letter).
2. "the stricter rule only reaches the 5% limit" — the value is 5.04%, just above the limit (≤ 0.05). Fixed in the
   full draft and letter.
3. Letter claims that no longer matched the paper (abstract wording, fourth qualification, "success share",
   overload-only variant, language-list items, "at least ACC's budget"). Fixed.
4. Internal or process remarks in the letter (review-file paths, notes to authors, "user's decision"). Removed or reworded.
5. Sentences made ambiguous by trimming: "evaluates both", the κ = 1 band, "EEM was only not worse", the RQ3 LLM-time
   sentence, "Both were fixed". Rewritten.

Judgment calls (applied):
- "part of the gain" → "up to about three quarters of the lead over C0 may come from free steps" (36 → 9 tasks),
  harmonised across paper, full draft, README and letter; the estimate now quotes 2.44 refreshes per solved task.
- Conclusion: "though much of that gain may come from uncharged steps"; abstract: "(no step charged)".
- "cut its overload in a capacity drop" (singular); "C0's 12-task lead over C2".
- Limiter finding: "among the tested variants, only ACC, with both a latency target below the SLO and an overload
  branch, was feasible".
- RQ2 pre-specification names both 8988ece and fa00421.
- Restored "this tests the selection, not the grid".
- Full draft: "[48]" now cited only for the gradient idea; Vegas after [50]; repository [51].

Not applied:
- DOI for TCP Vegas: not confirmed from a source here, so left out.

## Result

IEEE paper 6 pages (abstract unchanged in length); full draft 25 pages; build tests pass.
