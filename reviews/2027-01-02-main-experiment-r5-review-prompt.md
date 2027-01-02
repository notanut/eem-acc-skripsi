# Review prompt: r5 changes of the main DeepSeek experiment

Repo: https://github.com/notanut/eem-acc-skripsi. Review only the r5 commit ("Main experiment plan r5" in `git log`) against its parent.
Read "r4 to r5" in section 12 and section 8 of `docs/api_main_experiment_plan.md` first.

Do not open or ask for files in `results/`: the rehearsal's scores must stay unseen until the freeze. Run nothing that needs an API key.

What changed: (1) the test is analysed only when its follow-up is closed and its file list is public, or a reason is given; after that
analysis the follow-up cannot be started, continued, closed or voided; (2) "provider gone" counts only 404, 5xx and a wrong provider or
model; (3) Ctrl+C and power cuts are counted apart from the five restarts, up to twenty; (4) records deleted from GitHub are found in the
Git history and block a start and the analysis; (5) plan text: a started stream may always be finished, every void is pushed.

Not taken from the last review: that "provider gone" needs two different units. The program retries the same unit first, so a unit
would have to be given up before the rule could be met.

Give findings with file, line and a concrete scenario, most severe first, and say which you reproduced. Write "no problem found" if so.
1. Is there still a way in which something about the follow-up depends on the test's scores without the report showing it?
2. Can the new checks block a normal user who follows `docs/api_main.md`, or a run after a crash?
3. Is the count of interrupted attempts right (Ctrl+C, a start without an end, a unit file that was finished but not logged)?
4. Does the history check work with merges, renames and a restored record?
5. Do the plan, `docs/api_main.md`, the study guide and the code contradict each other?
6. Which wrong change to the new code would no test catch?

Say for each finding whether it must be fixed before the freeze or can wait.
