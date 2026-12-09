# IV. RESULTS — part D (draft r4)

## D. RQ3 Results

*Table IX. RQ3 (10 seeds × 20 LLM tasks per cell; CAP-steady, 32 scripted + 4 LLM agents). LLM overload rate: share
of the LLM agents' attempts; LLM SLO violation: share of their latency samples; background: the scripted agents;
LLM $J$: task success $- 0.5\,\times$ the LLM agents' mean latency excess $- 0.5\,\times$ their overload rate;
background $J$: Eq. (1) with $\lambda = \gamma = 0.5$ and call success as the success term; drift errors: the LLM agents' API calls answered with an error caused by drift, as in Table IV, summed over
the run's 20 tasks (a call that ran out of retries counts as transient, not as a drift error); notes: notes created
per run (merges not counted). No task was unfinished at $T_{\max}$ or never started, so the censored and
finished completion times are identical.*

| Cell | Solved / 200 | Mean completion time (s) | LLM overload rate | LLM SLO violation | LLM $J$ | Background goodput (calls/s) | Background $J$ | Drift errors / run | Notes / run |
|---|---|---|---|---|---|---|---|---|---|
| C0, no window | 30 | 54.1 | 88.1% | 61.7% | −0.30 | 15.2 | 0.45 | 60.6 | 0 |
| C0 + ACC | 49 | 55.9 | 0.0% | 1.9% | 0.24 | 17.8 | 1.00 | 79.6 | 0 |
| C2, no window | 32 | 58.4 | 90.6% | 62.7% | −0.30 | 15.3 | 0.45 | 56.5 | 20.4 |
| C2 + ACC | 41 | 63.0 | 0.0% | 1.6% | 0.20 | 17.9 | 1.00 | 81.5 | 19.2 |
| C2 + fixed $W = 4$ (descriptive) | 46 | 61.8 | 0.0% | 0.1% | 0.23 | 19.2 | 1.00 | 77.8 | 18.6 |

**1) Pre-registered tests.** None of the three hypotheses was rejected (Tables IX and X; per-seed results in Fig. 5). Under ACC, EEM solved 0.8 tasks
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
no window, fewer drift errors were observed (56–61 per run against 78–82 with a window), because the attempts of calls whose retries ran out were mostly rejected (429 or 503) before schema validation.

**4) Descriptive cells.** The fixed window $W = 4$, RQ2's global baseline, was at least as good as ACC on every measure
in this regime: 46 against 41 solved (+0.025 [−0.034, 0.084] per seed), SLO violation 0.1% against 1.6%, background
goodput 19.2 against 17.9 calls/s, and tasks 1.2 s shorter. This is consistent with RQ2's P2 in CAP-steady, the regime
where a window of 4 is optimal (Section IV-C2). With LLM times three times shorter (seeds 4000–4004), the R2 difference was +0.10 per seed [0.01, 0.19] (cells: C0
25% and 14%, C2 21% and 11%, with and without ACC), against +0.01 on the same five seeds in the main runs; C0's ACC
difference was +0.11, close to its main-run value (+0.095 over 10 seeds), and C2 − C0 under ACC was −0.04. These are
descriptive values on 5 seeds, not a test, and they do not show why C2's ACC difference changed. A private store per LLM
agent instead of the shared one changed success by +0.01 [−0.10, 0.12] per seed (5 seeds), so the data give no
evidence for or against sharing the store.

*Fig. 5.* RQ3, tasks solved per run (of 20) for each of the 10 test seeds; grey lines join the same seed without a
window and with ACC; black ticks are medians. C2 with the fixed window $W = 4$ is a descriptive cell. The tests are in
Table X. (`docs/evidence/s35_results_2026-12-09/fig_rq3_cells.png`)

## Provenance (not part of the paper text)

Moved here from `chapter4_rq13.md (E)` when Chapter IV was reordered to RQ1 first (2026-12-09); the earlier provenance and review
records, with the old section, table and figure numbers, are in `docs/chapter4_notes.md`.
