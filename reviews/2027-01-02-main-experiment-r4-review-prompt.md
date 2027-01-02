# Review prompt: r4 changes of the main DeepSeek experiment

Repo: https://github.com/notanut/eem-acc-skripsi. Review only what changed between `04aefca` and `c135fdd`:
`git diff 04aefca c135fdd`. Read the plan first: `docs/api_main_experiment_plan.md` (section 8, and "r3 to r4" in section 12). The steps
for the user are in `docs/api_main.md`.

Status: the plan is approved except for the supervisor's answer. The paid rehearsal ran with `c135fdd` (10 of 10 units, $0.0641, no
errors). Its scores were not looked at: **do not open or ask for files in `results/`.** The test has not run. It can be repeated only
once, after a code error, and it costs money. Run nothing that needs an API key.

An independent review of these changes gave five findings and two small ones. All were fixed before `c135fdd`, but **the fixes were not
reviewed again**, so please look at them first:
- a unit file is kept after a Windows file lock (`write_json` in `api_runner.py`, `_adopt` in `api_main.py`);
- a `void` that was cut off between two files can still be published (`start` in `api_main.py`);
- a follow-up belongs to one test (`test_run`), may be repeated once, and cannot begin after that test's analysis
  (`start` and `check` in `api_main.py`, `check_follow_up` in `analyze_api_main.py`);
- analyses and their public records are numbered (`main` in `analyze_api_main.py`, `was_analysed` in `api_main.py`).

Give findings with file, line and a concrete scenario, most severe first. Say which ones you reproduced. Write "no problem found" for
a question if that is so.
1. Can a finished, paid unit be lost, run twice or refused (crash between two writes, Ctrl+C, file lock, power cut)?
2. Start rules: $0.15 and 2 hours before a new stream, started streams may finish, closing at the latest 24 hours after the deadline,
   five restarts. Does the code do exactly this, and can a run get stuck?
3. Can the follow-up be started, skipped or repeated in a way that depends on the test result, without the report showing it?
4. Public records: does a normal user who follows `docs/api_main.md` step by step ever get blocked? Which restart or voided run would
   leave no trace on GitHub?
5. "Provider gone": can it be claimed too easily, or be refused when the provider is really gone?
6. Broken characters: does the replacement change any normal reply?
7. Do the plan, `docs/api_main.md`, the study guide (section 8 of `docs/study-guide/en/07-llm-on-t4.md`) and the code contradict each other?
8. Two rules were added by the coding assistant: closing with an unfinished stream 24 hours after the deadline, and one repeat of the
   follow-up with unchanged code. Are they sound?
9. Which wrong change to the new code would no test in `tests/test_api_main.py` catch?

Any code change now must be made before the freeze. Say for each finding whether it must be fixed before the freeze or can wait.
