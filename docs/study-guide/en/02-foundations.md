# 02. Foundations you need

> Level: basic. Skip any section you already know. Each one ends with where the idea appears in the code.

## 1. HTTP status codes used in this project

| Code | Meaning | What the gateway does | Overload signal (f_j = 1)? | Latency sample? |
|------|---------|-----------------------|---------------------------|-----------------|
| 200 | OK | return to agent | no | **yes** |
| 200 + `{"status": "error"}` | "silent" error | return to agent (EEM acts) | no | yes |
| 400 / 404 / 410 / 422 | bad request, route not found, operation removed, validation error | return to agent (EEM acts) | no | no |
| 408 | request timeout | retry | no | no |
| 429 | too many requests (rate limit) | retry, honour `Retry-After` | **yes** | no |
| 500 / 502 | server / bad gateway | retry | no | no |
| 503 | service unavailable (overloaded) | retry | **yes** | no |
| 504 | gateway timeout | retry | **yes** (D38) | no |
| client timeout | the client gave up after `T_out` | retry (a new request) | **yes** | yes, counted at `T_out` |

In code these three sets are constants in `src/eem_acc/status.py`:

```python
CLIENT_TIMEOUT = -1                              # not an HTTP status, on purpose
OVERLOAD = (429, 503, 504, CLIENT_TIMEOUT)       # f_j = 1
RETRYABLE = (408, 429, 500, 502, 503, 504, CLIENT_TIMEOUT)
LATENCY_SAMPLE = (200, CLIENT_TIMEOUT)
```

## 2. Concurrency, latency, throughput, goodput

- **In-flight / outstanding**: calls sent and not yet answered.
- **Latency**: time from send to answer. We use percentiles: **p95** = 95% of calls are faster than this.
- **SLO** (service level objective): a promise such as "p95 latency <= 0.45 s". Here `L_target = 0.45 s`
  (1.5 x the unloaded server's p95 of 0.303 s, D12).
- **Throughput**: calls per second. **Goodput**: *successful* calls per second (the headline RQ2 metric).
- **Little's law** (intuition): in-flight = rate x latency. If the server is slow, more calls pile up in flight, which
  makes it slower still. A window caps in-flight calls and breaks this loop.

## 3. AIMD in one minute

Additive Increase, Multiplicative Decrease, the rule TCP uses for its congestion window:
- no trouble -> W = W + 1 (probe gently for more capacity);
- trouble -> W = W x (1 - something) (back off fast).

It converges to a fair, stable share and reacts quickly to overload. ACC applies it to API calls (chapter 03).

## 4. Python asyncio, the event loop and **virtual time**

- `async def f(): ...` defines a *coroutine*. `await asyncio.sleep(0.2)` pauses it and lets other coroutines run.
- The **event loop** runs all coroutines; when everyone is waiting, it sleeps until the next timer.
- **Virtual time** (`src/eem_acc/env/vtime.py`): a custom event loop whose `time()` is a variable. When every
  coroutine is waiting, instead of really sleeping, the clock **jumps** to the next timer. So 120 s of simulated API
  traffic runs in well under a second, and the event order depends only on the seeds.

```python
class VirtualClockEventLoop(asyncio.SelectorEventLoop):
    def time(self) -> float:
        return self._vtime          # the simulated clock
# _VirtualSelector.select(timeout): self._loop._vtime += timeout, then polls with timeout 0
```

- Rule: inside a virtual loop, never do real I/O (sockets, subprocesses). An LLM call blocks the loop, so virtual time
  stands still while the GPU works; the agent is then charged a **modelled** LLM time (chapter 06).
- `run_virtual(coro)` also works inside Jupyter/Colab, where a loop is already running: it runs the simulation on a
  fresh loop in a worker thread.

## 5. Seeds, determinism and common random numbers (CRN)

- A **seed** fixes a random number generator, so a run can be repeated exactly.
- **Common random numbers**: when two methods (say ACC vs fixed W = 4) run on the same seed, the *same logical call*
  should see the *same* random server noise, so differences come from the method, not luck.
- Naive RNGs break this: if ACC delays a call, every later draw shifts. The fix is **keyed draws**
  (`src/eem_acc/keyed.py`): `KeyedNormals(seed).get(agent, k)` returns the k-th draw of agent `agent`'s own stream,
  whatever order calls happen in. The server noise is keyed by (agent, call index, admission number), the backoff
  jitter by (agent, call index, retry index).
- `stage3/apisuite/streams.py` uses named substreams `random.Random(f"{seed}:{component}")`, so changing one knob
  never reshuffles unrelated parts.

## 6. LLM agents, ReAct and JSON actions

- **ReAct**: the model alternates *thought* -> *action* -> *observation*. Here each step is one JSON object:

```json
{"thought": "Next I call create_order.", "action": "create_order", "args": {"customer_id": "C-1", "items": [...]}}
```

- The observation is the API response, e.g. `Observation: 422 {"detail": [...]}`.
- **Greedy decoding** (temperature 0): the model always picks the most likely token, so the same prompt gives the same
  output (on the same platform; chapter 07).
- **Grammar-constrained decoding**: llama.cpp can force output to match a grammar (here: the JSON envelope). It is
  slower (~64% more per output token), so it is used only as a fallback when a free reply does not parse (D46).
- **Tokens and context**: the model reads at most `n_ctx = 8192` tokens. Every call checks
  prompt + max_tokens fits.

## 7. Embeddings and cosine similarity

- An **embedding** maps text to a vector; similar meaning -> similar direction.
- **Cosine similarity** = cos(angle) between two vectors, in [-1, 1]. Here vectors are normalised and cosines are
  rounded to 1e-6 with ties broken by note id, so retrieval is identical on replay.
- Real runs use `all-MiniLM-L6-v2` (384-dimensional) on CPU. CPU tests use a deterministic hashed bag-of-words
  embedder (`stage3/agent/backend.py: BagOfWordsEmbedder`).
- **RAG** (retrieval-augmented generation): retrieve the top-k most similar stored texts and put them in the prompt.

## 8. Statistics you will meet

| Term | Plain meaning | Where |
|------|---------------|-------|
| dev / test split | tune on dev seeds, report on fresh test seeds | everywhere |
| paired comparison | compare two methods on the same seed/stream, then look at the differences | RQ1-RQ3 |
| sign-flip (permutation) test | under "no effect", each paired difference is equally likely + or -; count how many of the 2^n sign patterns give a mean at least as large | `analysis.py`, `stage3/analysis/stats.py` |
| one-sided test | H1 says "better", not just "different" | RQ1, RQ3 |
| non-inferiority (NI) | "not worse by more than a margin" (here: one task per stream) | RQ1, RQ3 |
| TOST | two one-sided tests: "equivalent within +-margin" | RQ2, C3 vs C2 |
| multiple testing | several tests -> control the family-wise error | Holm (RQ2), graphical procedure (RQ1/RQ3) |
| 95% t interval | mean +- t x SD / sqrt(n) | reported, not used to decide |

Chapter 08 explains each in depth.

## 9. Engineering habits used throughout

- **Atomic writes** (`utils/atomic.py`): write to a temp file, then `os.replace`, so a crash never leaves half a file.
- **Checkpoint / resume** (`utils/checkpoint.py`, `utils/runner.py`): long jobs save per-unit results and checksummed
  checkpoints; re-running the same call resumes.
- **Version stamps**: `SIM_VERSION`, `PARSER_VERSION`, `PROMPT_VERSION`, suite version and code commit are stored
  in every result, so results from different code are never mixed.
- **pytest markers**: `gpu`, `llm`, `drive`, `colab`, `notebook` tests are excluded from the fast suite
  (`pyproject.toml`).

Next: [03. ACC](03-acc.md).
