# RQ1 follow-up 2 design: a charged documentation lookup (r4, 2026-12-11)

**Status: approved by the user (2026-12-11); pre-specified, committed before any DRC run.** Asked for by both
second-round reviewers: arm DR (`docs/rq1_followup_design.md`) got its documentation refresh for free, and an
exploratory estimate (`docs/evidence/rq1_followup_2026-12-11/step_budget.py`) put up to about three quarters of DR's
lead over C0 on free steps. User decisions (2026-12-11): one new arm on the same 14 RQ1 test streams; the refresh
costs one step and one API call and no LLM call; it is shown as its own lookup step in the agent's history (not
appended to the error, which would leave every trajectory equal to DR's until the budget ends and so fix the result
from the stored logs); it fires at most once per operation per task; its thought text is marked automatic; the only
confirmatory test is the new arm against C0.

## 1. Question

**F5.** Does an agent without memory that automatically looks up the current documentation of an operation after its
first non-transient error on that operation in a task, paying one step and one API call for each lookup (arm
**DRC**), solve more tasks than the agent without memory (C0)?

## 2. The arm

DRC is C0 (no memory, no reflection, the same prompts, tools, step budget and parameters) plus an automatic lookup
policy. The trigger is DR's: a call to an operation fails with a non-transient error (any non-success response that
is not a gateway-retried transient, including HTTP 200 with an error body), the suite resolves the call to an
operation (`canonical_op`, including a moved operation called by its old name), and the failed action is not
`get_api_docs` itself.

**Trigger policy (user decision, 2026-12-11): once per operation per task.** The lookup fires on the first qualifying
failure of an operation (by `canonical_op`) in a task. Later failures of the same operation in that task trigger
nothing. Only forced lookups count toward "once": an earlier lookup the agent made itself does not prevent the forced
one. (In the DR logs, 52% of the 1,509 refreshes repeated an operation already refreshed in the same task, with the
same text, and 28% followed wrong-id errors.) If the first qualifying failure of an operation falls on the last step,
there is no lookup, and a later failure of that operation in the same task cannot occur.

When the trigger fires and at least one step of the budget is left, the next step is a **forced lookup step**:

1. The error observation is C0's (no block appended).
2. The loop makes the call `get_api_docs({"operation": canonical_op})` through the same dispatcher as any agent call
   (one API call: `k` and `n_api` advance), without an LLM call.
3. The history gets one entry, rendered exactly like a lookup the agent made itself: an assistant turn whose text is
   `json.dumps({"thought": T, "action": "get_api_docs", "args": {"operation": canonical_op}})` (default separators, this
   key order, no fence; all 190 agent-made lookups in the DR export have exactly this form) and the tool's observation
   (`Observation: 200` and the documentation). The lookup of `canonical_op` cannot fail (the suite resolves every
   operation name); the code asserts a success. **Thought text (user decision, 2026-12-11): marked automatic,**
   T = `"[automatic] documentation lookup after the error"`, kept out of `prompts.py` (no existing prompt hash
   changes); DRC units stamp `lookup_thought_sha256`.
4. The step counts against the budget like any other (`for step in range(max_steps)`). If the failed call used the
   last step, no lookup happens. If the lookup uses the last step, the task ends by `max_steps`.
5. The step is logged like an agent-made lookup (`action` `get_api_docs`, `arg_keys`, `k`, `status`, `truth`,
   `canonical_op`, `transient`) plus `forced_lookup: <canonical_op>` and an empty `llm` list. The triggering failed
   step is marked `lookup_due: true`, so triggers on the last step (no lookup) can be counted. Agent-made lookups have
   no `forced_lookup` key.
6. After the forced step, the retrieval state is set as after an agent-made lookup (`last_action = "get_api_docs"`,
   `last_keys = ["operation"]`, `last_obs` = the docs observation). There is no context-overflow check on the forced
   step (no LLM call); the next LLM step checks as usual. Placeholder check, scrub and echo trap are computed on the
   failed call only (as for any `get_api_docs` call). A successful lookup updates `vocab` as an agent-made one does.

Nothing else differs from C0. The condition is added to `CONDITIONS` and `make_memory` (no memory, like C0) and is
not in DR's `REFRESH_CONDITIONS`.

## 3. Units, platform and identity

- 14 units: phase `fu2-DRC`, RQ1, split test, seeds 2000–2013, condition DRC, 20 tasks, the T phase's parameters
  (`docs_wording` W1, k 5, k_s 3, θ_link 0.65; unused by DRC but kept so the loop configuration is identical).
- Platform: the S3.5 platform (model digest, llama-cpp-python 0.3.36 wheel, greedy sampling, n_ctx 8192, embedder).
  The notebook stops unless the canary keeps platform epoch 0; the analysis stops unless every DRC unit's LLM stamp
  equals its paired C0 unit's on the model digest, wheel, load parameters, sampling, chat template, platform
  fingerprint and prompt hash, with the same unit parameters.
- **Prefix check (analysis):** until DRC's first forced lookup, its prompts are identical to C0's (the request key
  `k` is only an idempotency key, error styles are fixed per operation, drift depends on the task index only, and
  the suite draws no random numbers at run time), so with greedy decoding DRC's step records before the first
  `forced_lookup` record (a range that ends with the triggering call) must equal the stored C0 unit's (action,
  argument keys, status, token counts). A mismatch stops the analysis.
- **Mechanism check (analysis):** every `forced_lookup` follows a qualifying failed call in the same task; its
  history entry (matched by position: every step record except a context-overflow event adds one entry) is the
  envelope and the observation equals `suite.docs(op, "current", task)` as the tool renders it; no qualifying failure lacks a lookup
  except on the last step or when a forced lookup of that operation already happened in the task; no operation is
  force-looked-up twice in a task.
- **Identity checks before the first DRC unit (notebook):** all 14 stored C0 test units and all 14 stored DR units are
  replayed from their LLM caches at the new commit (no generation) and must reproduce their stored payloads exactly.
  Each result is stored with its commit; a result from another commit (after a re-pin) is checked again. The
  analysis requires 28 passed checks, one per stored unit, all at the DRC units' commit, and that the imported DR
  analysis script still matches the DR plan's sha256.
- **Guards (tests):** a CPU golden test against commit 2134dcd (the DR code) covering C0, C1, C2, C3, R and DR on
  several seeds with the scripted backend in both modes (payload hashes without `code_commit`); DR's hash pins in
  `tests/test_s35_chain.py` become a historical check at 2134dcd and a new pin set covers the DRC-touched functions;
  DRC unit tests (no error → equal to C0 byte for byte; envelope form; step, API call and `k` counting; last-step
  rules; once per operation per task; moved operation; 404 and `get_api_docs` errors trigger nothing; HTTP 200 error body triggers; `vocab`
  update; determinism).
- Files: analysis `experiments/analyze_rq1_followup2.py` (new; may import helpers from the pinned
  `analyze_rq1_followup.py`, which stays unchanged); notebook `notebooks/08_rq1_followup2.ipynb` from
  `tools/make_nb08.py`; session `fu_drc.json`, phase `fu2-DRC`, export `fu_drc_export.zip`.
- No re-pin: a code fix after the first DRC unit means a new design version and a new phase. Units that failed are
  retried once per new runtime. The plan records the sha256 of this design, of the analysis script and of
  `docs/evidence/rq1_followup_2026-12-11/step_budget.csv`.
- Runs on Colab T4 with the existing runner: DR units took about 10–13 min; each forced step replaces an LLM step and
  the step budget caps steps, so DRC should need about 2.5–3.5 GPU-hours, plus a few minutes for the 28 replays.
  Per-unit LLM caches on Drive, resumable, results written once per finished unit.

## 4. Outcomes and analysis

Pre-specified test (unit = stream, paired by seed; success = share of the stream's 20 tasks solved):

- **H-DRC1 (the only confirmatory test):** DRC superior to C0 in success. Exact one-sided sign-flip test on the 14
  paired differences, α = 0.025 one-sided; "superior" = p ≤ 0.025. 95% t interval reported.
- Descriptive, no claim: DRC against DR (the cost of charging; mean paired difference with a two-sided 95% t interval
  and an exact two-sided sign-flip p) and DRC against C2.
- With u untied streams the smallest attainable p is 2^-u: H-DRC1 cannot be supported with u ≤ 5, and with u = 6 only
  if every untied difference is positive. u is reported.
- Reading rules, fixed now: supported means a charged lookup still beats C0 here; not supported means inconclusive,
  not "equal". The share of DR's lead over C0 lost to the charge, (DR − DRC)/(DR − C0) in tasks solved, is
  descriptive and mixes the cost in steps with the change in history form and the once-per-operation policy.
- H-DR1 and H-DRC1 are separate one-test families; there is no correction across the two follow-ups.
- All 14 DRC units are needed: a unit that fails is retried under the runner's failure policy; if one still cannot
  finish, the analysis stops and the user decides (no imputation). DRC units must come from platform epoch 0.

Descriptive (no tests): tasks solved; forced lookups per task, and forced lookups inside solved tasks per solved task
(as DR's 2.44 refreshes per solved task); agent-made lookups per task;
share of tasks ended by a context overflow; failed repeat exposures (as in RQ1); drift errors per task; API calls
per task; share of tasks that ran out of steps; LLM calls and input tokens per solved task; DRC against the oracle arm
R on the 5 streams where R ran (seeds 2000–2004); the per-stream budget-only counterfactual of DR (69 of 280,
`step_budget.csv`) beside DRC's counts, with no test or interpretation (DRC follows different trajectories, so 69 is
neither an upper nor a lower bound).

C0 and C2 values come from the stored S3.5 test export, DR's from the stored DR export
(`docs/evidence/rq1_followup_2026-12-11/fu_dr_export.zip`).

## 5. What this cannot show

The test reuses the 14 test streams after unblinding, and the arm and the estimate that motivated it came from the
DR result on them, so it is a pre-specified but data-suggested test, not an independent confirmation. The step budget
drives the result (64% of C0's tasks ran out of steps); another budget could change it. The trigger policy shapes the
cost: here a lookup fires once per operation per task, so DRC against DR mixes the cost in steps with the policy
(DR repeats refreshes) and with the history form. The
result holds for this rendering of the forced step, including its thought text, which the model may copy (agent-made
lookups per task show this). The forced step has no context check (no LLM call): if the triggering error already
overflows the context, DRC spends one more step and API call before the task ends by context overflow, which changes
steps and API calls in such tasks but not success. A forced lookup also changes the history's
form (an extra assistant turn), so DRC against DR mixes the cost in steps with that change. One model, one synthetic
API, as in RQ1. The lookup's API call is not delayed or rate-limited (RQ1 has no gateway); its LLM-side cost is zero.
