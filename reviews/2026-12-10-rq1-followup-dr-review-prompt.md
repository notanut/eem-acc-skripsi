# Review prompt: RQ1 follow-up, the documentation-refresh arm DR (2026-12-10)

You are a skeptical reviewer with fresh context. The repository (https://github.com/notanut/eem-acc-skripsi) is a
thesis on LLM agents (Qwen2.5-7B-Instruct, 4-bit, on a Colab T4) that call a synthetic API whose interfaces drift.
RQ1 compared C0 (ReAct, no memory), C1 (reflection retrieval), C2 (EEM, a structured error memory) and C3 in a blinded
test phase (S3.5, finished; EEM did not help). A strict reviewer asked whether simply refreshing the documentation
after a failure would be enough. The pre-specified follow-up adds one arm, DR.

Read:
1. `docs/rq1_followup_design.md` (question, arm, units, identity check, tests H-DR1/H-DR2, descriptives).
2. The DR parts of `src/eem_acc/stage3/agent/loop.py` (`Agent.__init__`,
   the error branch of `Agent.run_task`, `run_rq1_unit`) and `memory.py` (`CONDITIONS`, `make_memory`).
3. `tools/make_nb07.py` and `notebooks/07_rq1_followup.ipynb` (derived from the proven S3.5 notebook 06).
4. `experiments/analyze_rq1_followup.py`.
5. Tests: `tests/test_rq1_followup_dr.py`, `tests/test_make_nb07.py`, `tests/test_analyze_rq1_followup.py`, and the
   scope guard `test_after_the_freeze_only_the_followups_changed_s34_behaviour_modules` in `tests/test_s35_chain.py`.

Check:
1. **Correctness.** Which errors get the documentation block (non-transient errors on a resolvable operation,
   including a moved operation called by its old name and HTTP 200 error bodies; not unknown routes, not
   `get_api_docs`)? Is the text exactly what the documentation tool returns? Can DR change C0–C3 behaviour, prompt
   hashes or the replay of stored units?
2. **Fair comparison.** DR runs later, at a new commit, against stored C0/C2 test units. Are the units identical
   except for phase and condition (params, stream knobs, seeds)? Are the platform epoch check and the replay of a
   stored C0 unit enough to tie the new runs to the old platform and behaviour? Is a free refresh (no step, no LLM
   call, no lookup counted) a reasonable baseline, and is that stated?
3. **Analysis.** Paired exact one-sided sign-flip tests, Holm over two, one-sided α = 0.025; repeat-exposure
   definition identical to the RQ1 analysis; documentation calls counted from steps; stops if streams are missing or
   the platform epoch is not 0.
4. **Notebook.** Anything that would fail on Colab compared with notebook 06 (paths on Drive, the session file, the
   plan's frozen commit, resuming after a lost runtime, the export).
5. **Pre-specification.** Is any choice results-driven or missing (e.g. what counts as "superior", what happens if a
   unit fails)?

Output: findings tagged BUG / UNFAIR / DESIGN / MINOR with file:line, evidence and a concrete fix. Do not edit files.
