# Exploratory analyses for the conference reviews (2026-12-10)

**These analyses are post hoc, not pre-registered.** The two reviews in `reviews/2026-12-10-review-*-received.md`
asked for them. They use only runs that already exist: the S3.5 test-phase export T (14 RQ1 test streams) and the
RQ2 analysis tables in `docs/evidence/rq2_v2_analysis_2026-12-08/`. No new runs were made.

Reproduce: `python analyses.py <repo> <T export dir> <out dir>`. The script writes the eight CSV files here, byte for
byte; this was checked on 2026-12-10.

## Findings

1. **RQ1, stream position** (`rq1_solved_by_position_block.csv`, `rq1_block_11_15_per_stream.csv`).
   - Tasks solved per block of five positions (C0 / C1 / C2 / C3):

     | Positions | C0 | C1 | C2 | C3 |
     |---|---|---|---|---|
     | 1–5 | 13 | 8 | 10 | 10 |
     | 6–10 | 11 | 11 | 14 | 13 |
     | 11–15 | 23 | 9 | 12 | 13 |
     | 16–20 | 13 | 10 | 12 | 9 |

   - Positions 11–15 hold 11 of C0's 12-task lead over C2. C0 solved more there than C2 in 9 of 14 streams and fewer in none.
   - The lead is spread over about a dozen task templates (`rq1_block_11_15_by_template.csv`, added later the same day): C0 solved more than C2 there on 12 of 28 templates, by one or two tasks each, and fewer on 2.
   - Every condition sees the same task template at each stream position, so the block holds the same tasks for C0 and C2.
   - No cause was identified.
2. **RQ1, repeat exposures broken down** (`rq1_repeat_exposure_decomposition.csv`). These are exposures to a drifted operation after its first exposure in the stream. For C2 there were 356, and 81.5% failed, which reproduces Chapter IV:
   - a note on the operation that names the true change existed before the call in 61.0% of them;
   - when one existed, it was retrieved at that step in 49.8%;
   - when a correct note was retrieved, the first call succeeded in 54.6% (108 cases);
   - without a retrieved correct note, the first call succeeded in 2.8%.

   C3 is similar (56.9% / 50.8% / 55.4%). For C1 the figures are 34.2% / 23.4% / 38.5%. So EEM often learned the change, but it was retrieved only about half the time, and even then the agent did not use it in about 45% of cases.
3. **RQ1, documentation lookups** (`rq1_docs_lookups.csv`).
   - `get_api_docs` calls per task: C0 1.04, C1 0.61, C2 0.34, C3 0.36.
   - Share of drift errors followed directly by a lookup: C0 19.5%, C1 7.6%, C2 3.9%, C3 4.8%.
   - The memory conditions consulted the current documentation about three times less often than the agent without memory. The oracle arm, which sees the current schema, solved about three times as many tasks.
4. **RQ1, API calls per task over all tasks** (`rq1_api_calls_per_task.csv`, added later the same day): over all 14 streams C0 9.76, C1 10.34, C2 10.01, C3 9.97; on streams 2000–2004, 9.66 / 10.35 / 9.94 / 9.91, which are the values in Table V of Chapter IV. The other files were unchanged when the script was rerun with each addition.
5. **RQ1, untied streams.**
   - E2 (C2 vs C0): 9 of 12 streams with jointly solved tasks are untied.
   - E4 (C2 vs C1): only 7 are untied, so the smallest exact one-sided p is 1/128 ≈ 0.0078. That is above E4's initial level α/4 = 0.00625. E4 could therefore be rejected only after weight passed to it.
   - The 95% intervals in Table III of Chapter IV (Table I of the IEEE version) are unadjusted t intervals (`endpoints.py`, `st.t_ci`).
6. **RQ2, thresholds** (`rq2_threshold_sensitivity_key_methods.csv`). This uses the 14 key methods in `cell_table.csv`, judged on the worst loaded cell.
   - With an overload limit of 5%, no key method is feasible; ACC's worst cell is 7.29%.
   - Tightening a limit can only remove methods, so with a 5% overload limit none of the 33 tested methods is feasible.
   - With limits of 7.5–15% overload and a 5% SLO limit, the frozen ACC is the only feasible key method.
   - With a 10% SLO limit, the best κ = 1 configuration is feasible too.
7. **RQ2, event windows** (`rq2_event_window_during.csv`). These are the means over the event window of the loaded event cells.
   - CAP-drop at M = 32: ACC had 9.9% SLO violations and 13.7% overload, both above the limits. The oracle W = 12 had 16.0% SLO violations and 0% overload. The global W = 4 and the token bucket 15/s stayed within the limits there, but they fail in other cells.
   - CAP-burst at M = 32: ACC had 5.15% SLO violations and 5.28% overload.
   - At M = 96, ACC stayed within both limits over both event windows: CAP-drop 3.70% SLO violations and 4.45% overload; CAP-burst 1.08% and 0%.
8. **RQ1, post hoc power of NI1** (computed in a notebook cell, not by `analyses.py`): from the reported MDD of 0.104 (paired t, 14 streams, α/4, power 0.8), the implied standard error is 0.0276. The power to show non-inferiority (margin 0.05) if C2 and C0 were truly equal is 18.5% at α/4 and 38.9% at α = 0.025 (noncentral t).
