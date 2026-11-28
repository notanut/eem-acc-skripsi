# Second-opinion review request: S3.5 dev-data checks (the last items before the Part 1 freeze)

Repository: https://github.com/notanut/eem-acc-skripsi, commit `f33b546`.

**What ran.** `tools/s35_dev_check.py` ran on the 10 S3.4 pilot payloads (C0 and C2, seeds 1002-1006, real LLM
runs; dev data, results already known from S3.4). Output: `docs/evidence/s35_dev_check_2026-11-28.json`. Spec
section 9.3 summarises it.

**Changes since your last review (`86988ef`), all in `mechanism.py`:**
- your Medium (negation from the field's sub-clause start) and your four Lows were applied;
- a fresh check then found quadratic backtracking (17 s on 20,000 spaces), a case-sensitive first letter of the
  field and loose field bounds. All fixed;
- two limits are stated: a comma opens a new sub-clause, and a field can be an ordinary word.

Mutation testing of the new code: 0 of 14 survive.

**Results:**
- All 10 payloads pass the stream check.
- C0 solved 38/100, which matches S3.4's 0.380. C2 solved 28/100.
- Note correctness: 0.30 before the outcome update, 1.00 after, 0.73 final.
- Precision: 0.97 at operation level, 0.76 against the note's own truth.
- Recall: 0.60.
- D209 pilot: 29 C2 type-drift notes. 24 are named under both rules, and the loose rule adds none. The 5 misses are
  one wrong note in 5 snapshots.

**Questions:**
1. Do the dev-data numbers look internally consistent with the payloads? Spot-check one unit by hand if you can;
   the payloads are not in the repository, but the user can share one.
2. The D209 loose rule was never exercised on free text here, because the pilot has only C2, whose notes carry a
   structured k_t. Is it acceptable to freeze it and report both rates in the test phase? Or should a synthetic
   free-text check be added first?
3. Is there anything in the stand-in approach (copies of C0 and C2 as C1 and C3 to satisfy the complete-stream
   rule) that could mislead?
4. Is anything else needed before the analysis is frozen at the start of Part 2?

If you find only wording issues, say so. The next step is Part 2: the test chain and notebook 06.
