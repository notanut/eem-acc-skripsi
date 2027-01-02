# 09. Reference: repo map, how to run, exercises, glossary, FAQ

> Level: reference. Keep this chapter open while reading code.

## 1. Module map

Every Python module in `src/eem_acc/` (the `__init__.py` files only re-export). `tests/test_study_guide.py` checks
that this section lists every module, notebook, tool and experiment script by its full path, in both languages.

### Shared basics and RQ2 (Stage 1-2)

| Module | What it does | Chapter |
|--------|--------------|---------|
| `src/eem_acc/status.py` | status sets: `OVERLOAD`, `RETRYABLE`, `LATENCY_SAMPLE`, `CLIENT_TIMEOUT` | 02 |
| `src/eem_acc/keyed.py` | order-independent keyed random draws (common random numbers) | 02 |
| `src/eem_acc/env/vtime.py` | virtual-time asyncio loop, `run_virtual` (on Windows `src/eem_acc/__init__.py` corrects its clock precision) | 02 |
| `src/eem_acc/env/server.py` | mock server: token bucket (429), hard cap (503), load-dependent latency, capacity events | 04 |
| `src/eem_acc/acc/controller.py` | ACC: AIMD window update, ablation flags, window validation (follow-up), checkpointable | 03 |
| `src/eem_acc/acc/baselines.py` | RQ2 follow-up baselines: Netflix-style Gradient2, Vegas and overload-only AIMD limiters | 04 |
| `src/eem_acc/agent/gateway.py` | `SlotPool`, `Gateway` (window + retries + timeouts), `TokenBucketPacer` | 03 |
| `src/eem_acc/agent/scripted.py` | scripted agents, horizon mode, open-loop burst source | 04 |
| `src/eem_acc/sim.py` | `Scenario`, `run_scenario`, `SIM_VERSION` | 04 |
| `src/eem_acc/scenarios.py` | the frozen RQ2 design: regimes, scenarios, grids, seeds, constraints | 04 |
| `src/eem_acc/metrics.py` | goodput, SLO violation, overload rate, J, event windows, recovery time | 04 |
| `src/eem_acc/analysis.py` | dev selection, robustness matrix, sign-flip, TOST, Holm, primary comparisons | 04, 08 |
| `src/eem_acc/rq2_report.py` | Chapter IV tables for RQ2 | 04 |
| `src/eem_acc/rq2_figures.py` | Chapter IV figures for RQ2 | 04 |
| `src/eem_acc/viz.py` | live ACC illustration and progress figures for notebooks | 04 |
| `src/eem_acc/monitor.py` | progress snapshot of a running RQ2 phase | 04 |
| `src/eem_acc/utils/seed.py` | seed every RNG | 02 |
| `src/eem_acc/utils/atomic.py` | atomic file writes (temp + rename) | 02 |
| `src/eem_acc/utils/checkpoint.py` | checksummed checkpoints, rotation, RNG state | 02 |
| `src/eem_acc/utils/results.py` | one JSON per unit, atomic | 02 |
| `src/eem_acc/utils/runner.py` | `run_resumable`: resume, config-mismatch guard | 02 |
| `src/eem_acc/utils/progress.py` | progress log with ETA | 02 |
| `src/eem_acc/utils/paths.py` | Drive folder layout | 02 |

### Stage 3: API suite (S3.1)

| Module | What it does | Chapter |
|--------|--------------|---------|
| `src/eem_acc/stage3/apisuite/ops.py` | the 16 operations: documented schema, handlers, business rules | 06 |
| `src/eem_acc/stage3/apisuite/schema.py` | field specs and the strict pydantic-style validator | 06 |
| `src/eem_acc/stage3/apisuite/errors.py` | error bodies in informative and terse styles | 06 |
| `src/eem_acc/stage3/apisuite/docs.py` | plain-text docs rendering | 06 |
| `src/eem_acc/stage3/apisuite/drift.py` | drift catalogue (pairs), current schema views, canonicalise, dev/test pools | 06 |
| `src/eem_acc/stage3/apisuite/world.py` | in-memory world state, deterministic ids | 06 |
| `src/eem_acc/stage3/apisuite/templates.py` | 31 task templates: sampling, reference solution, sub-goals | 06 |
| `src/eem_acc/stage3/apisuite/streams.py` | stream sampler: drift set, styles, placement, seed ranges | 06 |
| `src/eem_acc/stage3/apisuite/suite.py` | `ApiSuite.execute`: route -> validate -> silent check -> business -> execute | 06 |
| `src/eem_acc/stage3/apisuite/oracle.py` | oracle / docs-only / naive solvers, `min_calls`, `check` | 06 |
| `src/eem_acc/stage3/apisuite/leakcheck.py` | the "Last working change" diff and item re-check | 05 |

### Stage 3: agent and EEM (S3.2)

| Module | What it does | Chapter |
|--------|--------------|---------|
| `src/eem_acc/stage3/agent/loop.py` | Algorithm 1, RQ1 units, task summaries, the follow-up arms DR (`REFRESH_*`) and DRC (`LOOKUP_*`, `lookup_envelope`) | 06 |
| `src/eem_acc/stage3/agent/memory.py` | all memory conditions; `EEMStore` merge/link/retrieve/outcome update | 05 |
| `src/eem_acc/stage3/agent/parser.py` | deterministic k_t parser | 05 |
| `src/eem_acc/stage3/agent/prompts.py` | prompt texts, docs wordings W1-W4, observation formats | 06 |
| `src/eem_acc/stage3/agent/scrub.py` | scrub task values before storing | 05 |
| `src/eem_acc/stage3/agent/backend.py` | backend protocol, `t_llm`, stub tokenizer, bag-of-words embedder, cosine | 06 |
| `src/eem_acc/stage3/agent/scripted.py` | rule-based CPU stand-in for the LLM | 06 |
| `src/eem_acc/stage3/rq3.py` | RQ3 wiring: semantic server, tagged gateway, LLM + background agents | 06 |
| `src/eem_acc/stage3/feasibility.py` | S3.0 feasibility: `parse_action`, timing fit, a tiny example shop | 06, 07 |

### Stage 3: LLM platform (S3.3)

| Module | What it does | Chapter |
|--------|--------------|---------|
| `src/eem_acc/stage3/llm/llama_backend.py` | llama.cpp backend, Qwen tokenizer, fresh KV per call | 07 |
| `src/eem_acc/stage3/llm/openrouter_backend.py` | API models through OpenRouter: spend limit, bounded retries, per-call cost (cost pilot; how to run: `docs/api_pilot.md`) | 07 |
| `src/eem_acc/stage3/llm/api_runner.py` | resumable API runs: one file per finished unit, a log line around every paid call, spend limit by upper bounds, pinned provider, same-code check (`docs/api_runs.md`) | 07 |
| `src/eem_acc/stage3/llm/api_main.py` | the main DeepSeek experiment: balanced order, approval and pushed commit before the test, limit and deadline over all runs, when a new stream may start, public records, closing with file hashes (`docs/api_main.md`) | 07 |
| `src/eem_acc/stage3/llm/api_text.py` | DeepSeek's tokenizer and MiniLM for API runs, downloaded once and checked by sha256 | 07 |
| `src/eem_acc/stage3/llm/embed.py` | MiniLM embedder on CPU, pinned code paths | 07 |
| `src/eem_acc/stage3/llm/embed_setup.py` | installing/pinning the embedder libraries on Colab | 07 |
| `src/eem_acc/stage3/llm/cache.py` | per-unit replay cache, strict replay | 07 |
| `src/eem_acc/stage3/llm/canary.py` | determinism canary, platform epochs | 07 |
| `src/eem_acc/stage3/llm/runner.py` | unit runner: plans, resume, failures, lease, claims, verify_replay | 07 |
| `src/eem_acc/stage3/llm/ledger.py` | GPU-hour budget ledger | 07 |
| `src/eem_acc/stage3/llm/audit.py` | scrub audit of stored notes | 07 |
| `src/eem_acc/stage3/llm/fsio.py` | durable file helpers for Drive | 07 |
| `src/eem_acc/stage3/llm/t4.py` | S3.3b T4 checks: verification, kills, benchmark | 07 |
| `src/eem_acc/stage3/llm/unit_worker.py` | worker process for the two-process benchmark | 07 |

### Stage 3: chains and analysis (S3.4, S3.5)

| Module | What it does | Chapter |
|--------|--------------|---------|
| `src/eem_acc/stage3/s34.py` | S3.4 pilot chain: rules, gate, freeze, selection, state machine | 08 |
| `src/eem_acc/stage3/s34_platform.py` | chain callbacks on the real runner (Colab platform) | 08 |
| `src/eem_acc/stage3/s35.py` | S3.5 blinded test chain (`TestChain`, `TestPlatform`) | 08 |
| `src/eem_acc/stage3/analysis/data.py` | normalised unit data, pairing, completeness | 08 |
| `src/eem_acc/stage3/analysis/stats.py` | sign-flip tests, t intervals, MDD, bootstrap | 08 |
| `src/eem_acc/stage3/analysis/graphical.py` | Bretz et al. (2009) graphical procedure, adjusted p | 08 |
| `src/eem_acc/stage3/analysis/endpoints.py` | RQ1 and RQ3 primary hypotheses | 08 |
| `src/eem_acc/stage3/analysis/secondary.py` | secondary analyses, mixed model | 08 |
| `src/eem_acc/stage3/analysis/descriptive.py` | descriptive arms, SP, RQ3 extras | 08 |
| `src/eem_acc/stage3/analysis/mechanism.py` | note correctness/precision, retrieval recall | 08 |
| `src/eem_acc/stage3/analysis/report.py` | `primary.json`, canonical hash, pins | 08 |

### Notebooks, tools, experiments, configs

| Path | Purpose |
|------|---------|
| `notebooks/00_setup.ipynb` | Colab setup |
| `notebooks/01_rq2.ipynb` | RQ2 runner |
| `notebooks/02_live.ipynb` | RQ2 with live view |
| `notebooks/03_s30_feasibility.ipynb` | S3.0 feasibility |
| `notebooks/04_stage3.ipynb` | S3.3b checks |
| `notebooks/05_s34.ipynb` | S3.4 pilot chain |
| `notebooks/06_s35.ipynb` | S3.5 test chain |
| `notebooks/07_rq1_followup.ipynb` | RQ1 follow-up: the DR arm on the 14 test streams (Colab T4) |
| `notebooks/08_rq1_followup2.ipynb` | RQ1 follow-up 2: the DRC arm (charged lookup) on the 14 test streams (Colab T4) |
| `tools/make_s30_notebook.py`, `tools/make_nb04.py`, `tools/make_nb05.py`, `tools/make_nb06.py`, `tools/make_nb07.py`, `tools/make_nb08.py` | notebook generators |
| `tools/build_section3_docx.py` | Section III .docx from markdown |
| `tools/build_chapter4.py` | assembles `docs/chapter4.md` (paper text) from the RQ2, RQ1/RQ3 and RQ4 part drafts |
| `tools/build_ieee_full.py` | typesets the full draft in IEEE format (`docs/paper_ieee_full/`) with `tools/ieee_full_filter.lua` (pandoc): no content cut |
| `tools/build_ieee_paper.py` | builds the 6-page IEEE version (`docs/paper_ieee/`): references in order of first citation, then `pdflatex`, page check |
| `tools/build_paper_draft.py` | assembles the full paper draft `docs/paper_draft.md`: proposal Sections I-II with the pending patches applied and marked, Sections III-V, references, appendices |
| `tools/fetch_test_models.py` | tiny GGUF fixtures for CPU tests |
| `tools/make_s31_evidence.py` | S3.1 evidence files |
| `tools/mutation_check.py` | reverts each review fix and checks the tests catch it |
| `tools/s35_dry_run.py`, `tools/s35_dev_check.py` | S3.5 analysis dry runs |
| `experiments/run_rq2.py`, `experiments/analyze_rq2.py` | RQ2 runs and Chapter IV analysis |
| `experiments/analyze_rq1_followup.py` | RQ1 follow-up analysis: DR vs C0 (test H-DR1), DR vs C2 (descriptive) and descriptives |
| `experiments/analyze_rq1_followup2.py` | RQ1 follow-up 2 analysis: checks (prefix, mechanism, identity), DRC vs C0 (test H-DRC1), DRC vs DR and C2 (descriptive) |
| `experiments/pilot_openrouter.py` | cost pilot on a dev stream (C0 and C2, or DR and DRC with `--conditions`) with DeepSeek V4.1 Flash, on a laptop without a GPU |
| `experiments/run_api.py` | development runs with the API model (`setup`, `new`, `continue`, `status`); replaces the pilot script for new runs |
| `experiments/run_api_main.py` | the main experiment: `streams`, `start`, `continue`, `raise`, `status`, `close`, `void`; no choices on the command line |
| `experiments/analyze_api_main.py` | its analysis: file checks, tests H1, S1, S2 with the worst case, intervals, repeated mistakes, steps, cost, voided runs and missing units; numbered results; `check` shows no scores |
| `experiments/run_rq2_followup.py`, `experiments/analyze_rq2_followup.py` | RQ2 follow-up (`docs/rq2_followup_design.md`): adaptive baselines, window validation, new regimes; runs and analysis |
| `experiments/calibrate_server_profile.py`, `experiments/smoke_stage2.py` | design aid, smoke test (not results) |
| `configs/rq2_frozen.json` | frozen ACC config + dev margins |
| `configs/rq2_followup_selected.json` | RQ2 follow-up selection (dev seeds only, committed before the test files were read) |
| `configs/canary_prompts.json`, `configs/t4_pins.json`, `configs/s35_pins.json` | canary prompts, library pins |
| `configs/api_run.json` | fixed settings of the API runs: model, provider, price bounds, EEM values, file checksums |
| `configs/api_main_test.json` | what the main experiment runs: streams and their sha256, arms, limits, the approval switch |

### Paper text and evidence (not code)

| Path | What it is |
|------|------------|
| `docs/section3_revised.md` (+ `.docx`) | Section III Methodology, r8 (matches the frozen Stage 3 code) |
| `docs/section4_eem_details.md` | EEM fine print moved out of Section III (outcome-update rules) |
| `docs/chapter4.md` | Chapter IV (assembled; RQ1 first): parts `docs/chapter4_a_setup.md` ... `chapter4_f_limitations.md`, records in `docs/chapter4_notes.md` |
| `docs/paper_draft.md` | full paper draft (Sections I-V, references, appendices) |
| `docs/paper_ieee/main.pdf` (+ `main.tex`, `refs.tex`) | the 6-page IEEE paper (final after the third review round) |
| `docs/paper_ieee_full/main.pdf` | the full draft typeset in IEEE format (nothing cut) |
| `docs/paper_ieee/response_to_reviewers.md` | response letter to the simulated conference reviews (`reviews/2026-12-1*-review*`) |
| `docs/rq2_followup_design.md`, `docs/rq1_followup_design.md`, `docs/rq1_followup2_design.md` | follow-up designs, each fixed before its runs |
| `docs/evidence/review_analyses_2026-12-10/` | post hoc analyses for the reviews (positions, repeat exposures, lookups, power, thresholds) |
| `docs/evidence/rq2_followup_2026-12-10/`, `docs/evidence/rq1_followup_2026-12-11/`, `docs/evidence/rq1_followup2_2026-12-12/` | follow-up results (RQ2 F1-F3, DR, DRC) |
| `docs/evidence/rq2_v2_analysis_2026-12-08/` | RQ2 tables, figures and extra facts (re-computed 2026-12-08) |
| `docs/evidence/s35_results_2026-12-09/` | RQ1/RQ3: `primary.json`, `full_T.json`, `full_S.json`, final bundle, reproduction scripts |
| `docs/bimbingan/cheatsheet-bimbingan.md` | supervisor-meeting cheat sheet (Indonesian) |
| `docs/reference_check.md`, `docs/section12_wording_patch.md` | reference check and Sections I/II wording patch |

## 2. How to run

```bash
git clone https://github.com/notanut/eem-acc-skripsi && cd eem-acc-skripsi
pip install -r requirements.txt -e .
pytest -q                                   # fast suite (GPU/LLM/Drive/Colab/notebook tests excluded)
PYTHONPATH=src python experiments/run_rq2.py --phase dev --root /tmp/rq2   # resumable; then select, test
```

Colab: open a notebook from GitHub with a commit-pinned link, run cells top to bottom; heavy outputs go to
`MyDrive/Skripsi/`. The LLM notebooks need a T4 runtime.

## 3. Exercises (easy -> hard)

1. **ACC by hand.** Using chapter 03's table, compute W after an interval with F = 0.5 from W = 40 (beta = 0.25).
   Check with `next_window`. (Answer: floor(40 x 0.875) = 35.)
2. **No window.** Run the chapter 04 snippet for `RATE-steady` with M = 96. Which status dominates, 429 or 503? Why?
3. **Ablation.** Build `S.acc_method(**fz, use_latency_branch=False)` for CAP-steady M = 32 and compare SLO
   violation with the full ACC.
4. **Drift.** `sample_stream(1000, 'dev')['drift_schedule']`: list which operations drift and by which type.
5. **EEM by hand.** Call `leakcheck.last_working_change` with a trigger that sends `amount` and a success that sends
   `total`. Why is the value not in the line?
6. **Conditions.** Run `run_rq1_unit` for C0 and C2 on stream 1000 with `ScriptedBackend` (see
   `tests/test_s32_e2e.py`) and compare API calls. Remember: plumbing, not evidence.
7. **Statistics.** Compute the one-sided sign-flip p of d = (1, 2, 0, 3, -1) by enumerating the 16 untied patterns.
   (Answer: observed sum 5; only sums 7, 5, 5 reach it, so p = 3/16 = 0.1875.)
8. **Graph.** In the RQ1 graph, suppose NI1 and NI3 are rejected. What local level does S1 have now?
   (Answer: NI1 passes all its 1/4 to S1, so 0.025/4 = 0.00625; NI3's weight goes to S3.)
9. **Read a decision.** Pick D47 in `HANDOFF.md` and explain to a friend why it is about validity, not speed.
10. **Read the real result.** Open `docs/evidence/s35_results_2026-12-09/primary.json`, find `rq1.graph.steps` and
    explain why only one step is listed. (Answer: only NI3's p was below its level; after its weight moved to S3, no
    other p was below its new level, so the procedure stopped.)

## 4. Glossary

| Term | Meaning |
|------|---------|
| AIMD | additive increase, multiplicative decrease |
| ACC | Adaptive Concurrency Controller (the window W) |
| EEM | Execution Experience Memory (notes from errors) |
| k_t | parsed error tuple (API_Name, Schema_Expected, Schema_Received, Error_Type) |
| note | k_t + reflection + embedding + outcome items |
| outcome line | "Last working change: ...", the deterministic diff of failed vs successful arguments |
| drift pair | one concrete schema change of one operation |
| stream | a sequence of 20 tasks under one drift set (RQ1 unit = one condition on one stream) |
| unit | the smallest result: one condition x one stream (RQ1) or one cell x one seed (RQ3) |
| loaded cell | an RQ2 (scenario, M) whose offered load is at least 1.2 x the capacity or the rate limit |
| goodput | successful calls per second |
| SLO violation | share of 200s/timeouts slower than 0.45 s |
| overload (throttle) rate | share of attempts that were 429/503/504/timeout |
| dev / test | tuning seeds vs reporting seeds |
| freeze | committing choices (config, suite, analysis) before test data exists |
| epoch | a platform state identified by the canary outputs |
| replay | re-running a unit from its cache of LLM outputs |
| re-pin / adoption | moving a campaign to a new commit and keeping units that replay identically |
| NI | non-inferiority (not worse by more than one task per stream) |
| TOST | two one-sided tests (equivalence) |
| blinding | hiding outcomes by condition while the test phase runs |
| graph-adjusted p | the smallest alpha at which the graphical procedure would reject a hypothesis; compare it with 0.025 |

## 5. FAQ

**Did EEM work?** Partly. In the pre-specified test (chapter 10) EEM was non-inferior to reflection RAG (C1) but was
not shown non-inferior to an agent with no memory (C0: 60 vs C2: 48 of 280 tasks), and nothing was rejected in RQ3.
Its deterministic outcome lines were accurate (100% after an update), but correct notes were retrieved only about half
the time and then often ignored. The dev pilot had already pointed the same way (C2 28/100 vs C0 38/100). After the
reviews (simulated), simply showing the current docs after a failure (DR) solved 96 of 280; charged as a real lookup (DRC), 73,
which was not significant. Everything is reported as it came out.

**Is a negative result okay for a thesis?** Yes: the analysis was fixed before the data, the runs are reproducible,
and the paper says plainly what was and was not shown. A clear "no" on a well-designed test is a result.

**Why is there so much process (reviews, decisions, freezes)?** Because the user's rules require it (HANDOFF section
2) and because an LLM experiment has many hidden degrees of freedom. The process is what makes the numbers credible.

**Why not use a paid API like GPT-4?** Cost (zero budget) and reproducibility (a local model with a fixed build can be
replayed; a hosted model can change silently).

**Why a synthetic API?** To know the ground truth of every error (drift vs agent mistake) and to control drift and
load. The paper states this as a limitation (drift is denser than in real APIs).

**Where do I start reading code?** `acc/controller.py` (about 150 lines) -> `agent/gateway.py` -> `stage3/agent/memory.py`
(`EEMStore`) -> `stage3/agent/loop.py` (`run_task`).

## 6. Decisions worth knowing first

D2/D9 (local Qwen on a T4), D12 (L_target), D15/D20 (selection rule), D21 (horizon, timeouts), D22 (kappa),
D38 (504), D40 (no FastAPI, no StableToolBench), D42 (conditions), D43 (statistics), D46 (free decoding + fallback),
D47 (fresh KV cache), D52 (60 GPU-hour budget), D59 (NI margin), D63/D64 (interleaving, blinding), D39/D86 (disjoint, balanced drift
pools), D98 (retrieval query), D112/D113 (note budget, merge keeps items), D123 (per-writer triggers), D192 (no
result-dependent decisions after unblinding).

Next: [10. Results](10-results.md). Back to the [index](../README.md).
