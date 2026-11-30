I'll check out `810d9d7`, read `s35.py`, the notebook builder and the tests against the S3.4 base classes, run the suite, then probe each of your seven questions.

I reviewed `810d9d7` and found no High, 2 Medium and 3 Low, plus one decision for you. Both Mediums are about finished T units being re-run, which is the unrecoverable kind of mistake. The fixes are small, but I'd apply them before the `s35-freeze` release.

What I checked:
- The 37 chain tests pass in my workspace.
- I reproduced three behaviours with the repo's fake-platform harness and the real runner:
  - a re-run before any budget check (M2);
  - a doubled divergence count after a crash (L1);
  - the export reproducing `primary_hash` when done units are present (Q6).
- The git rebuild of the S3.5 snapshot (`s35.sources_at`) equals the live sources exactly.

## Medium

**M1. A finished T unit can be re-run from scratch, with no `Z` count, no deviation record and no budget check** (`s35.py:584-590`, `:635-637`; `s34.py:82`).
- **What happens:**
  - At any re-pin, a unit whose adoption fails for an "I/O reason" (`IO_REASONS`) is put in `rerun` and left out of `replay_diverged`. The I/O reasons include `header differs`, `OSError`, `TimeoutError` and `CacheError: unreadable`.
  - So the `Z` doesn't count the unit, and `accept` doesn't report it.
  - At the next sweep, `run_phase` sees a result made at the old commit with no adoption record. It archives the result and its cache (`runner.py:604`), then runs the unit again from scratch.
- **Scenario:**
  - During the D212 re-pin, which is certain to happen, about 101 T units are replayed from Drive.
  - A transient Drive read error inside `verify_replay` comes back from `Platform.verify` as `"OSError: …"` (`s34_platform.py:98`).
  - That held-out unit is then re-run at full GPU cost, and a second draw replaces its result. Nothing in the pause text or the deviation list shows it.
  - The same happens to every unit made before an accepted backend change, at any later re-pin.
  - The test at `test_s35_chain.py:175` treats this as intended ("an I/O reason: re-run, no Z"). That was fine for S3.4's dev data; it isn't for held-out units.
- **Fix:**
  - For T plans before AP, a transient reason (`OSError`, `TimeoutError`, `PermissionError`, `JSONDecodeError`, `CacheError`) should raise `ChainRetry` before that plan's adoption is written. Adoption is then retried next session and nothing is re-run.
  - `header differs` should be counted in the `Z` like a divergence, so `accept` is explicit and the re-run is reported as a deviation.
  - Keep `not finished` as it is: units with no result, such as S units and units accepted as failed.

**M2. Re-runs that become due after a block's check run before any check** (`s35.py:396-409`).
- **What happens:** the check runs only while the block's phase is not yet in `t_started`, and `_sweep(k)` comes after it. A re-pin or a `Z accept` in the middle of a block therefore re-runs units of earlier blocks unchecked.
- **Reproduced:**
  - Block 2 started, then got an `X`.
  - I re-pinned with a block-1 unit not adopted, and set used to 59.9 h.
  - The block-1 re-run and the rest of block 2 ran, and the first pause was `B` before block 3.
- **How big it gets:** a behaviour fix for an `X` shows "N units replay differently" in its `Z`. The only answer is `accept`, so all N re-run at once.
  - The model leaves about 16 h of slack at T's end (T ends at 39.5 h; the hand-over check is at 43.5 h of 60).
  - So it is unlikely to break the budget, but it can quietly use up the tier-1 reserve.
- **Fix:** in `_do_T`, if `_pending(k)` holds units that weren't counted in this block's check, run the check again before `_sweep`. Project those units plus the block's units not yet done.
- H's sweep before the hand-over check matches section 13 ("after every retry").

## Low

**L1. A crash inside `adopt_repinned` double-counts divergences** (`s35.py:593-595`).
- The adoption record is appended before the new plan version is written. After a crash between the two, the next session appends it again.
- `replay_diverged` is a list built from all records, so I got `[u1, u1]`, and the `Z` said "2 finished units replay differently" for one unit.
- Fix: deduplicate with a set, or skip records already present for the same phase and target commit.

**L2. Two bundle fields go beyond "as of the last completed block"** (`s35.py:827-828`, `:835-836`).
- `not_verified` and `audit_hits` are live totals over every finished unit. If verification fails across the board in a session (a broken key source, say), `not_verified` equals the live count of finished units in the middle of a block. Section 15 hides exactly that count.
- `adoptions` gives adopted and re-run counts per block, although the log deliberately avoids per-plan counts (`:598`).
- Fix:
  - give verify and audit as totals over completed blocks, or as yes/no;
  - give adoptions as totals.

**L3. Test gaps.**
- `units_from_export` is never tested with done units; the end-to-end test rebuilds the units by hand. My probe passes; switch the end-to-end test to use it.
- There is no test that `s35.sources_at(commit)` equals `protocol_sources()`. I checked it by hand, and it passes.
- `progress()["next_block_fits"]` ignores pending re-runs (`:737-739`), so it can say "fits" just before a `B`.

## Answers

1. **State machine:**
   - **Checked:** P→T→H→W→AP→G, with Q, B, X, W and Z pauses, a Z re-opening a B, answers in the same session as a re-pin, and crashes at each write.
   - **Fine:** none of these left the chain stuck, skipped a unit, or reached AP unsettled. AP's guard holds, and the re-opened B stale-numbers case corrects itself.
   - **Wrong re-runs:** only M1. **Bad crash window:** only L1.
2. **Budget:** yes, it's a faithful reading of section 13, and D214's charge is conservative as stated. Hours are spent with no check before them only in three cases:
   - the M2 re-runs;
   - retries in the middle of a block, which is by design and stated in section 15;
   - after a blind `stop` (the decision below).
3. **Blinding:**
   - **Clean:** I found no leak of outcomes, of cost or time per unit or per condition, or of unit ids. Hours appear only on `B`, `H` and `G`.
   - **Closed:** the runner's progress line is a no-op, the log is redacted, and the redaction catches ids whose digits became `#`.
   - **Not clean:** the two L2 fields.
   - **Minor and acceptable:** an error signature can name a code path, such as the memory module.
4. **Retries and halts:** both are correct.
   - Continuing after a halt costs at most one block: a failed unit keeps its cache, so its retry resumes cheaply.
   - Marking retries per unit is S3.4's rule without its re-enabling of accepted units.
5. **Freeze:**
   - **Protocol coverage:** nothing that matters is missing.
   - **D212 re-pin:** it gives exactly one `Z`.
     - That `Z` names `stage3/s35.py:<module>` plus each changed method, not just "s35.py".
     - If notebook 06 changes in the same commit (section 16 needs a close-out cell for S), the same `Z` names it too.
     - The commit must not touch `analysis/*.py` or anything behind `FREEZE_HASHES`.
6. **AP and the export:** yes, in all three cases. Failed and never-run units are covered by an existing test. Done units are covered by my probe: the hash is equal and no float differs.
7. **D214–D216:** no concrete problem.
   - Wording for D216: `llm/embed_setup.py` is also outside the protocol and is used by notebook 06.
   - That is fine, because the embedder's id and versions are in the header and backend checks. D216 should say so.

## Decision for you

After a blind `stop`, H's sweep still re-runs pending units, i.e. units a re-pin didn't adopt (`s35.py:474`). Those are often the re-runs whose cost triggered the `B` pause in the first place. Two options:
- **Keep it and state it:** T must be settled before AP.
- **Let `stop` leave them not done** and drop their streams. AP's complete-stream rule already handles that, but AP's guard would then need to treat these units like skipped ones.

Fix M1 and M2, decide the stop question, and the rest is minor; then publish the release.