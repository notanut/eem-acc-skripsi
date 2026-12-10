I'll review the PDF you attached instead of the repo copy.

Same text as the 6-page version in your repo, so I'll review that and use the 23-page full version only to check claims, as the prompt allows.

This is the same text as `docs/paper_ieee/main.pdf` in your repo. I reviewed that 5-page version, and used the 23-page version only to check claims; it's cited below as "Suppl.".

---

## 1. Summary

The paper tests two components for LLM agents that call APIs:

- **EEM** stores structured notes about non-transient API errors. It also stores a "last working change" diff, computed without an LLM, and retrieves notes into the prompt.
- **ACC** limits the calls all agents have in flight with an AIMD window. The window shrinks with the overload fraction and with p95 latency above a target set below the SLO.

With a 4-bit 7B model on a synthetic 16-operation API with dense schema drift, EEM solved fewer tasks than a memory-less ReAct agent (48 vs 60 of 280). An oracle given the current schema solved about three times as many. In a discrete-event simulator with four regimes, ACC was the only tested method within all three limits in every loaded cell. It lost slightly to per-scenario oracle windows in two regimes and gained where capacity dropped. The combined experiment (RQ3) was inconclusive.

## 2. Strengths

1. **Honest reporting.** The paper itself states the negative EEM result, the contradicted RATE-steady endpoint, that P1 is "close to certain by construction", the tuning-budget gap, the grid-edge parameters and the in-sample regimes (Sec. VI, Table II caption).
2. **Careful experiments for an LLM study.** Streams are paired, test streams and seeds are held out, and cached LLM replies replay exactly. An automatic chain kept results hidden until the frozen primary analysis, which reproduces bit for bit (Sec. IV, Blinding).
3. **The oracle arm R makes the null informative.** It shows the bottleneck is knowing the current schema (67% vs 21%), not remembering errors (Sec. V-A).
4. **The ablations explain ACC, not just score it.** The latency branch is needed where capacity binds. The overload branch is needed where a rate limit binds (50.3% 429 responses without it). The κ=1 ablation confirms the tolerance-band argument in Sec. III-B. Client-side cost is reported next to the server-side SLO.
5. **Careful statistics.** The paper reports MDDs, uses exact tests suited to few streams, pre-specifies a floor rule so a weak interaction isn't over-read, and says openly that its p values sit at their floor.

## 3. Weaknesses

**No fatal flaw.** Every main claim, as literally worded, is supported by the data. The problems are what the claims are worth.

1. **[MAJOR] "The only feasible method" is largely built in (Sec. IV RQ2, V-B, Fig. 2, contribution (i), abstract).**
   - The scenarios were redesigned after v1 calibration showed a fixed W=8 beating ACC almost everywhere (Sec. VI; Suppl. IV-A2). In v2 the per-scenario oracle windows run from 4 to 24.
   - Feasibility requires one global value to pass in every loaded cell. With optimal windows that far apart, no static value can pass, and the paper's own explanation in Sec. V-B shows why. This follows from how the regimes were designed, not from tuning. So for one-parameter static families, the 243-vs-12/15 tuning budget is not the real problem. The missing comparison is other *adaptive* controllers.
   - **Thresholds are the authors' own choice.** ACC's 7.3% overload rate in RATE-steady passes the 10% limit and would fail a 5% one.
   - **Feasibility is averaged over 120-s runs and over seeds.** During the CAP-drop event, ACC's overload rate was 13.7% (Sec. V-B) and its SLO violation 9.9% (Suppl. IV-C5), both above the limits.
   - **The SLO is measured at the server.** ACC's end-to-end p95 is 1.7–2.7 s against a 0.45 s SLO (Suppl. Table VII).
   - *Fix:*
     - Text: qualify the headline.
     - Existing runs: report feasibility as a function of the three thresholds, and over the event window.
     - New, cheap simulator runs: adaptive baselines tuned with an equal budget, on fresh seeds and on regimes not used to design the scenarios or the grid.

2. **[MAJOR] ACC's novelty is thin, and nothing in RQ2 is specific to agents (Sec. II, III-B, IV).**
   - Cutting the window in proportion to the fraction of overload responses is DCTCP's rule.
   - Cutting it in proportion to latency above a target set below the limit is close to Swift's rule.
   - HiveMind, which the paper cites, already applies AIMD to calls to the LLM provider.
   - RQ2's clients are scripted closed-loop loops with 0.1-s think time and identical calls, so the experiment tests AIMD for generic RPC clients.
   - Window inflation (Sec. V-B) has a standard fix from TCP: congestion-window validation, which only grows the window when the window is actually limiting. The paper neither uses nor discusses it.
   - *Fix:* text for positioning; new runs if the authors adopt validation or claim agent-specific behaviour.

3. **[MAJOR] RQ1's negative result is narrow, and its primary test was underpowered by design (Sec. IV RQ1, V-A, Table I).**
   - The setup is narrow:
     - one 4-bit 7B model;
     - one synthetic API whose error formats were written by the same author as EEM's parser;
     - 61–70% of calls go to drifted operations;
     - the documentation-tool wording was tuned for C0 and not re-tuned for EEM;
     - test drift comes from a pool disjoint from development, and C0 scored 38% on development vs 21% on test (Suppl. IV-F).
   - Tuning for C0 is the cautious choice for a superiority claim, but it makes the *negative* claim specific to this prompt.
   - My calculation from the reported MDD (0.104 at α/4, margin 0.05, paired-t approximation) gives:
     - about **18% power** to show non-inferiority if EEM were exactly as good as C0;
     - 39% even at full α = 0.025.

     So "NI1 not shown" was the likely result even if EEM and C0 were equal. The informative statement is the upper confidence bound: EEM's advantage is below about 0.34 tasks per stream.
   - The Conclusion's "a memory of API errors did not help a 7B agent" should name this memory, model and API.
   - *Fix:*
     - Text: reframe around the upper bound, and add a power statement made at design time.
     - New GPU runs, for generality: a stronger model, and a "refresh docs after a drift error" baseline without an LLM (the oracle result suggests it).

4. **[MAJOR] Contribution (ii) promises a separation the paper doesn't deliver (Sec. I vs Sec. VI).**
   - The introduction says the mechanism checks separate "nothing was learned" from "learned but not used". The Discussion says the design cannot tell which of three explanations holds.
   - The checks measure how memory could help, not how it could hurt. The existing logs could support three analyses:
     - **(a) Decompose repeat exposures:** P(correct note exists) × P(retrieved | correct) × P(first call succeeds | correct note retrieved). At stream end 72% of notes are correct and retrieval recall is 65%, yet 81.5% of repeat exposures still fail. That points to a small third factor, i.e. "learned but not used".
     - **(b) Attribute C2's extra "other" errors** (3.24 vs 2.45 per task) to notes about a different operation or field.
     - **(c) Explain Fig. 1.** The whole C0–C2 gap lies in the second half of the streams (17.1% vs 17.1% in the first half; 25.7% vs 17.1% in the second). Read from the figure, about 11 of the 12 tasks fall in positions 11–15, where C0 nearly doubles its success on the same tasks the memory conditions face.
   - *Fix:* log analyses, no new runs; or reword (ii).

5. **[MAJOR] "Pre-registered" can't be checked, and it overstates what was done for RQ2 (abstract, Sec. IV, VII).**
   - The main paper gives only a commit hash, with no link. The supplement says the plan is in the authors' repository.
   - A hash fixes the content but not the time. Without an externally time-stamped deposit, a reader can't verify that the plan came before the data.
   - In RQ2, the scenarios were redesigned after calibration, and the expected directions and the κ grid came from development calibration. That is a pre-specified analysis with held-out seeds, not pre-registration in the usual sense.
   - **Departure 1 (RATE-steady expectation): handled correctly.** It was kept and reported as contradicted, and adding W=20 worked against ACC.
   - **Departure 2 (closest-to-feasible fallback): handled poorly.** It replaced "stop and ask" after the development data were seen. It produced endpoints that were close to certain, and these still count toward "six of seven".
   - *Fix:* text (say "pre-specified", demote P1); an anonymised, time-stamped plan with a diff against the paper.

6. **[MAJOR] RQ3 adds a setup, not evidence (Sec. IV RQ3, V-C, Table III, contribution (iii), abstract).**
   - The LLM agents made 1–1.5% of successful calls.
   - The floor rule fired, so the interaction is uninformative, as the authors pre-specified.
   - R2 was not significant.
   - A fixed W=4 did at least as well as ACC (46 vs 41).
   - R2's difference moved from +0.01 to +0.10 when the modelled LLM time was divided by three.
   - What remains is that queueing beats rejection when the server is saturated and retries are limited.
   - The abstract leads with the *untested* C0 comparison (49 vs 30) and leaves out the W=4 result, which the supplement's abstract includes.
   - "Overload hides drift" depends on the simulator checking limits before validating arguments, and the introduction uses that same assumption to motivate combining the two problems.
   - *Fix:* text (shrink RQ3 or move it to the supplement; fix the abstract). New runs only if the LLM agents are a real share of load and LLM time is measured.

7. **[MAJOR] The parts that make EEM new show no measurable value (Sec. II, III-A, V-A).**
   - Compared with MemToolAgent and A-MEM, the new elements are the deterministic key, merging, links and the outcome update.
   - Links: C3 ≈ C2 (45 vs 48).
   - Outcome update: tested only in a 5-stream descriptive arm (16% vs 20%).
   - *Fix:* text.

8. **[MINOR] Statistical details (Tables I–II, Sec. IV).**
   - **Margins:** neither margin is justified — non-inferiority at 1 task per stream (about 23% relative to C0's 21%), nor TOST at ±0.05.
   - **E4:** its starting significance level of 0.00625 could not be reached with 7 untied streams.
   - **E2/E4:** they only count tasks both conditions solved, a subset selected by the outcome.
   - **RQ2:** intervals of ±0.001 show the per-seed tests carry no information; descriptive values plus robustness over regime parameters would serve better.
   - **Table I:** Sec. IV says the MDD "is reported with each test", but Table I has no MDD column.

9. **[MINOR] The main paper alone can't be reproduced (Sec. III–IV).**
   - The 5 pages leave out:
     - the latency model, and the capacities of three regimes;
     - the burst size, Retry-After and run length;
     - the LLM time model and the embedding model;
     - the prompts, task templates and drift generator.
   - No artifact is linked.
   - The EEM tie-break statistic wasn't recorded (Suppl. Table XI).

10. **[MINOR] Presentation.**
    - Fig. 2 plots only one of the three constraints. Open markers left of the 5% line (W=4, 15/s) look feasible on the plotted axis, with no explanation in the figure. The no-overload ablation is hidden under ACC's marker.
    - Table II has no intervals.
    - "+0.01 to +0.10 per seed" reads as tasks but means shares of 20.
    - Sec. IV mixes up the development pilot and the RQ4 sweep.
    - The Results paragraphs are very dense.

## 4. Questions for the authors

1. Where is the plan, and can you provide a time-stamped copy? When were the thresholds, the 20% loaded-cell rule and the normalisation fixed?
2. Is ACC still the only feasible method with a 5% overload limit, or with feasibility judged over the event windows?
3. Why are there no adaptive baselines (delay-based, gradient, or a 429-only AIMD tuned with the same budget)?
4. How does the frozen ACC do on regimes outside the four?
5. Is the C0 spike at positions 11–15 spread across streams, or driven by a few? What did C2 do on those tasks?
6. How often did each condition call `get_api_docs` after a drift error? Did notes replace documentation lookups?
7. When a correct note was retrieved, how often did the first call succeed?
8. Was the roughly two-task MDD known when you chose the margin and the 14 streams?
9. Why was RQ3 run in CAP-steady with c=4, given the floor rule? How was the LLM time measured?

## 5. Missing references or comparisons

- **DCTCP** (Alizadeh et al., SIGCOMM 2010): same form as ACC's overload branch. ~95% confident it exists.
- **Swift** (SIGCOMM 2020), **TIMELY** (SIGCOMM 2015), **TCP Vegas**: delay-based control. ~90–95%.
- **RFC 2861 / RFC 7661**, TCP congestion-window validation: the fix for window inflation. ~90%.
- **Netflix concurrency-limits** library and **Envoy's adaptive concurrency filter** (software), plus the Google SRE book's chapter on handling overload (client-side throttling). ~90%.
- **DAGOR** (SoCC 2018). ~85%.
- **IETF RateLimit header fields draft**: lets a client learn a rate limit without probing for it. ~80%.
- **Agent memory and tool use:**
  - Voyager (~95%), CLIN (~80%), Agent Workflow Memory (~85%), AutoManual (~70%);
  - Gorilla, on API documentation that changes (~90%);
  - τ-bench (~90%), StableToolBench (~85%).
- **Comparisons:** adaptive controllers (W1); a documentation-refresh baseline and a stronger model (W3).

## 6. Scores

- Soundness: 2
- Presentation: 3
- Contribution: 2
- Overall: **3 (reject)**
- Confidence: 4

## 7. Recommendation

**Reject.** The single change most likely to raise my score: add adaptive controllers tuned with an equal budget, and evaluate on fresh seeds and on regimes that played no part in the design. That would make "only feasible method" evidence about ACC rather than a property of the scenario set.

## 8. What it would take

- **Rewrite the headline claims (text only):**
  - qualify "only feasible";
  - demote P1;
  - reword contribution (ii);
  - say "pre-specified" unless a time-stamped plan is supplied.
- **Strengthen ACC:**
  - adaptive baselines and out-of-regime scenarios (cheap simulator runs);
  - sensitivity of feasibility to the thresholds and to the event window (existing runs).
- **EEM — one of two routes:**
  - a stronger model plus a documentation-refresh baseline (GPU runs);
  - or reframe it explicitly as a bounded negative result, backed by the log analyses in W4 (no new runs).
- **RQ3:** move it to the supplement unless the LLM agents become a real share of the load.
- **Artifact:** release an anonymised one.
- **Venue fit:** as it stands, this suits a workshop on agents or negative results, or a regional IEEE conference. At MLSys, NSDI or NeurIPS the method is a strength but the contribution is too small.

---

For you, outside the reviewer role: most of these fixes are text-only or analyses of logs you already have. Only W1/W2 (cheap simulator runs) and the stronger-model part of W3 (GPU) need new experiments. Your repo is public, so for a double-blind venue you'd need an anonymised mirror to back the pre-registration claim.

Should I save this review as a file under `reviews/` in your repo? I'd need push access for that.