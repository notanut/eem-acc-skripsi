# Review prompt: multi-stream pilot (paste into another LLM with the files)

Files: experiments/pilot_openrouter.py, src/eem_acc/stage3/llm/openrouter_backend.py, tests/test_openrouter_pilot.py
(repo https://github.com/notanut/eem-acc-skripsi).

A first pilot with deepseek/deepseek-v4.1-flash-1214 on development stream 1000 solved 19/20 tasks without memory and
20/20 with error-note memory (the local 7B solved far fewer). `--seeds 1002 1003 1004 1005 1006` checks whether this
ceiling holds. It is a development check, not a result: provider not pinned, word-count tokenizer, bag-of-words
embedder, JSON mode instead of a grammar.

Please check: (1) can the shared spend limit be bypassed? (2) can test streams be used? (3) are the combined totals
right and is paid data kept after a crash? (4) which of the shortcuts could change the conclusion about the ceiling?
Report concrete findings with a failure scenario, most severe first.
