# 07. Running the LLM reproducibly on a free T4

> Level: advanced. Code: `stage3/llm/*` (S3.3), `stage3/feasibility.py` (S3.0), notebooks 03-06.
> Specs: `docs/s33_spec.md`, `docs/s33b_spec.md`; evidence: `docs/evidence/s33b_*`.

The hard requirement: **a result must be re-creatable**, even though Colab kills runtimes, GPUs differ and long
campaigns take ~9 sessions. This chapter is about how.

## 1. The model and the backend (`llama_backend.py`)

- **Qwen2.5-7B-Instruct, Q4_K_M GGUF**, via **llama-cpp-python 0.3.36** compiled with CUDA for the T4 (sm_75), wheel
  and model cached on Drive with sha256 checks.
- The chat template is rendered **exactly as llama-cpp-python builds it from the GGUF metadata** (`make_formatter`),
  then the text is tokenised and sent to `create_completion` (D126). So token counts and cache keys are exact.
- **Fresh KV cache per call** (D47): the output depends only on the prompt. S3.0 measured: fresh 8/8 identical;
  with prefix reuse, outputs differed in 5 of 6 episodes. In RQ3, reuse would make an agent's output depend on whose
  prompt filled the cache last, i.e. on the schedule: a validity problem, not only a reproducibility one.
- **Special-token safety**: `prompts.neutral()` breaks up strings like `<|im_start|>` in content, so user text can
  never become a control token.
- One `Llama` object behind a lock and a re-entry guard (`BackendBusy`): an interrupted Colab cell can leave a
  generation running in a daemon thread.
- Throughput levers tested in S3.3b session 2 (D53): a static-prefix KV snapshot was 11.9% faster but equal to
  fresh outputs in only 51/60 calls -> **not adopted** (D151); two model processes on one T4 gave no gain and 10.9 GB
  VRAM -> **one process** (D152).

## 2. Embeddings on CPU (`embed.py`, `embed_setup.py`)

`all-MiniLM-L6-v2` via sentence-transformers on CPU, one thread, normalised and rounded. Colab's preinstalled CUDA
torch failed to import in session 1, so the setup installs **PyTorch's CPU-only build** with pinned versions
(D142), pins MKL/ATen/oneDNN code paths so vectors do not depend on the VM's CPU (D143), caches wheels and the model on
Drive with sha256 manifests (D144), and checks a **probe-vector sha256** in every runtime (D146).

## 3. The per-unit replay cache (`cache.py`)

A **unit** = one condition on one stream (RQ1) or one cell on one seed (RQ3). Every LLM output and embedding the unit
uses is appended to `cache/<unit_id>.jsonl` (checksummed records, a header with model/backend/embedder identity).

- **Key** = model sha256, llama.cpp build, rendered template, grammar, sampling params, max_tokens, stop sequences,
  n_batch and the full prompt.
- **Resume by replay**: an interrupted unit restarts from the beginning; cached outputs replay instantly, the
  deterministic simulation reaches the same state, then continues with fresh calls.
- **Strict replay**: a cache miss before the end of the cache = `ReplayDivergence` (something changed), never a silent
  fresh generation. Records left unused at the end = `LeftoverRecords`.
- **Resume check**: on resume the last two cached calls are regenerated and compared (D61).
- `verify_replay` re-runs a finished unit purely from its cache and checks the payload is identical: used to *adopt*
  results after a code re-pin (D166).

## 4. The determinism canary and platform epochs (`canary.py`)

At the start of every session, 8 reference prompts (real prompts from dev stream 1000, `configs/canary_prompts.json`)
are regenerated and compared with stored outputs; the longest ones run twice.
- Same outputs -> the session is on a known **platform epoch** (the whole S3.5 campaign stayed in epoch 0: 19 of 19 canaries passed).
- Different -> a new epoch is registered; units never mix epochs; results are reported per epoch (D56).
- Different *within* a session -> the session halts (D131).
- `fingerprint` = sha256 of the reference outputs (recognises a platform even if `epochs.json` was lost).

## 5. The runner (`runner.py`), ledger and Drive layout

```text
Skripsi/stage3/
  plans/<phase>.json           unit list of a phase (written once)
  cache/<unit_id>.jsonl        replay caches (cache/archive/ for discarded ones, never deleted)
  units/<phase>/<unit_id>.json results (deterministic payload + run metadata)
  manifest/, failures/, ledger/, canary/, lease.json, claims/
```

- **Lease + heartbeat**: a second runtime on the same folder is refused while the lease is fresh.
- **Claims** (O_EXCL files) protect workers on one VM (D133).
- **Failure policy**: generic exceptions are retried by resuming; two units in a row failing with the same error halt
  the run (D130); a unit gets at most 4 attempts.
- **Ledger** (`ledger.py`): GPU-hours = runtime wall clock (Colab charges setup and idle time too), per VM boot, so
  kernel restarts are not double counted. Budget: **60 GPU-hours** for the Stage 3 runs (D52), counted since the S3.3b benchmark; by the end of S3.5,
  54.90 were used (S3.4 11.41, S3.5 about 43.5). The follow-ups were outside that budget: after DR the
  campaign total was 58.3, after DRC (about 2.3 GPU-hours) 60.6.
- **Scrub audit** (`audit.py`): every stored note, reflection, k_t and raw text is searched for the unit's task
  entities: a leak check on real LLM text.
- `fsio.py`: atomic writes, fsynced appends, torn-line-tolerant JSONL reading (Drive FUSE is not a real disk).

## 6. The notebooks (generated, not hand-edited)

| Notebook | Generator | Purpose |
|----------|-----------|---------|
| `00_setup.ipynb` | - | mount Drive, clone/pull, install, seed, run tests |
| `01_rq2.ipynb`, `02_live.ipynb` | - | RQ2 runs (02 with a live view) |
| `03_s30_feasibility.ipynb` | `tools/make_s30_notebook.py` | S3.0: timing fit, JSON validity, determinism |
| `04_stage3.ipynb` | `tools/make_nb04.py` | S3.3b: verification, canary epoch 0, smoke run, forced kills, benchmark |
| `05_s34.ipynb` | `tools/make_nb05.py` | S3.4 pilot chain |
| `06_s35.ipynb` | `tools/make_nb06.py` | S3.5 blinded test chain |
| `07_rq1_followup.ipynb` | `tools/make_nb07.py` | RQ1 follow-up DR: identity replay of a stored C0 unit, then 14 DR units |
| `08_rq1_followup2.ipynb` | `tools/make_nb08.py` | RQ1 follow-up DRC: 28 identity replays (C0 + DR), then 14 DRC units |

Rules: the notebook is thin, the logic is in tested Python; the setup cell checks that the running cells equal the
committed notebook (D177); every hand-off gives a **commit-pinned Colab link**; results come back as a downloaded
bundle uploaded to the chat (no GitHub token in Colab, D135).

## 7. What S3.0 and S3.3b established (evidence files)

- S3.0 (`docs/s30_feasibility_results.md`): timing model fitted, 20/20 free replies were valid envelopes, fresh-cache
  determinism 8/8.
- S3.3b session 2 (`docs/evidence/s33b_session2_2026-11-25.json`): forced kill mid-unit -> interrupted run equal to
  the reference (131/131 LLM calls, embeddings, payload, retrieval); kill right after a result write -> counted done,
  identical; audit 0 hits; 0 format errors; 3.10 s per fresh call.
- S3.5 test phase (`docs/evidence/s35_results_2026-12-09/`): 101 T + 70 S units done, 0 failed, 19/19 canaries,
  0 audit hits, Stage 3 ledger at 54.90 of 60 GPU-hours, run over several sessions on two Colab accounts. `primary.json` was recomputed from
  the export at the freeze commit with an identical hash. One known glitch, not fixed: notebook 06's last cell
  releases the runtime 20 s after the bundle download, which cut off the large T/S zip downloads; they were fetched
  from Drive instead.

## 8. API models on a laptop (`api_runner.py`, `api_text.py`, `experiments/run_api.py`)

The later runs use an API model through OpenRouter, so there is no GPU, no replay cache and no exact repeatability. What
replaces them (rules and commands: `docs/api_runs.md`):

- **One provider.** The same model served by different companies can behave differently, so one is pinned and a reply
  from any other stops the run.
- **Units and resume.** As in section 5, a unit is one condition on one stream. Its file is written in one step when the
  unit is complete; an unfinished unit starts again from its first task, because EEM's memory depends on every task before.
- **Money.** A line is written before and after every request. A request without a known cost counts at its highest
  possible cost, and is sent only if that still fits under the limit.
- **Broken characters.** Half an emoji in a reply is replaced before the agent reads it, because it would stop the program.
- **Same code.** A run continues only with the same code, settings and library versions.
- **Text tools.** DeepSeek's own tokenizer counts tokens, and MiniLM (section 2) embeds the notes, as in the Qwen study.

**The main experiment** (`api_main.py`, `experiments/run_api_main.py`, `experiments/analyze_api_main.py`; steps: `docs/api_main.md`) adds
rules, because its test streams can be used only once:

- What runs is written in `configs/api_main_test.json`, not typed. The test starts only when it is approved there and the commit is on GitHub.
  `start test` sends nothing: it writes a record that must be pushed first. `continue test` is the paid step.
- The five arms run in a balanced order: each arm is in each position equally often, so the time of day favours none.
- Nothing printed shows a score or the cost of one arm. When the run is closed, the sha256 of every file is published, and only then does
  the analysis open the files. The sha256 of each unit is also logged when the unit finishes. So changing or choosing files after
  seeing results would be noticed.
- If a unit is missing, the test is also computed as if EEM had done as badly as possible there, and the worse p value counts.
  This is strict: in simulation, one lost C2 unit lowers the chance of a supported main result from 0.94 to 0.08 if C2 truly solves
  90% and C0 78.5%.
- So losses are made rare. A new stream starts only with at least $0.15 and more than 2 hours left, a started stream may always be
  finished unless the spend limit is reached (closing because the seven days are over is refused for 24 hours while it is unfinished), and a unit may restart five times after technical errors.
  Ctrl+C and power cuts are counted apart, up to twenty.
- "The provider is gone" is a reason to close only after the same kind of refusal in at least 3 attempts in a row over at least 24 hours.
  Only 404, server errors and answers from another provider or model count, because a 400 or 403 can be caused by one prompt.
- Every start, voided run, closing and analysis of the test and its follow-up leaves a record in `docs/evidence/api_main/`.
  A voided test can be repeated once, and only with changed code. A record that was deleted from GitHub is found in the history. The report lists voided runs and names every missing unit with its reason. This leaves a trace; it cannot stop
  someone who wants to cheat on their own computer.
- The follow-up with a larger step limit is decided (yes or no) when the test is closed, before the analysis. After a no it
  cannot start. After a yes it must be closed before the test is analysed, or the report gives the reason. After that analysis it cannot be
  started, continued, closed or voided, so the result cannot influence it.

## 9. Self-check

1. Why is "fresh KV cache per call" a *validity* requirement in RQ3?
2. What is the difference between a canary mismatch across sessions and within a session?
3. Why is a cache miss mid-replay an error rather than a new generation?
4. Why are GPU-hours counted from VM boot rather than from the first LLM call?
5. Main experiment: why must the follow-up be decided before the analysis, and why may a started stream finish after the deadline?

Next: [08. Statistics, frozen analysis and the test chain](08-statistics-and-chain.md).
