# Review prompt: fixes to the API pilot before the DR/DRC run

Repo: https://github.com/notanut/eem-acc-skripsi. Files: experiments/pilot_openrouter.py,
src/eem_acc/stage3/llm/openrouter_backend.py, tests/test_openrouter_pilot.py, docs/api_pilot.md.
These changes answer your review of commit 4766589: the command after a stop now lists only the unfinished arms
(--first-conditions) and the money really left; cost_usd includes billed failed attempts; each LLM call has its task and
step; the stamp has the real commit on Windows, and local changes are recorded; C0 is run together with DR and DRC.
Rule for the analysis: an arm of a stream counts once, from the file where it is complete; partial arms are never used.
Check: (1) can any stop or resume lose paid data, pay twice for a finished arm, or exceed the limit by more than one
call? (2) is the printed PowerShell command always usable? (3) are costs and call positions right with retries, billed
failures, format-error fallbacks and reflections? (4) is the analysis rule unambiguous? Report concrete findings with a
failure scenario, most severe first.
