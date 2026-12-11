# Review record: RQ1 follow-up arm DR (2026-12-10)

Fresh-context subagent, read-only. It found no bug in the DR arm. It checked:

- Every drift type in both error styles, a moved operation called by its old name, unknown routes, `get_api_docs` and
  HTTP 200 error bodies.
- That C0–C3 and R payloads equal those of the code before the change (scripted units, via `git archive`).
- That the prompt hash is unchanged, context length (worst case far below 8,192), and that the DR units equal the
  stored C0 units' parameters.
- The glob for the stored C0 unit, and the runner call signatures.
- That the analysis reproduces the paper's descriptives when C0 is relabelled as DR.

Prompt for another LLM: `reviews/2026-12-10-rq1-followup-dr-review-prompt.md`.

| Finding | Verdict | Action |
|---|---|---|
| DESIGN: H-DR2 (DR > C2) mostly repeats the C0–C2 gap and can never show EEM ahead | Correct | H-DR1 is the only confirmatory test; DR vs C2 is descriptive (two-sided interval and p, no claim). |
| DESIGN: the platform check was weaker than the design said (epoch only) | Correct | The analysis stops unless each DR unit's LLM stamp equals its paired C0 unit's on model, wheel, load parameters, sampling, template, fingerprint, prompt and parser versions and embedder, with the same parameters and stream. A new prefix check requires DR's steps up to and including the first refresh to equal C0's (greedy decoding, identical prompts). |
| MINOR: re-pin advertised but impossible | Correct | Notebook 07 pauses if REPIN or USER_DECISION is set; the design says a code fix means a new design version. |
| MINOR: failed units never retried | Correct | Retried once per new runtime (`retry_failed`). |
| MINOR: end cell lacked the Drive-mounted assert | Correct | Added. |
| MINOR: pre-specification hard to verify | Correct | The plan records the sha256 of the design and of the analysis script; the export carries `plan.json` and `session.json`; the analysis checks the identity result, the commit and both hashes. Committed before any run. |
| MINOR: refreshes per task and context-overflow share missing | Correct | Added to the descriptives. |
| MINOR: the freeze scope test exempted whole functions | Correct | Their hashes are pinned at the DR commit. |
| MINOR: test gaps | Correct | Added tests: moved operation (both styles); unknown route with the same terse 404; HTTP 200 error body; golden C0–C3/R payloads against commit 653f343; analysis checks (stamp, prefix, provenance, epoch and missing-stream stops); the glob against the stored T index; the notebook's guards. |

After the review, full pytest found `test_every_behaviour_module_is_frozen` (S3.4): a new module imported by behaviour
code must be in the protocol file set. Rather than change S3.4's protocol list, the DR constants moved from a new
`agent/refresh.py` into `agent/loop.py` (a protocol file); the scope guard pins `loop.py:<module>` too.

## Accuracy check of the DR results write-up and the 6-page update (2026-12-11, fresh-context subagent)

The subagent reran the analysis and got byte-identical CSVs. It recomputed the DR rows from the unit files and checked
provenance (commit 2134dcd, epoch 0, identity ok, sha256 of the design and the script). No numeric errors. Applied:

- **Overclaims.**
  - The full-draft abstract now says ACC failed one new-regime cell.
  - The IEEE Discussion labels DR vs C2 as descriptive.
  - The Conclusion and the abstract say the refresh was not charged and applied after a failure on an operation.
  - The follow-up intro says RQ2 is design version 2 and that one replayed C0 unit and the re-run ACC cells matched.
- **Minor.**
  - The Table II caption gives the Holm basis again.
  - The new-regime results are labelled descriptive.
  - The fourth feasibility qualification is "original regimes only".
  - Contribution (i) says "original regimes".
  - "Without loss of feasibility or score" replaces "no loss elsewhere".
  - "of 280", "one-sided" and "on development seeds" were added.
  - The stale abstract word-count comment is updated.
  - The B7 checks list is five items (epoch added; "up to and including").
  - The Markdown lists in B7 now render as lists in the full IEEE draft.
  - [48] is cited as "as described in".
  - The README lists the prompt and spec hashes.

The IEEE version is still 6 pages, with a 239-word abstract.
