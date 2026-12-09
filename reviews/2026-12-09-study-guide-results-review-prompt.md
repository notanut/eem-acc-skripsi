# Review prompt: study guide update with the S3.5 results (2026-12-09)

Copy everything below the line into another LLM with access to https://github.com/notanut/eem-acc-skripsi (`main`).

---

You are checking an update to a **bilingual study guide** (`docs/study-guide/`, English `en/` and Indonesian `id/`)
for a thesis codebase: EEM (a memory of API-error notes for LLM agents) and ACC (an AIMD concurrency window). The
pre-registered, blinded test phase (S3.5) has just finished. The update adds chapter 10 (`en/10-results.md`,
`id/10-hasil.md`) with the RQ1/RQ3 results, and refreshes chapters 01, 03, 04, 05, 06, 07, 08, 09 and the README
(status, the RQ2 ablation renamed "no decrease", client-side latency cost, GPU-hours, FAQ, a docs map).

Sources of truth: `docs/evidence/s35_results_2026-12-09/` (`primary.json` = the frozen primary analysis;
`full_T.json` = secondary/mechanism on the 14 primary streams; `full_S.json` = the same plus descriptive arms;
`s35_bundle.json`; `README.md`), `HANDOFF.md` (2026-12-03..09 entries; decisions up to D231), `docs/chapter4_rq2.md`
(RQ2 draft r3), and the analysis code `src/eem_acc/stage3/analysis/` (definitions of every measure).

Please check:
1. Every number in chapter 10 against the JSON files, and whether each measure is described as the code defines it
   (e.g. "first call to a drifted operation succeeded", "repeat exposure", "note names the truth" by stage,
   "ratio of sums on jointly solved tasks", the RQ3 sensitivity run).
2. The claims: do the "what can / cannot be claimed" lines follow from the pre-registered graphs (RQ1: only NI3
   rejected; RQ3: nothing rejected)? Is anything overclaimed, or is a fair positive point missing?
3. The interpretation hints (e.g. outcome lines vs LLM reflections, "overload hides drift"): are they labelled as
   descriptive and not presented as settled?
4. The Indonesian chapter: same facts and numbers? Natural?
5. Anything in the rest of the guide that is now stale.

Answer with findings: severity (High / Medium / Low), file:line, problem, evidence (file + JSON key or line), fix.
Do not list correct items. End with counts per severity.
