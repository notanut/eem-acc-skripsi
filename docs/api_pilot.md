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

If a run stops, it prints the command that continues it with the arms and the money that are left. Keep all files: an
arm of a stream counts once, from the file where it is complete; a partial arm (under `stopped`) is never used.

Each run stops if it has spent $0.50 (`--max-usd`); one call can go slightly past the limit. Send back the new
`results\pilot_api\pilot-*.json` files (they do not contain the key). Update later with `git pull`.

Pilot shortcuts, to be decided before any confirmatory run: word-count tokenizer for the context limit,
bag-of-words embedder instead of MiniLM, JSON mode instead of the local grammar, provider not pinned.
