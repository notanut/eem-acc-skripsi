# Review record: IEEE revision after the conference reviews (2026-12-10)

Prompt: `reviews/2026-12-10-ieee-revision-review-prompt.md`. Reviewer: a fresh-context subagent (read-only).
It confirmed nearly every number in the new text against the CSVs, chapter files and RQ2 evidence, and that
`refs.tex` is in first-citation order. Each finding below was checked before it was applied.

| Finding | Verdict | Action |
|---|---|---|
| "retrieval and use, not learning" contradicts the data (39.0% of repeat exposures had no correct note; AN removes the retrieval bottleneck without raising success) | Correct | Abstract, contribution (ii), V-A, Discussion and Conclusion now say losses at every stage; same in full draft IV-B6. |
| DCTCP DOI 10.1145/1851275.1851192 is the CCR version, not the proceedings | Correct (the DOI printed on the paper is the CCR one) | Entry now cites the CCR version (vol. 40, no. 4, Oct. 2010, Proc. ACM SIGCOMM 2010) with that DOI. |
| Response letter claims a W7 sentence that is not in the paper | Correct | Sentence added to V-A; letter updated. |
| "succeeded"/"followed" overstate (a call counts as failed only with the drift error) | Correct | "did not fail with the drift error"; "followed" removed. |
| "agents with memory ... three times less often" includes C1 (1.7 times) | Correct | "EEM agents". |
| Exploratory results in the abstract unlabelled | Correct | Labelled "Exploratory analyses". |
| "pre-registered" leftovers (IEEE: floor, tie-break; full draft: abstract, title option, RQ2 Table VI) | Correct | Changed to "pre-specified"; RQ1/RQ3 sections of the full draft keep "pre-registered", defined in the limitations. |
| ACC claim not qualified in abstract and conclusion | Correct | "the only one of the tested static limits and ablations ... within our limits". |
| Threshold check covers 14 key methods | Correct | "among the 14 key methods". |
| Event windows: CAP-burst at M = 32 (5.15% SLO) omitted; CAP-drop numbers are M = 32 only | Correct | Added to IEEE and full draft (IV-C3), with M = 96 within limits (README item 7). |
| RQ2 not agent-specific; Netflix concurrency-limits and Envoy adaptive concurrency not cited | Correct | Sentence in VI; two verified online references [48], [49] cited in Sec. II and Section III of the full draft. |
| No power statement | Correct | Post hoc power 18.5% at α/4 (38.9% at 0.025), computed in a plugin cell from the reported MDD (noncentral t); in IEEE V-A and full draft IV-B1. |
| TOST margin rationale; E2/E4 selected subset | Partly | Subset caveat added; no rationale exists for the margin beyond "fixed in the plan", and none is invented. |
| Freeze not checkable (no date/tag; commit is the RQ1/RQ3 freeze) | Correct | "RQ1/RQ3: commit 22caee6, tag s35-freeze, 30 Nov. 2026; RQ2: its selection commit, before any test seed". |
| Abstract > 250 words | Correct | 247 words. |
| "rejected superiority" wording; RQ2 tests are two-sided | Correct | "supported"; "two-sided tests with Holm's correction". |
| "about a dozen templates" not backed by a CSV | Correct | `analyses.py` now writes `rq1_block_11_15_by_template.csv` (C0 ahead on 12 of 28 templates by 1–2 tasks, behind on 2); other CSVs unchanged on rerun. |
| Full draft: 9.94 vs 9.66 in IV-B3; 65% vs 49.8% populations; Table III wording | Correct | IV-B3 uses the 14-stream values; the population difference is explained; Table III says supported / not supported / not tested. |
| Swift reference lacks month and place | Correct | Aug. 2020, Virtual Event. |
| Fig. 1 label crowding | Correct | Gap widened; checked by eye. |
| Recovery definition thin | Correct | Defined in full draft IV-C5 from `metrics.recovery_time` (5 consecutive 1-s points; goodput ≥ 90% of pre-event; p95 ≤ max(SLO, pre-event p95); e2e p95 ≤ 2× pre-event); short form in the IEEE version. |
| Analysis (b), extra "other" errors | Not done | On the to-do list (no new runs needed). |

After the fixes: IEEE version 6 pages, full draft 24 pages, no overfull boxes. Full pytest: 1333 passed, 1 failed,
3 skipped. The failure was the number guard catching a TikZ length (1.05 cm), which was changed to 1.0 cm; the IEEE
tests then passed (8).
