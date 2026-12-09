# Review request: Chapter IV, RQ2 part (draft r1)

Repository: https://github.com/notanut/eem-acc-skripsi, file `docs/chapter4_rq2.md` (commit given in the push message
that added this prompt). Analysis outputs: `docs/evidence/rq2_v2_analysis_2026-12-08/` (CSV tables from
`experiments/analyze_rq2.py`, figures as PDF, and `extra_facts.py` for the few values the analysis script does not
print). Pre-registered design: `docs/rq2_design_v2.md` (section 16 lists the reporting requirements for Chapter IV).
Method: `docs/section3_revised.md` (III-A Eq. 1, III-C).

Context: RQ2 asks whether the Adaptive Concurrency Controller (ACC, AIMD on a shared window against a latency
target and overload signals) protects a shared API under concurrency. It is evaluated in a discrete-event
simulation: 4 server regimes x 3 agent counts, 8 loaded cells fixed in advance, selection on development seeds 0-4,
test seeds 100-109. The dev results were archived on 2026-11-14; on 2026-12-08 the selection was reproduced
byte-for-byte from them and the test phase re-run; all values match the 2026-11-14 record.

Please check independently:

1. Every number in the draft against the CSV tables.
2. Whether each reporting requirement of `rq2_design_v2.md` section 16 is met.
3. Claims stronger than the evidence: in particular the mechanism given for the contradicted endpoint (RATE-steady
   overload rate, ACC higher than the oracle W = 20), the ablation mechanisms, the client-side-cost argument (ACC
   does not meet the SLO by queueing more than the oracle), and the LOSO conclusion.
4. Whether the pre-registration is described correctly (primary vs secondary endpoints, Holm family, TOST margin,
   what was frozen before the test seeds).
5. Whether the limitations paragraph is complete, and whether anything a supervisor would flag is missing (e.g. the
   v1 redesign disclosure, the tuning-budget asymmetry, kappa at the grid edge).

Please give findings with severity (High/Medium/Low), location (quote), evidence and a suggested fix.

## r3 (2026-12-09)

r3 applies your second opinion on r2 (review record at the end of `docs/chapter4_rq2.md`). Values you could not
check are now printed by `docs/evidence/rq2_v2_analysis_2026-12-08/extra_facts.py` (output in
`extra_facts_output.txt`). If you review again, please check only: the renamed "No decrease" ablation (B6, Table IV),
the disclosures added to Section A (post-dev decisions, origin of the expectations), the rewritten client-side cost
paragraph (B3), the event-window paragraph (B5), and the extended limitations (B8).
