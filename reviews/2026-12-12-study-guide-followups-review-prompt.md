# Review prompt: study guide + cheat sheet update with the follow-up results (2026-12-12)

Copy everything below the line into another LLM with access to https://github.com/notanut/eem-acc-skripsi (`main`).

---

You are checking two teaching documents for a thesis codebase (EEM: a memory of API-error notes for LLM agents; ACC:
an AIMD concurrency window for API calls), after the post-review follow-ups finished:

1. The bilingual study guide `docs/study-guide/` (English `en/`, Indonesian `id/`). Changes: chapter 10 has a new
   section 6 (post hoc review analyses; RQ1 follow-ups DR = current docs shown after each failure, free, and DRC =
   charged automatic lookup; RQ2 follow-up F1 adaptive baselines, F2 new regimes, F3 window validation) and a revised
   summary; chapter 08 has a new section 7 on the words pre-specified / confirmatory / descriptive / exploratory /
   data-suggested / inconclusive; "pre-registered" was replaced by "pre-specified" throughout (no public registry was
   used; the analysis was frozen as a GitHub release); status lines in chapters 01, 04, 05, 07, 09 and the README.
2. The Indonesian supervisor cheat sheet `docs/bimbingan/cheatsheet-bimbingan.md`: follow-up results, progress table,
   new Q&A rows, updated questions for the supervisor, do/don't list.

Sources of truth: `docs/evidence/review_analyses_2026-12-10/`, `docs/evidence/rq2_followup_2026-12-10/`,
`docs/evidence/rq1_followup_2026-12-11/`, `docs/evidence/rq1_followup2_2026-12-12/` (each with a README and CSVs),
`docs/evidence/s35_results_2026-12-09/`, `HANDOFF.md` (2026-12-09 .. 12-12), `docs/paper_draft.md` (IV-B6..B8,
IV-C8, limitations), `docs/paper_ieee/main.tex`, `docs/paper_ieee/response_to_reviewers.md`.

Please check:
1. Every new number against the evidence files.
2. Claims: are the follow-ups presented with their status (after unblinding, data-suggested, DR's refresh free, DRC
   inconclusive)? Is anything overclaimed about ACC (original vs new regimes) or EEM?
3. Terminology: is each example in chapter 08 section 7 in the right category?
4. Indonesian versions: same facts, natural language.
5. Anything still stale.

Answer with findings: severity (High / Medium / Low), file:line, problem, evidence, fix. Do not list correct items.
End with counts per severity.
