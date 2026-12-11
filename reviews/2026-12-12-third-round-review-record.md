# Third-round reviews (2026-12-12): record

Pasted by the user. Strict reviewer: score unchanged (5 top-tier; accept regional), only wording left. Regional
reviewer: accept, no required changes; "stop revising here".

Applied (text only, IEEE paper still 6 pages, abstract 245 words):
- Abstract: the 96 → 73 drop is no longer credited to cost alone: "charged (one step, once per operation), it solved
  73 (one-sided p = 0.071)"; no "raised" for the non-significant result. Conclusion: "not significantly when charged".
  Full draft abstract/conclusion aligned.
- V-D: "81% of its own lookups copied the automatic thought" (verified earlier, `copied_thought.py`: 88 of 108).
- Freeze wording: the reviewer said the tag "has no date and was added later". Checked: `s35-freeze` is a
  lightweight tag, but it is also a GitHub release created 2026-11-30 08:59Z and published 09:07Z (gh api), the same
  day as commit 22caee6. Wording now: "commit 22caee6 of 30 Nov. 2026, GitHub release s35-freeze the same day" (paper
  and full draft), not "later tagged".
- Window validation: 5.04%, just above the limit (value 0.05043 in f3_validation_tests.csv).
- Sec. VI: charged documentation still beat EEM (+1.79 tasks per stream, descriptive).
- Table II caption: "TOST took the first step" (TOST raw 1/1024 → 0.007; directional 6 × 2/1024 = 0.012).
- Letter: RFC 7661 is cited in V-D (DCTCP and Swift in II), not "II and V-B".
- To fit: shorter V-D opener, merged DR oracle sentence, Discussion no longer repeats "adaptive baselines are
  re-implementations" (in V-D), conclusion drops the window-validation clause (in V-D).

Not applied: a five-row RQ1 results table and splitting V-D into three paragraphs (optional; no space in six pages).
Remaining limitation for a top-tier venue (both reviews, already in the letter): stronger model, real APIs.
