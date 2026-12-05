# EEM details for Section IV (or an appendix)

_Draft, 2026-12-05. Section III-B r8 states the EEM method; after the user's second opinion on r8, the fine print
below was moved out of III-B ("move fine print out", user's decision). It goes into Section IV (setup) or an
appendix when those are written. Every item is checked against the frozen code; file references are for the authors._

## Outcome line: exact rules (`apisuite/leakcheck.py: last_working_items`)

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

## Possibly outdated and re-check (`agent/memory.py`, `leakcheck.item_holds`)

- Errors that mark: every Error_Type except resource not found, business rule and unknown (`DRIFT_SIGNAL`).
- The note with the error's key is created or merged; a merged note's own kept items are always marked (whatever
  its error type).
- Re-check per item at the next success of the operation by any agent: rename (new key present with its type, old
  key absent); removed (key absent); added (key present with its type and, if recorded, value); type (key present
  with that type); value (key present with that value); remap (key present and not the old value); moved (that id was
  called). Failing items are removed; an empty line disappears; the mark is cleared.

## Retrieval and rendering

- Ties in every ranking are broken by note id (creation order; a merged note keeps its id).
- The query's observation part is the first 200 characters of the last observation's API text, without the appended
  note.
- Note line: at most 120 tokens including the `- ` prefix; k_t at most 30, the outcome line at most 40 including
  its "Last working change: " label and the "(possibly outdated)" mark (oldest items cut first, with a `...; `
  marker; remaps of one key are grouped into one item), the reflection the rest and at most 60. Format:
  `- <API_Name> (<Error_Type>): expected <...>; sent <...>. Fix: <reflection>. Last working change: <...>
  (possibly outdated)`.

## Scrub (`agent/scrub.py`)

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

## Timing in the shared store

The prompt is built when a generation starts; a new or merged note becomes visible after its reflection's LLM time
has elapsed (virtual time), or when the error arrives if the reflection is skipped (it would overflow the context);
the outcome update and the re-check run when the successful response arrives.

## Other values

Observation lengths (400 characters for an error, status code included in the cut text; 1,500 for a success body;
documentation responses in full); reflection: the LLM is asked for one instruction of at most 40 words (not enforced)
and generates at most 60 tokens; the context limit (the prompt plus the action's 320 tokens and a margin of 4 must
fit 8,192 tokens, else the task ends as a context overflow); EEM parameters from the S3.4
selection ($k = 5$, $k_s = 3$, $\theta_{\text{link}} = 0.65$); MaxSteps = minimal calls + 1 + 6.

## The example note in III-B

From the S3.4 dev pilot (unit `s34-B-r1-rq1-s1002-C2`, note 2, `find_customer`, dev seed 1002): created in task 1,
merged 49 times (later reflections replaced earlier ones), closed in task 19 at step 5 after the error at step 3,
with the rename `email` -> `email_address`. The line shown is the note's final state, rendered in the store's format
(verified by the fresh-context review). It also shows the limits the paper states: the reflection is vague, and the
first reflection of this note ("Use the <email>'s ID instead of email to find the <email>.") contains placeholders
in odd places.
