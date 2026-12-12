# 01. The big picture

> Level: basic. Goal: after this chapter you can explain the thesis in two minutes.

## 1. The thesis in one paragraph

Title: *"Learning from API Execution Experience: Self-Reflective Agentic AI with Adaptive Concurrency Control"*
(Bina Nusantara University). An **LLM agent** solves tasks by calling web **APIs** (create an order, pay it, ship
it). Two different things go wrong in real systems:

1. **The API contract changes** ("schema drift"): a parameter is renamed, its type changes, a new required field
   appears, an endpoint moves. The agent's documentation is now out of date and its calls fail with errors like 422.
   This is a *cognitive* problem: the agent must learn the new contract.
2. **The server is overloaded**: many agents call at once, the server answers 429 (too many requests), 503
   (service unavailable) or becomes slow. This is an *infrastructure* problem: someone must limit how many calls are
   in flight.

The thesis proposes one module for each problem and tests them alone and together:

| Module | Problem | One-line idea |
|--------|---------|---------------|
| **EEM** - Execution Experience Memory | API-contract errors | After a non-transient error, write a short structured *note* (what failed, what the API expected, a fix instruction), store it in a shared memory, and show the most relevant notes in later prompts. |
| **ACC** - Adaptive Concurrency Controller | Overload | Keep a global *window* W = max calls in flight. Shrink it multiplicatively on overload signals (429/503/504/timeout) or high latency; grow it by +1 when healthy (AIMD, like TCP). |

EEM and ACC share **no** runtime signal. They handle different failure classes. Their combination is measured with a
factorial experiment (RQ3).

## 2. The four research questions

| RQ | Question | How it is answered | Status (2026-12-12) |
|----|----------|--------------------|---------------------|
| RQ1 | Does EEM improve recovery from API-contract errors over a stream of tasks? | One LLM agent, 20-task streams with drift, conditions C0 (no memory), C1 (reflection RAG), C2 (EEM), ... | **Done** (S3.5 test phase, 2026-12-09): EEM non-inferior to reflection RAG (C1), **not** shown non-inferior to no memory (C0). Follow-ups: showing the current docs after a failure (DR) beat C0; a charged lookup (DRC) was inconclusive; chapter 10 |
| RQ2 | Does ACC protect the API under concurrency? | Simulated server + scripted (non-LLM) agents, many seeds | **Done**: results in `HANDOFF.md` section 8; follow-up with adaptive baselines, new regimes and window validation (chapter 10 section 6.4) |
| RQ3 | How do EEM and ACC combine when drift and overload happen together? | 4 LLM agents + 32 scripted background agents on a loaded server, {C0, C2} x {no window, ACC} | **Done**: nothing rejected; ACC removed overload for every agent (descriptive); chapter 10 |
| RQ4 | How sensitive are results to hyperparameters? | ACC: the RQ2 dev grid (243 configs). EEM: the S3.4 selection sweep | ACC done, EEM selection done |

## 3. The whole system in one picture

```mermaid
flowchart LR
    subgraph Agents["M agents (LLM or scripted)"]
      A1[Agent 1] & A2[Agent 2] & A3[Agent M]
    end
    EEM[(EEM store<br/>shared notes)]
    A1 <-->|retrieve / store notes| EEM
    A2 <--> EEM
    A3 <--> EEM
    A1 & A2 & A3 -->|API call| GW[Gateway<br/>window W + retries]
    GW -->|attempt| SRV[Mock server<br/>429 / 503 / latency<br/>+ schema drift]
    SRV -->|status, latency| GW
    GW -->|every n_c outcomes| ACC[ACC controller<br/>AIMD update of W]
    ACC -->|new W| GW
```

- The **gateway** owns the window W and the retry policy. Retried statuses (408, 429, 500, 502, 503, 504, client
  timeout) never reach the agent unless retries run out.
- **Non-transient** errors (e.g. 422 validation, 404 route, 200 with an error payload) go straight back to the agent:
  that is where EEM acts.
- Everything runs in **virtual time** (chapter 02): a simulated clock, so a 2-minute load test runs in a fraction of a
  second and is exactly reproducible.

## 4. Why this design is cheap

The user asked for "as affordable as possible". So:

- The LLM is a **free local open model**: Qwen2.5-7B-Instruct, 4-bit GGUF, run with `llama-cpp-python` on a free
  Colab T4 GPU (decision D2/D9).
- The concurrency experiment (RQ2) uses **scripted agents** instead of an LLM, so thousands of runs cost only CPU time.
- The API server is **in-process Python**, not a real HTTP server (D40). FastAPI was planned and then dropped.
- Embeddings use `all-MiniLM-L6-v2` on CPU.
- The LLM test campaign has a fixed budget of about **60 GPU-hours** on Colab (D52).

## 5. How the project was built (the stages)

| Stage | What | Where |
|-------|------|-------|
| 1 | Utilities: seeds, atomic writes, checkpoints, resumable runner | `src/eem_acc/utils/` |
| 2 | RQ2: virtual-time server, gateway, ACC, scripted agents, dev/select/test, analysis | `src/eem_acc/{env,acc,agent}/`, `sim.py`, `scenarios.py`, `analysis.py` |
| S3.0 | Feasibility on the T4: timing model, JSON validity, determinism | `stage3/feasibility.py`, notebook 03 |
| S3.1 | The synthetic API suite with schema drift (16 operations, 31 task templates) | `stage3/apisuite/` |
| S3.2 | Agent loop, EEM and all conditions (RQ1); RQ3 wiring | `stage3/agent/`, `stage3/rq3.py` |
| S3.3 | Real LLM backend, replay cache, canary, runner, Colab checks | `stage3/llm/`, notebook 04 |
| S3.4 | Automatic pilot chain: docs wording, pilot, budget gate, freeze, EEM selection | `stage3/s34*.py`, notebook 05 |
| S3.5 | Frozen analysis + blinded test chain | `stage3/analysis/`, `stage3/s35.py`, notebook 06 |
| Paper | Chapter IV, full draft, 6-page IEEE paper (LaTeX), three rounds of simulated conference reviews (LLM reviewers; not yet submitted) | `docs/chapter4*.md`, `docs/paper_draft.md`, `docs/paper_ieee/` |
| Follow-ups | Answers to the reviews: RQ2 adaptive baselines + new regimes + window validation; RQ1 arms DR and DRC | `acc/baselines.py`, `experiments/*followup*`, notebooks 07-08 |

Every stage followed the same discipline (`HANDOFF.md` section 2): **spec -> code + tests -> run tests -> independent
review -> second-opinion prompt for another LLM -> commit -> HANDOFF update**. That is why `reviews/` has ~110 files
and `HANDOFF.md` lists more than 200 numbered decisions (D1-D231). You do not need to read them all: chapter 09 tells
you which ones matter.

## 6. Three ideas to remember

1. **Separate the two failure classes.** Overload is retried and controlled (ACC); contract errors are learned from
   (EEM). An error is either *transient* (retry it) or *non-transient* (reflect on it), never both.
2. **Determinism everywhere.** Virtual time, keyed random numbers, fresh LLM KV cache per call, a replay cache and a
   determinism canary. A result can be re-created bit for bit.
3. **Decide before you look.** Hyperparameters are chosen on dev seeds and frozen before any test seed runs; the
   analysis code is frozen and published (GitHub release `s35-freeze`) before the test phase; the test phase is
   blinded.

Next: [02. Foundations](02-foundations.md). In a hurry? The results are in [chapter 10](10-results.md).
