# Review prompt: Chapter IV reordered (RQ1 first) and new Introduction motivation (2026-12-09)

Paste this into a second LLM together with `docs/paper_draft.md` and `docs/chapter4.md`. Ask for findings only.

---

On 2026-12-09 the authors made two decisions about the paper draft:

1. Chapter IV now presents RQ1 first. It has one shared setup section:
   - A. Experimental Setup: 1) RQ1 and RQ3: LLM Agents; 2) RQ2: Simulated Server
   - B. RQ1 Results
   - C. RQ2 Results
   - D. RQ3 Results
   - E. RQ4
   - F. Limitations

   A script renumbered the sections, tables and figures so that they follow their order of appearance:
   - Tables: II→VI, III→VII, IV→VIII, V→II, VI→III, VII→IV, VIII→V.
   - Figures: 1→2, 2→3, 3→4, 4→1.
   - The RQ2 limitations moved into F.
2. The Introduction no longer calls the system a "unified framework" (change W4). Change **[Δ N2]** now motivates the joint study by an RQ3 observation: overload hides drift. Without a concurrency limit, 56–61 drift errors per run were observed, against 78–82 with one.

Please check:
- **References.** Does every "Table N", "Fig. N" and "Section IV-X" reference point to the right content? Read each caption.
- **Reading order.** Does the new order read well? Is anything used before it is introduced?
- **N2.** Is it fair and accurate as a motivation?
   - It cites a result (Section IV-D) in the Introduction. Is that acceptable?
   - Does it fit Section III's statement that EEM and ACC "share no runtime signal"?
- **Section F.** Does merging the RQ2 limitations into F lose anything?

Report each finding as ERROR, OVERCLAIM or MINOR, with location, evidence and a fix.

## Fresh-context check already done (2026-12-09)

All 7 findings were verified and applied:

1. The IV-A intro now says "setup of RQ1–RQ3 (A; RQ4 reuses their selection sweeps)".
2. The RQ3 design now points forward to the closed-loop agents (Section IV-A2) and to the frozen configuration (Section IV-C1).
3. N2 is now scoped to "our simulated API", and the mechanism is stated (calls whose retries ran out never reached schema validation; Section IV-D3).
4. The RQ2 figures are now numbered by first citation: Fig. 2 frontier, Fig. 3 robustness, Fig. 4 time series. A test now checks the first-citation order of tables and figures.
5. D1 now cites Tables IX and X.
6. "(Section IV-B4)" was added for the crowded retrievals.
7. In Section III, the references to the scrub exceptions, the audit and the timing rules now point to Appendix D. "(Section IV)" was dropped after the validator.

Also: "Section IV-C" was made more precise as "Section IV-C2".
