# Review prompt: IEEE 6-page revision after the two conference reviews (2026-12-10)

You are a careful, skeptical reviewer with fresh context. Review the revision of the 6-page IEEE paper
(`docs/paper_ieee/main.tex`, built PDF `docs/paper_ieee/main.pdf`) and the matching changes in the full draft
sources, made in response to two reviews:

- `reviews/2026-12-10-review-regional-received.md` (accept with minor revisions)
- `reviews/2026-12-10-review-strict-received.md` (reject, 3/10)

The authors chose: text changes plus analyses of existing logs only (no new runs); add references only after
verifying each one; aim at a regional venue but keep the strict review's points that need new runs as a to-do list.

## Inputs

- Revised paper: `docs/paper_ieee/main.tex` (and `refs.tex`, `img/`).
- Full draft (source of every number): `docs/paper_draft.md`, built from `docs/chapter4_*.md`,
  `docs/section3_revised.md`, `docs/chapter5_abstract.md`, `docs/paper_references.md`.
- New post hoc analyses: `docs/evidence/review_analyses_2026-12-10/` (`analyses.py`, `README.md`, 7 CSV files).
- Earlier evidence: `docs/evidence/rq2_v2_analysis_2026-12-08/` (cell tables, test_descriptive.csv).
- Diff: `git diff HEAD -- docs/ reviews/`.

## Check, in this order

1. **Accuracy.** Every number and claim in `main.tex` must match the full draft or the analysis CSVs. Pay special
   attention to the new text: the repeat-exposure breakdown (61.0 / 49.8 / 54.6 / 2.8%), documentation lookups
   (1.04 / 0.61 / 0.34; 19.5% / 3.9%), API calls over 14 streams (10.01 vs 9.76), stream position (23 vs 12, 11 of
   12, 9 of 14), threshold sensitivity (7.29%, 3.48%, 3% and 5% limits, the κ = 1 configuration at a 10% SLO limit),
   event window (9.9%, 13.7%, 16.0%), end-to-end p95 range (1.71–2.66 s), simulator details (latency model, regimes,
   loaded cells, Retry-After, backoff base and cap), C1 definition, and the statistics paragraph (graphical procedure
   transitions, unadjusted t intervals, E4 untied streams, TOST margin).
2. **Overclaiming.** Exploratory/post hoc results must be labelled as such and not used as confirmatory evidence.
   Check "pre-specified" vs "pre-registered" usage is consistent and honest (repository commit, no external
   time-stamped registry; RQ2 directions from calibration). Check the ACC feasibility claim is qualified (server-side
   SLO, whole-run averages, thresholds, static baselines only) everywhere it appears (abstract, contributions,
   results, discussion, conclusion).
3. **References.** New entries [42]–[47] in `docs/paper_references.md` (Holm 1979; Schuirmann 1987; Liang & Zeger
   1986; DCTCP 2010; Swift 2020; RFC 7661). Check bibliographic details as far as you can, that each is cited where
   the claim fits (e.g., DCTCP reacts to ECN marks, not delay; Swift is AIMD on a delay target; RFC 7661 is about
   rate-limited/application-limited senders), and that `refs.tex` is in first-citation order.
4. **Responsiveness.** For each required change in the regional review and each MAJOR point of the strict review,
   say whether the revision addresses it, partly addresses it, or leaves it (and whether leaving it is justified by
   "no new runs").
5. **Presentation.** Fig. 1 (architecture, TikZ), Fig. 2 (RQ1 positions, now PDF with distinct markers), Fig. 3
   (RQ2 frontier, ACC variants labelled a–e), Table I wording ("supported / not supported / not tested", MDD column),
   Table II CIs; 6-page limit; language fixes from the regional review's list.
6. **Consistency between versions.** The full draft should not contradict the IEEE version (e.g., abstract claims,
   the "9.94 vs 9.66 on five streams" vs "10.01 vs 9.76 over 14 streams").

## Output

A list of findings, each tagged ERROR (factually wrong or contradicts the data), OVERCLAIM, MISSING (a review point
not addressed that could be addressed with text or existing logs), or MINOR, with the file and line, the evidence
(file and value you checked), and a concrete fix. End with a short responsiveness table. Do not edit files.
