# 05. EEM: Execution Experience Memory

> Level: intermediate to advanced. Code: `stage3/agent/parser.py` (k_t), `stage3/agent/memory.py` (the store),
> `stage3/apisuite/leakcheck.py` (the outcome line), `stage3/agent/scrub.py`, `stage3/agent/prompts.py`.
> Paper: Section III-B (since patch r8, 2026-12-05, it also describes the deterministic parser, the scrub and the
> outcome update as step 4; `docs/section3_patch_r8.md`). Design: `docs/stage3_design.md` section 6, `docs/s32_spec.md`.

## 1. The idea in three stages

When an API call fails with a **non-transient** error (one the gateway does not retry: 4xx other than 408/429, such
as validation errors, 404/410 and 409 business-rule errors; 5xx other than 500/502/503/504; or HTTP 200 with an error
payload):

```mermaid
flowchart LR
  E["error e_t = (status, body)"] --> P["1. parse -> k_t =<br/>(API_Name, Schema_Expected,<br/>Schema_Received, Error_Type)"]
  P --> R["2. reflect: the same LLM writes<br/>one fix instruction c_t (<= 40 words)"]
  R --> S["3. store note n = (c_t, k_t, z)<br/>merge / link / retrieve"]
  S --> Q[later prompts: top-k notes<br/>under 'Notes from earlier API errors:']
```

Retried errors (429, 503, timeouts, ...) **never** create notes. If retries run out, the agent sees
`"the API is temporarily unavailable ..."` and that step creates no note.

## 2. Stage 1: the k_t parser (`parser.py`)

A deterministic parser (no LLM) turns an error into a compact tuple. Real example from a scripted dev run
(illustration):

```text
Call:        add_comment {"ticket_id": "T-7525", "text": "The refund has been issued.", "public": true}
Observation: 422 {"detail": [{"type": "missing", "loc": ["body", "body"], "msg": "Field required"},
                             {"type": "extra_forbidden", "loc": ["body", "text"], "msg": "Extra inputs are not permitted"}]}
k_t.render(): add_comment (missing_field): expected body: missing; text: not allowed;
              sent ticket_id: string, text: string, public: boolean
```

- `Error_Type` comes from the pydantic-style `type` code (`missing` -> `missing_field`, `extra_forbidden` ->
  `unknown_field`, `int_type` -> `type_error`, `enum` -> `enum_error`, ...), or from the route errors
  (`route_not_found` for a plain 404, `operation_removed` for a 410 with a pointer), or `silent_error` for a 200
  with `{"status": "error"}`, or `bad_request` for a terse `400 Bad Request`; a wrong id gives `resource_not_found`
  and a broken business rule `business_rule`.
- `Schema_Received` lists the **keys and JSON types** that were sent, never entity values (D99). Enum values are shown
  only if they are schema values.
- With a terse error style the parser cannot know what was expected: `expected unknown`. That is the realistic
  hard case.
- Stated limitation (design `docs/stage3_design.md` section 6): the parser and the error formats were written by the
  same author, so parsing is accurate by construction.

## 3. Stage 2: reflection

`prompts.reflection_messages` asks: *"A call to an API operation failed. Write one imperative instruction of at most
40 words that tells how to fix the call next time. Reply with the instruction only."* The prompt includes the task,
the failed call and the k_t rendering (EEM arms) or the raw error (C1/F). Decoded greedily, `max_tokens = 60` (D58).

**Scrubbing (D92)**: before a reflection enters the *shared* store, task values (order ids, emails, product names,
amounts) are replaced by placeholders like `<order_id>` (`scrub.py`). Otherwise one task's data would leak into other
tasks' prompts. Schema vocabulary (enum values, operation names, booleans) is kept.

## 4. Stage 3: the store (`EEMStore` in `memory.py`)

### Merge
The key is `(API_Name, Error_Type)`. A new error with an existing key **updates** that note instead of adding a
duplicate: newer k_t, newer reflection, new trigger arguments, open again. Old outcome items are kept but marked
*possibly outdated* (D113).

### Link (Zettelkasten)
Each note has an embedding `z = Emb(reflection || k_t)`. After every create/merge the note is linked to every other
note with `cosine(z, z') > theta_link`.

### Retrieve
At every step the query is `q_t = Emb(state_text || tool names)`, where the state text is the instruction, the last
action with its argument keys and the first 200 characters of the last observation (D98).

```python
ranked = sorted(notes, key=lambda n: (-sim[n.id], n.id))
chosen = ranked[:k_s]                                    # seeds
neigh = sorted({linked neighbours of seeds} - chosen, key=(-sim, id))
add neighbours until k notes; then fill from `ranked` until k (D98)
```

Frozen EEM configuration after the S3.4 selection: **k = 5, k_s = 3, theta_link = 0.65** (`cfg5`).

### Note budget (D112)
Each rendered note is at most **120 tokens** (Qwen tokenizer): k_t <= 30, the outcome line <= 40, the reflection
gets the rest (<= 60). The memory section is therefore at most k x 120 tokens (except AN,
which shows every note).

## 5. The outcome update: "Last working change" (the part people find hardest)

A reflection is the LLM's *guess*. EEM also records what **actually worked**, deterministically (no LLM):

1. A note stores the arguments of the call that failed (its **trigger arguments**) and is **open**.
2. When the same agent, in the same task, later gets a success on that operation, the trigger arguments are
   **diffed** against the successful arguments, read against the *documented* (old) schema.
3. The diff becomes one line, e.g. (real outputs of `leakcheck.last_working_change`):

```text
trigger {"ticket_id": .., "text": "hi", "public": true}  success {"ticket_id": .., "body": "hi", "public": true}
-> Last working change: 'text' is now 'body' (string)

trigger {"order_id": .., "reason": "customer_request"}  success {.., "reason": "customer_request", "confirm": true}
-> Last working change: 'confirm' added (boolean) = true
```

Leak protection rules (why the code is long):
- values of renamed keys are never recorded (`amount` -> `total` would carry a money amount);
- identifier values (`*_id`) are never recorded;
- a new required field's value is recorded only when it is a scalar not seen in the trigger (the drift pool restricts
  such fields to enums, booleans or constants);
- enum changes are recorded as remaps `"card" -> "CARD"` (D102);
- for a moved operation the new operation id is recorded;
- an identical call, or one that only changed values, gives **no** line (D76), except an enum remap (above, D102)
  and a changed value of a field the note's own error named (D85).

It is called "Last working change", not "verified fix": the call worked, but the diff is not proven to be the cause.

### Possibly outdated
If a new *drift-signalling* error hits operation X (D114), every other note on X keeps its line but is marked
**(possibly outdated)**. At the next success on X (any agent), each item is re-checked against the successful
arguments; items that no longer hold are dropped. A plain logic error (wrong id) never erases a correct lesson.

### Aliases for moved operations (D115)
A 410 body says `"Use 'find_products'"`. EEM records `find_products -> search_products` as an alias it **observed**
(it never reads the suite's ground truth, second opinion M2), so a later success of `find_products` closes the note
on `search_products` and records the move.

### Shared store, per-writer triggers (D123)
In RQ3 four agents share one store. Each (agent, task) that wrote to a note keeps its own trigger arguments, so a
merge by agent 2 does not lose agent 1's pending outcome.

## 6. What a note looks like in the prompt

Illustration from the scripted policy (dev stream 1000, `C2`), after the outcome update:

```text
Notes from earlier API errors:
- add_comment (missing_field): expected body: missing; text: not allowed; sent ticket_id: string, text: string,
  public: boolean. Fix: Use the parameter names and types that add_comment expects now.
  Last working change: 'text' is now 'body' (string)

Task: ...
```

(One note is one line in the real prompt; it is wrapped here for reading. The scripted policy writes a generic fix
sentence; the real Qwen reflections are specific to the error.)

## 7. The memory variants (conditions)

All share one interface (`Memory`: `retrieve`, `render`, `on_error`, `on_success`), created by
`make_memory(condition, ...)`:

| Condition | Class | What differs from C2 |
|-----------|-------|----------------------|
| C0 ReAct, R oracle docs | `Memory` | no memory at all |
| C1 Reflection RAG | `ReflectionList` | reflections from the raw error, no k_t, no merge, no links, no outcome line |
| F FIFO | `FifoReflections` | the last k reflections, no retrieval |
| **C2 EEM** | `EEMStore` | the method |
| C3 flat | `EEMStore(links=False)` | no links: plain top-k |
| AN all notes | `EEMStore(all_notes=True)` | every note shown, no retrieval |
| A1 raw | `EEMStore(mode="a1", outcome=False)` | stores scrubbed raw error text, no reflection |
| A2 template | `EEMStore(mode="a2")` | "Fix the arguments of X as stated above." instead of an LLM reflection |
| C2-OU | `EEMStore(outcome=False)` | no outcome update (Section III r7 as originally written) |
| DR doc refresh (follow-up) | `Memory` + `REFRESH_*` in `agent/loop.py` | no memory; after a non-transient error on an operation, the observation also shows that operation's *current* documentation |
| DRC charged lookup (follow-up 2) | `Memory` + `LOOKUP_*` in `agent/loop.py` | no memory; after the first non-transient error on an operation in a task, the next step is an automatic `get_api_docs` call (one step, one API call, no LLM call) shown in the history like the agent's own lookup |

C2 - C1 measures EEM's structure **and** outcome update together; C2-OU separates the outcome update.

DR was added after the simulated conference reviews (`docs/rq1_followup_design.md`, notebook 07): if an agent simply sees
the current schema whenever a call fails, does it beat EEM? It costs no step and no LLM call, so it is an upper-ish
baseline for "refresh the docs" strategies; C0-C3 are unchanged (a stored C0 unit is replayed before the DR runs).

DRC (`docs/rq1_followup2_design.md`, notebook 08) answers the reviewers' objection that DR's refresh was free. The
lookup now costs a step and an API call, fires only once per operation per task, and appears in the history as an
assistant turn `{"thought": "[automatic] documentation lookup after the error", "action": "get_api_docs", ...}`. The
"pending" variable in `run_task` makes the lookup take the *next* step of the loop, so it uses the budget like any
step; if the error happened on the last step, there is no lookup. Before the DRC runs, notebook 08 replays all 14
stored C0 and all 14 stored DR units, and `tests/test_rq1_followup2_drc.py` compares C0-C3, R and DR with the code
the DR units ran at.

## 8. Self-check

1. Why is the outcome line not part of the embedding `z`? (Retrieval stays unchanged by outcomes; design section 6.)
2. Give an example where recording a value would leak task data.
3. Why does `merge` keep the old items instead of deleting them?
4. With k = 5 and k_s = 3, how many notes can come from links at most? (2, then fill from the ranking.)

DR and DRC results: chapter 10 sections 6.2-6.3 (DR 96 vs C0 60 of 280; DRC 73, not significant).

How did the notes do in the real test? Chapter 10 section 3: at an outcome update C2's notes named the true change
in 100% of cases; before any outcome line existed, the LLM's reflection line alone named it in 10%.

Next: [06. Agent loop and API suite](06-agent-and-suite.md).
