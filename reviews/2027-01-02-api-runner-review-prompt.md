# Review prompt: resumable API runs with one provider

Repo: https://github.com/notanut/eem-acc-skripsi. Read `docs/api_runs.md` first, then `src/eem_acc/stage3/llm/api_runner.py`,
`api_text.py`, `openrouter_backend.py`, `experiments/run_api.py`, `configs/api_run.json` and `tests/test_api_runner.py`.
The code runs an LLM agent through a paid API on Windows. It must survive crashes, never pay twice for a finished unit, never
pass the spend limit, and never mix code versions or providers in one run. Nothing has been run with a real key yet.

Check, with a concrete failure scenario for each finding, most severe first:
1. Money: can any crash, retry, odd reply, price change, raised limit or second process pass the limit or hide a paid call?
2. Resume: can a partial or damaged unit count as complete, a finished one be paid again, or a unit be stuck for good?
3. Identity: what could differ between two parts of one run without being refused (code, libraries, provider, settings)?
4. Blinding: does anything printed or written to the logs reveal task success?
5. Tokenizer and embedder: do they match the Qwen study where claimed? Does `truncate` ever exceed its limit?
6. Is every sentence of `docs/api_runs.md` true of the code? Which tests would still pass if the code were wrong?
