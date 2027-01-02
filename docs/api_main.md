# How to run the main DeepSeek experiment

The plan, with all reasons and rules, is `docs/api_main_experiment_plan.md`. This page is only the steps. Streams, arms and limits are
in `configs/api_main_test.json`; model, provider, prices and EEM settings in `configs/api_run.json`. Nothing can be chosen on the
command line. Scores are never printed before the analysis.

**Steps marked "paid" cost money: run them only after the user has said yes.**

1. Free: check the streams without a model.

       .venv\Scripts\python experiments/run_api_main.py streams

2. Paid, about $0.08, limit $0.30: the rehearsal on two development streams. Then the free check, which shows no scores.

       .venv\Scripts\python experiments/run_api_main.py start rehearsal
       .venv\Scripts\python experiments/analyze_api_main.py check rehearsal

3. Freeze: after the supervisor's answer and the user's approval, set `test_approved` to `true`, run all tests, commit and push.
   From here on only documentation may change.
4. Free: start the test. This sends nothing. It writes a record with the code commit to `docs/evidence/api_main/`. Put that commit, the date
   and the run id in section 11 of the plan, then commit and push both files.

       .venv\Scripts\python experiments/run_api_main.py start test

5. Paid, about $0.75, limit $3.00, about 4 hours, at most seven days: run it, and use the same command after a stop. `status` is free.
   `raise test` lifts the limit to $6.00, once. No new stream starts with less than $0.15 or 2 hours left; a started stream may
   always be finished, unless the limit is reached. Ctrl+C costs no restart, but the unit starts again and is paid again; stop after a "stream finished" line if you can.

       .venv\Scripts\python experiments/run_api_main.py continue test

6. Close it, with the decision on paying for the follow-up with 12 extra steps (about $0.10, limit $0.50): `yes` or `no`. This writes the
   sha256 of every file to `docs/evidence/api_main/`. Commit and push that file.

       .venv\Scripts\python experiments/run_api_main.py close test --follow-up yes

   Closing works only for a reason in the plan: all units done, limit reached, seven days over, a price above the cap, or the provider gone
   (add `--provider-gone "what happened"`; it needs the same refusal, 404, 5xx or another provider, in 3 attempts in a row over 24 hours). Do not close inside a stream if it
   can still be finished: one missing C2 unit costs the tests much of their power.
7. If the answer was yes: `start longer`, commit and push its record, `continue longer` (paid), `close longer`, commit and push. Do this
   before step 8: after the analysis of the test, nothing about the follow-up can be changed. If it cannot be run or finished, add
   `--without-follow-up "the reason"` to `run test`; the report shows the reason.
8. Free: the analysis. It refuses to run if a record is not on GitHub or a file differs from it. Commit and push the record it writes.

       .venv\Scripts\python experiments/analyze_api_main.py run test
       .venv\Scripts\python experiments/analyze_api_main.py run longer

If a code error that can change results is found before step 8: `void test --reason "..."`, commit and push its record (also if the
test is not repeated), repair, freeze again,
`start test`. This is possible once, and only with changed code. A follow-up of the voided test no
longer counts; the new test needs its own. A follow-up can also be voided and repeated once. The money and days already used still count.
Never delete, rename or edit a file in `docs/evidence/api_main/`: the program or the analysis may then refuse to go on until it is
restored.

Results are in `results/api_main/`, which Git ignores. Copy that folder to the Drive folder "Skripsi" after every
session, also when a run is not finished. If the folder of a started test or follow-up is lost, the program refuses every later start
of that kind and the analysis until it is restored. While a run is going, change nothing in `src`, `experiments` or `configs`.
