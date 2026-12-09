# Chapter IV: provenance and review records (not part of the paper text)

Chapter IV was reordered on 2026-12-09 (RQ1 first, one setup section). The records below keep the old
numbering. Renumbering map (old → new). Sections: A → A2, B → C (B8 → F), C → A1, D → B, E → D, F → F, G → E. Tables: II → VI, III → VII, IV → VIII, V → II, VI → III, VII → IV, VIII → V (I, IX, X, XI unchanged). Figures: 1 → 2, 2 → 3, 3 → 4, 4 → 1 (5 unchanged).

# From chapter4_rq2.md (old A-B)

## Provenance (not part of the paper text)

- Development results: the user's archive `rq2_v2_dev_results.tar.gz` (16,200 runs, seeds 0–4, SIM_VERSION 6).
  Re-running 5,725 of them in the sandbox on 2026-12-08 gave identical metrics (only the numpy version and source
  hash in the metadata differ). `--phase select` on these results reproduced `configs/rq2_frozen.json`
  byte-for-byte (dev digest `9994e60265900428`).
- Test results: re-run on 2026-12-08 from the frozen configuration (3,960 runs, seeds 100–109, no errors); boundary
  check 300 runs (development seeds). `experiments/analyze_rq2.py` output is stored in
  `docs/evidence/rq2_v2_analysis_2026-12-08/` (CSV tables, `rq2_tables.md`, figures as PDF). Every value above
  matches the values recorded on 2026-11-14 (HANDOFF section 8).
- Values computed outside `analyze_rq2.py` (from the stored test units, same seeds): light-cell goodput and SLO,
  maximum server concurrency, ACC window range and means, the fixed $W = 20$ goodput in RATE-steady, and the mean
$J$ over loaded cells; the script used is in the same
  folder (`extra_facts.py`).

## Review record (not part of the paper text)

- Fresh-context check of r1 (2026-12-08): 2 High, 8 Medium, 7 Low, all applied in r2. High: the selection rule
  (the frozen configuration is fifth by score and won the pre-registered tie rule; checked in `configs/rq2_frozen.json`)
  and the client-side cost next to every SLO number (Tables III and IV now carry e2e p95 and queue). Medium: T_out
  justification, J variants and the call-success term, P1 wording and W = 24 next to P1a, the no-latency-branch
  mechanism, the RATE-steady mechanism stated as consistent with the data (window 8-26, mean 20.8, checked in the
  stored units), Fig. 1 seed vs 10-seed means, kappa disclosure, definitions (SLO violation, call success over
  T - 20 s, recovery lag). Low: LOSO wording, "up to 67%", queue wording, "not substantially more", 99.98%, boundary
  wording, style.
- User's second opinion on r2 (2026-12-09): 1 High, 6 Medium, 10 Low, all applied in r3. High: the "additive only"
  ablation never decreases the window (`controller.py`: `multiplicative_decrease=False` returns `w` in both decrease
  branches); renamed "No decrease" and the conclusion limited to "decreases are needed". Medium: LOSO tests the
  selection, not the grid; post-dev decisions (D34 fallback, D35 secondary comparisons, kappa = 1 choice) disclosed;
  origin of the P2 expectations and the unrevised RATE-steady overload expectation disclosed; RATE-steady mechanism
  with its client cost (e2e p95 +76%); client-side cost argument corrected (queue within 6%, e2e p95 10-22% higher);
  event-window overload numbers added (CAP-drop 13.7% vs 0.0%; CAP-burst 5.1% / 5.3% vs 0 / 0). Low: 503 condition
  (burst), "kappa also matters", kappa = 1 dev feasibility (5/8, 0.919), light cells over all 12 fixed windows (from
  `extra_facts.py`), J latency term, "every table", warm-up statement, recovery "fixed windows that degraded", W = 24
  repetition, limitations. Values the second opinion could not check are now printed by `extra_facts.py`
  (`extra_facts_output.txt`): window ranges and means, light cells, kappa = 0.9 failures (81 configs, 0 feasible;
  failing cells 240 CAP-steady, 15 CAP-drop, 15 CAP-burst), dev failing cells of W = 12 and 33/s (CAP-steady only),
  and the Fig. 1 readings (window 119.9 -> 8.7 by t = 48-50 s; p95 0.761 s at 40-42 s in CAP-drop, 0.712 s in
  CAP-burst).

# From chapter4_rq13.md (old C-F)

## Provenance (not part of the paper text)

- `docs/evidence/s35_results_2026-12-09/`: `primary.json` (Colab, AP) and its reproduction script, `full_T.json`,
  `full_S.json`, `full_analysis.py`, the unit indexes and the final bundle.
- Table V, VI: `primary.json` (`rq1.cells`, `rq1.hypotheses`, `rq1.graph`). Table VII: `full_T.error_splits`,
  `full_T.cost_per_solved`. Section D2: `full_T.learning_curves` (halves computed from the 20 positions),
  `full_T.mixed_model` (GEE; `quotable` false). Section D3: `full_T.c1_vs_c0`, `c3_vs_c2_tost`, `ratio_of_sums`.
  Section D4: `full_T.mechanism`, `full_T.exposures`. Fallback, truncation and thought lengths: `s35_llm_step_rates.csv` (computed from the T and S exports). Figs. 4-5: drawn from the T and S exports. Table VIII: `full_S.arms_vs_c2`, `full_S.mechanism`,
  `full_S.sp`. Table IX and Section E: `primary.json` (`rq3`), `full_T.rq3_secondary`, `full_S.rq3_secondary`,
  `full_S.rq3_extras`.

## Review record (not part of the paper text)

- Fresh-context check of r1 (2026-12-09): 6 High, 9 Medium, 4 Low; applied in r2 after checking each claim (GPU-hour
  scope: the ledger counts from `benchmark_start`, i.e. 54.9 h includes the 11.41 h before the test phase; 31
  templates; greedy decoding; matched-seed R2 +0.01; E4 `below_initial_level`; per-condition note correctness and
  D209 strict/loose). High: all four RQ1 expectations and both RQ3 expectations reported; test-phase GPU-hours;
  two-stage unblinding; the re-pin described as the planned D212 step with adoption by replay; "does not exist"
  replaced; "correct by construction" for updated notes, with the LLM-line rates. Medium: like-for-like C1 vs C2
  reflection correctness, precision_op as headline, mixed stream sets in Table VIII, oracle wording, matched-seed
  sensitivity without a mechanism, RQ3 hypothesis table with weights and adjusted p, "solved by both" restriction,
  E4 flag, the dev pilot (C2 28/100 vs C0 38/100) disclosed. Low: planned/achieved n, unfinished 0, epoch, C3
  exposures, wording that read as tested, symmetry sentence, setup details, style. Open: fallback/truncation rates
  and thought lengths per condition (not computed yet).
- User's second opinion on r2 (2026-12-09): 0 High, 5 Medium, Low items; all applied in r3 after checking the
  numbers in the evidence JSON: NI3 with its context (C1 below C0); repeat exposures vs drift errors per task; three
  untested readings, with R's 1.37 other errors per task and AN against the retrieval reading; the full RQ1 graph;
  the modelled-time limitation with the matched-seed R2 values; Table VIII with C1/C3 rows, arm − C2 differences and
  other errors; staleness first calls; C1 vs C0 API calls; J in Table IX; W = 4 at least as good on every measure;
  "denser than we expect"; the C0-tuned prompt as a limitation; the blinding status details; the "no strong prior"
  expectation; D212 timing.

# From chapter4_rq4.md (old G)

## Provenance (not part of the paper text)

- ACC: `pareto_dev.csv` / `reporting_facts.csv` (56 feasible, all kappa 0.8), `boundary_dev.csv`, `loso_dev.csv`,
  `test_descriptive.csv` in `docs/evidence/rq2_v2_analysis_2026-12-08/`; the 81 kappa = 0.9 configurations from
  `extra_facts_output.txt` there.
- EEM: `docs/evidence/s34_chain_2026-11-27.json`, log entry n = 7 (step F, `decision.sweep`); configuration
  definitions in `src/eem_acc/stage3/s34.py` (`CONFIGS`).
