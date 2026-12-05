# Section III patch r8 (2026-12-05)

_Applied to `docs/section3_revised.md`; the Word file `docs/Section_III_Methodology_revised.docx` is rebuilt with
`python tools/build_section3_docx.py`. This patch brings Section III in line with the Stage 3 code that is now frozen
(S3.2a-S3.4; the S3.5 test phase runs on it). It is the "Section III patch r8" planned in `docs/stage3_design.md`
(S12) and collected since then in HANDOFF (D41, D98, D113, D123) and in `docs/section2_patch.md` r4. Values and
implementation details stay out of Section III; they go to Section IV (listed in the authors' notes)._

Each item names what changed, why, and its source. The exact new text is in `docs/section3_revised.md` (see `git diff`
of this commit).

| # | Where | Change | Source |
|---|---|---|---|
| P17 | III-A, step | A step is one action generation and **at most** one API call. An unparsable generation is regenerated once under the action grammar; if that fails, the step ends with an invalid-format observation and no API call (it still counts). Reflections are extra LLM calls, not steps. | design S12 ("a format-invalid generation also counts as a step"); S3.2a spec 2 |
| P18 | III-A, success | Success requires the agent to end with `Finish` **and** every sub-goal to be verified on the final state. MaxSteps is fixed per task a priori (minimal steps + a constant slack). | D93; design (MaxSteps) |
| P19 | III-B, trigger/observation | The agent always sees the raw error (status + truncated body); EEM appends its note, never replaces the error. Errors of the documentation lookup tool create no reflection. | design S12 ("the observation keeps the raw error and adds the note text"); D88 |
| P20 | III-B, parsing | $k_t$ comes from a deterministic rule-based parser (no LLM call); API_Name is the id the agent called; the Error_Type taxonomy is listed; Schema_Received holds keys and JSON types, not values. | S3.2a spec 6.1 |
| P21 | III-B, reflection | The reflection is one imperative fix instruction given the task instruction, the failed action and arguments, and $k_t$ ($x_t$ added to the signature); task values are replaced by typed placeholders before storage (scrub). | S3.2a spec 6.2; D92, D103 |
| P22 | III-B, store | The note carries the outcome line $\ell$ and per-writer trigger arguments. Merge replaces the reflection, $k_t$ and $z$ but keeps the outcome items marked possibly outdated and reopens the note. Links are undirected and recomputed on merge. | D113, D123 |
| P23 | III-B, retrieval | The query's state part is the task instruction + the last action's name and argument keys + the start of the last observation (no appended note); retrieval fills up to $k$ by similarity when seeds and neighbours give fewer; ties by note age; notes are shown as bounded plain-text lines. | D98, D105, D112 |
| P24 | III-B, new step 4 | **Outcome update:** a success by the note's writer in the same task closes its part and records a deterministic "Last working change" line (schema-level items only; never identifier values or renamed values; the new id for a moved operation); possibly-outdated marking on a new drift-capable error and item-by-item re-check at the next success by any agent; timing in the shared store. | design S12 + section 6 (H1(a)); D41, D102, D113, D114, D115, D123 |
| P25 | III-C, first sentence | "extending adaptive transaction management paradigms [18], [28]" overstated the link to ATCC; now "applying AIMD concurrency control against a latency (or queueing-delay) target, as used for agents' LLM calls [20] and in server overload control [37], to the agents' tool calls" ("or queueing-delay" added after the review: Breakwater's target is a queueing delay). | `docs/section2_patch.md` r4 ("Elsewhere") |
| P26 | III-C, controller target | Adds "Breakwater [37] likewise sets its delay target below the SLO" to the kappa paragraph. | `docs/section2_patch.md` r4 |
| P27 | Algorithm 1 | Memory parameters in the input; the format fallback and the invalid-format step (line 5); success needs the checker (line 6); `OutcomeUpdate` after a success (line 9); the deterministic parser, the scrub and the merge/link/mark store (lines 12-14); the observation appends the note after the raw error (line 15). The note under the algorithm says which success closes and which re-checks. | design S12; S3.2a spec 2, 6 |
| P28 | Authors' notes | EEM parameters chosen on development data (S3.4: $k=5$, $k_s=3$, $\theta_{\text{link}}=0.65$); MaxSteps fixed a priori; the implementation details that Section IV must give. [20] and [37] come from the Section II patch. | S3.4 result (HANDOFF 2026-11-27) |

**Not changed:** the objective $J$, the ACC window, signals, update rule, retry policy and Algorithm 2 (RQ2 is done
and they match its code); the trigger's status lists; the shared store.

**Dependency:** P25 and P26 cite [20] (HiveMind, already in the paper's reference list) and [37] (Breakwater, added
by the Section II patch r4). If that patch changes, these two sentences follow it.

## Fresh-context review of r8 (2026-12-05): 2 High, 4 Medium, 11 Low; all applied

Checked against the frozen code (`memory.py`, `loop.py`, `parser.py`, `scrub.py`, `prompts.py`, `leakcheck.py`):

- **H1:** the outcome-line rules followed the design text, not `leakcheck.last_working_items`. They are rewritten
  from the code:
  - the schema-change case (a documented required key is omitted): removed, added or rename, plus dropped keys that
    an earlier line introduced;
  - the other case: added keys with their type; the value of an added or error-named key only if it is a scalar,
    not identifier-like and not among the failed call's values;
  - documented keys: a type change; an enumeration remap old -> new.

  Documented booleans get no value item, and enumeration values appear only as a remap.
- **H2:** Schema_Received is not always value-free. For an enumeration error, a sent value that is documented or
  listed by the error is kept (D99); a moved or unknown operation gives the called id.
- **M1:** Algorithm 1 had no path for an error of the documentation tool. Lines 16-17 now add the observation and no
  note.
- **M2:** the taxonomy has 14 types. Enumeration and literal errors are separate types, so they give separate notes.
- **M3:** the scrub claim was stronger than the code. It catches known values only, including normalised forms, and
  keeps counts below 100; values the LLM paraphrases are not caught. The audit of stored reflections goes to
  Section IV.
- **M4:** the re-check can also remove an item when a successful call does not send its key. This is now stated.
- **Lows:**
  - the drift-signal types are named; "created or merged"; a merged note's own kept items are marked too;
  - moved operations: route-not-found (404) or operation-removed (410), with the argument comparison, and a success
    of the old id closes the note without a line;
  - items are added to the line without duplicates; ties are broken by note id;
  - "short imperative instruction"; a reflection is skipped when it would not fit the context;
  - Schema_Expected for resource and business-rule errors;
  - $\mathcal{A}_t \subseteq \mathcal{A}$; the checker runs on the final state;
  - per-writer closing in the note under Algorithm 1;
  - [20] is not new (only [37] is);
  - "S3.4 EEM selection" (not the pilot); documentation responses are shown in full; the full note budget and the
    context limit are in the authors' notes;
  - "latency (or queueing-delay) target".

## The user's second opinion on r8 (2026-12-05, commit 4330d8c): 0 High, 3 Medium, 7 Low; applied

Every claim was checked against the code first (all held). User decisions: move the fine print of step 4 out of
III-B (into `docs/section4_eem_details.md`, for Section IV or an appendix); add a real note line from the dev runs
(taken from the S3.4 dev pilot already uploaded for the S3.5 dry run: unit `s34-B-r1-rq1-s1002-C2`, note 2).

- **M1:** a type item is recorded only when the successful value does not match the documented type. III-B now
  states the rule once ("only differences that the documented schema does not already explain are recorded") and
  lists the item kinds under it.
- **M2:** the leak claims were too strong. "Identifier" means keys named `id`/`*_id` only; outcome lines are not
  scrubbed and are safe only because the server rejects unknown keys and allows only schema-defined values for a new
  field (our validator; stated, with the consequence if it did not hold); the trigger arguments are used only for
  the comparison (never shown, not embedded); the audit covers k_t, reflections and outcome lines.
- **M3:** the parser is written for our suite's error formats; unrecognised formats give "unknown"; same authors as
  the formats = a threat to validity; the business-rule message is value-free in our suite; k_t is scrubbed too.
- **Lows:** the error is the server's own, truncated (not "never hidden"); the value conditions moved out with the
  fine print; the re-check sentence now speaks of the re-check only; scrub exceptions moved out (numbers below 100,
  short strings, operation names, status words); $\theta_t$ for the generation at step $t$; a step can contain two
  generations; the context-overflow exit (III-A and Algorithm 1 line 5); the possibly-outdated mark is shown to the
  agents.
- **Algorithm 1:** prompt construction split (lines 4-5, context overflow); line 11 comment (this operation; docs
  responses record learned identifiers); line 14 scrubs k_t; line 15 notes a missing reflection; the text's line
  reference updated (line 11).
- **References:** [20] HiveMind is an arXiv preprint (arXiv:2604.17111, 18 Apr 2026; checked) - added to the
  required edits.
- Not changed: the reviewer found III-C fair to [20] and [37] and no result claim in Section III.

### Fresh-context check of that delta (0 High, 4 Medium, 11 Low; applied)

- **M1:** the item list missed the "value" item (a new value of an undocumented key the error named).
- **M2:** the enumeration item was the wrong way round; it is now "a documented enumeration value replaced by an
  undocumented one".
- **M3:** the value sentence was false for remaps, whose old value comes from the failed call. It now reads: no value
  for renamed, removed or type-changed keys or for `id`/`*_id` keys; a new value only if absent from the failed
  call; the only old value recorded is a remap's documented enumeration value.
- **M4:** the audit is narrower than "leftover task values": it searches for the stream's entity values verbatim.
  `section4_eem_details.md` gives its exact coverage.
- **Lows:**
  - the validator sentence covers enumeration fields too;
  - "documented schema" replaces "documentation", since a correction that follows a documentation response *is*
    recorded;
  - Schema_Received for moved or unknown operations;
  - the context-overflow wording;
  - "a later call in the same task" replaces "the next call": the dev log shows the close two steps after the
    error;
  - in `section4_eem_details.md`: merge marking, item values, the remap condition, the note budget, the timing for a
    skipped reflection, and small wording fixes.

