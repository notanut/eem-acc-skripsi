# Review request: Chapter IV, RQ1 and RQ3 parts (draft r1)

Repository: https://github.com/notanut/eem-acc-skripsi, file `docs/chapter4_rq13.md` (commit given in the push
message that added this prompt). Results: `docs/evidence/s35_results_2026-12-09/` (`primary.json` from the blinded
test chain, reproduced bit-for-bit at the freeze commit; `full_T.json` and `full_S.json` computed at the freeze commit
in the pinned environment; the final bundle). Pre-registration: `docs/stage3_design.md` (sections 7, 8, 11) and
`docs/s35_spec.md` (sections 4-8, 16). Method: `docs/section3_revised.md` (III-B).

Context: RQ1 tests whether EEM (structured error memory with an outcome update) helps a Qwen2.5-7B agent recover from
schema drift over a stream of 20 tasks, against a no-memory ReAct agent (C0) and reflection retrieval (C1), on 14 test
streams. RQ3 crosses {C0, EEM} with {no window, ACC} under CAP-steady load (10 seeds). The result is mostly negative:
only "EEM non-inferior to C1" was rejected; EEM solved 48 tasks against C0's 60; nothing in RQ3 was rejected.

Please check independently:

1. Every number against the JSON files.
2. Whether the pre-registered tests, graph, margins, floor rule and the three RQ1 and two RQ3 expectations are
   reported correctly and completely, including the negative outcomes.
3. Claims stronger than the evidence: the mechanism interpretation (D4, D5: notes partly correct, more non-drift
   errors, prompt load), "the outdated documentation was the main obstacle" (oracle arm), the RQ3 sensitivity
   sentence, and anything descriptive that reads as tested. Also whether anything understates the negative result.
4. Anything the spec requires Chapter IV to report that is missing.
5. Whether the setup (model, drift, conditions, RQ3 design, blinding, the bookkeeping re-pin deviation) is described
   accurately and fairly.

Please give findings with severity (High/Medium/Low), location (quote), evidence and a suggested fix.

## r3 (2026-12-09)

r3 applies your second opinion on r2 (review record at the end of the draft). If you review again, check only: the
NI3 context sentence (D1), the repeat-exposure wording and the three readings (D4), Table VIII (new rows and columns),
the RQ1 graph sentence (C), Table IX (J columns) and the limitations (C0-tuned prompt, modelled time).
