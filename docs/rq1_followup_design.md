# RQ1 follow-up design: a documentation-refresh baseline (2026-12-10)

**Status: pre-specified before any run.** Asked for by the user after the strict conference review (W3: "would
refreshing the documentation after a failure be enough?"). User decisions (2026-12-10): one new arm with the same
model (Qwen2.5-7B-Instruct, 4-bit) on the 14 RQ1 test streams; the refresh is automatic. This is a follow-up to the
blinded RQ1 analysis, not part of its pre-registration; the original RQ1 results stay as they are.

## 1. Question

**F4.** Does an agent without memory that is shown the current documentation of an operation right after a
non-transient error on it (arm **DR**) solve more tasks than the agent without memory (C0) and than EEM (C2)?

## 2. The arm

DR is C0 (no memory, no reflection, the same prompts, tools, step budget and parameters) plus one change. After a
call to an operation fails with a non-transient error (the branch where EEM would write a note: any non-success
response that is not a gateway-retried transient, including HTTP 200 with an error body), and the suite can resolve
the call to an operation (including a moved operation called by its old name), the observation gets one extra
block:

```
Current documentation of this operation:
<the text get_api_docs returns for that operation now>
```

The text is exactly what the documentation tool would return (`ApiSuite.docs(op, "current", task)`, rendered as the
tool renders it), so DR is "C0 that looks the operation up after every failure, without spending a step". Calls to
an unknown operation (HTTP 404 route) and calls to `get_api_docs` itself get no block. The refresh is not an API
call, costs no step and no LLM call, and is not counted as a documentation lookup; it is logged per step
(`docs_refresh`). The header string is kept out of `prompts.py` (it is in `stage3/agent/loop.py`), so the prompt hash of every existing
condition is unchanged; DR units stamp the header's sha256.

## 3. Units, platform and identity

- 14 units: phase `fu-DR`, RQ1, split test, seeds 2000–2013, condition DR, 20 tasks, the T phase's parameters
  (`docs_wording` W1, k 5, k_s 3, θ_link 0.65; unused by DR but kept so the loop configuration is identical).
- Platform: the S3.5 platform (model digest, llama-cpp-python 0.3.36 wheel, greedy sampling, n_ctx 8192, embedder).
  The notebook stops unless the canary keeps platform epoch 0; the analysis stops unless every DR unit's LLM stamp
  equals its paired C0 unit's on the model digest, wheel, load parameters, sampling, chat template, platform
  fingerprint and prompt hash, with the same unit parameters.
- **Prefix check (analysis):** until DR's first refresh, its prompts are identical to C0's, so with greedy decoding
  its steps up to and including the first refreshed step must equal the stored C0 unit's (action, argument keys,
  status, token counts). A mismatch stops the analysis.
- **Identity check before the first DR unit:** one stored C0 test unit (seed 2000) is replayed from its LLM cache at
  the new commit and must reproduce its stored payload exactly. This shows the DR code changed nothing for C0.
- No re-pin: a code fix after the first DR unit means a new design version and a new phase. Units that failed are
  retried once per new runtime. The plan records the sha256 of this design and of the analysis script.
- Runs on Colab T4 (about 11–15 min per unit, so about 3–4 GPU-hours in all) with the existing runner: per-unit LLM
  caches on Drive, resumable, results written once per finished unit.

## 4. Outcomes and analysis

Pre-specified test (unit = stream, paired by seed; success = share of the stream's 20 tasks solved):

- **H-DR1 (the only confirmatory test):** DR superior to C0 in success. Exact one-sided sign-flip test on the 14
  paired differences, α = 0.025 one-sided; "superior" = p ≤ 0.025. 95% t interval reported.
- DR against C2 is **descriptive**: mean paired difference with a two-sided 95% t interval and an exact two-sided
  sign-flip p, no claim. (A test of "DR superior to C2" would mostly repeat the C0–C2 gap of RQ1, where C0 already
  solved 60 tasks against C2's 48, and a one-sided test could never show EEM ahead.)
- All 14 DR units are needed: a unit that fails is retried under the runner's failure policy; if one still cannot
  finish, the analysis stops and the user decides (no imputation). DR units must come from platform epoch 0.

Descriptive (no tests): tasks solved; refreshes per task; share of tasks ended by a context overflow; failed repeat exposures (first call of a repeat exposure fails with the same
drift error, as in RQ1); drift errors per task; API calls per task (all tasks, all 14 streams); documentation-tool
calls per task; share of tasks that ran out of steps; LLM calls and input tokens per solved task; DR against the
oracle arm R on the 5 streams where R ran (seeds 2000–2004).

The C0 and C2 values come from the stored S3.5 test export (the blinded test phase, run at commits 6fafd2d = tag
s35-freeze's code and 65ba21e, the re-pin that changed no behaviour module); DR runs later at a new commit, which the identity check above ties to the same behaviour for C0.

## 5. What this cannot show

DR's refresh is free (no step, no lookup call); a real system would pay one documentation request per failure. One
model, one synthetic API, as in RQ1. A positive DR result would say that the current schema helps; it would not say
that memory cannot.
