# Second opinion: S3.5 dev-data checks (f33b546)

I reviewed `f33b546`; `58d718d` only adds the review prompt. I also used the 10 S3.4 pilot payloads the user
shared (`s34-B-r1`, C0 and C2, seeds 1002-1006).

**Verdict:** no High, 1 Medium, 3 Low, plus some nits. The Medium (M1) is a decision for the user, and it has to be
made before the analysis is frozen. Once M1 is decided and the Lows are applied, Part 2 can start.

## What I checked

- **Tests:** 142 pass.
- **Last round's fixes hold:**
  - every negation case I reported is now rejected ("Do not send query as a list", "query cannot be a list",
    "query isn’t a list", "tags (not query) must be a list");
  - "`query`: list", "**query**: array of strings" and "Query must be a list" now match;
  - inputs of 20,000+ characters take at most 9 ms.
- **Last round's test gaps are closed:** all 8 mutants I re-ran are now killed (loose rates, `rejected` and
  `mean_difference` in the hash, the tolerance, D208's boundaries, the comma rule).
- **Reproduction:** re-running `tools/s35_dev_check.py` on the shared payloads gives output identical to
  `docs/evidence/s35_dev_check_2026-11-28.json`.
- **Payload identity:** every payload's recomputed hash equals its stored `payload_sha256`, and each stored value
  equals S3.4's freeze record (`s34_chain_2026-11-27.json`, `/freeze/payload_sha256`). These are the accepted
  payloads.
- **Hand check of seed 1003,** computed from the raw JSON without the analysis modules:

| What | By hand | Dev check |
|---|---|---|
| Solved, C0 / C2 | 7 / 8, so the success difference is 0.05 | 0.05 |
| API-call difference over the 5 jointly solved tasks | −0.6 | −0.6 |
| LLM calls per solved task, C2 | 293 / 8 = 36.625 | 36.625 |
| Prompt tokens per solved task, C2 | 326,439 / 8 = 40,804.9 | 40,804.9 |
| Retrieval recall | 87 of 134 calls | 0.649 |
| Note events before / after the update | 75 / 18 | 75 / 18 |

  The 75 before-update events equal the unit's 75 drift-error steps. I read all 75 by eye, and the code's verdicts
  follow its definition.

## Answers

**Q1. Yes, the numbers are internally consistent.**
- **Solved tasks:** 38 for C0 and 28 for C2, the same as S3.4.
- **LLM calls:** LLM calls per solved task × solved gives 964 and 1,658, which is S3.4's 9.64 and 16.58 per task.
- **API calls:**
  - S3.4's API calls (9.15 and 9.27 per task) include documentation reads (`loop.py:152`); the drifted-call share
    (809 and 906 calls) excludes them.
  - That implies 106 and 21 documentation reads, and the payloads confirm 106 for C0.
- **p-values:**
  - the per-stream success differences add up to −10 tasks, and the NI values are d + 1/20;
  - exact enumeration gives the same p-values: 31/32, 7/8 and 1/4.
- **Note events:** over all C2 units, the 464 before-update events equal C2's 464 drift errors. Each drift error
  produced exactly one create or merge event.
- **Exposure counts:** counts by drift type are higher than by style (243 vs 193), because an operation with two drift
  pairs counts under each type, as documented.
- **C0's first-call success of 0 of 193 is real behaviour:**
  - 60 of those first calls came after a documentation read, but none of the reads was for the same operation;
  - documentation describes the documented (pre-drift) schema anyway.

**Q2. Yes, freeze D209.** The pilot does test the loose rule on real free text: every C2 note carries the LLM's own
instruction line.
- **On the LLM's line alone, the 29 type-drift rows give:**
  - strict 0 and loose 7;
  - all 7 loose matches are correct ("items[].qty is a string");
  - the 22 non-matches are also correct. They give the wrong type ("public is a boolean"), name another field
    ("ticket_id is an integer"), or are vague ("Correct the parameter types").
- **Across every drift note,** the loose rule adds 6 matches over strict on the LLM's line (3 distinct sentences),
  all correct.
- **Suggestion:** report these line-only counts in the dev-check output and in section 9.3, rather than adding a
  synthetic check. Then delete the 9.3 "Limit" bullet that says the loose rule is untried on free text.

**Q3. The stand-ins mislead nothing in this output.**
- `cell` is computed from `condition`, so the copies stay consistent.
- No C1 or C3 key appears in the evidence file.
- If a real unit is missing, its stand-in is missing too, so the complete-stream rule is mirrored, not bypassed.
- See L3 for the one guard to add.

**Q4.** Decide M1, and apply L1–L3.

## Medium

**M1. Note correctness mostly measures text the LLM didn't write, and "before the outcome update" mixes two groups**
(`mechanism.py:127-140`, `:214`).

- **What `note_text` joins.** Besides the LLM's instruction line, it includes two parts the LLM didn't write:
  - the expected value parsed from the API's error message;
  - the "Last working change" line, which is the difference between the agent's failing call and its working call.
- **Why the before-update group mixes two things.** A merge keeps the items from earlier closes
  (`memory.py:324`). So a merge snapshot can already carry an earlier outcome line.
- **The split on all five C2 units:**

| Notes | Whole note | LLM's line only (strict / loose) |
|---|---|---|
| Before update, no outcome line yet (368) | **0.11** | 0.05 / 0.06 |
| Before update, already carrying an outcome line (96) | 1.00 | 0.31 / 0.32 |
| After update (69) | 1.00 | 0.46 / 0.49 |
| Final notes (41) | 0.73 | 0.34 / 0.37 |

- **What this means for the reported numbers:**
  - 96 of the 138 "correct" before-update events get their credit from an earlier update.
  - The rate before any outcome information is 0.11, so "0.30 before, 1.00 after" in section 9.3 overstates what
    the outcome update does.
  - The 1.00 after the update is close to automatic: a note is closed only after a working call, and the recorded
    change is that call's difference.
- **Self-contradicting notes count as correct.**
  - In 1003-C2, 7 of the 10 `add_comment:type` snapshots count as naming the truth while the LLM's line says
    "public (boolean)" or "public is a boolean".
  - The parsed error says `public: integer`.
- **C1/F vs C2.** C1 and F are scored on their reflection only (spec lines 273-274), so comparing their note
  correctness with C2's isn't like-for-like.
- **Fix (cheap, but it must go in before the freeze):**
  1. Split `before_update` into "no outcome line yet" and "carries an earlier outcome line" (the snapshot's `line`
     is non-empty).
  2. At each stage, add the strict and loose rates on the LLM's line alone (the reflection field) for EEM notes.
  3. Optionally, count contradictions: the LLM's line names the truth's field with a different type.
  4. In Chapter IV, describe the whole-note rate as "the note as shown names the truth", and the line-only rate as
     the LLM's own.

  If the user keeps only the whole-note rate, Chapter IV must say that it mostly measures the error parser and the
  outcome difference.

## Low

**L1. Put the payload-identity check into the tool.**
- I confirmed it by hand (see "What I checked"), but `s35_dev_check.py` only checks `spec_sha256`.
- `spec_sha256` proves the stream was rebuilt correctly, not that the file is the one S3.4 accepted.
- Fix: in the tool, check each payload's recomputed `payload_sha` against S3.4's freeze record, and record the
  result in the evidence file.

**L2. Wording in section 9.3.**
- Report the M1 split instead of "0.30 before the outcome update, 1.00 after".
- Say that the 1.00 records the working change.
- Say that "recheck" events (a later success pruning a note marked as possibly outdated) count in no stage. Seed 1003
  has 13 of them. This matches the spec, where "its outcome update" means the close.

**L3. Guard the stand-ins.**
- They must never reach `report.primary` or `full_T`: there, C1 = C0 gives zero differences that look like results.
- Fix: assert in the tool that no output key names C1 or C3.

## Nits (matcher, optional; none occurred in the pilot)

- "list-of-strings" and "array-of-strings" don't match, because the type word can't be followed by a hyphen.
- A non-breaking space between words breaks the match.
- "No: query is a list" matches, because the colon starts a new sub-clause.
- "without" isn't treated as a negation.

## Before the freeze

1. The user decides M1. My recommendation is all three additions.
2. Apply L1–L3 and rerun the dev check.
3. Update section 9.3 with the new numbers.
4. Then freeze the analysis and start Part 2 (the test chain and notebook 06).
