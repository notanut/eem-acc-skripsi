# Review prompt: API cost pilot (paste into another LLM with the three files)

Files: src/eem_acc/stage3/llm/openrouter_backend.py, experiments/pilot_openrouter.py, tests/test_openrouter_pilot.py
(repo https://github.com/notanut/eem-acc-skripsi).

Context: a thesis agent loop (one JSON action per reply; arms C0 = no memory, C2 = error-note memory) ran a local 7B
model. This pilot sends the same loop to deepseek/deepseek-v4.1-flash-1214 through OpenRouter from a Windows laptop to
measure the real cost per task on a development stream. It is not a confirmatory experiment.

Please check: (1) can it spend much more than --max-usd, or report less than was billed? (2) can the API key reach a
file or the console? (3) what would break on Windows? (4) what would make the cost estimate misleading for the full
study? (5) what must change before a confirmatory run with API models (determinism, provider pinning, JSON mode vs.
grammar, reasoning disabled, new test streams)? Report concrete findings with a failure scenario, most severe first.
