# Response to reviewers (6-page IEEE version, revision of 2026-12-10)

Reviews: `reviews/2026-12-10-review-regional-received.md` (R1, accept with minor revisions) and
`reviews/2026-12-10-review-strict-received.md` (R2, reject). Scope chosen by the authors: text changes and analyses
of existing logs only (no new runs). After a fresh-context check (`reviews/2026-12-10-ieee-revision-review-record.md`), its findings were applied too. New analyses are post hoc and are labelled *exploratory* in the paper; they are
in `docs/evidence/review_analyses_2026-12-10/` and also in the full draft (Sections IV-B6 and IV-C3).

## R1 (regional), required changes

| # | Point | Response | Where |
|---|---|---|---|
| 1 | Qualify the ACC feasibility claim | Abstract and conclusion say "the only one of the tested static limits and ablations", "server-side", "our limits" and "averaged over each run". Event windows: limits exceeded at M = 32 in CAP-drop and marginally in CAP-burst (5.1% SLO), within limits at M = 96. Recovery is defined. A new paragraph gives four qualifications: end-to-end p95 1.71–2.66 s against the 0.45 s target; over the CAP-drop event window 9.9% SLO violations and 13.7% overload; sensitivity to the limits (none feasible at a 5% overload or 3% SLO limit); static baselines only. End-to-end latency is given in the text rather than as a new Table II column, to stay within 6 pages. | Abstract, Sec. I (i), V-B, VI, VII |
| 2 | Make the statistics easy to follow | New "Statistical analysis" paragraph: what non-inferiority means; the margin was fixed in the plan and is large relative to C0's 21% (no other justification is claimed); exact sign-flip test; how the graphical procedure passes levels; unadjusted t intervals (explains E2); smallest p is 2^-u (E4 had 7 untied streams); TOST margin; Holm, TOST and GEE cited [42]–[44]. Table I now says supported / not supported / not tested and has an MDD column. | Sec. IV, Table I |
| 3 | Make contribution (ii) agree with the Discussion | Contribution (ii) now states what the mechanism measures showed (exploratory breakdown: losses at every stage; no correct note in 39.0% of C2's repeat exposures, a correct note retrieved in 49.8% of the rest, and after a retrieved correct note the first call still failed with the drift error in about 45%); the Discussion says what stays untested. The two numbers are reconciled: repeat-exposure failures count only first calls, drift errors count every failed call. | Sec. I, V-A, VI |
| 4 | Explain Fig. 1 (now Fig. 2) | Exploratory: 11 of C0's 12-task lead lies in positions 11–15 (23 vs 12 solved); C0 solved more there in 9 of 14 streams and fewer in none; spread over about a dozen templates; same tasks for every condition; no cause found. | Sec. V-A |
| 5 | Fix and shorten the RQ3 part of the Abstract | The untested C0 comparison is gone from the abstract; the abstract now ends "no pre-specified test on task success was significant". | Abstract |
| 6 | Details to reimplement | Added: architecture figure (Fig. 1); C1 definition; embedding model, retrieval query, merge rule, Schema_Expected, note rendering, a real note from a development stream; p95 population and when "no latency sample" occurs; backoff base 0.1 s and cap 4 s; simulator latency model, hard cap, Retry-After, the four regimes with their parameters, run length 120 s, which cells are loaded, what the SLO violation rate is a share of, how the score is formed, how recovery is measured. A separate parameter table was left out for space; the values are in the text. | Sec. III, IV, V-B |
| 7 | Explain two numbers | API calls over all tasks are now given over all 14 streams (10.01 vs 9.76; new CSV); the 9.94 vs 9.66 values were from the five descriptive streams. The LLM-time check now says it is a difference in success share (of 20 tasks per seed) on five seeds. | Sec. V-A, V-C |
| 8 | Make the pre-registration checkable | The repository URL is given with the freeze commit. The paper now says "pre-specified" and states that there is no external time-stamped registry, and that RQ2's directions came from calibration. **For a double-blind venue the URL must be replaced by an anonymised mirror.** | Sec. IV |

## R1, suggested changes

| # | Point | Response |
|---|---|---|
| 1 | Mechanism table | Not added (space); the numbers are in Sec. V-A. |
| 2 | Positioning vs HiveMind, Breakwater, ATB; "joint evaluation" | Done (Sec. II; contribution (iii)). |
| 3 | Overload-only adaptive baseline from the ablation | Done: the variant without the latency branch is named as the only overload-only adaptive variant (feasible in 1 of 8 cells). |
| 4 | RQ1 null as a bound | Done: the interval excludes a gain of more than about a third of a task per stream (abstract and Sec. V-A). |
| 5 | Worked example of a note | Done with a real note from a development stream (Sec. III-A). |
| 6 | More limitations | Done: sharing only in RQ3, drift once per stream, whole-run feasibility, k_s not varied. |
| 7 | Window inflation: RFC 7661; DCTCP | Done (Sec. II and V-B), with verified references [45]–[47]. |
| 8 | CIs in Table II | Done. |
| 9 | Figures | Fig. 2 has distinct markers and line styles and is a vector PDF; Fig. 3 labels every ACC variant (a–e) and the caption says only the SLO limit is on the axis. |
| 10 | References | Holm, Schuirmann, Liang–Zeger, DCTCP, Swift and RFC 7661 added after checking each; Toolformer (already in the list) is now cited in the Introduction. ToolLLM and Gorilla were not added. Whether the seven arXiv preprints have since been published was not rechecked. |

Language list: applied (author initials, "vs.", "arise together", "the load ... adds up", "research question",
"site reliability engineering (SRE)", "shows only that ... itself worse", "partly recorded", split queue sentence,
Conclusion wording, 0.0625 → 0.063; the AIOS reference, [20] in the reviewed version, now has its month and place,
Oct. 2025, Montreal). Not applied: column balancing on the last page (to check in the final layout).

## R2 (strict), major points

| # | Point | Response | Needs new runs? |
|---|---|---|---|
| W1 | "Only feasible" is built in | Qualified as above, with threshold and event-window analyses from existing runs. | Adaptive baselines with an equal budget, fresh regimes: **to do** |
| W2 | ACC novelty; nothing agent-specific | Sec. II now relates ACC to DCTCP, Swift and client-side limiters (Netflix concurrency-limits, Envoy adaptive concurrency) and makes no claim of a new control law; Sec. VI says RQ2's clients are scripted, so it tests AIMD for generic API clients; window validation (RFC 7661) is discussed but not evaluated. | Window validation, agent-specific traffic: **to do** |
| W3 | RQ1 narrow and underpowered | The conclusion now names this memory, a 4-bit 7B model and a synthetic API; the upper bound is stated; a post hoc power statement is added (18.5% to show NI1 if C2 and C0 were equal). A power calculation made at design time does not exist and is not claimed. | Stronger model; documentation-refresh baseline: **to do** |
| W4 | Contribution (ii) promises a separation | Reworded; analyses (a) and (c) done; (b), attributing C2's extra "other" errors, not done. | No (b is a log analysis that could still be done) |
| W5 | "Pre-registered" cannot be checked; RQ2 | "Pre-specified" throughout the IEEE version (full draft: abstract, title option and RQ2 endpoints); repo link, commit 22caee6 with tag s35-freeze and date; no external registry stated; P1 demoted ("we do not count it as evidence"; four of five P2 endpoints as expected). | Anonymised time-stamped plan: **to do if double-blind** |
| W6 | RQ3 adds a setup, not evidence | The abstract no longer leads with the untested comparison; the text says what RQ3 mainly shows; RQ3 kept short. | Larger LLM share of load: **to do** |
| W7 | EEM's new parts show no value | One sentence in Sec. V-A: links (C3 45 vs C2 48 tasks) and the outcome update (without it 16% vs 20% success, 5 streams, descriptive) showed no measurable benefit. | No |
| 8 | Statistical details | Margins (fixed in the plan, large relative to C0; no further rationale exists), E4 unreachable at its initial level, unadjusted CIs, MDD column, E2/E4 on an outcome-selected subset, RQ2 tests two-sided. | No |
| 9 | Reproducibility | Simulator and EEM details added; repo linked. Prompts, templates and drift generator are in the repository, not in the paper. | No |
| 10 | Presentation | Fig. 3 and Table II fixed; the pilot vs RQ4 sentence separated. | No |

## Follow-up runs (2026-12-10/11, after the user's "do it in order"; both in the 6-page version as Section V-D)

1. **Adaptive baselines and new regimes: done** (`docs/rq2_followup_design.md`, results in
   `docs/evidence/rq2_followup_2026-12-10/`, full draft Section IV-C8).
   - Adaptive baselines: none of 540 adaptive configurations (Gradient2, Vegas, overload-only AIMD) was feasible in the
     original regimes, and ACC's score beat each family's closest configuration.
   - New regimes: in four milder regimes, ACC was feasible in 7 of 8 loaded cells. It failed the low-rate-limit cell
     at M = 96 on overload (10.9%). Small static limits passed all 8 at lower scores. ACC's unique feasibility is
     therefore a property of the original regimes.
2. **Window validation: done.** CAP-drop event overload fell from 13.7% to 9.1% (half-window rule) and to 4.6%
   (full-window rule), with no loss in feasibility or score.
3. **Documentation-refresh baseline (same 7B model, 14 streams): done** (`docs/rq1_followup_design.md`, results in
   `docs/evidence/rq1_followup_2026-12-11/`, full draft Section IV-B7, IEEE Section V-D).
   - DR solved 96 of 280 tasks against C0's 60 (pre-specified H-DR1, one-sided p = 0.0013) and C2's 48
     (descriptive).
   - It recovered within tasks rather than preventing first failures.
   - It stayed far below the oracle (34% against 67%).
4. **RQ3 with a larger LLM share:** kept as a limitation (user's decision).
5. Anonymised, time-stamped plan: only if the venue is double-blind.
6. Log analysis (b), C2's extra "other" errors: not done.
