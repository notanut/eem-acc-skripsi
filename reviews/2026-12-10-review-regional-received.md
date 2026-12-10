The PDF you uploaded has the same text as `docs/paper_ieee/main.pdf` in your repo (5 pages), so this review covers that version.

## 1. Summary

The paper tests two components for LLM agents that call APIs. Execution Experience Memory (EEM) turns non-transient API errors into structured, shared notes and records the change that later worked. The Adaptive Concurrency Controller (ACC) is an AIMD window driven by the overload rate and by p95 latency, measured against a target set below the SLO. In a pre-registered, partly blinded study, EEM did not help a 4-bit 7B agent recover from schema drift (48 vs. 60 of 280 tasks). ACC was the only tested method that met all three limits in all eight loaded simulator cells, at a small cost against fixed windows tuned for each regime. When both were combined under load (RQ3), no hypothesis was rejected. Overall, this is a carefully reported, mostly negative result with one positive systems component.

## 2. Scores

- **Relevance: 5.** LLM agents, API reliability and overload control fit a CS/IT conference squarely.
- **Originality: 3.** Each component adapts known ideas (Reflexion/A-MEM-style notes; TCP/Breakwater-style AIMD). The new part is testing both under drift and overload together, and Sec. II does not clearly separate this from HiveMind's AIMD [21] or the ATB limiter [17].
- **Technical quality: 4.** Pre-registration, frozen seeds, blinding and exact replay are well above the norm for this venue, but the simulator, the C1 baseline and several EEM details are not described well enough to reimplement.
- **Results and discussion: 4.** The conclusions mostly follow from Tables I–III and are honestly hedged; a few claims (ACC "met the SLO") need qualifying.
- **Clarity: 3.** The structure is logical, but Secs. IV–V pack too many numbers and statistical terms into running text for a general CS audience.
- **Presentation and format: 4.** The IEEE layout is correct, it fits within 6 pages and the captions are informative; Table I's outcome wording and a hidden point in Fig. 2 need fixing.
- **References: 4.** The 25 references are recent, relevant, correctly ordered and in IEEE style. Seven are preprints, and foundational references on tool use and on the statistical methods are missing.

## 3. Strengths

1. **Honest negative result.** Sec. V-A explains that the only rejected RQ1 hypothesis (NI3) compares EEM with a baseline that was itself worse than no memory. Deviations from the plan are disclosed (Sec. IV), and the result that went against expectation is flagged in Table II.
2. **Strong protocol.** Development seeds (0–4) and test seeds (100–109) are kept separate, the analysis code was frozen, the LLM test phase was blinded, and cached LLM replies allow exact replay (Sec. IV, "Blinding").
3. **Mechanism measures beyond success rate** (Sec. V-A): note correctness before a success (14.8%), retrieval rate (65%), repeat-exposure failures, running out of steps, LLM cost, and an oracle upper bound.
4. **The κ < 1 argument (Sec. III-B) is tested.** With κ = 1, ACC was feasible in only 3 of 8 cells, and each branch of Eq. (1) is ablated (Sec. V-B).
5. **Table III shows the interaction the Introduction promises:** overload hides drift (fewer drift errors without a window).
6. **Specific limitations (Sec. VI):** the unequal tuning budget, parameters at the grid edge, an API written by the same authors, a prompt tuned for C0, and the small LLM share of traffic.

## 4. Required changes

1. **Qualify the ACC feasibility claim** (Abstract; Sec. I contribution (i); Sec. V-B; Sec. VII).
   - The SLO is judged on server latency, which excludes the gateway queue (Sec. IV).
   - End-to-end p95 latency was higher than the tuned window's: 1.76 vs. 1.00 s in RATE-steady, and 10–22% higher in CAP-steady and CAP-burst.
   - During the CAP-drop event, ACC's overload rate (13.7%) exceeded the 10% limit, so feasibility holds only as a whole-run average.
   - Fix: write "server-side latency SLO" in the abstract and conclusion, add one Discussion sentence on both points, and add end-to-end p95 for each method to Table II from the existing runs.
2. **Make the statistics easy to follow** (Sec. IV; Table I).
   - In Table I, "NI3 … rejected" reads as if non-inferiority was rejected, when in fact it was shown. Replace "rejected / not rejected / not shown / weight 0" with "supported / not supported / not tested".
   - Add a 6–8-line "Statistical analysis" paragraph. It should explain what non-inferiority means and why one task per stream is an acceptable margin. It should say that the sign-flip test is an exact permutation test on per-stream differences. It should show how the graphical procedure passes α from one hypothesis to the next (one line or a tiny diagram), and why ±0.05 was chosen for TOST.
   - Say whether the confidence intervals are adjusted. E2's interval [−1.59, −0.05] excludes zero, yet its adjusted p is 0.064, which will confuse readers.
   - Sec. IV says the minimum detectable difference (MDD) is "reported with each test", but Table I has no MDD column. Add the column or change the sentence.
   - Cite the methods (references at the end of Section 5).
3. **Make contribution (ii) agree with the Discussion.**
   - Sec. I says the mechanism checks were designed to separate "nothing was learned" from "learned but not used". Sec. VI says the design cannot tell which of three explanations holds.
   - Fix: state what the checks did show. Notes were mostly wrong before a success (14.8% correct) and were retrieved in 65% of calls. Showing every note cut repeat failures to 52.1% on the 5 descriptive streams without raising success. Then say what remains open.
   - Also reconcile two numbers in Sec. V-A: C2 had fewer repeat first-call failures than C0 (81.5% vs. 99.3%) but more drift errors per task (4.43 vs. 4.01).
4. **Explain Fig. 1.** Reading values off Fig. 1 (they match the totals in Table I), almost the whole 12-task gap between C0 and C2 comes from positions 11–15: about 23 vs. 12 of 70 tasks. The other blocks differ by about three tasks at most. The text does not mention this. Fix: one or two sentences, drawn from the existing logs, on which tasks occupy those positions and why C0 did better there.
5. **Fix the RQ3 sentence in the Abstract and simplify it.**
   - Only the EEM comparison (41 vs. 32) was a pre-registered test; the C0 comparison (49 vs. 30) was not. Say so.
   - The abstract has 243 words (the limit is 250) and about 18 numbers. A possible 225-word version:

   > Large language model (LLM) agents that call external application programming interfaces (APIs) face two problems: interfaces change at run time, so calls that follow outdated documentation fail, and many agents calling one API can overload it. We evaluate two components in a pre-registered study. Execution Experience Memory (EEM) turns non-transient API errors into structured notes, records what changed once a later call succeeds, and retrieves relevant notes into the prompt. The Adaptive Concurrency Controller (ACC) limits the number of calls in flight with an additive-increase/multiplicative-decrease (AIMD) rule driven by latency and overload signals. With a 4-bit 7B model on 14 task streams with schema drift, EEM did not improve task success over an agent without memory (48 vs. 60 of 280 tasks). Before a call succeeded, only 14.8% of its notes named the true change, while an oracle given the current schema solved about three times as many tasks (descriptive). In a simulation of four server regimes, ACC was the only tested method that kept server-side latency, call success and overload within their limits in all eight loaded settings. It was slightly worse than a fixed window tuned for each regime in two regimes, much better where capacity dropped, and had higher end-to-end latency. Under combined drift and overload, ACC protected the API, but neither pre-registered effect on task success was significant.

6. **Add the details needed to reimplement the work.** The paper uses 5 of its 6 pages, so there is room for one architecture figure and one parameter table.
   - **C1:** define what it stores, how it retrieves and how notes are shown. It is only named in Sec. IV.
   - **EEM (Sec. III-A):** name the embedding model and say what text counts as "the current state". Give the merge rule, how Schema_Expected is obtained (especially for terse errors), and how notes appear in the prompt.
   - **ACC (Sec. III-B):** say whether p95 uses successful attempts only and when "no latency sample" occurs. Give the backoff base delay and cap.
   - **Simulator (Sec. IV, RQ2):** give the latency model, the rate-limit response, the CAP-drop timing and the CAP-burst profile. List which 8 of the 12 cells are loaded and what the "SLO violation %" is a share of. Explain how cell scores are combined into one score and how "recovery" is measured.
   - **Architecture figure:** agents → EEM → client-side gateway (ACC window and retries) → API.
7. **Explain two numbers.**
   - Sec. V-A reports API calls over all tasks "on five streams" (9.94 vs. 9.66), although 14 streams were run.
   - Sec. V-C's LLM-time check ("+0.01 to +0.10 per seed") gives no units and does not match the main +0.045. State the seed subset and the units.
8. **Make the pre-registration checkable** (Sec. IV, "Blinding"). "Pre-registered", "freeze commit 22caee6" and "reproduces bit for bit" cannot be verified without a link. Add the repository or pre-registration URL with its date.

## 5. Suggested changes

1. **Mechanism table.** Move the Sec. V-A mechanism numbers into a small table for C0, C1 and C2: repeat failures, correct notes, retrieval, drift errors per task, running out of steps, and LLM calls per solved task.
2. **Positioning in Sec. II.**
   - Add one sentence on how ACC differs from HiveMind [21] (tool APIs rather than LLM providers), Breakwater [16] (a client-side window rather than server credits) and ATB [17] (latency and overload signals rather than 429 responses only).
   - EEM and ACC do not exchange information, so call the contribution a "joint evaluation" rather than a "combination".
3. **Adaptive baseline.** Present the "without latency branch" ablation as an overload-only adaptive baseline, similar in spirit to [17]. It answers "why no adaptive baseline?" without new runs.
4. **RQ1 null as a bound.** State that the upper confidence limit (+0.34 tasks per stream, about 1.7 percentage points) rules out a larger gain from EEM in this setting.
5. **Worked example.** Extend the "email" example in Sec. III-A to show one note's full life: error → k_t → c_t → outcome update.
6. **More limitations for Sec. VI.**
   - Memory sharing is tested only in RQ3 (4 agents × 5 tasks), where it is confounded with load.
   - Drift is applied once before each stream, so it does not change within a stream.
   - Feasibility uses whole-run averages.
   - k_s was not varied in RQ4.
7. **Window inflation (Sec. V-B).**
   - Mention the standard fix from TCP: grow the window only while it is actually in use (congestion-window validation, RFC 7661).
   - Note that a decrease proportional to the measured signal is closer to DCTCP than to TCP's halving.
8. **Table II.** Add 95% confidence intervals or the range over seeds for each difference.
9. **Figures.**
   - Fig. 1: use distinct markers or line styles so C0/C1 and C2/C3 stay distinguishable in grayscale, and export it as a vector file.
   - Fig. 2: offset or label the ablation point hidden under ACC (the caption mentions it, but it cannot be seen), and label each diamond. Note that the x-axis shows only one of the three limits.
10. **References.** Add foundational tool-use and statistics references, and check whether the seven arXiv preprints have since been published.

Suggested references, with how sure I am that each exists as cited:
- S. Holm, "A simple sequentially rejective multiple test procedure," *Scand. J. Statist.*, 1979 — very sure.
- D. J. Schuirmann, the two one-sided tests (TOST) procedure for equivalence, *J. Pharmacokinet. Biopharm.*, 1987 — very sure.
- K.-Y. Liang and S. L. Zeger, "Longitudinal data analysis using generalized linear models," *Biometrika*, 1986 (GEE) — very sure.
- T. Schick et al., "Toolformer," NeurIPS 2023 — very sure.
- Y. Qin et al., "ToolLLM," ICLR 2024 — very sure.
- S. G. Patil et al., "Gorilla: Large Language Model Connected with Massive APIs," arXiv 2023 — sure (check the later venue).
- M. Alizadeh et al., "Data Center TCP (DCTCP)," SIGCOMM 2010 — very sure.
- G. Fairhurst et al., RFC 7661, "Updating TCP to Support Rate-Limited Traffic," 2015 — sure.

## 6. Language and format corrections

1. **Authors:** "Ashahra A Puspaanggraini, Natasya F Josy" → "Ashahra A. Puspaanggraini, Natasya F. Josy". Add e-mail addresses if the conference asks for them.
2. **Abstract:** "where a rate limit bound (7.3%, within the limit)" → "where a rate limit was binding (7.3%, within the 10% limit)".
3. **Sec. I:** "In production, two problems meet." → "In production, two problems arise together."
4. **Sec. I:** "many agents calling the same API add up" → "the load from many agents calling the same API adds up".
5. **Sec. I:** "our first question (RQ1)" → "our first research question (RQ1)".
6. **Sec. III-B:** "SRE practice" → "site reliability engineering (SRE) practice".
7. **Sec. V-A:** "so this says that EEM was not worse than a condition that did worse than no memory" → "so this shows only that EEM was not worse than a condition that was itself worse than no memory."
8. **Sec. V-A:** "EEM recorded the drift partly" → "EEM partly recorded the drift".
9. **Sec. V-B:** split the "mean gateway queue … 10–22% higher there" sentence into: "In CAP-steady and CAP-burst, ACC's mean gateway queue was within 6% of the oracle window's, so it held back about as many calls. Its end-to-end p95 latency, however, was 10–22% higher."
10. **Sec. VII:** "In a pre-registered evaluation, blinded for the experiments with LLM agents," → "In a pre-registered evaluation (blinded for the LLM-agent experiments),".
11. **Throughout:** "48 against 60" → "48 vs. 60".
12. **Table I:** "0.0625" → "0.063", matching the other rows.
13. **Ref. [20]:** add a month, like the other conference references.
14. **Page 5:** balance the two columns on the last page, as IEEE templates expect.

## 7. Recommendation

**Accept with minor revisions.** The design is sound, the negative EEM result is analysed and reported honestly, and the ACC result is useful within its stated scope. The required changes are qualifications, explanations and missing details that fit on the free page; no new experiments are needed.

## 8. Comments to the authors

This is a careful and unusually honest paper. You pre-registered your hypotheses, froze your seeds and reported a memory component that did not work, including a result that went against your own expectation (Table II). That is the kind of practice the field needs, and ACC is a well-tested piece of systems work. Most of our requests are about helping a general reader follow you: fewer numbers in the running text, a plain explanation of the tests, a system figure, and a few qualifications to the ACC claims. You have a free page. Spending it on an architecture figure, a parameter table and a short statistics paragraph will make the paper much easier to read and to reproduce. We look forward to the camera-ready version.

## 9. Confidential comments to the program committee

The paper is above the usual bar: its protocol (pre-registration, frozen seeds, blinding, exact replay) and its honest reporting of a negative result are stronger than most submissions to this venue. The main risk is readability for a general audience, which the required changes address.