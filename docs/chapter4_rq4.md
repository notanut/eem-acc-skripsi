# IV. RESULTS — RQ4 part (draft r1)

<!-- Draft for the user's review. RQ4 was answered from the selection sweeps that ran before the test phases, as the
design planned (stage3_design.md section 1: "ACC: RQ2 dev grid + boundary check. EEM: the dev selection sweep"). No
new runs. Sources: docs/evidence/rq2_v2_analysis_2026-12-08/ (pareto_dev.csv, boundary_dev.csv, loso_dev.csv,
test_descriptive.csv) and docs/evidence/s34_chain_2026-11-27.json (log entry n = 7, step F). -->

## G. RQ4: Sensitivity to Hyperparameters

RQ4 asks how sensitive the results are to the methods' hyperparameters. It was answered from the selection sweeps on
development seeds that preceded each test phase; no test seed was used for it.

**1) ACC.** Of the 243 configurations of the RQ2 grid, 56 were feasible on the development seeds, all of them with
the lowest target margin, $\kappa = 0.8$; none of the 81 configurations with $\kappa = 0.9$ and none with
$\kappa = 1.0$ was. Within the feasible set the score varied little: the five best configurations scored within 0.5%
of each other (0.952–0.948). Moving each parameter of the selected configuration one step beyond the grid edge gave
no better score (0.927–0.947 against 0.948; Section IV-B6), and the configuration chosen without each scenario in turn
was feasible on the left-out scenario in all four folds (Section IV-B4). On the test seeds, the same configuration
with $\kappa = 1$ violated the SLO in CAP-steady, and the $\kappa = 1$ configuration closest to feasible on the
development seeds did as well (Table IV). Among the feasible configurations, ACC's score was therefore insensitive to $\alpha$, $\beta$, $\epsilon$ and
$n_c$, but feasibility depended on $\kappa$: every feasible configuration used $\kappa = 0.8$. This is a larger margin
than the band condition of Section III-C requires, since $\kappa(1+\epsilon) \le 1$ also holds for $\kappa = 0.9$ with
$\epsilon \in \{0.05, 0.1\}$, and none of those configurations was feasible. Feasibility also depended on the other
parameters: 56 of the 81 configurations with $\kappa = 0.8$ were feasible.

**2) EEM.** Before the RQ1 test phase, six EEM configurations were run on four development streams (seeds 1007–1010,
20 tasks each): $k \in \{3, 5\}$, with $k_s = 2$ for $k = 3$ and $k_s = 3$ for $k = 5$, crossed with
$\theta_{\text{link}} \in \{0.5, 0.65, 0.8\}$ (Table XI). All six solved between 17 and 20 of the 80 tasks, within the
pre-registered margin of one task per stream of the best, and they differed little in API calls per task (9.75–10.01)
or LLM calls per task (17.2–18.1). The selection was therefore decided by the pre-registered tie-break (fewer API calls
on jointly solved tasks): $k = 5$, $k_s = 3$, $\theta_{\text{link}} = 0.65$. EEM's success was thus insensitive to $k$ and $\theta_{\text{link}}$ in this range, and the sweep gives no sign that
another configuration in it would have changed the RQ1 result; it has only four streams, however, and does not cover
$k = 1$ (a single retrieved note) or values beyond the grid. On the test streams, EEM without links (C3) solved 45 tasks
against EEM's 48; their equivalence was not shown (Section IV-D3), but the difference was small.

*Table XI. EEM selection sweep on development streams 1007–1010 (4 streams × 20 tasks per configuration).*

| Configuration | $k$ | $k_s$ | $\theta_{\text{link}}$ | Solved / 80 | API calls / task | LLM calls / task |
|---|---|---|---|---|---|---|
| cfg1 | 3 | 2 | 0.50 | 18 | 9.90 | 17.75 |
| cfg2 | 3 | 2 | 0.65 | 20 | 9.75 | 17.15 |
| cfg3 | 3 | 2 | 0.80 | 19 | 9.89 | 17.38 |
| cfg4 | 5 | 3 | 0.50 | 17 | 9.95 | 17.78 |
| cfg5 (selected) | 5 | 3 | 0.65 | 18 | 9.76 | 17.76 |
| cfg6 | 5 | 3 | 0.80 | 17 | 10.01 | 18.08 |

API and LLM calls per task are averages over all 80 tasks. The tie-break compared API calls on jointly solved
tasks, which the table does not show; this is why cfg5 was selected although cfg2 has more solved tasks and fewer
API calls per task here.

## Provenance (not part of the paper text)

- ACC: `pareto_dev.csv` / `reporting_facts.csv` (56 feasible, all kappa 0.8), `boundary_dev.csv`, `loso_dev.csv`,
  `test_descriptive.csv` in `docs/evidence/rq2_v2_analysis_2026-12-08/`; the 81 kappa = 0.9 configurations from
  `extra_facts_output.txt` there.
- EEM: `docs/evidence/s34_chain_2026-11-27.json`, log entry n = 7 (step F, `decision.sweep`); configuration
  definitions in `src/eem_acc/stage3/s34.py` (`CONFIGS`).
