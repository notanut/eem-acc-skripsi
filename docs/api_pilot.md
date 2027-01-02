# API cost pilot on Windows (DeepSeek V4.1 Flash through OpenRouter)

Measures what one task really costs, without and with EEM. It uses a development stream only; it is not a result.

1. Install [Python](https://www.python.org/downloads/) (tick "Add python.exe to PATH") and [Git](https://git-scm.com/download/win).
2. At openrouter.ai, add a few dollars of credit and create an API key. Set a credit limit on the key.
3. In PowerShell:

       git clone https://github.com/notanut/eem-acc-skripsi
       cd eem-acc-skripsi
       py -m pip install numpy
       notepad .env

4. In Notepad write one line, `OPENROUTER_API_KEY=your-key`, save, close. Git ignores this file; never send it.
5. Run one task, then one full stream of 20 tasks:

       py experiments/pilot_openrouter.py
       py experiments/pilot_openrouter.py --tasks 20

6. Check the result on five more development streams (about $0.10, roughly a quarter of an hour):

       git pull
       py experiments/pilot_openrouter.py --tasks 20 --seeds 1002 1003 1004 1005 1006

7. Run the two documentation arms (DR: free documentation refresh; DRC: charged lookup) on the same five streams,
   together with a new no-memory run (C0). API replies do not repeat exactly and providers change, so compare DR and DRC
   only with the C0 of this run; the old C0 shows how much C0 alone varies between days.

       git pull
       py experiments/pilot_openrouter.py --tasks 20 --seeds 1002 1003 1004 1005 1006 --conditions C0 DR DRC

If the run stops, it prints the command that continues it. Do not `git pull` before continuing. If the window closed
or the laptop restarted, nothing is printed: do not start again, send the files you have and ask for the command (at
most the arm that was running is lost, about $0.02).

Which files count (fixed on 2 January 2027, before any result of this run was seen):

1. This run is every file, whatever command made it, that has: a date of 2 January 2027 or later in its original file
   name; `dev_seed` 1002-1006; `n_tasks` 20; `model` `deepseek/deepseek-v4.1-flash-1214`; `local_changes` false (`null`
   does not count as false); and a `code_commit` with the same code as `34c47e2`, that is, this prints nothing:
   `git diff --stat 34c47e2 <code_commit> -- src experiments configs`.
   The files of 27 December are not part of it; their C0 is only a check of how much C0 varies between days.
2. Apply rule 1 first. Then each arm of a stream counts once: from the earliest remaining file that lists it under
   `conditions`. Later copies are reported but not used.
3. Earliest means the smallest date and time in the original file name (`pilot-YYYYMMDD-HHMMSS-s...`); with the same
   time, no suffix comes before `-2`, and `-2` before `-3`. If files are sent, send the whole `results\pilot_api` folder
   as one zip, so names stay original. A file whose original name is unknown is left out and reported.
4. Anything under `stopped` is never used, even if its `raw_result` is complete.
5. All tables and comparisons use only the streams where C0, DR and DRC are all complete; their number is reported.
6. Files from 2 January 2027 or later that fail rule 1 are left out and reported. Their arms are run again once; the
   rules are not relaxed.
7. After any stop, the run is continued with exactly the arms of 1002-1006 that are not complete yet, whatever the
   results so far look like. The run is closed when every arm is complete; later files do not count.

Each run stops if it has spent $0.50 (`--max-usd`); one call can go slightly past the limit. Send back the new
`results\pilot_api\pilot-*.json` files (they do not contain the key). Update later with `git pull`.

Pilot shortcuts, to be decided before any confirmatory run: word-count tokenizer for the context limit,
bag-of-words embedder instead of MiniLM, JSON mode instead of the local grammar, provider not pinned.

New runs use `experiments/run_api.py` instead (`docs/api_runs.md`), which replaces these shortcuts except JSON mode.
