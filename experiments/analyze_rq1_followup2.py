"""Analysis of the RQ1 follow-up 2 arm DRC (docs/rq1_followup2_design.md, section 4).

Inputs: the S3.5 test export T (directory with units.json and the unit files: C0 and C2), optionally the S3.5
descriptive export S (the oracle arm R), the DR export (`fu_dr_export.zip`) and the DRC export (`fu_drc_export.zip`
from notebook 08, or its extracted folder with units/*.json).

Checks first (design section 3): 14 DRC units from platform epoch 0; each DRC unit's LLM stamp equals its paired C0
unit's (model, wheel, load parameters, sampling, template, platform fingerprint, prompt hash) with the same unit
parameters, and it stamps the lookup thought's sha256; the prefix check (DRC's step records before its first forced
lookup equal C0's); the mechanism check (every forced lookup follows a qualifying failure of the same operation in the
same task, once per operation per task, shows the current documentation in the agent's own reply format, and every
qualifying first failure is followed by one unless it is the task's last step); the export's session.json reports
passed identity checks for all 14 C0 and all 14 DR units at the DRC units' commit; the plan's sha256 of the design, of
this script and of the step-budget CSV match the files. Any failure stops the analysis.

Pre-specified test (unit = stream, paired by seed, success = share of the 20 tasks solved):
  H-DRC1  DRC superior to C0   exact one-sided sign-flip test, alpha = 0.025 (the only confirmatory test)
DRC vs DR and DRC vs C2: descriptive (mean paired difference, two-sided 95% t interval, exact two-sided sign-flip p).
Descriptive: as for DR (helpers imported from analyze_rq1_followup.py, which stays unchanged), plus forced lookups per
task and per solved task, agent-made lookups per task, last-step triggers without a lookup, the share of DR's lead over
C0 lost to the charge, (DR - DRC) / (DR - C0) in tasks solved, and the budget-only counterfactual of DR per stream
(step_budget.csv) beside DRC's counts, with no test.

Usage (repo root): PYTHONPATH=src python experiments/analyze_rq1_followup2.py --t <T dir> [--s <S dir>]
                  --dr <zip or dir> --drc <zip or dir> --out <dir>
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyze_rq1_followup as F1  # noqa: E402  (the pinned DR analysis; imported, never changed)

from eem_acc.stage3.agent.loop import LOOKUP_THOUGHT_SHA256, lookup_envelope  # noqa: E402
from eem_acc.stage3.analysis import data as D  # noqa: E402
from eem_acc.stage3.analysis.stats import sign_flip_one_sided, sign_flip_two_sided, t_ci, untied  # noqa: E402
from eem_acc.stage3.apisuite import ApiSuite, World  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
SEEDS, R_SEEDS, ALPHA = F1.SEEDS, F1.R_SEEDS, F1.ALPHA
STEP_BUDGET_CSV = REPO / "docs" / "evidence" / "rq1_followup_2026-12-11" / "step_budget.csv"


def load(path: Path, condition: str, raw: bool = False):
    texts, _, _ = F1._read_export(path)
    out = []
    for t in texts:
        r = json.loads(t)
        r.pop("run", None)
        if r["unit"]["condition"] != condition or r["unit"]["rq"] != "rq1":
            raise ValueError(f"not a {condition} unit: {r['unit']}")
        out.append(r if raw else D.from_result(r))
    return out


def qualifying(s: dict) -> bool:
    """A failed call that triggers a lookup (design section 2): not get_api_docs, not transient, not a success
    (truth kind other than ok, which includes an HTTP 200 error body), resolved to an operation."""
    return (s.get("action") not in (None, "finish", "get_api_docs") and "status" in s and not s.get("transient")
            and (s.get("truth") or {}).get("kind") != "ok" and s.get("canonical_op") is not None
            and "forced_lookup" not in s)


def prefix_check(drc_raw: dict, c0_raw: dict) -> bool:
    """DRC's prompts equal C0's until its first forced lookup, so (greedy decoding) its step records before that
    record must equal C0's; with no forced lookup at all the whole step lists must be equal."""
    def key(s):
        return tuple(json.dumps(s.get(k), sort_keys=True) for k in F1.STEP_KEYS) + tuple(
            (c.get("kind"), c.get("n_in"), c.get("n_out")) for c in s.get("llm", []))
    ds, cs = drc_raw["steps"], c0_raw["steps"]
    cut = next((i for i, s in enumerate(ds) if "forced_lookup" in s), None)
    n = len(ds) if cut is None else cut
    return len(cs) >= n and all(key(ds[i]) == key(cs[i]) for i in range(n)) and (cut is not None or len(cs) == n)


def mechanism_check(r: dict) -> list[str]:
    """Design section 3, mechanism check, for one DRC unit (raw result). Returns the problems (empty = ok)."""
    bad = []
    suite = ApiSuite(World.build(r["spec"]), r["spec"]) if "spec" in r else None
    tasks = {t["task"]: t for t in r["tasks"]}
    trajs = dict(zip([t["task"] for t in r["tasks"]], r["trajectories"]))
    # every step record except a context-overflow event appends exactly one history entry (agent/loop.py)
    by_task: dict[int, list[dict]] = {}
    for s in r["steps"]:
        by_task.setdefault(s["task"], []).append(s)
    for ti, steps in by_task.items():
        done: set[str] = set()
        last = tasks[ti]["max_steps"] - 1
        for i, s in enumerate(steps):
            if "forced_lookup" in s:
                op = s["forced_lookup"]
                prev = steps[i - 1] if i else {}
                if not (prev.get("lookup_due") and prev.get("canonical_op") == op and qualifying(prev)):
                    bad.append(f"task {ti} step {s['step']}: forced lookup of {op} without a qualifying trigger")
                if op in done:
                    bad.append(f"task {ti}: {op} force-looked-up twice")
                done.add(op)
                if s.get("llm") or s.get("status") != 200 or s.get("action") != "get_api_docs":
                    bad.append(f"task {ti} step {s['step']}: forced lookup made an LLM call or did not succeed")
                if s["step"] != prev.get("step", -2) + 1:
                    bad.append(f"task {ti} step {s['step']}: forced lookup is not the next step")
            elif qualifying(s):
                op = s["canonical_op"]
                due = op not in done
                if bool(s.get("lookup_due")) != due:
                    bad.append(f"task {ti} step {s['step']}: lookup_due is {s.get('lookup_due')}, expected {due}")
                if due:
                    nxt = steps[i + 1] if i + 1 < len(steps) else None
                    if s["step"] < last and not (nxt and nxt.get("forced_lookup") == op):
                        bad.append(f"task {ti} step {s['step']}: a first failure of {op} has no lookup")
                    if s["step"] == last:
                        if nxt is not None:
                            bad.append(f"task {ti}: steps after the last step")
                        done.add(op)
            elif s.get("lookup_due"):
                bad.append(f"task {ti} step {s['step']}: lookup_due on a step that does not qualify")
        logged = [s for s in steps if s.get("event") != "context_overflow"]
        traj = trajs.get(ti, [])
        if len(traj) != len(logged):
            bad.append(f"task {ti}: {len(traj)} history entries for {len(logged)} step records")
            continue
        for s, entry in zip(logged, traj):
            if "forced_lookup" not in s:
                continue
            op = s["forced_lookup"]
            if list(entry)[0] != lookup_envelope(op):
                bad.append(f"task {ti} step {s['step']}: the forced lookup's history entry is not its envelope")
            if suite is not None and list(entry)[1] != "Observation: 200\n" + suite.docs(op, "current", ti):
                bad.append(f"task {ti} step {s['step']}: the forced lookup of {op} does not show the current docs")
    return bad


def forced(u: D.UnitData) -> int:
    return sum(1 for s in u.raw.get("steps", []) if "forced_lookup" in s)


def agent_lookups(u: D.UnitData) -> int:
    return sum(1 for s in u.raw.get("steps", []) if s.get("action") == "get_api_docs" and "forced_lookup" not in s)


def unserved(u: D.UnitData) -> int:
    """Triggers on a task's last step (no lookup followed)."""
    steps = u.raw.get("steps", [])
    return sum(1 for i, s in enumerate(steps) if s.get("lookup_due")
               and not (i + 1 < len(steps) and "forced_lookup" in steps[i + 1]))


def tests(drc, c0, dr, c2) -> pd.DataFrame:
    """H-DRC1 (confirmatory, one-sided) and DRC vs DR, DRC vs C2 (descriptive, two-sided p, no claim)."""
    rows = []
    for name, other, conf in (("H-DRC1: DRC > C0", c0, True), ("DRC - DR (descriptive)", dr, False),
                              ("DRC - C2 (descriptive)", c2, False)):
        seeds = [s for s in SEEDS if s in drc and s in other]
        if seeds != list(SEEDS):
            raise ValueError(f"{name}: streams missing ({sorted(set(SEEDS) - set(seeds))})")
        d = np.array([drc[s].success_rate() - other[s].success_rate() for s in seeds])
        lo, hi = t_ci(d)
        p = sign_flip_one_sided(d) if conf else sign_flip_two_sided(d)
        u = untied(d)
        rows.append({"comparison": name, "confirmatory": conf, "n_streams": len(d), "untied": u,
                     "smallest_attainable_p": 2.0 ** -u if conf else np.nan,
                     "mean_diff": float(d.mean()), "mean_diff_tasks_per_stream": float(d.mean() * 20),
                     "ci95_lo": lo, "ci95_hi": hi, "p": p, "sided": "one" if conf else "two",
                     "supported": bool(p <= ALPHA) if conf else None})
    return pd.DataFrame(rows)


def lost_share(drc, c0, dr) -> dict:
    """(DR - DRC) / (DR - C0) in tasks solved over the 14 streams; descriptive (design section 4)."""
    n = {k: sum(sum(t["success"] for t in v[s].tasks) for s in SEEDS) for k, v in (("DRC", drc), ("C0", c0), ("DR", dr))}
    gap = n["DR"] - n["C0"]
    return {**{f"solved_{k}": v for k, v in n.items()},
            "share_of_dr_lead_lost": (n["DR"] - n["DRC"]) / gap if gap else np.nan}


def budget_table(drc) -> pd.DataFrame:
    """Per stream: DRC's solved tasks beside DR's budget-only counterfactual (step_budget.csv); no test."""
    sb = pd.read_csv(STEP_BUDGET_CSV)
    cf = sb.groupby("seed").fits_if_charged.sum()
    return pd.DataFrame([{"seed": s, "drc_solved": sum(t["success"] for t in drc[s].tasks),
                          "dr_budget_only_counterfactual": int(cf.get(s, 0))} for s in SEEDS])


def descriptive(units: list[D.UnitData]) -> pd.DataFrame:
    rows = []
    per = {(u.condition, u.seed): u for u in units}
    for cond in ("DRC", "DR", "C0", "C2", "R"):
        for subset, seeds in (("all 14", SEEDS), ("2000-2004", R_SEEDS)):
            us = [per[(cond, s)] for s in seeds if (cond, s) in per]
            if not us or (cond == "R" and subset == "all 14") or len(us) != len(seeds):
                continue
            d = pd.DataFrame([F1.describe(u) for u in us])
            nt, solved = d.n_tasks.sum(), d.solved.sum()
            fl = sum(forced(u) for u in us)
            solved_fl = sum(sum(1 for s in u.raw.get("steps", []) if "forced_lookup" in s
                                and next(t for t in u.tasks if t["task"] == s["task"])["success"]) for u in us)
            rows.append({"condition": cond, "streams": subset, "n_streams": len(us), "solved": int(solved),
                         "success": solved / nt,
                         "failed_repeat_exposures": d.repeat_failed.sum() / max(d.repeat_n.sum(), 1),
                         "repeat_exposures": int(d.repeat_n.sum()), "drift_errors_per_task": d.drift_errors.sum() / nt,
                         "api_calls_per_task": d.api_calls.sum() / nt,
                         "agent_lookups_per_task": sum(agent_lookups(u) for u in us) / nt,
                         "forced_lookups_per_task": fl / nt,
                         # forced lookups inside solved tasks / solved tasks (as DR's 2.44 refreshes per solved task)
                         "forced_lookups_in_solved_per_solved": solved_fl / solved if solved else np.nan,
                         "last_step_triggers": sum(unserved(u) for u in us),
                         "out_of_steps_share": d.out_of_steps.sum() / nt,
                         "context_overflow_share": d.context_overflow.sum() / nt,
                         "refreshes_per_task": d.refreshes.sum() / nt,
                         "llm_calls_per_solved": d.llm_calls.sum() / solved if solved else np.nan,
                         "tok_in_per_solved": d.tok_in.sum() / solved if solved else np.nan})
    return pd.DataFrame(rows)


def provenance_check(session: dict, plan: dict, drc_raw: list[dict]) -> list[str]:
    """The export's identity checks passed (all 14 C0 and 14 DR units) at the DRC units' commit; the plan's recorded
    sha256 of the design, this script and the step-budget CSV match the files in this checkout."""
    bad = []
    ident = session.get("identity") or {}
    commits = {r["stamp"].get("llm", {}).get("code_commit") for r in drc_raw}
    for cond in ("C0", "DR"):
        for s in SEEDS:
            hits = [v for k, v in ident.items() if f"-rq1-s{s}-{cond}-" in k]
            if len(hits) != 1:
                bad.append(f"identity checks: {len(hits)} entries for {cond} seed {s}")
            elif not (isinstance(hits[0], dict) and hits[0].get("ok") is True):
                bad.append(f"identity check of {cond} seed {s} not passed")
    if len(ident) != 2 * len(SEEDS):
        bad.append(f"identity checks: {len(ident)} entries, expected {2 * len(SEEDS)}")
    id_commits = {v.get("commit") for v in ident.values() if isinstance(v, dict)}
    if len(commits) != 1 or id_commits != commits or session.get("identity_commit") not in commits:
        bad.append(f"DRC units' commits {sorted(map(str, commits))}, identity commits {sorted(map(str, id_commits))}, "
                   f"identity_commit {session.get('identity_commit')}")
    sha = (plan.get("meta") or {}).get("sha256") or {}
    need = {"docs/rq1_followup2_design.md", "experiments/analyze_rq1_followup2.py",
            "docs/evidence/rq1_followup_2026-12-11/step_budget.csv"}
    if set(sha) != need:
        bad.append(f"the plan records sha256 of {sorted(sha)}, expected {sorted(need)}")
    for f, h in sha.items():
        if hashlib.sha256((REPO / f).read_bytes()).hexdigest() != h:
            bad.append(f"{f} changed since the plan was written")
    return bad


def dr_script_check(dr_path: Path) -> list[str]:
    """The imported DR analysis is the file the DR plan pinned (its sha256 in the DR export's plan.json)."""
    _, _, plan = F1._read_export(dr_path)
    want = ((plan.get("meta") or {}).get("sha256") or {}).get("experiments/analyze_rq1_followup.py")
    have = hashlib.sha256((REPO / "experiments" / "analyze_rq1_followup.py").read_bytes()).hexdigest()
    return [] if want == have else ["experiments/analyze_rq1_followup.py differs from the DR plan's pin"]


def checks(tdir: Path, drc_path: Path, drc_units: list[D.UnitData], dr_path: Path | None = None) -> list[str]:
    """Every design-section-3 check; returns the failures (empty = go on)."""
    seeds = sorted(u.seed for u in drc_units)
    if seeds != list(SEEDS):
        return [f"DRC export has streams {seeds}, expected {list(SEEDS)}"]
    out = []
    if {u.epoch for u in drc_units} != {0}:
        out.append(f"DRC units from platform epochs {sorted({u.epoch for u in drc_units}, key=str)} (design: epoch 0)")
    c0_raw = {}
    for e in json.loads((tdir / "units.json").read_text()):
        u = e["unit"]
        if e.get("status") == "done" and u["rq"] == "rq1" and u["condition"] == "C0" and not u.get("tag"):
            c0_raw[int(u["seed"])] = json.loads((tdir / e["file"]).read_text())
    drc_raw = load(drc_path, "DRC", raw=True)
    for r, du in zip(sorted(drc_raw, key=lambda r: int(r["unit"]["seed"])), sorted(drc_units, key=lambda u: u.seed)):
        s = int(r["unit"]["seed"])
        bad = F1.stamp_check(r, c0_raw[s])
        if bad:
            out.append(f"seed {s}: stamp differs from C0 on {bad}")
        if r["stamp"].get("lookup_thought_sha256") != LOOKUP_THOUGHT_SHA256:
            out.append(f"seed {s}: lookup thought sha256 differs")
        if not prefix_check(r, c0_raw[s]):
            out.append(f"seed {s}: DRC's steps before its first forced lookup differ from C0's")
        out += [f"seed {s}: {m}" for m in mechanism_check({**r, "spec": du.spec})]
    _, session, plan = F1._read_export(drc_path)
    out += provenance_check(session, plan, drc_raw)
    if dr_path is not None:
        out += dr_script_check(dr_path)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--t", required=True, type=Path)
    ap.add_argument("--s", type=Path, default=None, help="S3.5 descriptive export (oracle arm R)")
    ap.add_argument("--dr", required=True, type=Path)
    ap.add_argument("--drc", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    t_units = F1.load_t(a.t, ("C0", "C2"))
    if a.s is not None:
        t_units += F1.load_t(a.s, ("R",))
    dr_units, drc_units = F1.load_dr(a.dr), load(a.drc, "DRC")
    stop = checks(a.t, a.drc, drc_units, a.dr)
    if stop:
        print("STOP:", "; ".join(stop[:50]))
        return 2
    by = lambda us, c: F1.by_seed(us, c)
    drc, c0, dr, c2 = by(drc_units, "DRC"), by(t_units, "C0"), by(dr_units, "DR"), by(t_units, "C2")
    t = tests(drc, c0, dr, c2)
    d = descriptive(drc_units + dr_units + t_units)
    share = pd.DataFrame([lost_share(drc, c0, dr)])
    b = budget_table(drc)
    t.to_csv(a.out / "drc_tests.csv", index=False)
    d.to_csv(a.out / "drc_descriptive.csv", index=False)
    share.to_csv(a.out / "drc_lead_lost.csv", index=False)
    b.to_csv(a.out / "drc_budget_counterfactual.csv", index=False)
    buf = io.StringIO()
    pd.set_option("display.width", 220)
    for x in (t, d, share, b):
        print(x.to_string(index=False), file=buf)
    print(buf.getvalue())
    return 0


if __name__ == "__main__":
    sys.exit(main())
