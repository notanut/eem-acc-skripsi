# Second-opinion review request: S3.5 Part 2, the blinded test chain (primary part)

Repository: https://github.com/notanut/eem-acc-skripsi, commit `71c531d`.

This chain runs the held-out **test phase** of the thesis experiment on Colab, blinded. A wrong rule here costs
held-out seeds or a blinding leak, and neither can be undone. Please look for bugs, not style.

## What to read

- **Spec:** `docs/s35_spec.md` r5.
  - Sections 10-17 hold the r4 design.
  - Section 30 says what the code does where it is more precise than, or differs from, the older text.
  - Section 31 lists the fresh-context review's findings, all applied.
  - Decisions D212 and D213 are in section 2.
- **Code:**
  - `src/eem_acc/stage3/s35.py`, about 935 lines: `TestChain(s34.Chain)` and `TestPlatform(s34_platform.Platform)`;
  - `tools/make_nb06.py`, which builds `notebooks/06_s35.ipynb`;
  - `tests/test_s35_chain.py`, 35 tests.
  - The S3.4 base classes in `s34.py` and `s34_platform.py`, and the runner in `llm/runner.py`, are unchanged. The
    overrides must agree with how those base classes call them.

## Scope (D212, D213)

- Only the primary part is implemented:
  - **P:** the S3.4 inputs, checked against `docs/evidence/s34_chain_2026-11-27.json`; D188; the write-once
    `s35/freeze.json`; all 19 plans, blind, each with the freeze sha256 in its `meta`.
  - **T:** 8 blocks, with the budget check and tier-1 reserve before each block.
  - **H:** the hand-over check.
  - **W:** a gate that stops the chain before AP until the S code exists.
  - **AP:** `primary.json`, its D210 hash in the log, and the T export.
- The S rules (D192-D211) are fixed in the spec. Their code will be added during T, while results are still blind,
  through a re-pin whose `Z` the user accepts.

## What I ran (all on CPU in my workspace; no agent ran on a held-out seed)

- `python -m pytest tests/test_s35_chain.py -q`: 35 passed.
  - The fake-platform tests run nothing.
  - The end-to-end test uses the real runner with the scripted backend, on dev seeds 1900-1904 and 5090-5095 with
    split `dev`. It runs P, 4 T blocks (45 units), H and W. Then a re-pin adopts every unit by replay. AP then runs,
    and the export alone reproduces `primary_hash`.
- Full suite: `python -m pytest -q` gave 1277 passed, 1 skipped, 6 deselected (GPU/Colab-marked).
- **D188, code half:**
  - S3.4's last accepted protocol snapshot (commit `9042d06`) was rebuilt from git with `s34.sources_at`. Its
    sha256 equals the one recorded in S3.4's freeze addendum.
  - Its function-level hashes equal the current S3.4 behaviour code: no difference.
  - The replay half (`verify_replay` of every finished S3.4 unit) runs on Colab in P.
- **Mutation check:** 31 hand-written mutants of the rules in `s35.py`, all killed:
  - the budget formula, the tier-1 reserve, the once-per-block check and the re-run cost;
  - `accept_failed`, the retry marks and the halt loop;
  - the W gate and its return to H; the AP guard;
  - the bundle whitelist, the counts and the redaction regex;
  - blind and `meta` kept on re-pin; `units.json`; the Q binding; stop -> G; and others.
- **Fresh-context review** (a separate agent): 4 High, 3 Medium and 5 Low findings, all applied (spec section 31):
  - a re-pin at W skipped the re-runs and the hand-over check;
  - accepted-failed units were not marked failed, and a runner halt left units unrun;
  - unit ids inside `#`-digit error signatures escaped the redaction;
  - the export could not reproduce the hash when units had failed.

## Questions

1. **State machine.** Can any sequence of the following leave the chain stuck, re-run a unit that should not run,
   skip a unit, or reach AP with an unsettled T unit?
   - pauses: Q, B, X, W, Z, including a Z that interrupts a B and re-opens it;
   - a crash at any write;
   - re-pins, with adoption and the `_sweep` re-runs;
   - answers given in the same session as a re-pin.
2. **Budget (spec section 13, section 30).**
   - Is "check once per block, before its first unit, counting the re-runs of earlier units" a faithful reading
     of section 13?
   - Is there a path where hours are spent without any check?
3. **Blinding (section 15, D189, D200).** Can the bundle (`blinded_bundle`, `KEEP`, `redact`) or the notebook output
   leak any of these?
   - outcomes;
   - per-unit or per-condition cost or timing;
   - unit ids (they name conditions);
   - GPU-hours outside the `B`, `H` and `G` entries.
4. **Retries and halts in T.**
   - Is marking halted units failed and continuing the block correct?
   - Is marking retries per unit (never `retry_failed=True`) correct, given S3.4's retry rule (first failure -> a
     retry in a fresh runtime; second failure -> `X`)?
5. **Freeze.**
   - Is anything missing from the protocol (`protocol_sources`: S3.4's files plus `s35.py`, `analysis/*.py`,
     notebook 06 and `configs/s35_pins.json`)?
   - Will the D212 re-pin that adds the S code produce exactly one `Z`, naming `s35.py`?
6. **AP and the export.** Can Claude reproduce `primary.json` exactly from the export (`units_from_export`), in every
   case: units failed, accepted as failed, or never run after a blind stop?
7. **Three choices left to the user** (the next three questions). Your view on each:
8. `setup_s` charge. The code charges one `setup_s` per session a block needs, at least one, so it is conservative
   by at most 0.36 h per check. The older text charges it only if the block would not fit in the current session.
9. Unit ids in the notebook's own output. The runner's "FAILED twice" lines show unit ids, which the spec allows.
   Should `TestPlatform` redact them too, given that the user is also blinded (D195)?
10. `llm/t4.py` and `llm/fsio.py` stay outside the protocol, as S3.4 decided, because they are infrastructure.

If you find only wording issues, say so. After your review, the commit is published as GitHub release
`s35-freeze`, and the first notebook 06 session runs.
