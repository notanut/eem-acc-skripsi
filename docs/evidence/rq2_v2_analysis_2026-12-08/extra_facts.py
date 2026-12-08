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
