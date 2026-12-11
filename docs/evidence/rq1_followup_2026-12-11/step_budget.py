"""Exploratory, post hoc (asked by a reviewer, 2026-12-11): how many of DR's solved tasks would still fit the step budget
if every documentation refresh had cost one step, assuming the same trajectory?

Reads fu_dr_export.zip (this folder) and writes step_budget.csv. It assumes the same trajectory (a
charged refresh would also change later prompts and actions), so it is a rough estimate, not a run.
Usage (repo root): python docs/evidence/rq1_followup_2026-12-11/step_budget.py
"""
import collections
import csv
import json
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent

rows = []
with zipfile.ZipFile(HERE / "fu_dr_export.zip") as z:
    for n in sorted(z.namelist()):
        if not (n.startswith("units/") and n.endswith(".json")):
            continue
        u = json.loads(z.read(n))
        ref = collections.Counter(s["task"] for s in u["steps"] if "docs_refresh" in s)
        for t in u["tasks"]:
            r = ref.get(t["task"], 0)
            rows.append({"seed": u["unit"]["seed"], "task": t["task"], "success": bool(t["success"]),
                         "steps": t["steps"], "refreshes": r, "max_steps": t["max_steps"],
                         "fits_if_charged": bool(t["success"] and t["steps"] + r <= t["max_steps"])})
with open(HERE / "step_budget.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
solved = [r for r in rows if r["success"]]
print(f"DR solved {len(solved)} of {len(rows)}; {sum(r['fits_if_charged'] for r in solved)} would fit the step budget "
      f"if each refresh cost one step; refreshes per solved task {sum(r['refreshes'] for r in solved) / len(solved):.2f}")
