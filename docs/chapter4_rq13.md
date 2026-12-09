# IV. RESULTS — RQ1 and RQ3 parts (draft r3)

<!-- Draft for the user's review. Numbers come from primary.json (computed on Colab at AP and reproduced bit-for-bit),
full_T.json and full_S.json, all computed at the freeze commit 22caee6 in the pinned environment; see
docs/evidence/s35_results_2026-12-09/. The RQ2 part is docs/chapter4_rq2.md. Sub-section letters continue after RQ2
(A, B) and are provisional. Every claim of an effect below is either a pre-registered test or labelled descriptive. -->

## C. RQ1 and RQ3 Experimental Setup

**Model and runtime.** All LLM agents use Qwen2.5-7B-Instruct (4-bit GGUF) through llama-cpp-python on a Colab T4 GPU
(context 8,192 tokens, greedy decoding: temperature 0, top-$k$ 1); note embeddings use all-MiniLM-L6-v2 on the CPU. Agents, gateway and API run on a
virtual clock (Section III-A): an LLM call stops virtual time while the GPU works, and the agent is then charged a
modelled LLM time $t_{\text{llm}} = b_{\text{in}} n_{\text{in}} + b_{\text{out}} n_{\text{out}}$ with constants measured
on the T4 ($b_{\text{in}} = 0.99$ ms and $b_{\text{out}} = 44.6$ ms per token; a constrained-grammar fallback call,
used when a reply cannot be parsed, is charged 1.09 ms and 70.5 ms per token in addition). Every unit (one condition on one
stream) caches its LLM replies, so it replays identically.

**API suite and tasks.** A synthetic API with 16 operations in three domains (customers, orders and payments;
inventory and shipping; support tickets) is documented to the agent as short OpenAPI-style summaries. Tasks are
sampled from 31 templates that need 2–6 dependent calls; success is checked against the final server state. A
task has a step budget of its minimum number of calls plus 7 (one for Finish). A documentation tool,
`get_api_docs(operation)`, returns the *current* schema of an operation; it counts as an API call. Its wording in the
system prompt was chosen on development streams to maximise the success of C0, so the memory-less baseline is as
strong as the setup allows.

**Schema drift.** Before the first task of a stream, 8 of the 16 operations drift (2 of them in two ways), while the
agent's documentation keeps the old schema. The six drift types are a renamed parameter, a type change, a new
required field, an enum value change, a moved operation, and a "silent" error (one of the first four reported as
HTTP 200 with an error body). Each drifted operation answers in an informative (field-naming) or terse error style,
half and half. Every drifted operation is called at least three times per stream. Between 61% and 70% of all API
calls in the test streams went to a drifted operation, denser drift than we expect of production APIs. The memory is
reset at the start of every stream.

**Conditions.** C0 is a ReAct agent without memory; C1 retrieves the top-$k$ verbal reflections written after past
errors (reflection retrieval); C2 is EEM (Section III-B); C3 is EEM without note links. Descriptive arms run on 5 of
the streams: F (the last $k$ reflections), AN (all EEM notes in the prompt, no retrieval), R (oracle: the current
schema is shown), A1 (raw error text stored instead of a note), A2 (no LLM reflection), and C2-OU (EEM without the
outcome update). EEM's parameters were selected on development streams before the test phase: $k = 5$, $k_s = 3$,
$\theta_{\text{link}} = 0.65$. All six candidate configurations were within one task per stream of the best, so the
pre-registered tie-break (fewer API calls on jointly solved tasks) decided. In the development pilot (5 streams,
default EEM parameters), C0 solved 38 of 100 tasks and C2 28 of 100; this was known before the test phase, and the
pre-registered expectations below were not changed after it (Appendix C).

**RQ1 design and statistics.** Each condition runs the same 14 test streams of 20 tasks (seeds 2000–2013; same tasks,
order, drift and error styles), so the unit of analysis is the stream and all comparisons are paired. The
pre-registered endpoints are success (C2 against C0 and against C1: non-inferiority with a margin of one task per
stream, then superiority) and, on tasks solved by both conditions of a pair, API calls per task (C2 fewer). Each is
tested with an exact one-sided paired sign-flip test, and the six hypotheses (NI1, S1, E2 against C0; NI3, S3, E4
against C1) are combined in a graphical multiple-testing procedure [BMBP09] at a family-wise one-sided
$\alpha = 0.025$: initial weights $\alpha/4$ on NI1, E2, NI3 and E4 and 0 on S1 and S3; transitions NI1 → S1 and
NI3 → S3 (weight 1), and from each of S1, S3, E2 and E4 to three other hypotheses
(S1 → E2, NI3, E4; S3 → E4, NI1, E2; E2 → NI1, NI3, E4; E4 → NI1, NI3, E2; 1/3 each). The superiority tests thus
inherit weight only from a rejected non-inferiority test.
The sign-flip test is exact if, under the null, each stream's tested value is symmetric about its null value (the
margin for non-inferiority, 0 for superiority and the API-call tests); with bounded task counts this holds only
approximately near the floor and the ceiling, where the test becomes conservative. A tie (no
difference) cannot change the test statistic, so the smallest attainable $p$ is $2^{-u}$ for $u$ untied streams;
$u$ is reported with every test, with the 95% $t$ interval and the minimum detectable difference (MDD) at the
observed standard deviation (one-sided $\alpha/4$ for RQ1 and $\alpha/2$ for RQ3, power 0.8).

**RQ3 design.** In the CAP-steady regime of RQ2 (capacity 4), 32 scripted agents and 4 LLM agents share one gateway;
each LLM agent solves 5 tasks, so a run has 20 LLM tasks, and the LLM agents start after a 20-s warm-up. The design
crosses {C0, C2} with {no window, ACC with the frozen RQ2 configuration} (2 × 2); both keep the same retry policy. The EEM store
is shared by the 4 LLM agents and reset at the start of each run. Ten seeds (4000–4009) are paired across the cells.
The pre-registered hypotheses are NI-R1 and S-R1 (C2 against C0 under ACC: non-inferiority, then superiority) and R2
(ACC against no window, within C2), in a graphical procedure at one-sided $\alpha = 0.025$ (initial weights $\alpha/2$ on NI-R1 and R2; transitions
NI-R1 → S-R1 → R2 → NI-R1, each with weight 1). The interaction
$(C2 - C0 \mid \text{ACC}) - (C2 - C0 \mid \text{no window})$ is an estimate only, and is declared uninformative if
success without a window is below 0.2 for both C0 and C2 (the floor rule). Descriptive cells: C2 with the fixed window
$W = 4$, C2 with a private store per agent (5 seeds), and the 2 × 2 design with LLM times three times shorter (5 seeds).

**Blinding and reproducibility.** The test phase ran as an automatic chain over 19 Colab runtimes (about 43.5
GPU-hours; 54.9 including the earlier pilot and selection): 101 units in 8 blocks (the RQ1 and RQ3 primary units and
the C2-OU arm), then the primary analysis, then 70 descriptive units in 11 tiers. Blinding had two stages. Until the
primary analysis, the researcher saw only the chain's status: progress, pauses, GPU-hours used, platform and
canary status, and failure counts with their error signatures, never a result. The primary results were then unblinded, before the
descriptive units ran; those ran under fixed, automatic rules, and their results stayed hidden until the end. The
analysis code, the seeds and the selected parameters were frozen beforehand (`s35/freeze.json`). One change was made
during the test phase: after block 5, the chain code was re-pinned (from 6fafd2d to 65ba21e) to add the planned
descriptive-phase steps; no agent, memory, API or analysis code changed. The change was accepted as a stated
deviation (a freeze addendum); the 65 finished units were adopted by replay and all 19 frozen plans kept their unit
lists, so no unit was re-run. The descriptive-phase code itself had been written while the primary results were
still blind. Every runtime passed its canary check, every finished unit replayed identically, and no
audit check fired. All planned units finished (RQ1: 14 of 14 streams; RQ3: 10 of 10 seeds), no task was left
unfinished or never started, and all units ran on the same platform epoch. The primary analysis computed on Colab was reproduced from the
exported units at the freeze commit: its canonical hash and the whole file are identical.

## D. RQ1 Results

**1) Pre-registered tests.** Table V gives the solved tasks and Table VI the six hypotheses. Only NI3 was rejected:
EEM is non-inferior to reflection retrieval (C1). This needs its context: C1 itself solved fewer tasks than C0
(secondary, Section IV-D3), partly because near-duplicate reflections crowd its retrievals, so NI3 says that EEM is
not worse than a condition that did worse than no memory. EEM was **not** shown to be non-inferior to the memory-less agent
(NI1): it solved 48 tasks against C0's 60, a mean of 0.86 tasks fewer per stream (95% CI −2.05 to +0.34 tasks). With
NI1 not rejected, S1 receives no weight. On tasks solved by both conditions, EEM needed fewer API calls than C0 (0.82
fewer per task, $p = 0.021$) and than C1 (0.53 fewer, $p = 0.016$), but at the levels the graph gives them these are not
rejections (adjusted $p$ 0.064 and 0.0625). E4 could not have been rejected at its initial level in any case: with 7
untied streams its smallest attainable $p$ (0.0078) is above that level (0.00625), so it depended on weight passed from
another rejected hypothesis. The pre-registered version that counts failed units as unsolved gives the same results,
because no unit failed.

*Table V. RQ1 test streams (14 streams × 20 tasks): tasks solved (no task unfinished or never started).*

| Condition | Solved / 280 | Success |
|---|---|---|
| C0, ReAct (no memory) | 60 | 21.4% |
| C1, reflection retrieval | 38 | 13.6% |
| C2, EEM | 48 | 17.1% |
| C3, EEM without links | 45 | 16.1% |

*Table VI. Pre-registered RQ1 hypotheses. Mean difference = C2 minus comparator per stream (success: share of the 20
tasks, i.e. 0.05 = one task; API calls: calls per jointly solved task, negative = C2 fewer). One-sided exact sign-flip
$p$; adjusted $p$ from the graphical procedure (family-wise one-sided 0.025).*

| Hypothesis | Mean difference [95% CI] | $n$ / untied | $p$ | Adjusted $p$ | MDD | Outcome |
|---|---|---|---|---|---|---|
| NI1: C2 non-inferior to C0 (success) | −0.043 [−0.103, 0.017] | 14 / 8 | 0.449 | 0.449 | 0.104 | not shown |
| S1: C2 superior to C0 (success) | −0.043 [−0.103, 0.017] | 14 / 13 | 0.943 | 0.943 | 0.104 | not rejected (weight 0) |
| E2: C2 fewer calls than C0 | −0.82 [−1.59, −0.05] | 12 / 9 | 0.021 | 0.064 | 1.34 | not rejected |
| NI3: C2 non-inferior to C1 (success) | +0.036 [−0.019, 0.091] | 14 / 12 | 0.004 | 0.018 | 0.096 | **rejected** |
| S3: C2 superior to C1 (success) | +0.036 [−0.019, 0.091] | 14 / 11 | 0.115 | 0.230 | 0.096 | not rejected |
| E4: C2 fewer calls than C1 | −0.53 [−0.97, −0.08] | 12 / 7 | 0.016 | 0.0625 | 0.78 | not rejected (below initial level) |

The MDDs set the scale of what 14 streams can show: about two tasks per stream for success, so a smaller true
difference between C2 and C0 could not have been detected; the confidence interval for NI1 does, however, exclude
an advantage for EEM of more than about one third of a task per stream. Two streams had no task solved by both C2 and
C0 (and two by both C2 and C1) and are left out of E2 (E4).

**2) Pre-registered expectations.** Four RQ1 expectations were written before any run. (i) "C2 is non-inferior to C0
and C1 in success": it held against C1 and did not hold against C0. (ii) "C2 needs fewer API calls than C0 and C1 on
jointly solved tasks": the direction held, but neither test was rejected (E2, E4 above). (iii) "The C2 − C0 advantage
grows with position in the stream": it did not hold. C2's success was the same in the first and second half of the
streams (17.1% each), while C0's was 17.1% and 25.7% (Fig. 4). (iv) "With the outcome update, the advantage is at least as
large for terse as for informative errors" (descriptive): it did not hold. C2's first call at a drifted operation
succeeded in 15.1% of exposures with informative errors and 4.0% with terse ones, against 0% for C0 in both styles.
The design also stated no strong prior for C3 against C2 or for C2 against C1, which bears on how NI3 and S3 are
read. The task-level GEE model (logistic, with condition, centred position and their interaction; stream-clustered,
bias-reduced covariance) gives a C2-by-position interaction of −0.011 log-odds per task [−0.073, 0.050], i.e. no sign
of a growing advantage. The frozen rule for quoting the mixed-effects model is not met, because its MAP fit
did not converge; the GEE model is therefore reported alone. C0 has no memory, so its higher second-half success is not
learning; its position slope in the GEE model, 0.021 log-odds per task [−0.042, 0.084], is compatible with chance.

**3) Secondary results.** Cross-task reflection without EEM's structure (C1) solved fewer tasks than C0: −0.079 per
stream [−0.139, −0.018], two-sided $p = 0.024$ (secondary, outside the graph); on jointly solved tasks it made 0.58 fewer API calls
than C0 [−1.28, 0.11], two-sided $p = 0.117$. The equivalence of EEM with and without
links (C3 against C2, margin one task per stream) is not shown by the frozen sign-flip TOST ($p = 0.029 > 0.025$; mean
−0.011, 95% CI [−0.047, 0.025]), although the paired-$t$ check would call them equivalent. In the ratio-of-sums form of
E2/E4, EEM used 15% fewer API calls than C0 (ratio 0.853 [0.768, 0.955]) and 10% fewer than C1 (0.896 [0.841,
0.964]), again only on the tasks both conditions solved, which are the tasks the weaker condition could solve. Over
all tasks, EEM did not make fewer calls (on streams 2000–2004: 9.94 calls per task against C0's 9.66). EEM's own cost is high (Table VII): per solved task it used 2.2 times as many LLM calls and
1.7 times as many input tokens as C0, because it solved fewer tasks and adds a reflection call and notes to the
prompt.

*Table VII. RQ1 test streams, per task (errors, budget) and per solved task (cost).*

| Condition | Drift errors / task | Other errors / task | Tasks out of steps | LLM calls / solved | Input tokens / solved |
|---|---|---|---|---|---|
| C0 | 4.01 | 2.45 | 63.9% | 47.3 | 66,384 |
| C1 | 5.66 | 2.04 | 80.4% | 134.2 | 124,964 |
| C2 | 4.43 | 3.24 | 76.4% | 104.5 | 110,705 |
| C3 | 4.35 | 3.36 | 75.7% | 111.5 | 117,762 |

No condition had format errors or context overflows and no reply was truncated at the token limit. The constrained-
grammar fallback was needed in at most 0.2% of LLM steps in any RQ1 condition (C0 0.07%, C1 0.10%, C2 0.07%, C3 0.17%;
at most 0.6% in any descriptive arm), so parsing did not shape the results. The agent's thought before an action
was of similar length in the four RQ1 conditions (median 76–92 characters; descriptive arms 71–94). Most failed tasks ran out of steps.

**4) Mechanism checks.** The checks were defined before the test phase to tell "nothing was learned" apart from
"learned but not used".
- *Repeat exposures.* When a drifted operation was called again after its first exposure in a stream, the first
  call failed with the same drift error in 99.3% of C0's repeat exposures, 95.7% of C1's and 81.5% of C2's (C3 82.0%).
  So under EEM about one repeat exposure in five did not fail on its first call (descriptive), more often than under
  reflection retrieval. This is not a lower drift-error count overall: per task, C2 met more drift errors than C0
  (4.43 against 4.01, Table VII).
- *First call at a drifted operation, by drift type and style.* EEM's first calls succeeded most often after a new
  required field (16.9%), a moved operation (11.9%), an enum change (9.0%) and a rename (8.7%), and rarely after a type
  change (1.7%) or a silent error (2.4%); by style, 15.1% with informative errors against 4.0% with terse ones (C0: 0%
  throughout, C1: at most 5.5%; C3 behaved like C2, 14.1% and 4.3%). The numbers of exposures per drift type and
  style are in the evidence files (59–138 per type for C2).
- *Note correctness* (strict / loose type matching). Before any successful call, a C2 note named the true
  change (the new field, type, value or operation) in 14.8% of cases, and its LLM reflection line alone in 10.3% /
  10.7% (21 contradictions in 1,028 notes). C1's reflections, the like-for-like comparison, named it more often:
  15.4% / 16.5% (31 contradictions in 1,585). The outcome update records what changed in the call that later
  succeeded, so an updated note names the true change by construction (178 of 178); this measures the outcome
  difference rather than the LLM, whose line in those notes was right in 55.6% / 61.2% (9 contradictions). Every item
  recorded in a "last working change" line belonged to the drifted operation (precision 1.00, 88 items), and 93% to
  that operation's true drift. At the end of the streams, 72% of C2's notes named the true change (C3: 74%).
- *Retrieval recall.* When a drifted operation that already had a note was called, the note was among the retrieved
  ones in 65% of calls for C2 (51% for C1). C1's retrievals were crowded by near-duplicate reflections: 95% of them
  contained duplicates, which filled 45% of the slots on average.

Taken together, EEM recorded the drift partly (fewer repeat exposures failing on their first call, although before a success only
14.8% of its notes named the true change), but C2 met more drift errors per task than C0 overall (4.43 against 4.01), and this did not translate
into more solved tasks. The design does not isolate why. Descriptively, C2 had more other errors per task than C0
(3.24 against 2.45), ran out of steps more often (76.4% against 63.9%) and carried more prompt tokens per task. Part
of the "other" errors follows from the drift itself: the oracle arm R, which changes only the documentation, had 1.37
per task (Table VIII streams). Three readings are consistent with the observations, and none is tested. (a) The gain
per exposure is too small to change task outcomes: C2's first calls at a drifted operation succeeded in only 15.1%
(informative) and 4.0% (terse) of exposures, while 61–70% of calls go to drifted operations and most failures run
out of steps. (b) Notes are often wrong when they are used: before a success, most notes did not name the true change.
(c) The extra prompt material distracts the 7B model from the task. Retrieval alone does not explain the result:
showing every note (AN, Section IV-D5) gave fewer failed repeat exposures but no higher success.

**5) Descriptive arms (5 streams, 2000–2004).** Table VIII lists the arms next to C0 and C2 on the same streams
(100 tasks each). The oracle arm R, which sees the current schema, solved 67% of the tasks against 21% for C0, the
largest difference of any arm (R − C2 +0.47 [0.31, 0.63]); R still failed a third of the tasks. No memory variant
exceeded C0 on these streams (15–20% against 21%). Showing every note (AN) gave fewer failed repeat exposures (52%)
without higher success (17%), with the largest prompts (21,988 input tokens per task). Without the outcome update
(C2-OU), failed repeat exposures were 87.9% and success 16%. The repeated-drift rates of C0 and C2 in the table come from all 14 streams,
those of the arms from their 5 streams, so the two are not directly comparable. None of the arm differences is large
relative to its interval, except R.

*Table VIII. Descriptive arms on streams 2000–2004 (100 tasks each), descriptive only. Arm − C2: paired difference in
success per stream [95% CI]. Failed repeat exposures: share of repeat exposures whose first call failed (C0–C3: all 14
streams; arms: their 5 streams).*

| Arm | Success | Arm − C2 | API calls / task | Input tokens / task | Other errors / task | Failed repeat exposures |
|---|---|---|---|---|---|---|
| C0 | 21% | | 9.66 | 14,121 | 2.45 (14 streams) | 99.3% |
| C1 | 15% | | 10.35 | 16,984 | 2.04 (14 streams) | 95.7% |
| C2 | 20% | | 9.94 | 18,931 | 3.24 (14 streams) | 81.5% |
| C3 | 19% | | 9.91 | 18,903 | 3.36 (14 streams) | 82.0% |
| F, last $k$ reflections | 15% | −0.05 [−0.18, 0.08] | 10.39 | 17,112 | 2.51 | 96.7% |
| AN, all notes | 17% | −0.03 [−0.19, 0.13] | 9.73 | 21,988 | 3.20 | 52.1% |
| R, oracle documentation | 67% | +0.47 [0.31, 0.63] | 5.97 | 9,126 | 1.37 | 10.8% |
| A1, raw error text | 18% | −0.02 [−0.18, 0.14] | 8.83 | 14,633 | 1.67 | 94.5% |
| A2, no LLM reflection | 17% | −0.03 [−0.10, 0.04] | 9.66 | 16,940 | 2.82 | 80.6% |
| C2-OU, no outcome update | 16% | −0.04 [−0.14, 0.06] | 10.32 | 19,362 | 2.37 | 87.9% |

*Staleness probe* (seeds 3000–3004; a field renamed at the start is renamed again at the midpoint): C0 and C2 both
solved 14% of tasks before the re-drift and 28% after it (there is no run without the re-drift to compare with). C2
updated the stale note after the re-drift in 4 of 5 streams, and the updated note named the new name in 2. After the
re-drift, C2's first call at the re-drifted operation succeeded at its third and fourth exposures (1 of 2 and 1 of 1;
0 of 4 and 0 of 3 at the first two), C0's never.

## E. RQ3 Results

*Table IX. RQ3 (10 seeds × 20 LLM tasks per cell; CAP-steady, 32 scripted + 4 LLM agents). LLM overload rate: share
of the LLM agents' attempts; LLM SLO violation: share of their latency samples; background: the scripted agents;
$J$: Eq. (1) with $\lambda = \gamma = 0.5$. No task was unfinished at $T_{\max}$ or never started, so the censored and
finished completion times are identical.*

| Cell | Solved / 200 | Mean completion time (s) | LLM overload rate | LLM SLO violation | LLM $J$ | Background goodput (calls/s) | Background $J$ | Drift errors / run | Notes / run |
|---|---|---|---|---|---|---|---|---|---|
| C0, no window | 30 | 54.1 | 88.1% | 61.7% | −0.30 | 15.2 | 0.45 | 60.6 | 0 |
| C0 + ACC | 49 | 55.9 | 0.0% | 1.9% | 0.24 | 17.8 | 1.00 | 79.6 | 0 |
| C2, no window | 32 | 58.4 | 90.6% | 62.7% | −0.30 | 15.3 | 0.45 | 56.5 | 20.4 |
| C2 + ACC | 41 | 63.0 | 0.0% | 1.6% | 0.20 | 17.9 | 1.00 | 81.5 | 19.2 |
| C2 + fixed $W = 4$ (descriptive) | 46 | 61.8 | 0.0% | 0.1% | 0.23 | 19.2 | 1.00 | 77.8 | 18.6 |

**1) Pre-registered tests.** None of the three hypotheses was rejected (Table X; per-seed results in Fig. 5). Under ACC, EEM solved 0.8 tasks
fewer per seed than C0 (−0.040 [−0.119, 0.039]); its non-inferiority was not shown, so an EEM effect under load was not
observed, although the interval still includes an advantage of up to 0.8 tasks per seed. Within EEM, ACC solved 0.9
tasks more per seed than no window (+0.045 [−0.023, 0.113]), not significant. Of the two RQ3 expectations, "ACC raises
LLM-task success over no window" agrees in direction for both C2 and C0 (C0: 49 against 30 solved, not a tested
comparison) but was not confirmed, and "the EEM effect holds under ACC" has no effect to hold.

*Table X. Pre-registered RQ3 hypotheses (10 seeds; mean difference per seed as a share of 20 tasks).*

| Hypothesis | Mean difference [95% CI] | $n$ / untied | $p$ | Adjusted $p$ | MDD | Outcome |
|---|---|---|---|---|---|---|
| NI-R1: C2 + ACC non-inferior to C0 + ACC | −0.040 [−0.119, 0.039] | 10 / 7 | 0.445 | 0.445 | 0.124 | not shown |
| S-R1: C2 + ACC superior to C0 + ACC | −0.040 [−0.119, 0.039] | 10 / 9 | 0.889 | 0.889 | 0.124 | not rejected (weight 0) |
| R2: ACC superior to no window, within C2 | +0.045 [−0.023, 0.113] | 10 / 8 | 0.125 | 0.250 | 0.108 | not rejected |

**2) Interaction.** The interaction estimate is −0.05 [−0.13, 0.03] (descriptive). Success without a window was 0.15 for C0 and 0.16
for C2, below the pre-registered floor of 0.2 for both, so the interaction is reported as uninformative.

**3) What ACC did to the API** (Table IX). Without a window, 88–91% of the LLM agents' attempts met an overload response and
62–63% of their latency samples violated the SLO; with ACC both fell to 0% and about 2%, and the scripted agents' goodput
rose from 15.2–15.3 to 17.8–17.9 calls/s, as in the RQ2 CAP-steady results. With ACC, C2's tasks took 4.6 s longer
on average (63.0 against 58.4 s; [−0.1, 9.3], an interval that includes 0), which is consistent with LLM calls waiting
in the gateway queue behind the scripted agents. Under ACC, C2's tasks took 7.2 s longer than C0's [3.7, 10.7],
consistent with EEM's extra LLM calls in modelled time. Overload hides drift: with
no window, fewer drift errors were observed (56–61 per run against 78–82 with a window), because calls whose retries
are exhausted never reach schema validation.

**4) Descriptive cells.** The fixed window $W = 4$, RQ2's global baseline, was at least as good as ACC on every measure
in this regime: 46 against 41 solved (+0.025 [−0.034, 0.084] per seed), SLO violation 0.1% against 1.6%, background
goodput 19.2 against 17.9 calls/s, and tasks 1.2 s shorter. This is consistent with RQ2's P2 in CAP-steady, the regime
where a window of 4 is optimal (Section IV-B). With LLM times three times shorter (seeds 4000–4004), the R2 difference was +0.10 per seed [0.01, 0.19] (cells: C0
25% and 14%, C2 21% and 11%, with and without ACC), against +0.01 on the same five seeds in the main runs; C0's ACC
difference was +0.11, close to its main-run value (+0.095 over 10 seeds), and C2 − C0 under ACC was −0.04. These are
descriptive values on 5 seeds, not a test, and they do not show why C2's ACC difference changed. A private store per LLM
agent instead of the shared one changed success by +0.01 [−0.10, 0.12] per seed (5 seeds), so the data give no
evidence for or against sharing the store.

*Fig. 4.* Success by task position on the 14 RQ1 test streams: share of tasks solved in each block of five
positions, mean over streams; error bars ±1 standard error across streams for C0 and C2. Descriptive; the
pre-registered position test is the GEE interaction in Section IV-D2. (`docs/evidence/s35_results_2026-12-09/fig_rq1_position.png`)

*Fig. 5.* RQ3, tasks solved per run (of 20) for each of the 10 test seeds; grey lines join the same seed without a
window and with ACC; black ticks are medians. C2 with the fixed window $W = 4$ is a descriptive cell. The tests are in
Table X. (`docs/evidence/s35_results_2026-12-09/fig_rq3_cells.png`)

## F. Limitations of RQ1 and RQ3

- *One small model.* All agents use one 4-bit 7B model. Its success was low (C0 21% on test streams, against 38% on
  the development streams, which drew drift from a disjoint pool), and most failures were budget exhaustion; a
  stronger model could use notes differently. The result is about EEM with this model, not about memory in general.
- *Power.* With 14 streams, the MDD for success is about two tasks per stream; with 10 seeds, 2.2–2.5 tasks per run
  for RQ3. Smaller effects in either direction could not be detected, and several tests had few untied streams.
- *Dense, synthetic drift.* 61–70% of calls went to drifted operations, denser than we expect of production APIs; the
  API suite, the error formats and EEM's parser were written by the same author.
- *A prompt tuned for C0.* The documentation-tool wording was chosen to maximise C0's success on development streams,
  and EEM was not re-tuned with it; this favours C0. The development pilot had already shown C2 below C0 (28 against
  38 of 100).
- *Modelled time.* Virtual completion times use a measured but modelled LLM time, and the RQ3 ACC effect within EEM
  depends on it: on the same five seeds, R2's difference was +0.01 with the measured LLM time and +0.10 [0.01, 0.19]
  with LLM times divided by three (descriptive).
- *Descriptive arms* run on 5 streams or seeds and support no tests.
- *RQ3 load.* The LLM agents' successful calls were about 1–1.5% of the scripted agents' (0.18–0.28 against 15–19
  calls/s; the design had stated "under 1%"), so "EEM reduces load on the API" cannot be tested.
- *Mechanism explanations* in Sections IV-D4 and IV-D5 are observations, not tested causes.
- *One deviation* (the re-pin after block 5 that added the descriptive-phase steps) is stated above; it changed no
  agent, memory, API or analysis code.

## Provenance (not part of the paper text)

- `docs/evidence/s35_results_2026-12-09/`: `primary.json` (Colab, AP) and its reproduction script, `full_T.json`,
  `full_S.json`, `full_analysis.py`, the unit indexes and the final bundle.
- Table V, VI: `primary.json` (`rq1.cells`, `rq1.hypotheses`, `rq1.graph`). Table VII: `full_T.error_splits`,
  `full_T.cost_per_solved`. Section D2: `full_T.learning_curves` (halves computed from the 20 positions),
  `full_T.mixed_model` (GEE; `quotable` false). Section D3: `full_T.c1_vs_c0`, `c3_vs_c2_tost`, `ratio_of_sums`.
  Section D4: `full_T.mechanism`, `full_T.exposures`. Fallback, truncation and thought lengths: `s35_llm_step_rates.csv` (computed from the T and S exports). Figs. 4-5: drawn from the T and S exports. Table VIII: `full_S.arms_vs_c2`, `full_S.mechanism`,
  `full_S.sp`. Table IX and Section E: `primary.json` (`rq3`), `full_T.rq3_secondary`, `full_S.rq3_secondary`,
  `full_S.rq3_extras`.

## Review record (not part of the paper text)

- Fresh-context check of r1 (2026-12-09): 6 High, 9 Medium, 4 Low; applied in r2 after checking each claim (GPU-hour
  scope: the ledger counts from `benchmark_start`, i.e. 54.9 h includes the 11.41 h before the test phase; 31
  templates; greedy decoding; matched-seed R2 +0.01; E4 `below_initial_level`; per-condition note correctness and
  D209 strict/loose). High: all four RQ1 expectations and both RQ3 expectations reported; test-phase GPU-hours;
  two-stage unblinding; the re-pin described as the planned D212 step with adoption by replay; "does not exist"
  replaced; "correct by construction" for updated notes, with the LLM-line rates. Medium: like-for-like C1 vs C2
  reflection correctness, precision_op as headline, mixed stream sets in Table VIII, oracle wording, matched-seed
  sensitivity without a mechanism, RQ3 hypothesis table with weights and adjusted p, "solved by both" restriction,
  E4 flag, the dev pilot (C2 28/100 vs C0 38/100) disclosed. Low: planned/achieved n, unfinished 0, epoch, C3
  exposures, wording that read as tested, symmetry sentence, setup details, style. Open: fallback/truncation rates
  and thought lengths per condition (not computed yet).
- User's second opinion on r2 (2026-12-09): 0 High, 5 Medium, Low items; all applied in r3 after checking the
  numbers in the evidence JSON: NI3 with its context (C1 below C0); repeat exposures vs drift errors per task; three
  untested readings, with R's 1.37 other errors per task and AN against the retrieval reading; the full RQ1 graph;
  the modelled-time limitation with the matched-seed R2 values; Table VIII with C1/C3 rows, arm − C2 differences and
  other errors; staleness first calls; C1 vs C0 API calls; J in Table IX; W = 4 at least as good on every measure;
  "denser than we expect"; the C0-tuned prompt as a limitation; the blinding status details; the "no strong prior"
  expectation; D212 timing.
