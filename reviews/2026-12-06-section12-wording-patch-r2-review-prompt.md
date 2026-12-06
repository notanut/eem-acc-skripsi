# Review request: Sections I and II wording patch r2

Repository: https://github.com/notanut/eem-acc-skripsi, file `docs/section12_wording_patch.md` (commit given in the
push message that added this prompt). r2 applies your second opinion on r1 (record at the end of the file).

Please check only the r2 changes:

1. W5 (ACC bullet): calls in flight incl. retries, retries with backoff, AIMD credited to HiveMind [20], latency
   target at or below the SLO, overload signals. Accurate against Section III-C r8, and short enough for an
   Introduction bullet?
2. W12 (EEM bullet): the outcome update now says "what changed in that call that the documentation does not
   explain". Accurate against Section III-B r8 step 4?
3. W3: new problem-statement opening (our own argument), DynTaskMAS described by subtasks, [17] described as ATB
   reacting to 429 only, with our own argument about latency. Fair?
4. W2: [32], [35] cited unconditionally for the premise that APIs change at run time.
5. W6 now defines RQ1–RQ4 instead of describing the evaluation. Right for the last sentence of the Introduction?
6. New W13 (DRACO/BLOC sentence in II-C) and W14 ([30], indirect prompt injection).
7. W3 now ends with the question of RQ2/RQ3, and its latency argument is a separate uncited sentence. Fair?
8. Anything else that reads worse than r1.

(r3, 2026-12-06: applies the second opinion on r2; see the review record at the end of the patch.)

Please give findings with severity (High/Medium/Low), location (W-number), evidence and a suggested fix.
