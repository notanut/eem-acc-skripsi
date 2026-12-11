# Title, Abstract and V. Conclusion (provisional draft r2)

<!-- Provisional: written before the supervisor meeting (bimbingan) on how to frame the negative EEM result; adjust
after it. Every number is from Chapter IV (docs/chapter4.md) and its evidence. Keywords follow the proposal's list,
adjusted. -->

## Title options

1. **Learning from API Execution Experience? An Evaluation of Self-Reflective Memory and Adaptive Concurrency Control
   for LLM Agents** (keeps the proposal's title and signals the evaluation; recommended)
2. **Adaptive Concurrency Control Protects Shared APIs, but Execution Memory Does Not Help a Small LLM Agent Recover
   from Schema Drift** (states both findings; long)
3. **Execution Experience Memory and Adaptive Concurrency Control for LLM Agents: A Pre-Specified Evaluation**
   (neutral; stresses the method)

## Abstract

LLM-based agents that call external APIs face two problems: interfaces change at run time, so calls that follow
outdated documentation fail, and many agents calling the same API at once can overload it. We propose two components
and evaluate them in a pre-specified study (plan committed before the test phase), blinded for the experiments with LLM agents. Execution Experience Memory
(EEM) turns non-transient API errors into structured notes with a verbal reflection, shares them among agents,
records what changed in a later successful call, and retrieves relevant notes into the prompt. The Adaptive
Concurrency Controller (ACC) limits the API calls in flight for all agents and adapts the limit with
additive-increase/multiplicative-decrease (AIMD) to measured latency and overload signals. With a 7B open-weight model
on 14 task streams with schema drift, EEM was not shown to be non-inferior to an agent without memory (48 against 60
of 280 tasks solved); it was non-inferior only to reflection retrieval, which itself solved fewer tasks (38). Before a
call succeeded, only 14.8% of EEM's notes named the true change. In a pre-specified follow-up, showing the agent the
current documentation of an operation right after a failure on it solved 96 of 280 tasks (one-sided $p = 0.0013$
against no memory) when free, but 73 when the lookup was charged (one step, once per operation per task), which
was not significant (one-sided
$p = 0.071$). In a discrete-event simulation with four server
regimes, ACC was the only tested method (among static windows, token buckets and ablations) that met the server-side latency SLO,
call-success and overload limits in all eight loaded scenario cells, averaged over each run; on development seeds no configuration of
three re-implemented adaptive limiters did, but in four milder new regimes small static limits also passed and ACC
failed one cell. Against a fixed window tuned for each scenario,
it lost 0.068 and 0.063 normalised goodput in two regimes, gained 0.35 where capacity changed, and, contrary to the
pre-specified expectation, had a higher overload rate where a rate limit was binding (7.3%, within the 10% limit). Under load,
both agents solved more tasks with ACC than without a window (49 against 30, not tested, and 41 against 32 of 200), but the one
pre-specified test was not significant, and for EEM a fixed window of 4 did at least as well (46 against 41,
descriptive). We release the simulation, the task suite, the test chain and all analysis code.

*Index Terms* — LLM agents, tool learning, schema drift, self-reflection, agent memory, adaptive concurrency control,
AIMD, rate limiting, pre-specified analysis.

<!-- About 420 words after the follow-ups (longer than a conference abstract; the IEEE version has its own, 6-page one). "We release": only if the repository will be made public; otherwise drop the last sentence. -->

## V. Conclusion

This paper asked whether an LLM agent can learn from its own API execution errors (RQ1), whether an adaptive
concurrency controller protects a shared API (RQ2), how the two combine (RQ3), and how sensitive the results are to
the methods' parameters (RQ4). The primary tests were pre-specified and run on held-out test seeds; for RQ1 and RQ3 the analysis code was frozen
before the test phase, whose results stayed blinded until the primary analysis ran, and that analysis reproduces bit
for bit from the exported runs.

**EEM (RQ1).** EEM did not help the 7B agent solve more tasks: it solved fewer than the agent without memory (48
against 60 of 280; non-inferiority not shown), met more drift errors per task, and ran out of steps more often. It
recorded the drift only partly. Repeat exposures to a drifted operation failed less often than without memory (81.5%
against 99.3%), and once a later call had succeeded, the outcome update recorded the true change in its notes (by
construction); before a success, only 14.8% of its notes named the change. In this setup, reflection retrieval also solved
fewer tasks than the agent without memory (38 against 60 of 280; secondary test). The study cannot say which of three explanations holds: the benefit per
exposure is too small to change a task's outcome, notes are often wrong when they are used, or the extra prompt
material distracts a small model. An oracle arm that sees the current schema of every operation from the start solved
about three times as many tasks as the agent without memory (67% against 21%; descriptive, 5 streams). This is an
upper bound, since the oracle also helps on first exposures, which no memory can; still, the gap is large, and in this
setup no memory variant closed any of it. A pre-specified follow-up (Section IV-B7) closed part of it without
memory: showing the agent the current documentation of an operation right after a failure on it solved 96 of 280
tasks against C0's 60 (one-sided $p = 0.0013$) and EEM's 48. It did not prevent first failures, but let the agent
recover within the task. That refresh cost no step; when a second follow-up (Section IV-B, item 8) charged each lookup
one step and one API call (once per operation per task, shown as a marked step in the history), the agent solved 73
tasks, and the gain over C0 was not significant (one-sided
$p = 0.071$, inconclusive).

**ACC (RQ2).** A single AIMD window, driven by latency against a target set below the SLO and by overload signals,
was the only tested method that kept every loaded scenario cell within the limits, judged on server latency and averaged
over each run: during the CAP-drop event it exceeded the SLO and overload limits, and with an overload limit of 5% no
tested method would be feasible (exploratory). A pre-specified follow-up (Section IV-C8) found no configuration of
re-implementations of three published adaptive limiters (Gradient2, Vegas, overload-only AIMD) feasible in all 8
original loaded cells on development seeds, but in four milder new regimes ACC was feasible in 7 of 8 loaded cells
(one overload failure under a rate limit), the selected Vegas in 6 at a similar score, and small static limits in all
8 at lower scores; growing the window only when it is in use cut the overload during
the capacity drop by a third to two thirds. On development seeds, a
configuration selected without one scenario was still feasible on it, although the grid itself, including
$\kappa = 0.8$, was set after calibration runs on all four regimes. It is not free: where a single small window is
optimal (CAP-steady) or the optimal window is known in advance (CAP-burst), a fixed window does slightly better (by
0.068 and 0.063); AIMD finds a rate limit by exceeding it, here at an overload rate of 7.3% (within the 10% limit) and with
higher end-to-end latency; and it recovers slowly after capacity returns. Its feasibility depended most on the target
margin $\kappa$: every feasible grid configuration used the lowest grid value, 0.8 ($\kappa = 0.7$, tested only in
the boundary check, was also feasible), and along the feasible front its score fell as the latency-decrease gain $\alpha$ grew.

**Both under load (RQ3).** ACC protected the API in the presence of LLM agents; both agents solved more tasks with it
than without a window, but the one pre-specified test was not significant, and for EEM a fixed window of 4 did at
least as well (46 against 41, descriptive).

**Implications.** For agents that call evolving APIs, the results argue for (i) giving the agent the current schema
directly, rather than relying on it to look the schema up or to remember past errors (arm R: 67% against 21%,
descriptive); showing the current documentation when an operation fails helped when free (96 against 60 tasks) but
not significantly when charged (73); and (ii)
controlling concurrency against latency, not only against 429 responses (in simulation, ACC without its latency branch
was feasible in 1 of 8 cells).

**Limitations and future work.** The findings hold for one 4-bit 7B model, a synthetic API with dense drift, modelled
LLM time and 14 test streams, which can detect only differences of about two tasks per stream. Future work should
test EEM and documentation lookups with stronger models, and EEM with notes written only after a fix is
confirmed (a hypothesis that no arm here tested), and with a prompt tuned for
EEM rather than for the agent without memory; evaluate ACC on real APIs and with LLM agents that produce a larger
share of the load; and replace the modelled LLM time with measured times, to which the RQ3 effect of ACC was
sensitive (descriptive, 5 seeds).

## Notes for the authors (not part of the paper text)

- r2 (2026-12-09) applies the user's second opinion: P1 (+0.444/+0.558, "close to certain by construction") is no
  longer in the Abstract; P2 numbers are given instead. The 178/178 note correctness is by construction and is no
  longer presented as a finding; the 14.8% is. Implication "notes only after a confirmed fix" moved to future work as
  a hypothesis (arms A2 17% and C2-OU 16% against C2 20% do not support it).
- "Three times as many tasks": R 67% against C0 21% is 3.2 times; against C2 20% it is 3.35 times (streams 2000–2004,
  descriptive, Table V).
- RQ4 is answered in Section IV-E; the Conclusion folds the ACC part into the ACC paragraph.
