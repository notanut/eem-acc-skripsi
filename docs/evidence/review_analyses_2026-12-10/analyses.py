"""Exploratory analyses requested by the two conference reviews of 2026-12-10 (post hoc; not pre-registered).

Usage: python analyses.py <repo> <S3.5 T export dir> <out dir>
Inputs: the S3.5 test-phase export (T, the RQ1 units) and the RQ2 analysis tables in this repository
(docs/evidence/rq2_v2_analysis_2026-12-08/). Writes the six CSV files of this folder.
"""
import collections
import json
import pathlib
import sys

import numpy as np
import pandas as pd

repo, tdir, out = (pathlib.Path(a) for a in sys.argv[1:4])
sys.path.insert(0, str(repo / "src"))
from eem_acc.stage3.analysis import data as D  # noqa: E402
from eem_acc.stage3.analysis.mechanism import DRIFT_KINDS, note_names_truth, op_pairs  # noqa: E402
from eem_acc.stage3.s35 import analysis_phase  # noqa: E402

out.mkdir(parents=True, exist_ok=True)


def load(d):
    res = []
    for e in json.loads((d / "units.json").read_text()):
        if e.get("status") != "done":
            continue
        r = json.loads((d / e["file"]).read_text())
        res.append(D.from_result({**r, "unit": {**r["unit"], "phase": analysis_phase(r["unit"]["phase"])}}))
    return res


rq1 = [u for u in load(tdir) if u.rq == "rq1" and u.condition in ("C0", "C1", "C2", "C3")]
assert len(rq1) == 56

# 1. Success by stream position (blocks of five) and the 11-15 block per stream.
pos = pd.DataFrame([{"cond": u.condition, "seed": u.seed, "pos": t["pos"], "template": t.get("template"),
                     "success": int(bool(t["success"]))} for u in rq1 for t in u.tasks])
pos["block"] = pos.pos // 5
pos.pivot_table(index="block", columns="cond", values="success", aggfunc="sum").rename(
    index=lambda b: f"{5 * b + 1}-{5 * b + 5}").to_csv(out / "rq1_solved_by_position_block.csv")
b3 = pos[pos.block == 2].pivot_table(index="seed", columns="cond", values="success", aggfunc="sum")
b3["C0-C2"] = b3.C0 - b3.C2
b3[["C0", "C1", "C2", "C3", "C0-C2"]].to_csv(out / "rq1_block_11_15_per_stream.csv")
bt = pos[(pos.block == 2) & pos.cond.isin(["C0", "C2"])].pivot_table(index="template", columns="cond",
                                                                      values="success", aggfunc="sum")
bt["C0-C2"] = bt.C0 - bt.C2
bt.sort_values("C0-C2", ascending=False).to_csv(out / "rq1_block_11_15_by_template.csv")


# 2. Repeat exposures to a drifted operation: is a correct note on the operation (state before the call), was it
#    retrieved at that step, and did the first call succeed? Population as mechanism.repeat_exposure.
def note_events(u):
    ev = collections.defaultdict(list)
    for e in u.raw.get("note_events", []):
        at = e.get("at") or [0, 0, 0]
        ev[e["id"]].append(((at[1], at[2]), e))
    return ev


def state_before(evlist, key):
    s = None
    for k, e in evlist:
        if k < key:
            s = e
        else:
            break
    return s


rows = []
for c in ("C2", "C1", "C3"):
    agg = collections.Counter()
    for u in [x for x in rq1 if x.condition == c]:
        ev = note_events(u)
        by_task = collections.defaultdict(list)
        for s in u.raw["steps"]:
            by_task[s["task"]].append(s)
        seen = set()
        for t in sorted(u.tasks, key=lambda t: t["pos"]):
            drifted = op_pairs(u.spec, t["pos"])
            for op, kind in (t.get("first_call") or {}).items():
                if op not in drifted:
                    continue
                if op in seen:
                    st = next((s for s in sorted(by_task[t["task"]], key=lambda s: s["step"])
                               if s.get("canonical_op") == op), None)
                    if st is None:
                        continue
                    key = (t["task"], st["step"])
                    vis = {v[0] if isinstance(v, (list, tuple)) else v for v in (st.get("visible") or [])}
                    pre = [i for i in (st.get("notes_on_op") or []) if i in vis]
                    correct = [i for i in pre if (lambda e: e is not None and note_names_truth(e) is True)(
                        state_before(ev.get(i, []), key))]
                    fail = kind in DRIFT_KINDS
                    r_corr = bool(set(correct) & set(st.get("retrieved") or []))
                    agg["n"] += 1
                    agg["fail"] += fail
                    agg["note"] += bool(pre)
                    agg["correct"] += bool(correct)
                    agg["corr_retr"] += r_corr
                    agg["corr_retr_ok"] += r_corr and not fail
                    agg["no_corr_retr"] += not r_corr
                    agg["no_corr_retr_ok"] += (not r_corr) and not fail
                seen.add(op)
    n = agg["n"]
    rows.append({"cond": c, "repeat_exposures": n, "first_call_failed": agg["fail"] / n,
                 "P(note on op)": agg["note"] / n, "P(correct note on op)": agg["correct"] / n,
                 "P(correct retrieved | correct exists)": agg["corr_retr"] / max(agg["correct"], 1),
                 "P(first call ok | correct retrieved)": agg["corr_retr_ok"] / max(agg["corr_retr"], 1),
                 "P(first call ok | no correct note retrieved)": agg["no_corr_retr_ok"] / max(agg["no_corr_retr"], 1),
                 "n_correct_retrieved": agg["corr_retr"]})
pd.DataFrame(rows).to_csv(out / "rq1_repeat_exposure_decomposition.csv", index=False)

# 3. Documentation lookups (get_api_docs) per task, and the share of drift errors followed by a lookup.
rows = []
for u in rq1:
    st = sorted(u.raw["steps"], key=lambda s: (s["task"], s["step"]))
    drift_err = [i for i, s in enumerate(st) if (s.get("truth") or {}).get("kind") in DRIFT_KINDS]
    rows.append({"cond": u.condition, "docs_calls": sum(s.get("action") == "get_api_docs" for s in st),
                 "drift_errors": len(drift_err), "tasks": len(u.tasks),
                 "docs_next_after_drift": sum(1 for i in drift_err if i + 1 < len(st) and st[i + 1]["task"] == st[i][
                     "task"] and st[i + 1].get("action") == "get_api_docs")})
dl = pd.DataFrame(rows).groupby("cond").sum()
dl["docs_per_task"] = dl.docs_calls / dl.tasks
dl["share_drift_err_followed_by_docs"] = dl.docs_next_after_drift / dl.drift_errors
dl.to_csv(out / "rq1_docs_lookups.csv")

# 3b. API calls per task over all tasks, on all 14 streams and on the five descriptive-arm streams (2000-2004).
ac = pd.DataFrame([{"cond": u.condition, "seed": u.seed, "api_calls": t["api_calls"]} for u in rq1 for t in u.tasks])
pd.DataFrame({"all_14_streams": ac.groupby("cond").api_calls.mean(),
              "streams_2000_2004": ac[ac.seed <= 2004].groupby("cond").api_calls.mean()}).round(2).to_csv(
    out / "rq1_api_calls_per_task.csv")

# 4. RQ2: feasibility of the 14 key methods of cell_table.csv under other thresholds (worst loaded cell), and the
#    event windows ("during") of the loaded event cells.
E = repo / "docs" / "evidence" / "rq2_v2_analysis_2026-12-08"
LOADED = {("CAP-steady", 8), ("CAP-steady", 32), ("CAP-steady", 96), ("RATE-steady", 96), ("CAP-drop", 32),
          ("CAP-drop", 96), ("CAP-burst", 32), ("CAP-burst", 96)}
cells = pd.read_csv(E / "cell_table.csv")
cells = cells[[(s, m) in LOADED for s, m in zip(cells.scenario, cells.M)]]
assert ((cells.slo_violation_rate <= 0.05) & (cells.call_success_rate >= 0.99) & (cells.throttle_rate <= 0.10)
        == cells.feasible).all()
rows = []
for slo in (0.03, 0.05, 0.10):
    for ovl in (0.05, 0.075, 0.10, 0.15):
        f = (cells.slo_violation_rate <= slo) & (cells.call_success_rate >= 0.99) & (cells.throttle_rate <= ovl)
        ok = cells.assign(f=f).groupby("tag")["f"].all()
        rows.append({"slo_max": slo, "overload_max": ovl, "success_min": 0.99,
                     "n_feasible_of_14_key_methods": int(ok.sum()), "feasible": "; ".join(sorted(ok[ok].index))})
pd.DataFrame(rows).to_csv(out / "rq2_threshold_sensitivity_key_methods.csv", index=False)
ev = pd.read_csv(E / "event_windows.csv")
mask = np.array([(s, m) in LOADED for s, m in zip(ev.scenario, ev.M)]) & (ev.window == "during").to_numpy()
ev[mask][["scenario", "M", "method", "slo_violation_rate", "throttle_rate"]].to_csv(
    out / "rq2_event_window_during.csv", index=False)
print("done")
