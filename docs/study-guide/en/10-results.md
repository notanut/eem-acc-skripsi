# 10. Results: what the experiments found

> Level: all levels (read chapters 01, 05 and 08 first for the terms). Sources: `HANDOFF.md` section 8 (RQ2),
> `docs/chapter4_rq2.md` (RQ2 write-up), `docs/evidence/s35_results_2026-12-09/` (RQ1/RQ3: `primary.json`,
> `full_T.json`, `full_S.json`, `s35_bundle.json`). Every number below is copied from those files.
> The thesis's own interpretation (Chapter IV RQ1/RQ3) is not written yet; this chapter reports the facts and
> explains how to read them.

## 1. Was the test phase clean?

| Check | Outcome |
|-------|---------|
| Units run | T (primary): 101 of 101 done; S (descriptive): 70 of 70 done; 0 failed |
| Platform | 19 of 19 canaries passed; every unit in platform epoch 0 |
| Leak audit | 0 hits (no task data found in stored notes) |
| Budget | Stage 3 used 54.90 of its 60 GPU-hours (counted since the S3.3b benchmark; S3.4 used 11.41 of them, so S3.5 about 43.5); no planned unit was cut |
| Blinding | outcomes by condition first seen at AP, after T was complete |
| Reproduction | `primary.json` recomputed from the T export at the freeze commit 22caee6, in the pinned environment: the primary hash and the file's sha256 are identical (0 floating-point mismatches) |

So the numbers below are the pre-registered analysis of a complete design, not a selection.

## 2. RQ1: does EEM help one agent recover from schema drift?

14 test streams (seeds 2000-2013) x 20 tasks = **280 tasks per condition**.

| Condition | Solved | Success |
|-----------|--------|---------|
| C0 ReAct, no memory | 60 | 21.4% |
| C1 reflection RAG | 38 | 13.6% |
| **C2 EEM** | 48 | 17.1% |
| C3 EEM without links | 45 | 16.1% |

The pre-registered graph (chapter 08 section 3), alpha = 0.025 one-sided:

| Hypothesis | Estimate (per stream) | p (raw) | p (graph-adjusted) | Rejected? |
|------------|-----------------------|---------|--------------------|-----------|
| NI1: C2 not worse than C0 by more than 1 task/stream | C2 - C0 = -0.043 (-0.9 tasks of 20) | 0.449 | 0.449 | **no** |
| S1: C2 better than C0 | same | 0.943 | 0.943 | no |
| NI3: C2 not worse than C1 by more than 1 task/stream | C2 - C1 = +0.036 (+0.7 tasks) | 0.0044 | 0.018 | **yes** |
| S3: C2 better than C1 | same | 0.115 | 0.230 | no |
| E2: fewer API calls than C0 (tasks both solved) | -0.82 calls per task | 0.021 | 0.064 | no |
| E4: fewer API calls than C1 (tasks both solved) | -0.53 calls per task | 0.016 | 0.063 | no |

How the graph ran: NI3's p (0.0044) was below its level 0.025 x 1/4 = 0.00625, so NI3 was rejected and its weight
moved to S3 (chapter 08: NI3 -> S3 with weight 1). No other p was below its new level, so the procedure stopped.

**What can be claimed:** EEM is non-inferior to reflection RAG (C1): not worse by more than 1 task per stream. It was
not shown to be *better* than C1 (S3). **What cannot:** EEM was not shown non-inferior to (let alone better than) the
no-memory baseline C0, and the API-call savings were not significant after the
multiple-testing correction. Read the E2/E4 rows carefully: nominal p values of 0.02 are not "significant" here,
because the graph only gives them a level of 0.00625. (E2 and E4 use 12 of the 14 streams: a stream where the two
conditions solved no task in common has no value; E2 leaves out 2003 and 2009, E4 2003 and 2011.)

### Secondary analyses (no multiplicity control; descriptive)

- **C1 vs C0:** reflection RAG solved fewer tasks than no memory: -0.079 per stream, about -1.6
  tasks of 20 (two-sided p = 0.024; secondary, not corrected for multiplicity).
- **C3 vs C2 (links on/off), TOST with a margin of 1 task/stream:** mean -0.011, p_TOST = 0.029 > 0.025, so
  equivalence was **not** shown (the links made no visible difference, but the test cannot prove they make none).
- **Cost per solved task:** C0 47 LLM calls and 66k input tokens; C2 105 calls and 111k tokens; C1 134 calls and
  125k tokens. Memory arms make about 1.8x as many LLM calls per task (the reflection/note calls) and also solve
  fewer, so they cost 2-3x as much per solved task.
- **Ratio of API calls on jointly solved tasks** (stream bootstrap 95% CI): C2/C0 = 0.85 [0.77, 0.95];
  C2/C1 = 0.90 [0.84, 0.96].
- **Errors per task:** format errors 0 in every condition; drift errors C0 4.0, C1 5.7, C2 4.4, C3 4.35;
  agent errors (wrong ids, business rules) C0 2.4, C1 2.0, C2 3.2, C3 3.4.
- **Mixed model:** not quotable under the pre-registered rule D208 (the MAP fit did not converge).

## 3. Why? The mechanism numbers

These say *what EEM's notes did*, which helps explain the success table. All from `full_T.json`, i.e. the 14
primary streams (`full_S.json` repeats note correctness, note precision, repeat exposure and retrieval recall with the S
arms added; the T values are the same).

| Measure | C0 | C1 | C2 | C3 |
|---------|----|----|----|----|
| First call to a drifted operation succeeded, informative errors | 0% (239) | 5.4% (185) | **15.1%** (212) | 14.1% (199) |
| same, terse errors | 0% (286) | 0% (244) | 4.0% (247) | 4.3% (257) |
| Exposures after the first in a stream whose first call failed with a drift error | 99.3% | 95.7% | **81.5%** | 82.0% |
| Retrieval recall (top-k) | - | 0.51 | 0.65 | 0.67 |

(The number of exposures is in brackets.)

Note quality, C2:
- notes with **no outcome line yet** named the true change in 15% of cases (n = 1028); the LLM's own reflection line
  alone in 10%;
- notes **at an outcome update** named it in **100%** (n = 178), the LLM's line alone in 56%; all "Last working
  change" items belong to a drift active on the note's operation (headline precision, 88 items), 93% to the note's own
  drift;
- C1's reflections named the true change in 15%. Of C1's 2,900 retrievals that returned at least two notes, 95%
  contained duplicate reflections, and on average 45% of a retrieval's slots were duplicates: its memory crowds itself
  out.

Reading: the deterministic outcome line is what makes a note reliably correct; the LLM's reflection alone names the
change in only 10-15% of notes before an outcome line exists. EEM does make
agents avoid a repeat drift error more often than C0 (81.5% vs 99.3% still fail), but that gain did not turn into more
solved tasks. Chapter IV will have to explain the gap; the error splits above (more agent errors in C2) are one place
to look. Do not present this as settled.

## 4. Descriptive arms (streams 2000-2004, 100 tasks each)

R, A1, A2, AN and F ran in the S phase; the C0, C1, C2, C3 and C2-OU rows are the T units on the same five streams.

| Arm | Success | What it tells you |
|-----|---------|-------------------|
| **R** oracle docs (current docs given) | **67%** | drift is the bottleneck: with correct docs the same model solves 3x more |
| C0 | 21% | baseline on these streams |
| C2 EEM | 20% | |
| C3 no links | 19% | |
| A1 raw error text | 18% | |
| A2 template reflection | 17% | |
| AN all notes | 17% | |
| C2-OU no outcome update | 16% | |
| F FIFO reflections | 15% | |
| C1 reflection RAG | 15% | |

Five streams are too few for tests; differences of 1-5 points here are noise-level.

**Staleness probe** (5 streams 3000-3004, a field renamed twice): success before / after the second rename was
0.14 / 0.28 for both C0 and C2; C2 updated the affected note after the re-drift in 4 of 5 units (2 of them naming the
new name).

## 5. RQ3: EEM and ACC together under overload

10 test seeds (4000-4009) x 4 LLM agents x 5 tasks = **200 tasks per cell**, with 32 scripted background agents.

| Cell | Solved | Success |
|------|--------|---------|
| C0 + ACC | 49 | 24.5% |
| C0 + no window | 30 | 15.0% |
| C2 + ACC | 41 | 20.5% |
| C2 + no window | 32 | 16.0% |

| Hypothesis | Estimate | p (raw) | p (adjusted) | Rejected? |
|------------|----------|---------|--------------|-----------|
| NI-R1: C2 not worse than C0 under ACC (margin 1 task/seed) | -0.04 | 0.445 | 0.445 | no |
| S-R1: C2 better than C0 under ACC | -0.04 | 0.889 | 0.889 | no |
| R2: ACC better than no window, within C2 | +0.045 | 0.125 | 0.25 | no |

The graph rejected nothing. The interaction (does EEM gain more with ACC?) is flagged **uninformative** by the
pre-registered floor rule (both no-window arms below 20% success): they sit at 15-16%.

What ACC did to the infrastructure (descriptive, means over seeds):

| | no window | ACC |
|--|-----------|-----|
| Background overload rate (429/503/timeouts) | 0.75 | 0.00 |
| Background SLO violation rate | 0.60 | 0.02 |
| Background goodput (calls/s) | 15.2-15.3 | 17.8-17.9 |
| LLM attempts' overload rate | 0.88-0.91 | 0.00 |
| Drift errors seen per seed (C0 / C2) | 60.6 / 56.5 | 79.6 / 81.5 |

The last row is the "overload hides drift" effect predicted in chapter 06: without a window many calls never reach
validation. Extra cells: C2 with fixed W = 4 also removed overload and solved 23% (background goodput 19.2/s), a
little more than C2 with ACC (+0.025 paired): in this one steady regime a well-chosen fixed window does as well, as in
RQ2. A private store per agent vs the shared store on the same 5 seeds: 19% vs 18% (+0.01, 95% CI -0.10 to 0.12),
within noise. A sensitivity run with a 3x faster LLM (5 seeds) gave R2 = +0.10
(95% CI 0.01 to 0.19), descriptive only.

**What can be claimed:** ACC removed overload for every agent, LLM or scripted, and C0's success rose from 15% to
24.5% with it (descriptive). **What cannot:** the primary R2 test (within C2) was not significant; C2 was not shown
non-inferior to C0 under ACC (NI-R1); and in this steady regime ACC was not better than a well-chosen fixed window.

## 6. RQ2 in one paragraph (done earlier, see chapter 04)

The frozen ACC configuration was the only method feasible in all 8 loaded test cells; it beat fixed W = 4 and the
15/s token bucket on normalised goodput (+0.444, +0.558); a fixed window tuned for one regime can beat it there
(CAP-steady, CAP-burst); its RATE-steady overload rate was higher than the comparator, contrary to the pre-registered
expectation. ACC pays a client-side price: end-to-end p95 latency 10-22% above the oracle window in the
capacity-limited scenarios and 76% above in RATE-steady (`docs/chapter4_rq2.md`).

## 7. The honest summary to give your friends

- ACC works as an infrastructure safeguard (RQ2: the only method feasible everywhere; RQ3: overload gone for every
  agent, as with a well-chosen fixed window).
- EEM's deterministic outcome lines are accurate (100% at an update), and EEM is not worse than plain reflection
  memory by more than 1 task per stream (NI3), though not shown better. Reflection memory itself solved fewer tasks
  than no memory in a secondary, unadjusted comparison.
- But EEM did **not** beat the no-memory agent on task success, in RQ1 or under overload in RQ3.
- With correct docs (R), the same model solves 67%: schema drift is the hard part, and none of the memory designs
  closed most of that gap.
- These are pre-registered, blinded results on a synthetic API with a 7B model. They are reported as they came out.

## 8. Self-check

1. Why is E2 (raw p = 0.021) not a significant result?
2. What does "NI3 rejected" allow you to say, in one sentence, and what does it not allow?
3. Why does the RQ3 table show *more* drift errors with ACC than without?
4. What does the R arm's 67% tell you about where the difficulty lies?

Back to the [index](../README.md).
