# Title, Abstract and V. Conclusion (provisional draft r1)

<!-- Provisional: written before the supervisor meeting (bimbingan) on how to frame the negative EEM result; adjust
after it. Every number is from Chapter IV (docs/chapter4.md) and its evidence. Keywords follow the proposal's list,
adjusted. -->

## Title options

1. **Learning from API Execution Experience? An Evaluation of Self-Reflective Memory and Adaptive Concurrency Control
   for LLM Agents** (keeps the proposal's title and signals the evaluation; recommended)
2. **Adaptive Concurrency Control Protects Shared APIs, but Execution Memory Does Not Help a Small LLM Agent Recover
   from Schema Drift** (states both findings; long)
3. **Execution Experience Memory and Adaptive Concurrency Control for LLM Agents: A Pre-Registered Evaluation**
   (neutral; stresses the method)

## Abstract

LLM-based agents that call external APIs face two problems: interfaces change at run time, so calls that follow
outdated documentation fail, and many agents calling the same API at once can overload it. We propose two components
and evaluate them in a pre-registered, blinded study. Execution Experience Memory (EEM) turns non-transient API errors
into structured notes with a verbal reflection, shares them among agents, records what changed in a later successful
call, and retrieves relevant notes into the prompt. The Adaptive Concurrency Controller (ACC) limits the API calls in
flight for all agents and adapts the limit with additive-increase/multiplicative-decrease (AIMD) to measured latency
and overload signals. In a discrete-event simulation with four server regimes, ACC met the latency SLO, call-success and overload limits in all eight loaded scenario cells, the only tested method to do so, and outperformed the closest-to-feasible static global baselines by 0.44–0.56 normalised goodput; against a fixed window tuned for each scenario it lost slightly in two regimes, gained 0.35 where capacity changed, and,
where a rate limit bound, met more 429 responses (7.3%, within the limit). With a 7B open-weight model on 14 task streams with schema drift,
EEM was not shown to be non-inferior to an agent without memory (48 against 60 of 280 tasks solved), although it was non-inferior to reflection retrieval and, once a call succeeded, its outcome update recorded the true
change. Under load, ACC raised the
number of solved tasks for both agents, but no pre-registered RQ3 test was significant. We release the simulation,
the task suite, the test chain and all analysis code.

*Index Terms* — LLM agents, tool learning, schema drift, self-reflection, agent memory, adaptive concurrency control,
AIMD, rate limiting, pre-registration.

<!-- About 230 words. "We release": only if the repository will be made public; otherwise drop the last sentence. -->

## V. Conclusion

This paper asked whether an LLM agent can learn from its own API execution errors (RQ1), whether an adaptive
concurrency controller protects a shared API (RQ2), how the two combine (RQ3), and how sensitive the results are to
the methods' parameters (RQ4). The primary tests were pre-registered and run on held-out test seeds; for RQ1 and RQ3 the analysis code was frozen
before the test phase, whose results stayed blinded until the primary analysis ran, and that analysis reproduces bit
for bit from the exported runs.

**ACC (RQ2).** A single AIMD window, driven by latency against a target set below the SLO and by overload signals,
was the only method that kept every loaded scenario within the limits, and a configuration selected without a
scenario still worked on it. It is not free: where one small window is optimal and known, a fixed window does better;
AIMD finds a rate limit by exceeding it, at a bounded 429 rate and higher end-to-end latency; and it recovers slowly
after capacity returns. Its feasibility depended most on the target margin $\kappa$: every feasible configuration used the lowest value
tested, 0.8.

**EEM (RQ1, RQ3).** EEM did not help the 7B agent solve more tasks. It recorded the drift partly, and once a later call had succeeded, the outcome update recorded the true change in its notes, yet the agent solved fewer tasks than without memory, met more
drift errors per task, and ran out of steps more often. Reflection retrieval did worse still, so an unstructured
verbal memory is not a safe default either. The study cannot say which of three explanations holds: the benefit per
exposure is too small to change a task's outcome, notes are often wrong when they are used (before a success, most
did not name the change), or the extra prompt material distracts a small model. An oracle arm that sees the current
documentation solved about three times as many tasks (descriptive, 5 streams), so the gap that memory would have to
close is large, and in this setup no memory variant closed any of it. Under load, ACC protected the API in the presence of
LLM agents, and the agents solved more tasks with it, but not significantly.

**Implications.** For agents that call evolving APIs, the results argue for (i) giving the agent the current schema of a
failing operation directly, rather than relying on it to look the schema up or to remember past errors; (ii) writing a note only after a fix is confirmed, since notes written before a confirmed fix rarely named the true change; and (iii) controlling concurrency against latency, not only against 429 responses.

**Limitations and future work.** The findings hold for one 4-bit 7B model, a synthetic API with dense drift, modelled
LLM time and 14 test streams, which can detect only differences of about two tasks per stream. Future work should
test EEM with stronger models and with a documentation-refresh step, confirm-before-write notes, and a prompt tuned
for EEM rather than for the memory-less agent; evaluate ACC on real APIs and with LLM agents that produce a larger
share of the load; and replace the modelled LLM time with measured times, on which the RQ3 effect of ACC depended.

## Notes for the authors (not part of the paper text)

- "Outperformed the best static global baselines by 0.44–0.56": P1a +0.444, P1b +0.558 (closest-to-feasible global
  baselines; Section IV-B2). If the supervisor prefers, replace with "where a fixed window tuned for each scenario
  lost or gained 0.06–0.35" only.
- "Three times as many tasks": R 67% against C2 20% on streams 2000–2004 (descriptive, Table VIII); against C0 21% it
  is 3.2 times.
- Implication (i)-(iii) are recommendations from the observations, not tested claims; keep them in "Implications".
- RQ4 is answered in Section IV-G; the Conclusion folds it into the ACC paragraph and the EEM sentence about
  sensitivity is not repeated (EEM was insensitive to $k$ and $\theta_{\text{link}}$ in the sweep).
