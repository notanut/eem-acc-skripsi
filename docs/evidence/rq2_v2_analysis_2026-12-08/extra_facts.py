"""Facts quoted in docs/chapter4_rq2.md that analyze_rq2.py does not print (2026-12-08).

Usage: python docs/evidence/rq2_v2_analysis_2026-12-08/extra_facts.py <ROOT>
<ROOT> is the RQ2 root holding results/rq2/test/units (test seeds 100-109) and analysis/cell_table.csv.
Prints: light-cell goodput / SLO / overload, frozen-ACC window statistics maximum server concurrency per cell, the fixed W = 20 goodput in RATE-steady,
and mean J over the loaded cells.
"""
import collections
import glob
import json
import statistics as st
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(sys.argv[1])
UNITS = ROOT / "results" / "rq2" / "test" / "units"
ACC = "acc_a0.25_b0.25_e0.05_n32_k0.8"


def metrics(scn, m, tag):
    return [json.loads(Path(f).read_text())["result"]["metrics"] for f in glob.glob(str(UNITS / f"{scn}__{m}__{tag}__s*.json"))]


print("light cells: tag, goodput, SLO violation, overload rate (means over seeds)")
for scn, m in [("RATE-steady", "M8"), ("RATE-steady", "M32"), ("CAP-drop", "M8"), ("CAP-burst", "M8")]:
    row = []
    for tag in [ACC, "fixed_w4", "fixed_w12", "fixed_w20", "fixed_w24", "fixed_w64"]:
        ms = metrics(scn, m, tag)
        row.append((tag, round(st.mean(x["goodput"] for x in ms), 1), round(st.mean(x["slo_violation_rate"] for x in ms), 4),
                    round(st.mean(x["throttle_rate"] for x in ms), 4)))
    print(scn, m, row)

print("frozen ACC per cell: max server in-flight, max window, mean window, min window")
cells = collections.defaultdict(list)
for f in glob.glob(str(UNITS / f"*__{ACC}__s*.json")):
    scn, m = Path(f).name.split("__")[:2]
    cells[(scn, m)].append(json.loads(Path(f).read_text())["result"]["metrics"])
for k in sorted(cells):
    ms = cells[k]
    print(k, max(x["server_max_inflight"] for x in ms), max(x["window_max"] for x in ms), round(st.mean(x["window_mean"] for x in ms), 1),
          min(x["window_min"] for x in ms))
print("fixed W=20, RATE-steady M96 goodput", round(st.mean(x["goodput"] for x in metrics("RATE-steady", "M96", "fixed_w20")), 1))

ct = pd.read_csv(ROOT / "analysis" / "cell_table.csv")
for meth in ["ACC (frozen)", "Fixed W=4 (global, dev: closest to feasible, 6/8; best for CAP-steady; reported)"]:
    k = ct[ct.method == meth]
    print(meth, "mean J_05 over loaded cells", round(k.J_05.mean(), 3), "| per cell", k[["scenario", "M", "J_05", "goodput"]].round(3).values.tolist())


# --- added 2026-12-09 (second opinion on draft r2) ---------------------------------------------------------------
print("light cells against every fixed window run on the test seeds (goodput, SLO): best fixed and ACC")
for scn, m in [("RATE-steady", "M8"), ("RATE-steady", "M32"), ("CAP-drop", "M8"), ("CAP-burst", "M8")]:
    res = {}
    for f in glob.glob(str(UNITS / f"{scn}__{m}__fixed_w*__s*.json")):
        tag = Path(f).name.split("__")[2]
        res.setdefault(tag, []).append(json.loads(Path(f).read_text())["result"]["metrics"])
    best = max(res, key=lambda t: st.mean(x["goodput"] for x in res[t]))
    acc = metrics(scn, m, ACC)
    ga, gb = st.mean(x["goodput"] for x in acc), st.mean(x["goodput"] for x in res[best])
    print(scn, m, "best fixed", best, round(gb, 2), "ACC", round(ga, 2), "ratio", round(ga / gb, 4),
          "ACC SLO", round(st.mean(x["slo_violation_rate"] for x in acc), 4))

DEV = ROOT / "results" / "rq2" / "dev" / "units"
LOADED = {("CAP-steady", "M8"), ("CAP-steady", "M32"), ("CAP-steady", "M96"), ("RATE-steady", "M96"), ("CAP-drop", "M32"),
          ("CAP-drop", "M96"), ("CAP-burst", "M32"), ("CAP-burst", "M96")}


def dev_cell_means(tag):
    out = {}
    for scn, m in LOADED:
        ms = [json.loads(Path(f).read_text())["result"]["metrics"] for f in glob.glob(str(DEV / f"{scn}__{m}__{tag}__s*.json"))]
        if ms:
            out[(scn, m)] = (st.mean(x["slo_violation_rate"] for x in ms), st.mean(x["call_success_rate"] for x in ms),
                             st.mean(x["throttle_rate"] for x in ms))
    return out


def failing(cells):
    return sorted(k for k, (slo, suc, thr) in cells.items() if slo > 0.05 or suc < 0.99 or thr > 0.10)


print("dev: kappa = 0.9 ACC configurations, failing loaded cells (limits 5% SLO, 99% success, 10% overload)")
fail_count = collections.Counter()
n_cfg = n_feasible = 0
for tag in sorted({Path(f).name.split("__")[2] for f in glob.glob(str(DEV / "CAP-steady__M8__acc_*_k0.9__s0.json"))}):
    cells = dev_cell_means(tag)
    if len(cells) < 8:
        continue
    n_cfg += 1
    bad = failing(cells)
    n_feasible += not bad
    for k in bad:
        fail_count[k[0]] += 1
print("kappa 0.9 configs", n_cfg, "feasible", n_feasible, "| failing cells by scenario:", dict(fail_count))
for tag in ["fixed_w12", "tb_r33"]:
    cells = dev_cell_means(tag)
    if cells:
        print("dev", tag, "failing loaded cells:", failing(cells))

print("Fig. 1 (seed 100, M = 32) re-simulated: ACC window and p95 per 2-s bin around each event")
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src"))
from eem_acc import scenarios as S  # noqa: E402
from eem_acc.sim import simulate  # noqa: E402
from eem_acc.rq2_figures import _series  # noqa: E402

frozen = json.loads((Path(__file__).resolve().parents[3] / "configs" / "rq2_frozen.json").read_text())
for scn, lo, hi in [("CAP-drop", 36, 60), ("CAP-burst", 36, 60)]:
    ser = _series(simulate(S.build(scn, 32, S.acc_method(**frozen["acc"]), 100)), S.HORIZON, 2.0)
    sel = (ser["t"] > lo) & (ser["t"] < hi)
    print(scn, "t", [float(x) for x in ser["t"][sel]])
    print(scn, "window", [round(float(x), 1) for x in ser["window"][sel]])
    print(scn, "p95", [round(float(x), 3) for x in ser["p95"][sel]])
