# IV. RESULTS — part A (draft r4)

## A. Experimental Setup

Section IV first describes the setup of RQ1–RQ3 (A; RQ4 reuses their selection sweeps), then reports RQ1 (B), RQ2
(C), RQ3 (D) and RQ4 (E), and closes with the limitations (F). RQ3 combines the LLM agents of RQ1 with the simulated server
and the frozen ACC configuration of RQ2, so it follows both.

### 1) RQ1 and RQ3: LLM Agents

**Model and runtime.** All LLM agents use Qwen2.5-7B-Instruct (4-bit GGUF) through llama-cpp-python on a Colab T4 GPU
(context 8,192 tokens, greedy decoding: temperature 0, top-$k$ 1); note embeddings use all-MiniLM-L6-v2 on the CPU. Agents, the API and (in RQ3) the gateway run on a virtual clock (Appendix D): an LLM call stops virtual time while the GPU works, and the agent is then charged a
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
calls in the test streams went to a drifted operation, denser drift than we expect of production APIs. In RQ1 each unit runs one agent on one stream: its calls go straight to the API (no gateway, so no overload and no
retries), its prompt keeps the old schema, and the memory persists across the stream's 20 tasks and is reset at the
start of every stream. Sharing the store among agents occurs only in RQ3.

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

### 2) RQ2: Simulated Server

RQ2 asks whether ACC protects a shared API under concurrency. It is evaluated in a discrete-event simulation of
the API gateway of Section III-C, without an LLM: $M$ closed-loop agents each start at a uniform random time in [0, 1) s and then
repeatedly think (exponential, mean 0.1 s) and issue one call, which the gateway dispatches under the method being evaluated. Every method uses the same
gateway and the same retry policy (at most $r_{\max} = 6$ retries, truncated exponential backoff with jitter, base
0.1 s, cap 4 s, honouring `Retry-After`; client timeout $T_{\text{out}} = 1.0$ s), so differences between methods
come from the dispatch limit alone.

**Simulated server.** The server has a capacity $c$ and a hard cap of $2c$ in-flight calls. A call admitted while
$n$ calls are in flight takes a lognormal time (median 0.2 s, $\sigma = 0.25$) multiplied by
$1 + 1.5\max(0, n/c - 1)$, fixed at admission, so throughput falls when the server is driven beyond its capacity. At the hard cap the
server answers 503; an optional rate limit answers 429 with `Retry-After: 0.5`; both take 0.02 s. The SLO is a p95
server latency of $L_{\text{target}} = 0.45$ s; the *SLO violation rate* is the share of latency samples (HTTP 200
attempts and timed-out attempts) above it, so a timeout always counts as a violation. $T_{\text{out}} = 1.0$ s is about
$2.2\,L_{\text{target}}$ and 3.3 times the unloaded p95 latency (0.303 s), so it fires only under heavy overload or
in rare latency tails, and it is well below the backoff cap (4 s) and the length of a full retry chain (about 15 s),
so a timed-out call can still succeed on a retry. A fixed client timeout is the common setting of HTTP clients
(TCP's retransmission timeout, by contrast, is adaptive). *Call success* is measured over the calls requested before
$T - 20$ s, because a closed-loop agent almost always has a call in flight at the end of the run; 20 s exceeds the
longest retry chain.

**Scenarios.** Four server regimes (Table I) at $M \in \{8, 32, 96\}$ give 12 cells. Each run lasts 120 s of
simulated time. A cell is *loaded* if its offered demand exceeds a server limit by at least 20% at some time,
computed from the parameters alone before any run; 8 of the 12 cells are loaded, and selection and scoring use only
those. The light cells are reported as sanity checks.

*Table I. RQ2 scenarios (capacity / hard cap; loaded cells).*

| Scenario | Server | Event | Loaded at $M$ |
|---|---|---|---|
| CAP-steady | 4 / 8 | none | 8, 32, 96 |
| RATE-steady | 48 / 96, rate limit 100/s (burst 20) | none | 96 |
| CAP-drop | 24 / 48 | capacity and hard cap ×1/3 during [40, 80) s | 32, 96 |
| CAP-burst | 24 / 48 | open-loop Poisson burst of 80 extra calls/s during [40, 60) s | 32, 96 |

**Methods and tuning budget.** ACC (Section III-C) starts at $W_0 = 8$ with $W_{\min} = 1$, $W_{\max} = 128$; its
five parameters were tuned on a grid of 243 configurations ($\alpha, \beta \in \{0.25, 0.5, 0.75\}$,
$\epsilon \in \{0.05, 0.1, 0.2\}$, $n_c \in \{8, 16, 32\}$, $\kappa \in \{0.8, 0.9, 1.0\}$). The baselines are
fixed windows (12 values from 1 to 96) and a token bucket with backoff (15 rates from 10 to 130 calls/s, burst 1).
ACC thus had a larger tuning budget than either baseline (243 against 12 and 15 configurations); the comparisons
that do not favour ACC by construction are stated below. ACC starts every run at $W_0 = 8$, and its warm-up (growing
from 8 to the regime's working window) counts in its goodput; the fixed windows have no warm-up.

**Selection (development seeds 0–4).** A configuration is *feasible* if, in every loaded cell (averaged over seeds),
its SLO violation rate is at most 5%, its call success at least 99% and its overload rate (429, 503, 504 and
timeouts per attempt) at most 10%. Its *score* is the mean over loaded cells of its goodput (successful calls per
second) divided by the best goodput of any method feasible in that cell; these denominators are frozen with the
configuration. In each family the feasible configuration with the highest score is chosen; candidates within 0.5% of the best score are treated as tied, and
among them the one with the lowest mean SLO violation is chosen (then the lowest overload rate). If no candidate of a
family is feasible, the *closest-to-feasible* one is used instead, i.e. the one feasible in the most loaded cells, then
with the highest score (applied only to the global static baselines). This fallback, the secondary comparisons of
Section IV-C2 and the choice of the reported $\kappa = 1$ configuration by the same ordering were adopted after the
development results showed that no static value was feasible, but before any test seed was run; the pre-registered
rule had been to stop and ask in that case. The selected configuration, the denominators and the analysis were
committed before any test seed was run.

**Test phase (seeds 100–109) and statistics.** Two primary comparisons were pre-specified with their expected
direction. P1 compares ACC with the selected *global* (one value for all scenarios) fixed window and token-bucket rate on the
score (expected: ACC
higher). P2 compares ACC with the best fixed window *of each scenario*, an oracle that knows the scenario (expected:
ACC lower in CAP-steady and CAP-burst, about equal goodput with a lower overload rate in RATE-steady, higher in
CAP-drop). Primary endpoints use a paired exact sign-flip test over the 10 test seeds (all 1,024 sign patterns),
Holm-corrected [42]; the "about equal" endpoint is an equivalence test (TOST [43], margin ±0.05 normalised goodput). Effect
sizes are reported with paired 95% $t$ intervals. Per-cell results are descriptive. Results that contradict the
expected direction are reported as such.

**Disclosure.** An earlier scenario set (v1) was never run as an experiment, but its calibration on development
seeds showed a fixed window of 8 beating ACC almost everywhere, because every v1 regime had the same best window.
The scenarios above were redesigned after seeing this. To keep the comparison fair, the expected direction of every
comparison was stated in advance, ACC is compared with the per-scenario best fixed window (where it is expected to
lose in two scenarios), and the selection is repeated leaving one scenario out (Section IV-C4). The expected
directions were themselves derived from v2 calibration runs on development seeds, so confirming them on the test
seeds shows that they hold for new seeds of the same simulator, not that they were predicted a priori. In particular,
the RATE-steady overload expectation ("ACC lower") was written when the best calibrated windows there were 24–32
(51% 429 responses); the window $W = 20$ was added to the grid later, when calibration already showed it with no 429
responses, and the expectation was not revised. The v1 calibration
evidence (432 development-seed runs) and the v2 calibration table are given in Appendices A and B.

### 3) RQ3: LLM Agents on the Simulated Server

**RQ3 design.** In the CAP-steady regime of RQ2 (capacity 4; Section IV-A2), 32 scripted agents (the closed-loop agents of Section IV-A2) and 4 LLM agents share one gateway;
each LLM agent solves 5 tasks, so a run has 20 LLM tasks, and the LLM agents start after a 20-s warm-up. The design
crosses {C0, C2} with {no window, ACC with the frozen RQ2 configuration (Section IV-C1)} (2 × 2); both keep the same retry policy. The EEM store
is shared by the 4 LLM agents and reset at the start of each run. Ten seeds (4000–4009) are paired across the cells.
The pre-registered hypotheses are NI-R1 and S-R1 (C2 against C0 under ACC: non-inferiority, then superiority) and R2
(ACC against no window, within C2), in a graphical procedure at one-sided $\alpha = 0.025$ (initial weights $\alpha/2$ on NI-R1 and R2; transitions
NI-R1 → S-R1 → R2 → NI-R1, each with weight 1). The interaction
$(C2 - C0 \mid \text{ACC}) - (C2 - C0 \mid \text{no window})$ is an estimate only, and is declared uninformative if
success without a window is below 0.2 for both C0 and C2 (the floor rule). Descriptive cells: C2 with the fixed window
$W = 4$, C2 with a private store per agent (5 seeds), and the 2 × 2 design with LLM times three times shorter (5 seeds).

## Provenance (not part of the paper text)

Moved here from `chapter4_rq13.md (C) and chapter4_rq2.md (A)` when Chapter IV was reordered to RQ1 first (2026-12-09); the earlier provenance and review
records, with the old section, table and figure numbers, are in `docs/chapter4_notes.md`.
