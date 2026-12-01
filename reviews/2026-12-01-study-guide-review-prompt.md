# Review prompt: bilingual study guide (2026-12-01)

Copy everything below the line into another LLM, with access to the repository
https://github.com/notanut/eem-acc-skripsi (branch `main`).

---

You are reviewing a **study guide** for a thesis codebase, not the code itself. The thesis is "Learning from API
Execution Experience: Self-Reflective Agentic AI with Adaptive Concurrency Control". It has two modules:
- **EEM** (Execution Experience Memory): after a non-transient API error, a deterministic parser builds
  k_t = (API_Name, Schema_Expected, Schema_Received, Error_Type), the LLM writes a short fix instruction, and the note
  goes into a shared, Zettelkasten-style vector store (merge by (API_Name, Error_Type), link by cosine > theta_link,
  retrieve top-k_s seeds + 1-hop neighbours up to k). A deterministic "Last working change" line records the diff
  between the failed and the next successful arguments.
- **ACC** (Adaptive Concurrency Controller): a global AIMD window W over outstanding API attempts, updated every n_c
  finished attempts from the overload rate F (429/503/504/client timeout) and the p95 latency vs
  L_ctrl = kappa x L_target.

The guide is in `docs/study-guide/`: `README.md` (index + sync log), `en/01`..`en/09` (English) and `id/01`..`id/09`
(Bahasa Indonesia, intended to say exactly the same). Audience: the author's friends (students), from basic to
advanced. A guard test `tests/test_study_guide.py` checks that chapter 09's module map lists every module in
`src/eem_acc/`, every notebook, tool and experiment script, in both languages, that both languages have the same
chapters, that relative links resolve, and that the README has a sync-log row. `HANDOFF.md` section 2, rule 12, makes
renewing the guide part of every code/spec commit.

Sources of truth: `src/eem_acc/**`, `configs/`, `docs/section3_revised.md` (paper Section III), `docs/stage3_design.md`,
`docs/s31_spec.md` .. `docs/s35_spec.md`, `docs/rq2_design_v2.md`, `docs/evidence/`, and `HANDOFF.md` (decision table
D1-D219, section 4 status, section 8 RQ2 results). As of 2026-12-01 the RQ1/RQ3 **test phase has not run**; RQ2 is done.

Please check:
1. **Correctness.** Every number, formula, rule and decision number (Dxx) in the English chapters against the sources.
   In particular: the ACC update rule and worked example (chapter 03), the gateway's record-then-release order, the
   RQ2 design and results (chapter 04), the EEM pipeline and outcome-update leak rules (chapter 05), the API suite,
   agent loop and RQ3 wiring (chapter 06), the LLM reproducibility machinery (chapter 07), and the statistics,
   graphical procedure and S3.4/S3.5 chains (chapter 08). Run the code snippets if you can.
2. **Honesty.** Nothing may present RQ1/RQ3 test results as existing, and dev/illustration numbers must be labelled.
3. **Pedagogy.** Is the basic -> advanced order sensible? What would confuse a second-year CS student? Which concept is
   missing that a thesis examiner is likely to ask about?
4. **Indonesian version.** Does `id/` say the same as `en/` (no missing or changed facts)? Is the Indonesian natural?
5. **The guard test.** Can it pass while the map is stale, or fail spuriously? Is rule 12 enforceable as written?

Answer with a list of findings: severity (High / Medium / Low), file and line, what is wrong, evidence (file:line in
the sources), and a suggested fix. Do not list things that are correct. End with counts per severity.
