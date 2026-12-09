# Appendices (draft r1)

<!-- Draft for the user's review. Each appendix is referred to from Chapter III or IV. Sources are named in each. -->

## Appendix A. RQ2 Scenario Redesign (Disclosure)

The RQ2 scenarios reported in Section IV-A2 are the second version (v2). A first version (v1) was never run as an
experiment, but its calibration on development seeds (432 simulated runs) showed that a fixed window of 8, the
controller's start value, beat ACC almost everywhere. An independent review of v1 found why:

- every v1 regime had a throughput-optimal fixed window of about 8, so a single fixed window was optimal in all of
  them, and no regime required adaptation;
- the SLO constraint was averaged over all cells, which hid about 10% violation in the loaded cells;
- the smallest agent count (4) and a closed-loop burst did not discriminate between methods;
- events at absolute times diluted unequally across agent counts;
- the token-bucket grid was coarse, and normalisation used a method that could itself be infeasible.

The scenarios were redesigned after seeing this. To keep the comparison fair, v2 (a) stated the expected direction
of every comparison in advance, (b) compares ACC with the best fixed window of each scenario, where ACC was expected
to lose in two scenarios, and (c) repeats the selection leaving one scenario out. Appendix B gives the v2 calibration
that the expectations were derived from. (The design document and the calibration data are in the repository.)

## Appendix B. RQ2 v2 Calibration (Development Seeds; Not Results)

Calibration of the v2 scenarios with a scratch prototype on development seeds 0–1, before the RQ2 code was frozen.
These numbers informed the design and the expected directions; they are not results, and the prototype differs from
the frozen code in its accounting (completed calls only). Entries: goodput (calls/s) / SLO violation rate; ACC with
$\alpha = 0.75$, $\beta = 0.5$, $\epsilon = 0.05$, $n_c = 32$, $\kappa = 0.8$.

*Table B1. v2 calibration (development seeds 0–1).*

| scenario | M | W2 | W4 | W8 | W16 | W24 | W32 | W48 | W64 | W96 | ACC ($\kappa = 0.8$) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| CAP-steady | 8 | 10 / 0.00 | 19 / 0.00 | 15 / 0.33 | 15 / 0.33 | 15 / 0.33 | 15 / 0.33 | 15 / 0.33 | 15 / 0.33 | 15 / 0.33 | 17.6 / 0.020 |
| CAP-steady | 32 | 10 / 0.00 | 19 / 0.00 | 15 / 0.67 | 15 / 0.61 | 15 / 0.61 | 15 / 0.61 | 15 / 0.61 | 15 / 0.61 | 15 / 0.61 | 16.6 / 0.028 |
| CAP-steady | 96 | 10 / 0.00 | 19 / 0.00 | 15 / 0.67 | 15 / 0.64 | 15 / 0.64 | 15 / 0.64 | 15 / 0.64 | 15 / 0.64 | 15 / 0.64 | 15.6 / 0.034 |
| RATE-steady | 8 | 10 / 0.00 | 19 / 0.00 | 26 / 0.00 | 26 / 0.00 | 26 / 0.00 | 26 / 0.00 | 26 / 0.00 | 26 / 0.00 | 26 / 0.00 | 25.9 / 0.001 |
| RATE-steady | 32 | 10 / 0.00 | 19 / 0.00 | 38 / 0.00 | 77 / 0.00 | 100 / 0.00 | 100 / 0.00 | 100 / 0.00 | 100 / 0.00 | 100 / 0.00 | 97.6 / 0.001 |
| RATE-steady | 96 | 10 / 0.00 | 19 / 0.00 | 39 / 0.00 | 77 / 0.00 | 100 / 0.00 | 100 / 0.00 | 100 / 0.00 | 100 / 0.00 | 100 / 0.00 | 95.8 / 0.001 |
| CAP-drop | 8 | 10 / 0.00 | 19 / 0.00 | 26 / 0.00 | 26 / 0.00 | 26 / 0.00 | 26 / 0.00 | 26 / 0.00 | 26 / 0.00 | 26 / 0.00 | 25.9 / 0.001 |
| CAP-drop | 32 | 10 / 0.00 | 19 / 0.00 | 38 / 0.00 | 61 / 0.11 | 78 / 0.08 | 78 / 0.08 | 78 / 0.08 | 78 / 0.08 | 78 / 0.08 | 74.3 / 0.008 |
| CAP-drop | 96 | 10 / 0.00 | 19 / 0.00 | 39 / 0.00 | 61 / 0.11 | 87 / 0.08 | 79 / 0.13 | 70 / 0.65 | 72 / 0.63 | 72 / 0.63 | 78.4 / 0.008 |
| CAP-burst | 8 | 10 / 0.00 | 19 / 0.00 | 30 / 0.00 | 36 / 0.00 | 39 / 0.00 | 39 / 0.01 | 38 / 0.16 | 38 / 0.14 | 38 / 0.14 | 36.6 / 0.006 |
| CAP-burst | 32 | 10 / 0.00 | 19 / 0.00 | 39 / 0.00 | 77 / 0.00 | 105 / 0.00 | 102 / 0.01 | 100 / 0.11 | 101 / 0.10 | 101 / 0.10 | 83.9 / 0.007 |
| CAP-burst | 96 | 10 / 0.00 | 19 / 0.00 | 39 / 0.00 | 77 / 0.00 | 116 / 0.00 | 103 / 0.05 | 90 / 0.66 | 92 / 0.64 | 92 / 0.64 | 106.1 / 0.007 |

The windows $W = 12$ and $W = 20$ were added to the grid after this table, because the grid had
nothing between 16 and 24: in a calibration run of RATE-steady at $M = 96$ (seed 0), $W = 20$ reached 97.0 calls/s with
no 429 responses, against 96.4 for ACC. The RATE-steady expectation ("far fewer 429s for ACC") had been written when
the best calibrated windows were 24–32, which had 51% 429 responses, and was not revised (Section IV-A2, Disclosure).

## Appendix C. Selection Before the RQ1/RQ3 Test Phase

The selection chain ran on development streams before the RQ1/RQ3 test-phase freeze. Before the EEM sweep it was
re-pinned (6ad55ac → 9042d06) because the GPU backend, numpy and the Python minor version had changed; the re-pin was
accepted as a freeze addendum, 36 finished units were adopted by replay, and the six sweep units on stream 1010,
which had not finished, were re-run.

- *Documentation-tool wording:* three wordings of the `get_api_docs` instruction were run with C0 on development
  streams 1000–1001 (40 tasks each); W1 solved 15, W2 4 and W3 14, and W1 was kept (highest C0 success).
- *Pilot:* on development streams 1002–1006 (100 tasks each), C0 solved 38 and C2 (default EEM parameters) 28. No
  pre-registered switch fired (grammar-fallback and truncation rates below their thresholds).
- *RQ3 wiring check:* one run each of two RQ3 cells (C2 with ACC, C0 without a window) on development seed 5001;
  both finished and passed verification.
- *EEM selection sweep:* Table XI (Section IV-E).

(The chain record is in the repository.)

## Appendix D. EEM Implementation Details

The rules below complete Section III-B; every item was checked against the frozen code.

### Outcome line: exact rules (`apisuite/leakcheck.py: last_working_items`)

- Arguments are compared along JSON paths; arrays of objects by item key path (`items[].qty`). Item values are used
  only for their types, or as an added key's value when the array has exactly one item.
- **Schema-change case** (the successful call omits a documented required key): the documented required keys that
  the failed call sent and the successful call dropped are recorded as removed; keys absent from the documented
  schema that appeared are recorded as added with their JSON type; exactly one removed and one added key form a
  rename. Undocumented keys that an earlier outcome line on the same operation introduced, and that the successful
  call dropped, are recorded as removed by name.
- **Otherwise:** keys absent from the documented schema that appeared are recorded as added with their JSON type, and
  with their value only if the value is a scalar, the key occurs once and is not identifier-like (`id`, `*_id`), and
  the value does not occur among the failed call's argument values. An undocumented key that the error named and
  whose value changed is recorded with its new value under the same conditions.
- **Documented keys:** a type item only when the successful value does not match the documented type (and the type
  differs from the failed call's); an enumeration remap old -> new only when the failed call used a documented value
  and the successful call one that is not documented and does not occur among the failed call's argument values.
  The remap has no identifier check (no enumeration key in our suite is identifier-like). Documented booleans never
  get a value item.
- A comparison with no item adds nothing; new items are added to the note's existing items without duplicates,
  across writers.
- **Moved operations** (route not found 404, operation removed 410): a success of an identifier that some agent
  learned for the operation (410 pointer or documentation response, alias chains followed) closes the note and
  records `use operation '<id>'` plus the argument comparison against the documented schema of the original
  operation; a success of the old identifier closes it without adding anything. A note whose operation has no
  documented schema closes without a line.

### Possibly outdated and re-check (`agent/memory.py`, `leakcheck.item_holds`)

- Errors that mark: every Error_Type except resource not found, business rule and unknown (`DRIFT_SIGNAL`).
- The note with the error's key is created or merged; a merged note's own kept items are always marked (whatever
  its error type).
- Re-check per item at the next success of the operation by any agent: rename (new key present with its type, old
  key absent); removed (key absent); added (key present with its type and, if recorded, value); type (key present
  with that type); value (key present with that value); remap (key present and not the old value); moved (that id was
  called). Failing items are removed; an empty line disappears; the mark is cleared.

### Retrieval and rendering

- Ties in every ranking are broken by note id (creation order; a merged note keeps its id).
- The query's observation part is the first 200 characters of the last observation's API text, without the appended
  note.
- Note line: at most 120 tokens including the `- ` prefix; k_t at most 30, the outcome line at most 40 including
  its "Last working change: " label and the "(possibly outdated)" mark (oldest items cut first, with a `...; `
  marker; remaps of one key are grouped into one item), the reflection the rest and at most 60. Format:
  `- <API_Name> (<Error_Type>): expected <...>; sent <...>. Fix: <reflection>. Last working change: <...>
  (possibly outdated)`.

### Scrub (`agent/scrub.py`)

- Known values: the task's setup entities and parameters, the scalar values of its call arguments and successful
  responses (not documentation responses), with normalised forms (thousand separators, the number part of ids, name
  tokens of 4+ characters, e-mail local parts).
- Not scrubbed: numbers below 100 (not identifying in our suite, where prices start at 15,000; quantities are task
  parameters below 100 and are neither scrubbed nor audited),
  strings shorter than three characters, schema vocabulary (documented enumeration values, booleans, operation names,
  the suite's response status words) and schema vocabulary the agent observed (error context, documentation).
- k_t's fields are scrubbed as well (the agent chooses operation and key names).
- The scrub audit (`llm/audit.py`) searches every version of every note (k_t, reflection, outcome line; merged and
  overwritten versions included) and the steps' k_t for the stream's entity values verbatim: ids, e-mails, names,
  product names, ticket subjects, free-text parameters, and setup amounts of at least 1,000. Normalised forms,
  values that appear only in responses, and numbers below 1,000 are not searched.

### Timing in the shared store

The prompt is built when a generation starts; a new or merged note becomes visible after its reflection's LLM time
has elapsed (virtual time), or when the error arrives if the reflection is skipped (it would overflow the context);
the outcome update and the re-check run when the successful response arrives.

### Other values

Observation lengths (400 characters for an error, status code included in the cut text; 1,500 for a success body;
documentation responses in full); reflection: the LLM is asked for one instruction of at most 40 words (not enforced)
and generates at most 60 tokens; the context limit (the prompt plus the action's 320 tokens and a margin of 4 must
fit 8,192 tokens, else the task ends as a context overflow); EEM parameters from the
selection ($k = 5$, $k_s = 3$, $\theta_{\text{link}} = 0.65$); MaxSteps = minimal calls + 1 + 6.

### The example note in III-B

From the development pilot (EEM, development stream 1002, the note for `find_customer`): created in task 1,
merged 49 times (later reflections replaced earlier ones), closed in task 19 at step 5 after the error at step 3,
with the rename `email` -> `email_address`. The line shown is the note's final state, rendered in the store's format.
It also shows the limits the paper states: the reflection is vague, and the
first reflection of this note ("Use the <email>'s ID instead of email to find the <email>.") contains placeholders
in odd places.

## Appendix E. Test-Phase Record

The RQ1/RQ3 test phase ran as one automatic chain (its final record is in the repository).

| Step | Content | Units |
|---|---|---|
| P | plan: 8 blocks, 11 tiers, freeze hash recorded | – |
| T, blocks 1–5 | RQ1 and RQ3 primary units, C2-OU | 14, 14, 13, 12, 12 |
| Z, U | re-pin (6fafd2d → 65ba21e) adding the descriptive-phase steps; accepted as a freeze addendum | 65 adopted by replay, 0 re-run |
| T, blocks 6–8 | remaining primary units | 12, 12, 12 |
| H, W | budget check before the primary analysis; descriptive phase confirmed | – |
| AP | primary analysis: 101 units, 0 failed; primary hash recorded | – |
| S, tiers 1–11 | descriptive units | 15, 6, 5, 12, 8, 4, 4, 4, 2, 5, 5 |
| G | end: 70 descriptive units exported | – |

All 19 runtimes passed their canary check; no unit failed, none was left unverified, and no audit check fired. The
GPU-hours since the start of the benchmark were 54.9, of which about 43.5 in the test phase.
