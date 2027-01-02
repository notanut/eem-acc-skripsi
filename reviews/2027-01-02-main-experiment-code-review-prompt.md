# Review prompt: code of the main DeepSeek experiment

Repo: https://github.com/notanut/eem-acc-skripsi. The plan `docs/api_main_experiment_plan.md` is approved; review the code against it.
Read `src/eem_acc/stage3/llm/api_main.py`, `experiments/run_api_main.py`, `experiments/analyze_api_main.py`,
`configs/api_main_test.json`, `tests/test_api_main.py`, and as context `src/eem_acc/stage3/llm/api_runner.py` and
`src/eem_acc/stage3/analysis/stats.py`. Nothing has been run with a model. The test can be run only once and costs money.

Give findings with file, line and a concrete scenario, most severe first:
1. Do the tests match section 5 (larger of two p values, worst case, H1 before S1 and S2, Holm, fewer than 10 streams)?
2. Can a run pass the spend limit or the deadline, get stuck, or end in files the analysis refuses after the money is spent?
3. Can a score, or the cost of one arm, be seen before the analysis?
4. Can streams, files or arms be changed after seeing results without the checks noticing?
5. Are steps, repeated mistakes, cost and the "within each step limit" counts computed as described?
6. Does the larger step limit touch anything except the follow-up?
7. Which wrong change to the code would no test catch?
