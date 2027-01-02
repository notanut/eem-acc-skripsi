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

3. Freeze: after the supervisor's answer and the user's approval, set `test_approved` to `true`, run all tests, fill in section 11 of the
   plan, commit and push. From here on only documentation may change.
4. Paid, about $0.75, limit $3.00, about 3 hours, at most seven days: the test.

       .venv\Scripts\python experiments/run_api_main.py start test
       .venv\Scripts\python experiments/run_api_main.py continue test

   `continue` is for after a stop. `status` is free. `raise test` lifts the limit to $6.00, once.
5. Close it. This writes the sha256 of every file to `docs/evidence/api_main/`. Commit and push that file.

       .venv\Scripts\python experiments/run_api_main.py close test

   Closing works only for a reason in the plan: all units done, limit reached, seven days over, a price above the cap, or the provider gone
   (add `--provider-gone "what happened"`).
6. Decide on paying for the follow-up with 12 extra steps (about $0.10, limit $0.50), **before** step 7. `start longer` runs it.
7. Free: the analysis. It refuses to run if the list of step 5 is not on GitHub or a file differs from it.

       .venv\Scripts\python experiments/analyze_api_main.py run test

If a code error that can change results is found before step 7: `void test --reason "..."`, repair, freeze again, `start test`. This is
possible once. The money and days already used still count.

Results are in `results/api_main/`, which Git ignores. Copy that folder to the Drive folder "Skripsi" after every run. While a run is
going, change nothing in `src`, `experiments` or `configs`.
