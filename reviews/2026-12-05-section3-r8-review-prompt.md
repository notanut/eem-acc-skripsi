# Review request: Section III (Methodology) patch r8

Repository: https://github.com/notanut/eem-acc-skripsi, commit `4330d8c`.

Please review the paper text `docs/section3_revised.md`, now at patch r8. It is also built as
`docs/Section_III_Methodology_revised.docx`. The patch record is `docs/section3_patch_r8.md` (items P17-P28 and the
internal review). Look for wrong statements, claims stronger than the method guarantees, unclear wording, and
anything a reviewer of an IEEE paper would object to; style comes second.

## What r8 does

It brings Section III in line with the Stage 3 code that is now frozen (the S3.5 test phase runs on it):

- **III-A:**
  - a step is one action generation and at most one API call;
  - the format fallback: an unparsable generation is regenerated once under the action grammar; if that fails, it
    is a step without an API call;
  - success needs `Finish` plus the checker;
  - MaxSteps is fixed a priori.
- **III-B:**
  - the agent always sees the raw error, and EEM appends its note;
  - $k_t$ comes from a deterministic parser with a 14-type taxonomy;
  - the reflection is scrubbed of task values;
  - the note gains an outcome line and per-writer trigger arguments;
  - merge keeps the line's items as possibly outdated;
  - retrieval: the query's state summary, a fill up to $k$, tie-breaking;
  - **a new step 4, the outcome update:** a deterministic "Last working change" line from comparing the failed and
    the successful arguments against the documented schema, possibly-outdated marking, an item-by-item re-check, and
    the timing in the shared store.
- **III-C:** the first sentence no longer claims to extend ATCC. It now applies AIMD concurrency control against a
  latency target, citing [20] and [37], and Breakwater [37] is cited for its below-SLO target.
- **Algorithm 1:**
  - the format step;
  - `OutcomeUpdate` after a success;
  - the parser, scrub and store lines;
  - a path for errors of the documentation tool.

The ACC parts (objective $J$, window, signals, update rule, retry policy, Algorithm 2) are unchanged from r7.

Code it must match:
- `src/eem_acc/stage3/agent/memory.py`;
- `loop.py`, `parser.py`, `scrub.py` and `prompts.py` in the same folder;
- `src/eem_acc/stage3/apisuite/leakcheck.py`.

A fresh-context review against that code (2 High, 4 Medium, 11 Low) is already applied. In particular, the
outcome-line rules were rewritten from `last_working_items` rather than from the design text.

## Questions

1. Does III-B describe the method correctly and at the right level for a methods section? Is anything too detailed
   (better in Section IV), or missing?
2. Is the outcome-update description (step 4) correct, readable and honest about what it guarantees, i.e. about
   leaks into the shared store and about the re-check?
3. Does Algorithm 1 match the text?
4. Is the new III-C first sentence fair to the prior work it cites?
5. Does any sentence claim a result? Section III must not.
