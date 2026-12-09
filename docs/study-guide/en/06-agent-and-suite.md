# 06. The agent loop, the API suite, the conditions and RQ3

> Level: advanced. Code: `stage3/agent/loop.py` (Algorithm 1), `stage3/agent/prompts.py`, `stage3/agent/scripted.py`,
> `stage3/apisuite/*` (S3.1), `stage3/rq3.py` (S3.2b). Specs: `docs/s31_spec.md`, `docs/s32_spec.md`,
> `docs/s32b_spec.md`.

## 1. The synthetic API suite (S3.1)

Why not a public benchmark? StableToolBench needs a GPT-4 judge/simulator (not free) and nothing published gives
controllable schema drift **and** 429/503 ground truth (decisions D1, D40). So the project built its own shop API,
pure Python, CPU-testable.

**16 operations** in three domains (`apisuite/ops.py`):

| Domain | Operations |
|--------|------------|
| customers / orders / payments | `find_customer`, `get_cart`, `create_order`, `get_order`, `pay_order`, `refund_payment`, `cancel_order` |
| inventory / shipping | `search_products`, `check_stock`, `reserve_stock`, `create_shipment`, `track_shipment` |
| support tickets | `create_ticket`, `update_ticket`, `add_comment`, `list_tickets` |

Plus two tools: `get_api_docs(operation)` (returns the **current** schema; one API call like any other) and
`finish(summary)`.

Docs are plain text (`apisuite/docs.py`), for example:

```text
create_order - Create an order for a customer.
  customer_id      required  identifier
  items            required  array of objects:
    sku            required  identifier
    qty            required  integer
  shipping_method  required  enum: standard | express
  returns: order_id, total
```

**Request pipeline** (`apisuite/suite.py`, `ApiSuite.execute`):

```mermaid
flowchart TD
  C[call op_id, args] --> R{route exists?}
  R -- old id of a moved op --> M[404 or 410 'Use new_id'<br/>truth: drift]
  R -- unknown --> U[404<br/>truth: agent error]
  R -- ok --> V[strict validator, extra keys forbidden<br/>drift items first]
  V -- framework errors --> E422[422 or 400<br/>truth: drift or agent]
  V -- silently drifted aspect --> S200["200 {status: error}<br/>truth: silent_drift"]
  V -- valid --> B[canonicalise args to documented form<br/>business rules + execute]
  B --> OK[200 body] & B4[404 resource / 4xx business rule<br/>truth: agent]
```

Every response carries a ground-truth tag (`Truth`): `ok`, `drift`, `silent_drift` or `agent`. EEM **never reads**
it; only the analysis does.

- **Strict validator** (`schema.py`): imitates pydantic v2 error items (`type`, `loc`, `msg`) without echoing input,
  so error bodies never carry entity values (D72).
- **Two error styles** per (stream, operation), half and half: *informative* (FastAPI-style 422 naming the field)
  or *terse* (`400 Bad Request`). Results are reported per style.
- **Idempotency** (D68): a retried call with the same `(agent, k)` gets the stored first response, so a gateway retry
  never double-charges.
- **World** (`world.py`): customers, products, orders, payments, shipments, tickets; every task has its own entities
  plus look-alike distractors (D67, D77, D78).

### Schema drift (`apisuite/drift.py`)

A **pair** = one concrete change of one operation. Types:

| Type | Example |
|------|---------|
| rename | `text` -> `body` (also inside arrays: `items[].qty`) |
| type | an integer field becomes a string |
| new_required | `confirm` (boolean) now required |
| enum | `card` -> `CARD` |
| moved | `search_products` -> `find_products` (404 terse, 410 with pointer informative) |
| silent | a rename/type/new_required/enum change reported as HTTP 200 + `{"status": "error"}` (never a move, D71) |

58 base pairs + 16 silent pairs are split into **disjoint dev and test pools** (D86), so test drift was never seen
during tuning. A stream drifts **8 of 16 operations, 2 of them twice** (10 pairs), applied before task 0; the agent's
docs stay **old**. `OpView` / `canonicalize` translate between the current and the documented schema, so business
logic never depends on drift.

### Templates, streams and the checker

- **31 task templates** (`templates.py`), each 2-6 calls with data dependencies (find customer -> cart -> order ->
  pay -> ship). `solve()` is the reference policy against the documented schema; the oracle translates it to the
  current schema, and its trace length is `min_calls` (D75).
- **Streams** (`streams.py`): 20 tasks; constructive placement so every drifted operation is exposed at least 3 times
  within the first 15 positions, the first within positions 0-6 (D70). Seed ranges: RQ1 dev 1000-1999, RQ1 test
  2000-2999, SP 3000-3099, RQ3 test 4000-4099, RQ3 dev 5000-5099.
- **Success** = the task called `finish` **and** every sub-goal holds in the final world state (`oracle.check`).
- **MaxSteps** = `min_calls + 1 (finish) + 6`, fixed a priori, not tuned.
- `oracle.py` also has `DocsOnlyAPI` (what a perfect agent reading docs could do) and `NaiveAPI` (documented form,
  drift visible): sanity bounds for the suite.

## 2. The agent loop (`loop.py`, Algorithm 1)

`Agent.run_task(inst)` for each step until MaxSteps:

1. **Retrieve** notes with query = state text + tool names; render them (empty for C0).
2. **Build messages** (`prompts.build_messages`): system = rules + docs + docs-tool wording; user = memory section +
   task; then the trajectory as alternating assistant/user turns.
3. **Context guard**: if prompt tokens + max_tokens + 4 > 8192, stop with reason `context_overflow`.
4. **Generate** the action (free decoding, `max_tokens = 320`), charge the modelled LLM time
   `t_llm = a + b_in x n_in + b_out x n_out` with `asyncio.sleep` (virtual time).
5. **Parse** (`feasibility.parse_action`): after stripping one surrounding code fence, the reply must be exactly
   one JSON object with keys `thought`, `action`, `args`. If not: **one** regeneration with the JSON-envelope grammar
   (D46). Still invalid -> observation `invalid action format` (a step, no API call).
6. `finish` -> stop. Otherwise dispatch through `DirectDispatcher` (RQ1) or `GatewayDispatcher` (RQ3).
7. Observation:
   - transient (retries exhausted): `TRANSIENT` notice, no note;
   - success: `Observation: 200 <json, cut at 1500 chars>`; `memory.on_success` (outcome update);
   - error: `Observation: <status> <body, cut at 400>`; `_on_error`: parse k_t, scrub, reflect, `memory.on_error`;
     the note text is **appended** to the observation (the raw error is never hidden).

Measured LLM-time constants on the T4 (D49): a = 0, b_in = 0.99 ms/token, b_out = 44.6 ms/token (free);
1.09 and 70.5 ms for a grammar call. Because time is modelled from token counts, a slow GPU never distorts API load,
and replays are deterministic.

**Docs-tool wording** (D94): four variants W1-W4 for the sentence about `get_api_docs`; the S3.4 pilot chose the one
that maximised **C0's** dev success (W1), so the baseline is as strong as possible.

### The scripted backend (`agent/scripted.py`)
A rule-based policy that plays the LLM on CPU: it replays the template's `solve` against the observations in the
prompt, with strategies `naive`, `docs`, `memory`, `prompt_docs`. It makes the whole pipeline testable without a GPU.
Its numbers are **plumbing checks, never evidence**.

## 3. The RQ1 conditions (single agent, no overload)

Primary comparisons: **C2 vs C0** and **C2 vs C1** (chapter 05 lists all arms). The primary phase (T) interleaves
blocks of 2 RQ1 streams (C0-C3, plus C2-OU on the first 5 streams) with 1 RQ3 seed (D63). The other descriptive arms
(F, AN, R, A1, A2, SP, RQ3 extras) run afterwards in tiers (phase S), ordered so that a budget overrun loses the least
important units first (reverse cut order). The **staleness probe (SP)**
renames an enum-valued field again at mid-stream (e.g. check_stock `warehouse` -> `depot` at the start, `depot` ->
`site` at the midpoint; SP renames enum fields only, D69) to see whether an outdated note hurts.

Test design (frozen): 14 RQ1 test streams (seeds 2000-2013) x 20 tasks; conditions in a seeded random order within
each stream.

## 4. RQ3: EEM and ACC together (`rq3.py`)

```mermaid
flowchart LR
  L["4 LLM agents<br/>5 tasks each, start after 20 s warm-up"] --> G
  B["32 scripted background agents<br/>(RQ2 CAP-steady M=32 load)"] --> G
  G["RQ2 Gateway<br/>window: ACC frozen / none (W=128) / W=4"] --> S["SemanticServer = MockServer<br/>+ S3.1 suite for LLM requests"]
```

- Primary cells: {C0, C2} x {no window, ACC} on 10 test seeds (4000-4009). C2 with fixed W = 4 is a descriptive cell
  run later in the S tiers (and the first to be cut if the budget is short). The EEM store is shared
  by the 4 LLM agents and reset per seed.
- `SemanticServer` first applies RQ2's capacity path (429/503/latency); only admitted LLM requests reach the API
  semantics. Semantic 4xx return after 0.02 s (D107).
- Background calls are load only (D110); infrastructure metrics are computed over background traffic (D117),
  LLM metrics over the LLM's capacity-path attempts (D122); S3.5 also reports RQ2 metrics for both kinds of traffic
  (D206).
- Run until every LLM agent finishes, capped at `T_max = 3600 s` virtual; unfinished tasks are failures.
- **Overload hides drift**: a call whose retries run out never reaches validation, so fewer drift errors (and notes)
  can appear without a window. Counted per cell.
- Manipulation check on RQ2 dev data (CAP-steady, M = 32): no window -> call success 0.854, overload rate 0.747;
  ACC -> 1.000. So ACC can change LLM task success.

## 5. Self-check

1. Why does `get_api_docs` count as an API call and a step?
2. What happens when the free reply is wrapped in a ```json fence?
3. Why is the LLM time *modelled* instead of measured?
4. Why do dev and test streams draw drift from disjoint pools?

RQ1 and RQ3 test results: [chapter 10](10-results.md).

Next: [07. Running the LLM reproducibly on a T4](07-llm-on-t4.md).
