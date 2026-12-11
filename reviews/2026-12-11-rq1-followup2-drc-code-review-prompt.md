# Review prompt for another LLM: DRC implementation (RQ1 follow-up 2)

Paste with `docs/rq1_followup2_design.md`, `src/eem_acc/stage3/agent/loop.py`, `experiments/analyze_rq1_followup2.py`,
`tools/make_nb08.py` and `tests/test_rq1_followup2_drc.py`.

---

Review this implementation of a pre-specified experiment arm against its design. The arm (DRC) is an LLM agent
without memory that, after the first non-transient error on an operation in a task, gets an automatic documentation
lookup as its next step: one step of the budget, one API call, no LLM call, rendered in the history as an assistant
turn in the agent's own JSON format with the thought "[automatic] documentation lookup after the error".

Check:
1. Does `Agent.run_task` implement exactly the trigger, the once-per-operation rule, the step and API-call charge, the
   last-step rules and the history rendering of the design? Can the change alter any other condition (C0–C3, R, DR)?
2. Does `analyze_rq1_followup2.py` implement the pre-specified test (H-DRC1: one-sided exact sign-flip, α = 0.025) and
   the checks (stamp, prefix, mechanism, identity, provenance) so that any deviation stops the analysis? Any check
   that could pass wrongly or fail wrongly?
3. Does notebook 08's cell 7 make it impossible to run DRC units unless all 28 stored units replay identically at the
   current commit?
4. Are the tests strong enough (would they catch a plausible bug)?

List problems by severity with a concrete fix.
