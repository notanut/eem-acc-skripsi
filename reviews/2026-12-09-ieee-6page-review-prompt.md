# Review prompt: 6-page IEEE version (2026-12-09)

Paste this into a second LLM together with these files:
- `docs/paper_ieee/main.pdf` (or `main.tex`)
- `docs/chapter4.md`
- `docs/paper_draft.md`

Ask for findings only.

---

`docs/paper_ieee/main.tex` is a new IEEE conference version (IEEEtran) of the thesis paper. The limit is 6 pages; the
paper is 5 pages including 24 references. It was condensed from the full draft (`docs/paper_draft.md`, about 18k
words). Chapter IV (`docs/chapter4.md`) is the only source of the results.

Please check:
1. **Numbers and claims.** Does every number and claim match Chapter IV? Is anything stronger than the source, or has a caveat been lost that changes the meaning (descriptive, development seeds, in-sample regimes, by construction)?
2. **Balance.** Within 6 pages, is the negative EEM result presented honestly, and is ACC's positive result stated without overreach?
3. **Missing content.** Is anything missing that a reviewer would need, or included that could go? There is about one page of room.
4. **IEEE conventions.** Check the title, abstract length, keywords, the references (IEEE style, order of first citation) and the figure and table captions.
5. **Tables I–III and Figs. 1–2.** Are they correct and readable at column width?

Report each finding as ERROR, OVERCLAIM or MINOR, with location, evidence and a fix.

---

## Fresh-context review already done (2026-12-09)

The internal review found 14 findings. All were verified and applied:
- **RQ1 weighting:** S1 has weight 0, and S3 (adjusted p 0.230) was tested after NI3. Both rows were added to Table I.
- **Retried errors:** the list is now 408, 429, 500, 502–504 and timeouts (501 is not retried).
- **Oracle:** the "descriptive, 5 streams, upper bound" caveats were restored.
- **"Safe default":** replaced by "only tested method feasible in all four simulated regimes", with the in-sample-regime caveat.
- **Abstract:** the RQ3 counts and the descriptive W = 4 cell were restored.
- **Leave-one-scenario-out:** caveat added (the grid was set after calibration on every regime).
- **Departures from the plan:** disclosed (the closest-to-feasible fallback, and the RATE-steady expectation that was not revised).
- **Limitations added:** the tuning budget, the parameters on the grid edge, the 1–1.5% RQ3 LLM load, and the descriptive arms.
- **Fewer API calls:** now stated only on jointly solved tasks; over all tasks the counts are 9.94 against 9.66.
- **RQ4:** every feasible configuration used κ = 0.8, the boundary check found κ = 0.7 feasible, and "Pareto front" is now used.
- **Update rule:** now in order, with the no-latency-sample branch and the window bounds.
- **Definitions added:** the step budget, loaded cells, the frozen denominators, the SLO excluding queue wait, and the 10–22% higher end-to-end p95.
- **Citations:** the A-MEM, AIOS and R40 wording was fixed, and Breakwater [R37] was added for the target below the SLO.
- **Other:** the repository sentence was commented out (only if the repository is public and the venue is not double-blind); E4 is now 0.0625; the TOST p of 0.007 was added.

## Second opinion received (2026-12-09) and r2

The reviewer found no errors, 3 overclaims and about 25 minor points. Each point was checked before it was applied.

**Overclaims (all applied)**
- **RQ2 directions:** these were derived from development calibration. The paper now says the expected directions held for new seeds of the same simulator, not that they were predicted a priori.
- **"Learned something, but not enough":** replaced by "recorded the drift partly, but this did not translate into more solved tasks".
- **ACC costs:** the costs were missing and are now stated. Window inflation up to W_max gave 13.7% overload during the CAP-drop event, against 0.0% for the oracle W = 12. Recovery took a median of 9–10 s, against 4.5–5 s. The Conclusion was updated to match.

**Missing content (applied)**
- **RQ1 setup:** one agent per stream with direct API calls (no gateway, overload or retries), and memory kept across the stream's 20 tasks. Checked in `loop.py`: `run_rq1_unit`, `Agent(0)`, `DirectDispatcher`. Chapter IV (IV-A1) now says the same.
- **Retrieval recall:** 65% (C1: 51%).
- **AN arm:** 52.1% failed repeat exposures, 17% success.
- **RQ4:** now its own subsection, covering the κ = 0.9 band, the α trend and the EEM sweep.
- **Freeze commit:** 22caee6 is given. A comment marks where the repository link goes.
- **Floor caveat for p:** added to the Table II caption.

**Minor points (applied)**
- **Wording:** "designed to separate"; "was sensitive to"; "for EEM (C2), descriptive"; the contrary clause moved next to the overload rate, with "within the 10% limit"; "did not hold back more calls than the oracle window"; "for both C0 and C2"; the Conclusion's blinding scope; and "retried by the gateway".
- **Table I:** restructured, with the tasks solved in a header row, the hypotheses written in full, 95% CIs added and S1/S3 placed in order.
- **Table II:** units given for the overload row.
- **Fig. 2:** redrawn for one column from `test_descriptive.csv`, with the same data and encoding. The text is now at least 7 pt, the x-range is wider, the legend has two columns and uses κ, and the caption gives the 0.1% floor.
- **Abstract:** under 250 words, with the acronyms defined (LLM, API, SLO, AIMD; GEE, TOST and p95 in the body).
- **Front matter:** Index Terms put in alphabetical order, American spelling throughout, and the author order now follows the proposal.
- **Introduction:** the second paragraph no longer repeats the citations of Related Work.
- **Citations:** AIMD is now cited with RFC 5681 [R38].
- **Journal names:** abbreviated in `paper_references.md`.

**Not applied**
- **Page ranges for the NeurIPS entries and the book chapter:** not verified, so not added.
- **Citations for Qwen2.5, Holm and TOST:** these references were not verified and are not in the list.
- **Title case:** titles were kept as published.

**Fresh-context check of IEEE r2:** 7 of 8 findings were applied after verification; the 8th needed no change.
- **α:** "additive step α" was wrong. α is the gain of the latency decrease, and the additive step is +1. This is now fixed in the IEEE version, in Chapter IV-E and in Section V.
- **Queue:** "held back about as many calls as the oracle window". In CAP-burst the queue is 6% longer, 54.2 against 51.1. Fixed here and in Chapter IV-C3.
- **AN arm:** the 52.1% is now labelled as coming from 5 streams.
- **p floor in Table II:** 0.012 is the smallest value after Holm correction; the raw value is 2/1024.
- **Window inflation:** now attributed to M = 32 and softened to "consistent with this".
- **Old schema:** "except for the oracle arm R" added.
- **Conclusion:** "a memory of API errors" (RQ1 has one agent).
- **No change needed:** the Fig. 2 floor of 0.1% was confirmed in the drawing code (FLOOR = 1e-3).
