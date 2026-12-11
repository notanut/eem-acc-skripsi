# Review prompt for another LLM: RQ1 follow-up 2 design (charged documentation lookup)

Paste with `docs/rq1_followup2_design.md` and, for context, `docs/rq1_followup_design.md` (the free-refresh arm DR)
and `docs/evidence/rq1_followup_2026-12-11/README.md`.

---

You review a pre-specified follow-up experiment before it runs. An LLM agent without memory (C0) is compared with
DRC: the same agent, but after the first non-transient error on an operation in a task, the system makes a
documentation lookup for it, shown in the history as the agent's own lookup step (thought text marked
"[automatic]"), costing one step and one API call and no LLM call. The previous arm DR got the same documentation for
free, appended to the error message; DR beat C0 (96 vs 60 of 280 tasks), and an estimate suggested much of that came
from free steps. Same 14 test streams (after unblinding), greedy decoding, cached LLM replies.

Please check:
1. Does DRC answer the reviewers' question ("does the documentation still help when it costs steps")? What does it
   not answer, given that it also changes the trigger policy (once per operation) and the history form?
2. Is H-DRC1 (DRC > C0, exact one-sided sign-flip, α = 0.025, 14 paired streams) the right single test? Are the
   reading rules and the tie rule (smallest p = 2^-u) adequate?
3. Are the identity, prefix and mechanism checks sufficient to rule out unintended behaviour changes?
4. Is the synthetic assistant turn acceptable methodologically, and is its disclosure enough?
5. Anything that would make a positive or negative result misleading?

Rank problems (major / minor) with a concrete fix for each.
