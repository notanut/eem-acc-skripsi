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
