# Second-opinion review request: S3.5, the fixes from your review of the S part

Repository: https://github.com/notanut/eem-acc-skripsi, commit `71a43fb` (your review was of `6d28168`).

The primary part T is still running at the frozen commit `22caee6`. This commit enters by the D212 re-pin before the
primary analysis (AP). After AP a change to `s35.py` is refused (D203), so this is the last chance to fix the S
rules. Please look for bugs, not style.

## What changed (spec `docs/s35_spec.md` r7, section 34; decisions D226, D227)

- **H1 → D226 (a revert keeps what it cannot replay).** In `_adopt_after_ap`'s revert branch:
  - a Drive / I/O verdict waits once for a fresh runtime (`ChainRetry`, D217);
  - any other failing replay keeps the unit. It is marked `failed` in the manifest, so the runner skips it before any
    discard. It is listed in `RP.kept` and in the adoption record's `kept`, and settled (`_settled`, used by
    `_s_due` and `_s_units`). It is left out of later D197 comparisons, and the S export carries its stored payload
    as `kept_unverified`;
  - adoption records after AP now carry the real `rerun` (reason `not finished`) and `kept` lists.
- **M1 → D227 (stalls are recorded).**
  - When an S session cannot start a unit, the notebook calls `note_stall` and the chain records `ST`. That covers
    `STOP` after AP, and an error or interrupt that is no chain rule before any S unit finished or failed.
  - `REPIN_FOR = 'stall:...'` counts only while a stall is open (`_open_stall`). Otherwise it is refused on
    procedure, and nothing else is decided. Under D220 such a refusal uses nothing and doesn't stop S.
  - A stall closes when an S unit finishes or fails (`_progressed`, `s_progress_at`), or when a tier or an adopted
    re-pin is recorded.
- **L1 (after the end).** Once an `S` entry with `last` exists:
  - `next_step` gives `G`, then `done`;
  - `_check_freeze_after_repin` only logs;
  - `_adopt_after_ap` returns `[]`;
  - `G` records its commit.
- **L2 (record before marks).**
  - `_s_units` announces the run (`s_pending`) before `run_units`, and saves the halts right after it.
  - `_settle` reads every signature, writes one `SF`, then marks.
  - `_settle_pending` (at the start of `_do_S`) settles a run that was cut off, as the runtime it ran in.
  - The marks of settled units are re-applied before a tier's units run again.
  - Stated limit: if `run_units` itself raised, the halts are unknown, and the halted units count as plain failures.
- **Notebook 06 chain cell:**
  - the vocabulary load moved inside the `try`;
  - `stall()` is called on `STOP`, on a non-chain error, and on `KeyboardInterrupt`;
  - before AP, `note_stall` does nothing.
- **Wording:** section 12 now says the re-runs run right after the next tier's budget check. It also says that a fix
  landing after the last tier has started re-runs nothing (D224). Section 34 states the remaining human choices.

## A fresh-context review of this delta, applied before this commit

- **H-1:** S could start after a blind stop. L1's end check missed AP → G after a stop, so a refused re-pin and its
  revert led to `S`. Now S has ended with an `S` `last` entry, a `G`, or a blind stop after AP, and `_do_S` refuses
  to run after a stop.
- **H-2:** stale verify verdicts.
  - A refused re-pin's D197 replay stored `False` verdicts. `_verify_mismatches` read them at the revert commit and
    archived those units (S) or logged deviations (T).
  - Now only verdicts of the current commit count, and kept units never count.
- **M-1:** stalls you could cause with one click. Now:
  - an error counts only inside the chain's `run()`, so a stray `USER_DECISION` or `EXPECT_LOG` error does not;
  - an interrupt counts only inside a started S run with no progress;
  - `LeaseHeld` never counts, including at start, where the notebook passes `STOP_ERR`.
- **Lows:**
  - L1: the progress snapshot is taken after the retry marks;
  - L2: a cut-off run is settled at the start of `run()`, before any re-pin is judged;
  - L3: "once kept, always kept" (stated);
  - L4: an adoption record after AP is written once;
  - L5: more tests.
- **Redundant code removed** (each found as a surviving mutant):
  - the re-apply of marks, since a failure already leaves a unit's last status `failed`;
  - the settle call in `_do_S`, since `run()` settles first.

Code: `git diff 6d28168 71a43fb -- src/eem_acc/stage3/s35.py tools/make_nb06.py tests/test_s35_chain.py`.

## What I ran (CPU, my workspace; no agent ran on any held-out seed)

- **Full suite:** `python -m pytest -q` gave 1288 passed, 3 skipped (llama_cpp, nbformat/nbclient not installed in this sandbox), 6 deselected.
- **Chain tests:** 96 passed.
- **New chain tests: 20 functions, 21 cases.**
  - D226: keep, for a header difference and for a divergence; wait then keep; not compared by a later fix; kept
    stays kept; the export; a crash after the revert record before its marks;
  - D227: a procedural refusal and S continues; when a stall is recorded and when it closes; a later session's
    progress closes it; none during a pause or after the end; no stall from one click;
  - L1: nothing acts after the end; G after a `Z`; no S after a blind stop;
  - L2: a crash after the run; a cut-off run settled as its own runtime; settled before a re-pin is judged;
  - also: a retried unit failing again is progress; verdicts of another commit are no mismatch.
- **Changed tests:**
  - three earlier stall tests now record a stall first, since they predate D227;
  - two stall tests mark the chain's run as started (M-1);
  - the review-H1 crash test now also checks that the adoption record is written once;
  - the bundle test expects the new `kept` total;
  - the fake's `export_s` takes `kept`.
- **Mutation check:** 26 mutants of the new rules, all killed.
  - Three survived at first: kept units still compared by D197; progress not closing a stall; a cut-off run settled
    as the wrong runtime. I strengthened the tests until all three were killed.
  - One mutant was rewritten because it didn't parse.
  - Two more survived after the delta review, and both showed redundant code, which I removed.
- **Fresh-context review of this delta:** 2 High, 1 Medium, 5 Low, all applied; see the section after this list.

## Questions

1. Does D226 hold in every crash window? Consider a crash after `RP` and before the marks or plan writes, and a
   second revert later. Can a kept unit ever re-run, or be counted as failed, done or accepted?
2. Is D227 airtight? Could a human still end S at will after AP? Could a real stall fail to be recorded, so that a
   needed environment fix is refused? I see two residuals: a stall the user provokes (a non-T4 runtime), and an
   interrupt before any unit finishes. Are they acceptable as stated in section 34?
3. L2: can `s_pending` cause a double count, a missed failure, or a wrong runtime? Cases: a pending run of an
   earlier tier (a due re-run), the D201 path, a halt.
4. Is the T path before AP still unchanged, including the notebook's vocabulary load now inside the `try`?
5. Blinding: `ST` keeps `kind` and `error_type`, `RP.kept` becomes a count, and the adoption totals gain `kept`.
   Is anything else leaking?
