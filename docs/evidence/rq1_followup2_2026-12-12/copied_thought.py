"""Exploratory, post hoc (2026-12-12): how often did DRC's own steps reuse the automatic lookup's thought text?

Reads fu_drc_export.zip (this folder). History entries line up with step records except context-overflow events.
Usage (repo root): python docs/evidence/rq1_followup2_2026-12-12/copied_thought.py
"""
import json
import zipfile
from pathlib import Path

T = "[automatic] documentation lookup after the error"
z = zipfile.ZipFile(Path(__file__).resolve().parent / "fu_drc_export.zip")
n = {"lookup": 0, "lookup_copied": 0, "other": 0, "other_copied": 0}
for name in z.namelist():
    if not name.startswith("units/"):
        continue
    r = json.loads(z.read(name))
    by = {}
    for s in r["steps"]:
        by.setdefault(s["task"], []).append(s)
    for t, traj in zip(r["tasks"], r["trajectories"]):
        logged = [s for s in by.get(t["task"], []) if s.get("event") != "context_overflow"]
        assert len(logged) == len(traj)
        for s, (a, _) in zip(logged, traj):
            if "forced_lookup" in s or s.get("action") is None:
                continue
            try:
                copied = json.loads(a).get("thought") == T
            except ValueError:
                copied = False
            k = "lookup" if s["action"] == "get_api_docs" else "other"
            n[k] += 1
            n[k + "_copied"] += copied
print(f"agent-made lookups {n['lookup']}, with the automatic thought {n['lookup_copied']}; "
      f"other agent steps {n['other']}, with it {n['other_copied']}")
