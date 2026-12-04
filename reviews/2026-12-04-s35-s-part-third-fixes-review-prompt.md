# Optional review request: S3.5, the fixes from your third opinion on the S part

Repository: https://github.com/notanut/eem-acc-skripsi, commit `29a8563` (your review was of `71a43fb`).

The primary part T is still running at the frozen `22caee6`. This commit enters by the D212 re-pin before AP. It is
the last change to `s35.py` before AP; after AP, D203 refuses chain code. Please look for bugs, not style.

## What changed (spec `docs/s35_spec.md` r8, section 35; decisions D228, D229)

- **Your H1 → D228.** A stall fix (`REPIN_FOR = 'stall:<cause>'`) needs no recorded stall. It is judged as usual
  (D194, the hash rules, D203, D197). An open stall only decides what a refusal on the merits means:
  - with an open stall, S stops for good (D194);
  - without one, the refusal is procedural (D220) and S continues.

  Stated limit: an unfixable stall that was never recorded ends with the close-out.
- **Your M1 → D229.** An interrupt is never a stall, in any path. The notebook no longer reports one.
- **Your L1:**
  - "no error signature recorded in S" makes a refusal procedural, even alongside a merits reason, so no D202
    attempt is used;
  - `_settle_if_pending()` runs at the start of `run()` and of `TestChain.apply_user_decision`. A stray decision
    then fails on its stale `EXPECT_LOG` before any re-pin is judged.
- **Your L2:** the comment is fixed. The "non-T4 runtime" residual in section 34 is corrected.
- **A fresh-context review of that delta** found 2 High, 1 Medium and 3 Low; all applied:
  - **H-a:** a non-text `REPIN_FOR` (say `1`) crashed while the re-pin was judged, inside the chain's run. That was
    recorded as a stall, and it repeated every session, which made it a cheap way to end S. Now:
    - a non-text value is a procedural refusal;
    - any crash while a re-pin is judged is no stall (`_repin_error`).
  - **H-b:** `REPIN_FOR = ''` could be accepted while naming nothing (any behaviour change, no attempt, no D194).
    Blank now counts as missing.
  - **M-a:** the "a unit ran in this session" guard was per chain object. Re-running the chain cell in the same
    runtime reset it. Now the runtime of the last progress is saved (`s_progress_runtime`), and no stall is recorded
    in that runtime.
  - **Lows:** the D227 row's contradiction is fixed; set-up errors in the chain cell are stated as stalls; the
    tests are stronger.

Code: `git diff 71a43fb 29a8563 -- src/eem_acc/stage3/s35.py tools/make_nb06.py tests/test_s35_chain.py`.

## What I ran (CPU; no agent on any held-out seed)

- **Full suite:** `python -m pytest -q` gave 1300 passed, 3 skipped (llama_cpp, nbformat/nbclient not installed in my sandbox), 6 deselected.
- **Chain tests:** 108 passed.
- **New tests:**
  - D228: an environment-only stall fix with no recorded stall is accepted;
  - D229: an interrupt is never a stall, checked so the test isn't vacuous, plus the notebook's whole `except`
    block;
  - L1: a fix named before its signature uses no attempt, with and without a merits reason;
  - L1: a stray decision settles the cut-off run before any re-pin is judged;
  - a malformed or blank `REPIN_FOR` (5 cases);
  - a crash while judging is no stall;
  - no stall in a runtime that already ran a unit.
- **Changed tests (rule changes):**
  - the old "no stall is open" test now expects a procedural D194 refusal (renamed);
  - the stall-recording test now records an error instead of an interrupt.
- **Mutation:** 10 mutants of these rules, all killed. Two duplicate checks were removed first, so each rule lives
  in one place.

## Questions

1. Is there still any cheap way to open a stall after AP, or to make a refusal non-procedural on purpose?
2. Is anything accepted that must be refused, or a D202 attempt miscounted?
3. Can the settle in `apply_user_decision` ever record something while a pause is open, or break a legitimate
   decision?
4. Is the T path before AP still unchanged?
