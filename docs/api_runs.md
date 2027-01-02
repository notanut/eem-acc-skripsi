# API runs: one provider, real tokenizer and embedder, safe to stop

`experiments/run_api.py` replaces the pilot script for new runs. Development streams only (1000-1999); test streams are
refused. Nothing here is a result by itself. Settings are in `configs/api_run.json`.

| Part | Pilot | Now |
|---|---|---|
| Provider | any, changed between calls | Parasail only (`parasail/fp8`), no fallback; a reply from another provider stops the run |
| Token counts | word count | DeepSeek's own tokenizer, pinned revision |
| Embedder of EEM | bag of words | MiniLM, same model files and library versions as the Qwen study |
| Reply format | free; JSON mode (`json_object`) only after a format error | the same as in the pilot |

Parasail was chosen on listed price, stated precision, seed and JSON support and uptime, not on task success. Seed 0 and
temperature 0 are sent, but replies can still differ between runs. The Qwen study used a grammar where this uses JSON mode.

## Install (once, free, about 1 GB)

    py -3.11 -m venv .venv
    .venv\Scripts\python -m pip install -r requirements-api.txt -r requirements.txt
    .venv\Scripts\python experiments/run_api.py setup

## Use

    .venv\Scripts\python experiments/run_api.py new --seeds 1011 --conditions C0 C2 --max-usd 0.10
    .venv\Scripts\python experiments/run_api.py status
    .venv\Scripts\python experiments/run_api.py continue RUN_ID

`new` and `continue` cost money. `status` is free, and can be used while a run is going. Task scores are never printed.

## What is saved, in `results/api_runs/<run id>/`

- `run.json`: the command, streams, conditions, settings, code commit and library versions. Never changed.
- `units/<stream>-<condition>.json`: one file per finished unit (one condition on one stream), written in one step.
- `ledger.jsonl`: one line before and one after every request, so a crash cannot hide a paid call.
- `attempts.jsonl`: every start and end of a unit, and every change of the limit.

## Rules the program enforces

1. A finished unit is never run again. An unfinished one starts again from its first task; its partial result is not used.
2. A unit may be started again at most twice after an error, a crash or Ctrl+C. Stops at the spend limit and outages (no
   connection, no credit, a refused key, a busy or failing server) do not count, but after ten outages in one unit it is
   given up. On a busy server the program waits up to about three minutes before it stops. Failed requests that may have
   been billed are tried at most three times and count towards the limit.
3. `src`, `experiments` and `configs` must be committed, and must be the same as when the run began. Python, NumPy,
   tokenizer and embedder versions must be the same too. Commits that only change documentation are allowed.
4. A request is sent only if its highest possible cost still fits under the limit. If the real cost is unknown, that
   highest cost is counted. The bound uses twice the listed price of 2 January 2027, which is also sent as the highest
   price we accept. If a call is dearer anyway, the run is closed for good and a new one is needed.
   Requests refused with HTTP 400-405, 409, 413, 422, 429 or 503 count as free; this is an assumption about billing.
5. Two programs cannot work on the same run.
6. A damaged unit file, or one of another run, stops the program before anything is paid.
7. Within a stream, conditions run in an order drawn from the stream number.
