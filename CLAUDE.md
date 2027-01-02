# Instructions for Claude Code

Thesis and IEEE paper (Bina Nusantara University): "Learning from API Execution Experience: Self-Reflective Agentic AI
with Adaptive Concurrency Control". The user runs everything on a Windows laptop (PowerShell, `py`). No Colab any more.

Start every session by reading the "API models" section at the end of HANDOFF.md, then section 2 (rules). Read older
sections only when needed.

The user also works on this thesis in a claude.ai chat (planning, paper, bimbingan material). That chat cannot see this
session: HANDOFF.md and git are the only link between the two.

## Start and end of a session
- Start: run `git status` and `git fetch`. If the tree is clean, `git pull --ff-only` (not while a pilot is running or
  unfinished, see "Data rules"). If there are uncommitted changes, show them and ask; never stash, reset, discard or
  overwrite them on your own.
- End, or when the user says "hand off": add a dated entry to the "API models" section of HANDOFF.md, at most 10 lines
  (what changed, results, test status, decisions, open questions, next step), then commit and push.

## Rules from the user
- Ask before deciding anything (design, data, models, baselines, metrics, hyperparameters, repo layout, libraries, any
  Methodology change): give 2-3 options with a recommendation and wait.
- Never fabricate results. Report weak or contradicting results honestly.
- Reply in English, concisely, in easy language.
- Every spec and every piece of code gets an independent review by a fresh-context subagent. Also save a review prompt
  for another LLM under `reviews/<date>-<topic>-review-prompt.md` and show it in chat. Judge each point of returned
  feedback critically.
- Write tests with the code and run them before every commit. Never weaken, skip or delete a test to make it pass.
- Commit small and often, push to GitHub, keep HANDOFF.md current.
- After new code, update the study guide in both languages (`docs/study-guide/en`, `docs/study-guide/id`).
- Paper: at most 6 pages, IEEE format; author order as it is now; no e-mail addresses in the author block.

## Keys and money
- The OpenRouter key is in `.env`, which git ignores. Never open, print, copy or commit it, and never ask for it.
- Ask before every command that calls a paid API, and give the expected cost.

## Data rules
- Heavy outputs (results, logs, checkpoints, datasets) go to the Google Drive folder "Skripsi", never to git.
- Development streams are 1000-1999. Test streams are 2000-2999: never use them without an approved, written plan.
- "Which files count" in `docs/api_pilot.md` was fixed before the DR/DRC run. Do not change it after seeing results.
- While the pilot is running or unfinished, do not edit tracked files, commit or `git pull` in this folder: that would
  exclude the remaining files of the run.

## Tests
- Environment: `.venv` (Python 3.11). To rebuild it: `py -3.11 -m venv .venv`, then `.venv\Scripts\python -m pip install
  -r requirements-api.txt -r requirements.txt pytest-xdist statsmodels==0.14.6 patsy==1.0.1 pandas==3.0.5`.
- Run from the repo folder: `$env:PYTHONPATH="src"; .venv\Scripts\python -m pytest -q -n 8` (about 10 minutes).
- Needs full git history and the versions in `configs/s35_pins.json`. Passes on Windows since 2027-01-02 (1559 passed,
  11 skipped) and on Linux before that. Report new failures, do not hide them.
