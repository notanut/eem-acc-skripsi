# Second-opinion review request: S3.5, the descriptive part "S" of the blinded test chain

Repository: https://github.com/notanut/eem-acc-skripsi, commit `6d28168`.

This chain runs the held-out **test phase** of the thesis experiment on Colab, blinded.

- The primary part T is **running now**: it is at block 6 of 8, at the frozen commit `22caee6` (GitHub release
  `s35-freeze`).
- This commit adds the code for the descriptive part S, written while every result is still blind. It enters
  through a re-pin before the primary analysis (D212).
- After the primary analysis the results are visible, so every S answer must be automatic or mandatory (D192).
- Mistakes here are irreversible: a held-out unit re-run silently, a decision that could depend on results, or a
  blinding leak. Please look for bugs, not style.

## What to read

- **Spec `docs/s35_spec.md` r6:**
  - section 2: decisions D184-D203 and D212-D225;
  - sections 12-16: the chain, the budget, the pauses table, blinding, outputs. Section 12's "After AP (D192)"
    covers REPIN_FOR, the refused state and revert, the start gate, D197, D202, D203 and D194;
  - **section 33**: what the code does, the review fixes, and 9 listed interpretations of the fixed rules.
- **Code:** `git diff 4d65ee6 -- src/eem_acc/stage3/s35.py tools/make_nb06.py tests/test_s35_chain.py`.
  - The S3.4 base classes in `s34.py` and `s34_platform.py`, and the runner in `llm/runner.py`, are unchanged.
    The overrides must agree with how those base classes call them.
  - Main S methods: `_do_S`, `_s_units`, `_record_sf`, `open_signatures`, `_verify_mismatches`,
    `_adopt_after_ap`, `_repin_rules`, the auto-`Z` branch of `_check_freeze_after_repin`, `_do_G`, `close_out`.

## What I ran (CPU, my workspace; no agent ran on any held-out seed)

- **Chain tests:** `python -m pytest tests/test_s35_chain.py -q` gave 76 passed.
  - The fake-platform tests run nothing.
  - The end-to-end test uses the real runner with the scripted agent, on dev seeds and split `dev`. It runs P, T,
    H, W, a re-pin adopted by replay, and AP; the T export reproduces `primary_hash`.
  - It then runs **S for real**:
    - tier 1's SP units use seeds outside SP's pool, so they fail;
    - two failures in a row halt the runner (D199);
    - the start gate pauses, and `no_fix` is recorded;
    - the retries fail again: they are accepted, and the same signature halts a second session (D201);
    - in session 3 the rest of the tier runs one attempt each, S ends, and G writes the S export;
    - `close_out` gives the same export.
- **Full suite:** `python -m pytest -q` gave 1268 passed, 3 skipped (llama_cpp, nbformat/nbclient not installed in my sandbox), 6 deselected.
- **Re-pin scope:** `test_the_d212_repin_changes_only_the_chain_and_notebook_06` rebuilds `22caee6`'s protocol from
  git and compares it with this commit's function-level hashes. Only `stage3/s35.py` and `notebooks/06_s35.ipynb`
  differ: no analysis module, no S3.4 protocol file, no other protocol data. So the re-pin's `Z` names these two
  files, and every finished T unit replays identically.
- **Mutation check:** 33 hand-written mutants of the S rules. Each mutant was run against a copy of the repo
  with `PYTHONPATH`; the four git-based tests are left out there, because the copy is not a git checkout.
- **Fresh-context review:**
  - its findings: 1 High, 4 Medium and 5 Low, all applied (spec section 33);
  - **H1:** a crash after recording an accepted re-pin made it refuse itself;
  - **M1:** an `SF` record from re-running an earlier tier carried the wrong tier for D201;
  - **M2:** a refused revert lost an earlier stall refusal;
  - **M3:** a revert had to pass D197, which the spec says it passes trivially;
  - **M4:** the verify-mismatch "re-run" resumed from the cache;
  - **L2:** split records could be torn apart by a crash; each run of a tier's units now writes one `SF` record.
  - A bug found by a new test is fixed: in D201 mode, units already accepted were counted as new failures.
- **The user's decisions D220-D225:** procedural refusals use no D202 attempt; D197 stays strict after a backend
  change (stated limitation); a verify mismatch re-runs fresh; D201 accepts units that already failed; no re-runs
  after the last tier; the sessions-per-tier leak is stated.

## Questions

1. **Can this commit change the running T phase in any way?**
   - Compare the T path (P, T, H, W, AP, `adopt_repinned` and `_check_freeze_after_repin` before AP, `apply_user_decision`
     for Q/B/X/Z) with `git show 22caee6:src/eem_acc/stage3/s35.py`.
   - Is the re-pin from a W pause, or from mid-T, handled correctly? Expected: W -> U (re-pin) -> Z (user 'accept')
     -> H -> W -> AP.
2. **The S state machine.** Can any sequence leave the chain stuck, stop S from ending, run a unit twice in one
   runtime, count a failure twice, skip a unit, or re-run a unit after S ended? Consider:
   - failures, halts, `SX`, the gate, `no_fix`, D199 and D201;
   - verify mismatches;
   - fix, stall and revert re-pins;
   - crashes at any write.
3. **Re-pins after AP.** Can any path:
   - adopt or write before deciding;
   - accept a change that D197, D203 or the hash rules should refuse;
   - re-run a T unit;
   - refuse an accepted commit;
   - lose a stall refusal?
4. **No decision after AP may depend on results.** Is there any point where a human choice after AP can change which S
   units run or how they are treated, beyond what sections 12-14 allow (mandatory fixes, `no_fix` as a written
   finding)?
5. **Blinding.** Can anything leak outcomes, per-unit or per-condition cost, or unit ids into the bundle or the
   notebook output? Check `KEEP`, `COUNTED`, `_bundle_entry` with the new `SF` and `VM` records, and the S progress.
6. **The 9 interpretations in section 33.** Does any of them contradict the fixed rules?
7. **Notebook 06:**
   - the new settings `REPIN_FOR` and `CLOSE_OUT`, and the setup's settings check;
   - the automatic epoch after AP;
   - the S export download;
   - the close-out cell (run alone, no GPU, nothing installed).

If you find only wording issues, say so. After your review the commit is re-pinned into the running chain. That
happens when T reaches the W pause, or earlier if the user prefers.
