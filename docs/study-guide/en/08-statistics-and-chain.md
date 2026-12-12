# 08. Statistics, the frozen analysis and the test chain

> Level: advanced. Code: `analysis.py` (RQ2 tests), `stage3/analysis/*` (S3.5 Part 1), `stage3/s34.py`,
> `stage3/s34_platform.py`, `stage3/s35.py`. Specs: `docs/stage3_design.md` section 8, `docs/s34_spec.md`,
> `docs/s35_spec.md`.

## 1. The exact paired sign-flip test (the workhorse)

Setting: n paired units (seeds or streams); for each, the difference d_i = method - comparator.
Null hypothesis: no effect, so each d_i is as likely to be +|d_i| as -|d_i| (symmetric about 0).

Procedure: compute the observed mean; flip signs in all 2^n ways; **p = share of sign patterns whose mean is >= the
observed mean** (one-sided). Exact, no normality assumption. Zeros (ties) change nothing, so the smallest attainable
p is 2^-(number of non-zero differences).

Tiny example: d = (+2, +1, +3). Patterns: 8. Only (+,+,+) reaches a mean of 2, so p = 1/8 = 0.125. With 10 seeds all
positive, p = 1/1024 ~ 0.001 one-sided; the two-sided version counts |mean| and gives 2/1024 ~ 0.002 (the value
RQ2 reports).

Code: `analysis.sign_flip_test` (two-sided, RQ2), `stage3/analysis/stats.sign_flip_one_sided` (RQ1/RQ3).

## 2. Non-inferiority (NI) with integer counts

RQ1 per stream: C2 solved s_2 of 20 tasks, C0 solved s_0. Margin = **one task per stream** (D59).
- Superiority value: `(s_2 - s_0) / 20`, H1: mean > 0.
- NI value: `(s_2 - s_0 + 1) / 20`, H1: mean > 0. So "C2 exactly one task worse" is exactly 0, a tie (review M7).

Why integers? Computed from counts, "exactly one task worse" is exactly 0 (a tie the test ignores). Subtracting a
float margin such as 0.05 from a float difference can leave a tiny non-zero rest and turn a tie into a sign.

**TOST** (two one-sided tests): equivalence = both "not worse by more than m" and "not better by more than m" are
rejected. Used for RQ2 RATE-steady goodput (margin 0.05) and C3 vs C2 (one task per stream).

## 3. Multiple testing

- RQ2 primary endpoints: **Holm** step-down.
- RQ1 and RQ3: the **graphical procedure** of Bretz, Maurer, Brannath and Posch (2009) (`graphical.py`).
  Each hypothesis has a weight (a share of alpha = 0.025 one-sided); when one is rejected its weight flows along the
  graph's edges to others.

RQ1 graph (`graphical.rq1_graph`):

```mermaid
flowchart LR
  NI1["NI1 C2 vs C0 success<br/>w = 1/4"] -->|1| S1["S1 superiority<br/>w = 0"]
  NI3["NI3 C2 vs C1 success<br/>w = 1/4"] -->|1| S3["S3 superiority<br/>w = 0"]
  E2["E2 fewer API calls vs C0<br/>w = 1/4"]
  E4["E4 fewer API calls vs C1<br/>w = 1/4"]
  S1 -->|1/3| E2 & NI3 & E4
  S3 -->|1/3| E4 & NI1 & E2
  E2 -->|1/3| NI1 & NI3 & E4
  E4 -->|1/3| NI1 & NI3 & E2
```

So superiority is tested only after non-inferiority is shown (a fixed sequence), and a success anywhere passes alpha
on. E2/E4 compare mean API calls over tasks **solved by both** conditions in that stream.

RQ3 graph: NI-R1 (C2 vs C0 under ACC, w = 1/2) -> S-R1 (w = 0) -> R2 (ACC vs no window within C2, w = 1/2) -> NI-R1.

Validation before the freeze: equal weights + full transitions reproduce Holm; every rejection order gives the same
set; closed-test adjusted p-values; and the paper's own worked examples (Figures 2, 4, 9, 10, 12) are reproduced in
`tests/data/bmbp09_examples.json` (with a typo in the paper noted).

## 4. What else is reported (outside the graph)

`secondary.py`: C1 vs C0, C3 vs C2 TOST, cost per solved task, learning curves by stream position, error splits
(format errors, MaxSteps exhaustion, drift vs agent errors), drifted-call share, ratio-of-sums with a stream bootstrap,
and a mixed model (statsmodels, crossed random intercepts for stream and template; quoted only if it converges
cleanly, D208).
`descriptive.py`: the descriptive arms vs C2, the staleness probe, private vs shared store, the 3x-faster-LLM
sensitivity.
`mechanism.py`: *why* it works: note correctness against the drift ground truth, note precision of "Last working
change" items, retrieval recall, repeat exposures, C1's duplicate crowding.

## 5. The S3.4 pilot chain (done 2026-11-27)

`s34.Chain` is a state machine driven by notebook 05; it stops only at pre-specified pauses.

```mermaid
flowchart LR
  A[A docs wording<br/>W1-W4 on C0] --> B[B pilot C0, C2<br/>switch rules, acceptance,<br/>recalibration ladder]
  B --> C[C RQ3 wiring check]
  C --> D[D budget gate]
  D --> E[E FREEZE suite + prompts]
  E --> F[F EEM selection<br/>6 configs x 4 dev streams]
  F --> D2[D gate again] --> G[G done]
```

Outcome (`docs/evidence/s34_chain_2026-11-27.json`): wording **W1**; pilot C0 success 0.380 accepted; no decoding
switch fired (fallback ~0.1%, truncation 0); all six EEM configs within one task per stream of each other (solved of
80: 18, 20, 19, 17, 18, 17), so the pre-specified tie-break (fewer API calls) chose **cfg5: k = 5, k_s = 3,
theta_link = 0.65**; final gate 11.41 h used + 46.15 h projected = 57.56 of 60 h, no cuts, 20 tasks per stream.

Machinery worth knowing: a write-once chain log with a fingerprint; `USER_DECISION` / `EXPECT_LOG` cells for answering
pauses; re-pinning to a fixed commit and **adoption by replay** (finished units are kept only if they replay
identically under the new code); a `Z` pause whenever frozen behaviour code changed.

## 6. S3.5: freeze, blinding and the test chain (finished 2026-12-09)

1. **Part 1 - the analysis is written and frozen first.** All the code above was unit-tested, dry-run on synthetic
   units and on real S3.4 dev payloads, committed and published as the GitHub release **`s35-freeze`** before any
   test unit ran. Hashes of the protocol files are in the freeze record.
2. **Part 2 - the chain** (`s35.TestChain`, notebook 06):
   - **P** preflight: S3.4 inputs checked against the evidence file, freeze, plans;
   - **T** primary blocks `s35-T-b01..b08` (D63 interleaving) with a budget check per block;
   - **H** hand-over budget check; **W** a gate after H that held AP until the code for S was frozen. That code was
     written during T, while results were still blind, and enters through a re-pin the user accepts (D212);
   - **AP** primary analysis: `primary.json` + its canonical hash, exported so it can be reproduced independently;
   - **S** descriptive tiers `s35-S-t01..t11`, one budget check per tier (spec section 33). After AP every answer is
     automatic or mandatory, because the primary results are already visible:
     - a failed unit is retried once in a fresh runtime; a second failure (`SX`) gets one more retry after the
       "start gate"; a third is accepted as failed (`SA`);
     - a runner halt ends the session and marks its error signature (D199); the same signature halting two sessions
       in a row ends S after the current tier (D201);
     - a code fix after AP must name what it fixes (`REPIN_FOR`), may not touch the analysis, protocol data or chain
       code (D203), and every finished unit must still replay identically (D197); otherwise it is refused and
       reverted. A revert re-runs nothing: a finished unit that does not replay at the revert commit is kept and
       exported as `kept_unverified` (D226);
     - a "stall" (S cannot go on, e.g. a broken install) may get an environment-only fix (`REPIN_FOR = 'stall:...'`)
       at any time (D228). If that fix is refused, S stops for good only when the chain recorded the stall itself
       (`ST`: the runtime did not start, or an error before any unit ran); an interrupt never counts (D229). So
       nobody can end S at will after seeing results. While a revert is due, any other re-pin is simply refused
       without being judged, so it costs nothing (D230);
   - **G** the end: the S export and the GPU-hours used.
3. **Blinding** (D64, D189): while T and S run, the live view and bundles show only progress, budget, epoch and canary
   status, never success by condition. No interim analysis. Early stop only by budget accounting (D179).
4. **No decision after unblinding may depend on results** (D192): T is final at AP; later fixes are allowed only for
   crashes and only if every finished unit still replays identically (D197).

Why so strict? The project has many tunable choices (wording, caps, k, thresholds, cut order...). Looking at test
outcomes even once would let them leak into those decisions. The freeze + blinding make the RQ1/RQ3 p-values honest.

**How it ended.** T finished 8/8 blocks and AP was recorded; S ran to its end (70/70 units, no budget cut); 0 units
failed. The T code was re-pinned once during T, while blind, to add the S code (D212, commit 65ba21e; the analysis
package is unchanged since the freeze). `primary.json` was then re-computed outside Colab from the T export at the
freeze commit with an identical hash. In the RQ1 graph only NI3 was rejected (p = 0.0044 below 0.00625; its weight
then moved to S3, which stayed unrejected); the RQ3 graph rejected nothing. The numbers and how to read them are in
[chapter 10](10-results.md).

## 7. Words that matter: pre-specified, confirmatory, exploratory, data-suggested

The paper chooses these words carefully, and a reviewer will check them.

| Word | Meaning here | Examples |
|------|--------------|----------|
| **pre-specified** | hypotheses, margins, alpha and analysis code fixed in a committed file before the runs or results they test were produced (for the follow-ups, after other data had been seen: see *data-suggested*). The paper says *pre-specified*, not *pre-registered*, because nothing was filed in a public registry such as OSF; the S3.5 analysis was frozen and published as the GitHub release `s35-freeze` on 30 November 2026 | the RQ1/RQ3 graphs, the frozen RQ2 configuration and pre-test analysis (commits 8988ece and fa00421, 14 Nov), H-DR1, H-DRC1, the RQ2 follow-up tests |
| **confirmatory** | a pre-specified test whose result counts as evidence for or against a claim | NI1, NI3, S1, S3, E2, E4; NI-R1, S-R1, R2; the RQ2 primary endpoints; H-DR1, H-DRC1; F1/F3 tests |
| **descriptive** | numbers reported to help understanding, with no claim; p values, if shown, only indicate size | the arms on streams 2000-2004, DR vs C2, the RQ3 infrastructure table |
| **exploratory / post hoc** | analyses thought of after seeing the data | `docs/evidence/review_analyses_2026-12-10/` (position block 11-15, repeat-exposure breakdown, power of NI1) |
| **data-suggested** | a pre-specified test whose *idea* came from looking at the test data, run on data that were already unblinded | DR and DRC: designed after the documentation-lookup analysis, run on the same 14 test streams |
| **inconclusive** | a test that did not reject; it does not show the opposite | H-DRC1 (p = 0.071); NI1 (low power, about 18.5%) |

Rule of thumb for your friends: the strongest claims rest on the confirmatory results of the blinded RQ1/RQ3 phase
(chapter 10 sections 2 and 5) and on RQ2 (held-out seeds); the follow-ups support claims only with their qualifier
(the paper's abstract mentions them that way); everything else explains.

## 8. Self-check

1. With 10 seeds of which 3 are ties, what is the smallest possible one-sided sign-flip p? (2^-7 = 0.0078.)
2. Why does S1 start with weight 0?
3. Why use "solved by both" for API-call endpoints, and what bias could it introduce?
4. What is "adoption by replay" protecting against?

Next: [09. Reference](09-reference.md).
