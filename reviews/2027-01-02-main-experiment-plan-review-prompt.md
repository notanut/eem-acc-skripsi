# Review prompt: plan for the main DeepSeek experiment

Repo: https://github.com/notanut/eem-acc-skripsi. Read `docs/api_main_experiment_plan.md`, then `docs/api_runs.md`,
`docs/stage3_design.md` (RQ1 endpoints), `src/eem_acc/stage3/analysis/stats.py` and the "API models" section of `HANDOFF.md`.
It is a thesis and a 6-page IEEE paper. The plan must be fixed before any test stream is used. Nothing has been run for it.

Check, with a concrete scenario for each finding, most severe first:
1. Is the main question answered by H1, and are the secondary claims worded no stronger than their tests allow?
2. Are the test, the order of tests, the handling of C2 against DR, and the power figures right? Recompute what you can.
3. Could any rule let someone choose streams, files, arms or wording after seeing results? Can two people following it differ?
4. Are the stop, rerun and missing-data rules complete? Could dropped streams favour EEM?
5. Is everything known from the pilots disclosed, and is anything presented as more certain than it is?
6. Do cost, time and "what must be built" match the code? What is missing?
7. What would a sceptical IEEE reviewer attack first, and what is the cheapest fix before the run?
