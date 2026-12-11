# Response to reviewers (6-page IEEE version; revisions of 2026-12-10 and 2026-12-11)

Reviews: R1 (regional, accept with minor revisions) and R2 (strict, reject). First revision: text changes and
analyses of existing logs only. We then ran the pre-specified follow-ups listed at the end (Section V-D of the paper).
New analyses are post hoc and are labelled *exploratory* in the paper; their scripts and outputs are in the project
repository (`docs/evidence/`) and in the full version (Sections IV-B6 and IV-C3).
Reference numbers below are those of the 6-page paper.

## R1 (regional), required changes

| # | Point | Response | Where |
|---|---|---|---|
| 1 | Qualify the ACC feasibility claim | Abstract and conclusion say "the only tested method, among static limits, ablations and three re-implemented adaptive limiters", "server-side", "our limits" and "averaged over each run". Event windows: limits exceeded at M = 32 in CAP-drop and marginally in CAP-burst (5.1% SLO), within limits at M = 96. Recovery is defined. A new paragraph gives four qualifications: end-to-end p95 1.71–2.66 s against the 0.45 s target; over the CAP-drop event window 9.9% SLO violations and 13.7% overload; sensitivity to the limits (none feasible at a 5% overload or 3% SLO limit); the original regimes only (Sec. V-D). End-to-end latency is given in the text rather than as a new Table II column, to stay within 6 pages. | Abstract, Sec. I (i), V-B, VI, VII |
| 2 | Make the statistics easy to follow | New "Statistical analysis" paragraph: what non-inferiority means; the margin was fixed in the plan and is large relative to C0's 21% (no other justification is claimed); exact sign-flip test; how the graphical procedure passes levels; unadjusted t intervals (explains E2); smallest p is 2^-u (E4 had 7 untied streams); TOST margin; Holm, TOST and GEE cited [30]–[32]. Table I now says supported / not supported / not tested and has an MDD column. | Sec. IV, Table I |
| 3 | Make contribution (ii) agree with the Discussion | Contribution (ii) now states that mechanism measures locate where EEM fell short (shortened in the second revision); Sec. V-A gives what they showed (exploratory breakdown: losses at every stage; no correct note in 39.0% of C2's repeat exposures, a correct note retrieved in 49.8% of the rest, and after a retrieved correct note the first call still failed with the drift error in about 45%); the Discussion says what stays untested. The two numbers are reconciled: repeat-exposure failures count only first calls, drift errors count every failed call. | Sec. I, V-A, VI |
| 4 | Explain Fig. 1 (now Fig. 2) | Exploratory: 11 of C0's 12-task lead lies in positions 11–15 (23 vs 12 solved); C0 solved more there in 9 of 14 streams and fewer in none; no cause found (template and same-task detail: full draft, after the second revision's cuts). | Sec. V-A |
| 5 | Fix and shorten the RQ3 part of the Abstract | The untested C0 comparison is gone from the abstract; the abstract now ends "no pre-specified test on task success was significant". | Abstract |
| 6 | Details to reimplement | Added: architecture figure (Fig. 1); C1 definition; embedding model, retrieval query, merge rule, Schema_Expected, note rendering; p95 population and when "no latency sample" occurs; backoff base 0.1 s and cap 4 s; simulator latency model, hard cap, Retry-After, the four regimes with their parameters, run length 120 s, which cells are loaded, what the SLO violation rate is a share of, how the score is formed, how recovery is measured. A separate parameter table was left out for space; the values are in the text. A real note from a development stream was added and later cut to fit the follow-up results into six pages; it is in the full draft (Section III-B). | Sec. III, IV, V-B |
| 7 | Explain two numbers | API calls over all tasks are now given over all 14 streams (10.01 vs 9.76; new CSV); the 9.94 vs 9.66 values were from the five descriptive streams. The LLM-time check now says it is a difference in success share on five seeds. | Sec. V-A, V-C |
| 8 | Make the pre-registration checkable | The repository URL is given with the freeze commit. The paper now says "pre-specified" and states that there is no external time-stamped registry, and that RQ2's directions came from calibration. For a double-blind venue the URL will be replaced by an anonymised mirror. | Sec. IV |

## R1, suggested changes

| # | Point | Response |
|---|---|---|
| 1 | Mechanism table | Not added (space); the numbers are in Sec. V-A. |
| 2 | Positioning vs HiveMind, Breakwater, ATB; "joint evaluation" | Done (Sec. II; contribution (iii)). |
| 3 | Overload-only adaptive baseline from the ablation | Done: the variant without the latency branch is named (feasible in 1 of 8 cells), and a separately tuned overload-only AIMD baseline was added (Sec. V-D). |
| 4 | RQ1 null as a bound | Done: the interval excludes a gain of more than about a third of a task per stream (abstract and Sec. V-A). |
| 5 | Worked example of a note | Added, then cut for space in the second revision; it is in the full draft (Section III-B). |
| 6 | More limitations | Done: sharing only in RQ3, drift once per stream, whole-run feasibility, k_s not varied. |
| 7 | Window inflation: RFC 7661; DCTCP | Done (Sec. II and V-B), with verified references [24], [25], [35]; window validation was then run (Sec. V-D). |
| 8 | CIs in Table II | Done. |
| 9 | Figures | Fig. 2 has distinct markers and line styles and is a vector PDF; Fig. 3 labels every ACC variant (a–e) and the caption says only the SLO limit is on the axis. |
| 10 | References | Holm, Schuirmann, Liang–Zeger, DCTCP, Swift and RFC 7661 added after checking each; Toolformer (already in the list) is now cited in the Introduction. ToolLLM and Gorilla were not added. The arXiv preprints are cited as preprints. |

Language list: applied (author initials, "vs.", "arise together", "the load ... adds up", "research question",
"shows only that ... itself worse", "partly recorded", split queue sentence,
Conclusion wording, 0.0625 → 0.063; the AIOS reference, [20] in the reviewed version, now has its month and place,
Oct. 2025, Montreal). Column balancing on the last page will be done in the camera-ready layout.

## R2 (strict), major points

| # | Point | Response | Needs new runs? |
|---|---|---|---|
| W1 | "Only feasible" is built in | Qualified as above, with threshold and event-window analyses from existing runs. Adaptive baselines (Vegas with ACC's 243 configurations, Gradient2 with 270, overload-only AIMD with its full grid of 27) and four new regimes were run (Sec. V-D). | Done |
| W2 | ACC novelty; nothing agent-specific | Sec. II now relates ACC to DCTCP, Swift and client-side limiters (Netflix concurrency-limits) and makes no claim of a new control law; contribution (i) and Sec. VI say RQ2's clients are scripted, so it tests AIMD for generic API clients; window validation was run (Sec. V-D). | Window validation: done. Agent-specific traffic: limitation |
| W3 | RQ1 narrow and underpowered | The conclusion now names this memory, a 4-bit 7B model and a synthetic API; the upper bound is stated; a post hoc power statement is added (18.5% to show NI1 if C2 and C0 were equal). A power calculation made at design time does not exist and is not claimed. A documentation-refresh baseline was run (Sec. V-D). | Refresh baseline: done. Stronger model: limitation |
| W4 | Contribution (ii) promises a separation | Reworded; analyses (a) and (c) done; (b), attributing C2's extra "other" errors, not done. | No (b is a log analysis that could still be done) |
| W5 | "Pre-registered" cannot be checked; RQ2 | "Pre-specified" throughout the IEEE version (full draft: abstract, title option and RQ2 endpoints); repo link, commit 22caee6 with tag s35-freeze and date; no external registry stated; P1 demoted ("we do not count it as evidence"; four of five P2 endpoints as expected). | Anonymised time-stamped plan: only if double-blind |
| W6 | RQ3 adds a setup, not evidence | The abstract no longer leads with the untested comparison; the text says what RQ3 mainly shows; RQ3 kept short. | Larger LLM share of load: limitation |
| W7 | EEM's new parts show no value | One sentence in Sec. V-A: links (C3 45 vs C2 48 tasks) and the outcome update (without it 16% vs 20% success, 5 streams, descriptive) showed no measurable benefit. | No |
| 8 | Statistical details | Margins (fixed in the plan, large relative to C0; no further rationale exists), E4 unreachable at its initial level, unadjusted CIs, MDD column, E2/E4 on an outcome-selected subset, RQ2 tests two-sided. | No |
| 9 | Reproducibility | Simulator and EEM details added; repo linked. Prompts, templates and drift generator are in the repository, not in the paper. | No |
| 10 | Presentation | Fig. 3 and Table II fixed; the pilot vs RQ4 sentence separated. | No |

## Follow-up runs (2026-12-10/11; Section V-D of the 6-page version)

1. **Adaptive baselines and new regimes: done** (`docs/rq2_followup_design.md`, results in
   `docs/evidence/rq2_followup_2026-12-10/`, full draft Section IV-C8).
   - Adaptive baselines: none of 540 adaptive configurations (Gradient2, Vegas, overload-only AIMD) was feasible in the
     original regimes, and ACC's score beat each family's closest configuration.
   - New regimes: in four milder regimes, ACC was feasible in 7 of 8 loaded cells. It failed the low-rate-limit cell
     at M = 96 on overload (10.9%). Small static limits passed all 8 at lower scores. ACC's unique feasibility is
     therefore a property of the original regimes.
2. **Window validation: done.** CAP-drop event overload fell from 13.7% to 9.1% (half-window rule) and to 4.6%
   (full-window rule), and the event SLO violation from 9.9% to 7.2% and 5.0% (descriptive), with no loss in
   feasibility or score.
3. **Documentation-refresh baseline (same 7B model, 14 streams): done** (`docs/rq1_followup_design.md`, results in
   `docs/evidence/rq1_followup_2026-12-11/`, full draft Section IV-B7, IEEE Section V-D).
   - DR solved 96 of 280 tasks against C0's 60 (pre-specified H-DR1, one-sided p = 0.0013) and C2's 48
     (descriptive).
   - It recovered within tasks rather than preventing first failures.
   - It stayed far below the oracle (34% against 67%).
   - A charged version (DRC) was run after the second round; see below.
4. **RQ3 with a larger LLM share:** kept as a limitation.
5. Anonymised, time-stamped plan: only if the venue is double-blind.
6. Attributing C2's extra "other" errors (analysis b): not done.

## Second round (2026-12-11): re-reviews of the revised paper

R1 (regional, accept) and R2 (strict, borderline). Changes:

| Point | Response | Where |
|---|---|---|
| DR's refresh is free; how much of its gain is free steps? (R1, R2 major) | **New pre-specified arm DRC** (design fixed before its runs): after the first non-transient error on an operation in a task, an automatic documentation lookup step, marked in the history, costs one step and one API call (once per operation per task). Same model, same 14 streams; all 14 stored C0 and 14 stored DR units replayed exactly before the runs. **Result: H-DRC1 (DRC > C0) not supported**: 73 vs 60 of 280 tasks, +0.93 tasks per stream, 95% CI −0.24 to +2.09, one-sided p = 0.071 (inconclusive). Charging the lookup, together with its once-per-operation rule and history form, removed 64% of DR's lead over C0 (descriptive; the three cannot be separated). Descriptive: DRC − DR −1.64, DRC − C2 +1.79 tasks per stream. The abstract, Discussion and Conclusion now say that the documentation helped when free but not significantly when charged. | Abstract; Sec. I, V-D, VI, VII; full draft IV-B7, IV-B8 |
| What kind of test is DR? (R2) | Stated: the idea came from the post hoc lookup analysis of the test streams, so the pre-specified test reuses them after unblinding. The same holds for DRC (full draft, Limitations). | Sec. V-D; full draft IV-B7, IV-F |
| Holm caption (R1) | Now: "Holm-adjusted p = 0.012 (raw 2/1024, the smallest attainable with 10 seeds; Holm over all seven endpoints)". | Table II |
| Window-validation rules and SLO (R2) | Rule defined in one clause (grow only if at least half, or all, of the window was in use); event SLO violation 9.9% → 7.2% → 5.0% added (descriptive; in the full version: 5.04%, just above the 5% limit). | Sec. V-D; full draft IV-C8 |
| Adaptive limiters (R2) | Stated: Gradient2 and Vegas are SLO-unaware, so their failure was expected; Gradient2 ignores 429/503 (mean call success 92.4% over the loaded cells); simplifications (per-interval statistics, no probe jitter). Finding stated as: among the tested variants, only ACC, with both a latency target below the SLO and an overload branch, was feasible. Cited the concurrency-limits repository [33] and TCP Vegas [34]; access date added to [26]. Envoy is no longer cited in the 6-page version. | Sec. V-D; full draft IV-C8 |
| N-CAP-ramp (R2) | Caveat: same simulator, a CAP-drop variant. | Sec. V-D; full draft IV-C8 |
| Pre-specification record (R2) | RQ2's commits and date added (selection 8988ece and final pre-test analysis fa00421, 14 Nov. 2026, before any test seed). The full draft now says "pre-specified" throughout. | Sec. IV; full draft |
| Wording (R1) | "within both limits at M = 96" made explicit; "54.6% (of 108 cases)"; contribution (i) says RQ2 uses scripted clients; "whether EEM's notes displaced useful lookups is untested" restored. | Sec. I, V-A, V-B, VI |

To fit six pages: Fig. 2 and 3 slightly smaller; shorter contribution (ii) and conclusion; a few sentences in
Sections II–VI shortened (the Discussion now refers to the qualifications in V-B instead of repeating them). The position analysis in V-A lost its template detail, and contribution (ii) no longer repeats the
mechanism and oracle numbers (both stay in V-A and the full draft). To make room for DRC, the exploratory step-budget estimate (69 of
96), the remark that DR vs C2 is the cleaner comparison, two DR details (failed repeat exposures, LLM calls per solved
task) and the DRC − C2 comparison are now in the full version only.

Not done (would need new runs): C0/C2/DR/DRC on a stronger model (stated as a limitation).
