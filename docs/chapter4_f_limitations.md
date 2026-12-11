# IV. RESULTS — part F (draft r4)

## F. Limitations

**RQ1 and RQ3.**

- *One small model.* All agents use one 4-bit 7B model. Its success was low (C0 21% on test streams, against 38% on
  the development streams, which drew drift from a disjoint pool), and most failures were budget exhaustion; a
  stronger model could use notes differently. The result is about EEM with this model, not about memory in general.
- *Documentation follow-ups.* DR and DRC reuse the 14 test streams after unblinding and were suggested by their
  data, so their tests are pre-specified but not independent confirmations. DRC's result depends on the step budget
  (most tasks ran out of steps), its once-per-operation rule and its rendering of the lookup, including the
  "[automatic]" thought text.
- *Power.* With 14 streams, the MDD for success is about two tasks per stream; with 10 seeds, 2.2–2.5 tasks per run
  for RQ3. Smaller effects in either direction could not be detected, and several tests had few untied streams.
- *Dense, synthetic drift.* 61–70% of calls went to drifted operations, denser than we expect of production APIs; the
  API suite, the error formats and EEM's parser were written by the same author.
- *A prompt tuned for C0.* The documentation-tool wording was chosen to maximise C0's success on development streams,
  and EEM was not re-tuned with it; this favours C0. The development pilot had already shown C2 below C0 (28 against
  38 of 100).
- *Modelled time.* Virtual completion times use a measured but modelled LLM time, and the RQ3 ACC effect within EEM
  depends on it: on the same five seeds, R2's difference was +0.01 with the measured LLM time and +0.10 [0.01, 0.19]
  with LLM times divided by three (descriptive).
- *Descriptive arms* run on 5 streams or seeds and support no tests.
- *RQ3 load.* The LLM agents' successful calls were about 1–1.5% of the scripted agents' (0.18–0.28 against 15–19
  calls/s; the design had stated "under 1%"), so "EEM reduces load on the API" cannot be tested.
- *Overload hides drift* (Section IV-D3) depends on the simulated server checking its limits before it validates a
  call's arguments.
- *Mechanism explanations* in Sections IV-B4 and IV-B5 are observations, not tested causes; the post hoc analyses in
  Section IV-B6 are exploratory.
- *Sharing* among agents is tested only in RQ3 (4 LLM agents, 5 tasks each), where it is confounded with load; in RQ1
  each stream has one agent.
- *Drift once per stream.* Drift is applied before each stream and does not change within it, apart from the
  descriptive staleness probe.
- *The retrieval width* $k_s$ was not varied in RQ4.
- *What "pre-specified" means here.* The plan, hypotheses, seeds and analysis code were committed to the project
  repository before the test phase (RQ1/RQ3: commit 22caee6 of 30 Nov. 2026, published as GitHub release `s35-freeze` the same day; RQ2: the
  frozen configuration, commit 8988ece of 14 Nov. 2026, before any test seed); there is no deposit in an external,
  time-stamped registry, so the commit history is the only record.
- *One deviation* (the re-pin after block 5 that added the descriptive-phase steps; Section IV-A1) changed no agent,
  memory, API or analysis code.

**RQ2.**

- *Simulated server.* The server is simulated, with one latency model and four regimes; the results show how the
  controller behaves under these regimes, not how a particular production API behaves. Client timeouts were rare
  (5,027 of 23.4 million test attempts), so RQ2 says little about timeout handling.
- *Tuning budget.* ACC had a larger tuning budget than the static baselines (243 configurations against 12 and 15),
  and the selected $\kappa$ lies at the lowest grid value; the oracle comparison (P2), the $\kappa = 1$
  configurations and the boundary check are the parts of the evaluation that do not favour ACC by construction. All
  five selected parameters lie at the edge of the grid, and the boundary check moves only one parameter at a time.
- *In-sample regimes.* The test seeds vary only the randomness, not the regimes, so the test results are in-sample
  with respect to the scenarios; the leave-one-scenario-out analysis (development seeds) is the only out-of-regime
  evidence. Exact $p$ values at their floor show consistency across ten seeds of one simulator, nothing more.
- *Dense traffic.* The scripted agents think for 0.1 s between calls, much denser traffic than LLM agents produce
  (RQ3 adds four LLM agents, whose successful calls were about 1–1.5% of the scripted agents').
- *Redesigned scenarios.* The scenario set itself was redesigned after a first calibration (Section IV-A2,
  Disclosure), and the expected directions and the $\kappa$ grid came from development calibration, so RQ2 is a
  pre-specified analysis on held-out seeds, but its expected directions are not independent of the development data.
- *Whole-run feasibility and chosen limits.* Feasibility averages over each run; over the CAP-drop event window ACC
  exceeded both the SLO and the overload limit, and with an overload limit of 5% no tested method is feasible
  (Section IV-C3). The SLO is judged on server latency; end-to-end latency is reported separately.
- *No adaptive baselines.* The baselines are static (fixed windows and token buckets); the ablation without the
  latency branch is the only overload-only adaptive variant, and other adaptive controllers were not tested.

**RQ4.**

- *Development data only.* Sensitivity was measured on the selection data: the ACC grid and its boundary check on
  development seeds, and an EEM sweep on four development streams, which can detect only large differences.

## Provenance (not part of the paper text)

Moved here from `chapter4_rq2.md (B8) and chapter4_rq13.md (F)` when Chapter IV was reordered to RQ1 first (2026-12-09); the earlier provenance and review
records, with the old section, table and figure numbers, are in `docs/chapter4_notes.md`.
