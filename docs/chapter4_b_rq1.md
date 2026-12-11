# IV. RESULTS — part B (draft r4)

## B. RQ1 Results

**1) Pre-specified tests.** Table II gives the solved tasks and Table III the six hypotheses. Only NI3 was supported (its null hypothesis rejected):
EEM is non-inferior to reflection retrieval (C1). This needs its context: C1 itself solved fewer tasks than C0
(secondary, Section IV-B3), and its retrievals were crowded by near-duplicate reflections (Section IV-B4), so NI3 says that EEM is
not worse than a condition that did worse than no memory. EEM was **not** shown to be non-inferior to the memory-less agent
(NI1): it solved 48 tasks against C0's 60, a mean of 0.86 tasks fewer per stream (95% CI −2.05 to +0.34 tasks). With
NI1 not rejected, S1 receives no weight. On tasks solved by both conditions, EEM needed fewer API calls than C0 (0.82
fewer per task, $p = 0.021$) and than C1 (0.53 fewer, $p = 0.016$), but at the levels the graph gives them these are not
rejections (adjusted $p$ 0.064 and 0.0625). E4 could not have been rejected at its initial level in any case: with 7
untied streams its smallest attainable $p$ (0.0078) is above that level (0.00625), so it depended on weight passed from
another rejected hypothesis. The pre-specified version that counts failed units as unsolved gives the same results,
because no unit failed.

*Table II. RQ1 test streams (14 streams × 20 tasks): tasks solved (no task unfinished or never started).*

| Condition | Solved / 280 | Success |
|---|---|---|
| C0, ReAct (no memory) | 60 | 21.4% |
| C1, reflection retrieval | 38 | 13.6% |
| C2, EEM | 48 | 17.1% |
| C3, EEM without links | 45 | 16.1% |

*Table III. Pre-specified RQ1 hypotheses. Mean difference = C2 minus comparator per stream (success: share of the 20
tasks, i.e. 0.05 = one task; API calls: calls per jointly solved task, negative = C2 fewer). One-sided exact sign-flip
$p$; adjusted $p$ from the graphical procedure (family-wise one-sided 0.025).*

| Hypothesis | Mean difference [95% CI] | $n$ / untied | $p$ | Adjusted $p$ | MDD | Outcome |
|---|---|---|---|---|---|---|
| NI1: C2 non-inferior to C0 (success) | −0.043 [−0.103, 0.017] | 14 / 8 | 0.449 | 0.449 | 0.104 | not supported |
| S1: C2 superior to C0 (success) | −0.043 [−0.103, 0.017] | 14 / 13 | 0.943 | 0.943 | 0.104 | not tested (weight 0) |
| E2: C2 fewer calls than C0 | −0.82 [−1.59, −0.05] | 12 / 9 | 0.021 | 0.064 | 1.34 | not supported |
| NI3: C2 non-inferior to C1 (success) | +0.036 [−0.019, 0.091] | 14 / 12 | 0.004 | 0.018 | 0.096 | **supported** |
| S3: C2 superior to C1 (success) | +0.036 [−0.019, 0.091] | 14 / 11 | 0.115 | 0.230 | 0.096 | not supported |
| E4: C2 fewer calls than C1 | −0.53 [−0.97, −0.08] | 12 / 7 | 0.016 | 0.0625 | 0.78 | not supported (below initial level) |

The MDDs set the scale of what 14 streams can show: about two tasks per stream for success, so a smaller true
difference between C2 and C0 could not have been detected; the confidence interval for NI1 does, however, exclude
an advantage for EEM of more than about one third of a task per stream. Computed after the fact from the MDD (paired-$t$
approximation, post hoc), the power to show NI1 if C2 and C0 were truly equal was about 18.5% at the initial level
$\alpha/4$ (38.9% at the full one-sided 0.025), so "not shown" was the likely outcome even without a true difference; no
power calculation was made at design time. E2 and E4 compare calls on jointly solved tasks, a subset selected by the
outcome. Two streams had no task solved by both C2 and
C0 (and two by both C2 and C1) and are left out of E2 (E4).

**2) Pre-specified expectations.** Four RQ1 expectations were written before any run. (i) "C2 is non-inferior to C0
and C1 in success": it held against C1 and did not hold against C0. (ii) "C2 needs fewer API calls than C0 and C1 on
jointly solved tasks": the direction held, but neither test was rejected (E2, E4 above). (iii) "The C2 − C0 advantage
grows with position in the stream": it did not hold. C2's success was the same in the first and second half of the
streams (17.1% each), while C0's was 17.1% and 25.7% (Fig. 1). (iv) "With the outcome update, the advantage is at least as
large for terse as for informative errors" (descriptive): it did not hold. C2's first call at a drifted operation
succeeded in 15.1% of exposures with informative errors and 4.0% with terse ones, against 0% for C0 in both styles.
The design also stated no strong prior for C3 against C2 or for C2 against C1, which bears on how NI3 and S3 are
read. The task-level GEE model [44] (logistic, with condition, centred position and their interaction; stream-clustered,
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
all tasks, EEM did not make fewer calls (over the 14 streams: 10.01 calls per task against C0's 9.76; Section IV-B6). EEM's own cost is high (Table IV): per solved task it used 2.2 times as many LLM calls and
1.7 times as many input tokens as C0, because it solved fewer tasks and adds a reflection call and notes to the
prompt.

*Table IV. RQ1 test streams, per task (errors, budget) and per solved task (cost). Drift errors: API calls answered
with an error caused by drift (a validation or moved-operation error, or an error in an HTTP 200 body); other errors:
all other API errors of the agent (documented schema violated, unknown operation or resource, business rule).*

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
  (4.43 against 4.01, Table IV).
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
per task (Table V streams). Three readings are consistent with the observations, and none is tested. (a) The gain
per exposure is too small to change task outcomes: C2's first calls at a drifted operation succeeded in only 15.1%
(informative) and 4.0% (terse) of exposures, while 61–70% of calls go to drifted operations and most failures run
out of steps. (b) Notes are often wrong when they are used: before a success, most notes did not name the true change.
(c) The extra prompt material distracts the 7B model from the task. Retrieval alone does not explain the result:
showing every note (AN, Section IV-B5) gave fewer failed repeat exposures but no higher success.

**5) Descriptive arms (5 streams, 2000–2004).** Table V lists the arms next to C0 and C2 on the same streams
(100 tasks each). The oracle arm R, which sees the current schema, solved 67% of the tasks against 21% for C0, the
largest difference of any arm (R − C2 +0.47 [0.31, 0.63]); R still failed a third of the tasks. No memory variant
exceeded C0 on these streams (15–20% against 21%). Showing every note (AN) gave fewer failed repeat exposures (52%)
without higher success (17%), with the largest prompts (21,988 input tokens per task). Without the outcome update
(C2-OU), failed repeat exposures were 87.9% and success 16%. The repeated-drift rates of C0 and C2 in the table come from all 14 streams,
those of the arms from their 5 streams, so the two are not directly comparable. None of the arm differences is large
relative to its interval, except R.

*Table V. Descriptive arms on streams 2000–2004 (100 tasks each), descriptive only. Arm − C2: paired difference in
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

**6) Exploratory analyses after review (post hoc, not pre-specified).** Two conference reviews asked for these;
they use only the existing test-phase export (no new runs).

- *Stream position.* Tasks solved per block of five positions (C0 / C1 / C2 / C3): positions 1–5, 13 / 8 / 10 / 10;
  6–10, 11 / 11 / 14 / 13; 11–15, 23 / 9 / 12 / 13; 16–20, 13 / 10 / 12 / 9. Positions 11–15 hold 11 of C0's 12-task
  lead over C2: C0 solved more tasks there than C2 in 9 of 14 streams and fewer in none, and the lead is spread over
  about a dozen task templates: C0 solved more tasks there than C2 on 12 of 28 templates (by one or two tasks each)
  and fewer on 2. Every condition meets the same task at each position of a
  stream, so the block holds the same tasks for C0 and C2. We found no cause.
- *Repeat exposures, broken down.* Of C2's 356 repeat exposures (81.5% failed on their first call), a note on the
  operation that named the true change existed before the call in 61.0%; when one existed, it was retrieved at that
  step in 49.8% (unlike the retrieval recall of IV-B4, which counts every call to an operation that already had a
  note, correct or not, this counts only repeat exposures with a correct note); and when a correct note was retrieved, the first call succeeded in 54.6% (of 108 cases), against 2.8%
  without a retrieved correct note. C3 is similar (56.9% / 50.8% / 55.4%); C1's figures are 34.2% / 23.4% / 38.5%.
  So the loss is spread over every stage: in 39.0% of repeat exposures no correct note existed, a correct note was
  retrieved in only about half of the rest, and after a retrieved correct note the first call still failed with the
  drift error in about 45%. (A first call counts as failed only if it fails with the drift error.) Repeat-exposure failures count only the first call of each repeat
  exposure; drift errors per task count every failed call, so the two measures can move in opposite directions.
- *Documentation lookups.* Calls to the documentation tool per task: C0 1.04, C1 0.61, C2 0.34, C3 0.36. The share of
  drift errors followed directly by a lookup: C0 19.5%, C1 7.6%, C2 3.9%, C3 4.8%. The memory conditions consulted
  the current documentation about three times less often than C0, while the oracle arm R, which sees the current
  schema, solved about three times as many tasks.
- *API calls over all tasks.* Over all 14 streams, API calls per task were C0 9.76, C1 10.34, C2 10.01 and C3 9.97;
  Table V gives the values on its five streams (9.66 for C0, 9.94 for C2). EEM did not make fewer calls over all tasks.
- *EEM's distinctive parts.* Links: C3 solved 45 tasks against C2's 48. Outcome update: without it (C2-OU, 5
  streams, descriptive) success was 16% against 20% and failed repeat exposures 87.9% against 81.5%. Neither part
  showed a measurable benefit on success.
- *Untied streams.* E2 had 9 untied streams of 12 with jointly solved tasks, E4 only 7, so E4's smallest exact
  one-sided $p$ is $1/128 \approx 0.0078$, above its initial level $\alpha/4 = 0.00625$: E4 could be rejected only after
  weight passed to it. The 95% intervals in Table III are unadjusted $t$ intervals, which is why E2's interval
  excludes zero while its adjusted $p$ does not reach the level.

**7) Follow-up after the conference reviews: documentation refresh (pre-specified).** A follow-up
(`docs/rq1_followup_design.md`), fixed before its runs, added one arm, DR. It is not part of the blinded RQ1 phase: it
reuses the same 14 test streams after unblinding, and the idea came from the post hoc documentation-lookup analysis of
those streams (Section IV-B6). The test was pre-specified, but the hypothesis was suggested by the test data. DR is C0 plus the current documentation of
an operation, shown right after a non-transient error on it. The refresh costs no step and no LLM call, and is not
counted as a documentation lookup. DR ran on the same 14 test streams with the same model and platform at a later
commit.

Five checks tied it to the stored units, and all passed:

- every DR unit ran on platform epoch 0;
- the stored C0 unit replayed exactly at that commit;
- every DR unit's platform stamp equals its C0 pair's;
- DR's steps up to and including its first refreshed step equal C0's;
- the plan's hashes of the design and the analysis match.

Results:

- **DR beat C0 (pre-specified H-DR1).** DR solved 96 of 280 tasks against C0's 60 (+2.57 tasks per stream, 95% CI
  +1.20 to +3.94; exact one-sided $p = 0.0013$, 13 of 14 streams untied).
- **DR beat C2 by more (descriptive).** It solved 48 more tasks than C2 (+3.43 per stream, 95% CI +2.24 to +4.62).
- **DR did not prevent the first failure.** On repeat exposures its first call failed as often as C0's (99.1% against
  99.3%; C2 81.5%). DR recovered within the task instead:
  - drift errors per task 3.47 (C0 4.01);
  - tasks out of steps 51.1% (C0 63.9%);
  - LLM calls per solved task 27.9 (C0 47.3, C2 104.5).
- **DR was still far below the oracle R** on the five streams where R ran (34% against 67%).
- **Free steps (exploratory, post hoc).** DR saw 5.39 refreshes per task (2.44 per solved task) without spending
  steps, while the step budget allows six steps beyond the minimum and C0 spends a step on every lookup (1.04 per task). If each
  refresh had cost one step and the trajectory stayed the same, 69 of DR's 96 solved tasks would still have fit the
  budget, against C0's 60 (script `step_budget.py` in the follow-up's evidence folder). DR's lead over C0 would shrink
  from 36 to 9 tasks, so up to about three quarters of it may come from free steps rather than from the information
  itself. DR against C2 is the cleaner comparison, since
  EEM's notes are also free, but it is descriptive. The charged arm DRC (item 8 below) tests this directly.

**8) Follow-up 2: a charged documentation lookup (pre-specified).** Both second-round reviewers asked whether DR's
gain came from free steps. A second follow-up (`docs/rq1_followup2_design.md`), fixed before its runs, added arm DRC:
C0 plus, after the first non-transient error on an operation in a task, an automatic `get_api_docs` step that costs
one step of the budget and one API call (no LLM call). It fires at most once per operation per task and appears in the
history as an assistant turn in the agent's own format with the thought "[automatic] documentation lookup after the
error". Like DR, it reuses the 14 test streams after unblinding and was suggested by their data. Before the runs, all
14 stored C0 units and all 14 stored DR units replayed exactly at the new code; the prefix and mechanism checks of the
analysis passed.

- **Pre-specified test (H-DRC1, DRC superior to C0): not supported.** DRC solved 73 of 280 tasks, C0 60: +0.93 tasks
  per stream (success +0.046), 95% CI −0.24 to +2.09, exact one-sided sign-flip p = 0.071, 14 untied streams. By the
  pre-stated rule this is inconclusive, not evidence that the two are equal.
- **Descriptive.** DRC − DR: −1.64 tasks per stream (95% CI −2.94 to −0.35); DRC − C2: +1.79 (+0.58 to +2.99). Of DR's
  36-task lead over C0, 23 tasks (64%) were lost; this share mixes the cost in steps with the once-per-operation rule
  and the different history form. DRC made 2.41 forced lookups per task (1.88 inside solved tasks per solved task,
  against DR's 2.44 refreshes) and 0.39 lookups of its own (C0: 1.04); 65.4% of its tasks ran out of steps (C0 63.9%,
  DR 51.1%); its first call on a repeat exposure failed in 99.0% of cases; it needed 30.4 LLM calls per solved task
  (C0 47.3, DR 27.9). DR's budget-only counterfactual was 69 tasks; DRC solved 73 (no test; it follows other
  trajectories and is no bound). Exploratory: 88 of DRC's 108 own lookups (81%) reused the automatic thought text
  word for word, and none of its other steps did, so its own lookup count partly reflects copying. On the five streams with the oracle arm: DRC 22%, C0 21%, DR 34%, R 67%.
- **In short:** current documentation at the point of failure helped this agent when it was free; charged at a step
  per lookup, its gain over no memory was smaller and not significant. A memory of past errors did not help, and none
  of these came near knowing the schema in advance.

*Fig. 1.* Success by task position on the 14 RQ1 test streams: share of tasks solved in each block of five
positions, mean over streams, for C0, C1, C2 and C3; error bars ±1 standard error across streams for C0 and C2 (C1 and C3
are drawn thinner, as means only). Descriptive; the
pre-specified position test is the GEE interaction in Section IV-B2. (`docs/evidence/s35_results_2026-12-09/fig_rq1_position.png`)

## Provenance (not part of the paper text)

The post hoc analyses in IV-B6 (2026-12-10) are in `docs/evidence/review_analyses_2026-12-10/` (`analyses.py` and its CSV files, reproduced byte for byte).

Moved here from `chapter4_rq13.md (D; Fig. 4 from E)` when Chapter IV was reordered to RQ1 first (2026-12-09); the earlier provenance and review
records, with the old section, table and figure numbers, are in `docs/chapter4_notes.md`.
