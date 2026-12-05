# Review request: Sections I and II wording patch r1

Repository: https://github.com/notanut/eem-acc-skripsi, file `docs/section12_wording_patch.md` (commit given in the
push message that added this prompt). It applies your reference check review (`docs/reference_check.md`, items
1–19) to the paper text.

Context: IEEE-style thesis paper, "Learning from API Execution Experience: Self-Reflective Agentic AI with Adaptive
Concurrency Control" (EEM memory of API errors + AIMD Adaptive Concurrency Control, ACC). Each change W1–W12 gives
the proposal's exact text (Old) and the replacement (New). The proposal PDF is not in the repository; the user can
paste Sections I–II. A separate Section II patch r4 (`docs/section2_patch.md`) is still pending; W-changes avoid the
sentences r4 rewrites.

Please check independently:

1. Does every New sentence cite a reference only for what that reference says? Riskiest: W1 ([1] for sequential
   decision-making and programming, [25] for industrial systems, [20]–[22] as OS-inspired scheduling), W2 ([27]
   Voyager as experiential learning without fine-tuning), W3 ([12], [20], [14]–[16], [18], [19]), W7 (the [2]
   taxonomy, which we could only partly confirm), W9 (ExpeL description).
2. Are the uncited sentences (our own argument) fair: W2 "the agent then issues calls the server rejects"; W3
   "it was not designed for LLM agents, whose next call depends on the outcome of the previous one"?
3. W5 describes ACC as one global window of outstanding API calls adapted by AIMD to latency and to throttling and
   overload responses (Section III-C r8, `docs/section3_revised.md`). Is that accurate and clear for an Introduction?
4. W6 replaces the result claim with what is evaluated. Is that the right interim wording?
5. W12 rewrites the Introduction EEM bullet to match Section III-B r8; is it accurate?
6. Anything that reads worse than before, or a finding of the reference check left unapplied?

Please give findings with severity (High/Medium/Low), location (W-number), evidence (link or quote) and a suggested
fix.
