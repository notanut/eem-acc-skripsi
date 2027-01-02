# Review prompt: making the code give the same results on Windows

Repo: https://github.com/notanut/eem-acc-skripsi. 147 tests failed on Windows and passed on Linux. Causes: line endings in files
that are checked by sha256, asyncio's 15.6 ms clock tick on Windows (simulated timers fired too early), and paths.
Read `src/eem_acc/__init__.py`, `src/eem_acc/stage3/llm/fsio.py`, `.gitattributes`, `tests/conftest.py`, `tests/test_windows.py` and the
small edits in `tests/test_s34.py`, `tests/test_s33b_embed_setup.py`, `tests/test_study_guide.py`.
Limits: the modules in `PROTOCOL_FILES` of `src/eem_acc/stage3/s34.py` are frozen, because the finished Qwen study used them.

Check, with a concrete failure scenario for each finding:
1. Does anything change on Linux, where the published results were made?
2. Is the clock fix complete (Python 3.11 and 3.15, threads, a loop inside a loop), and does it leave other loops alone?
3. Was any test weakened? Does the change in `conftest.py` hide a real Windows problem in code that will run on Windows?
4. Can the retry in `atomic_write` lose data, hang, or hide a real permission error?
5. Does `.gitattributes` change what is committed, or harm an existing checkout?
