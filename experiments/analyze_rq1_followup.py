"""Analysis of the RQ1 follow-up arm DR (docs/rq1_followup_design.md, section 4).

Inputs: the S3.5 test export T (directory with units.json and the unit files: C0 and C2), optionally the S3.5
descriptive export S (the oracle arm R), and the DR export (`fu_dr_export.zip` from notebook 07, or its extracted folder with units/*.json).

Checks first (design section 3): 14 DR units from platform epoch 0; each DR unit's LLM stamp equals its paired C0
unit's (model, wheel, load parameters, sampling, template, platform fingerprint, prompt hash) with the same unit
parameters; the prefix check (DR's steps up to and including its first refreshed step equal C0's); the export's
session.json reports a passed identity check at the DR units' commit, and the plan's sha256 of the design and of this
script match the files. Any failure stops the analysis.

Pre-specified test (unit = stream, paired by seed, success = share of the 20 tasks solved):
  H-DR1  DR superior to C0   exact one-sided sign-flip test, alpha = 0.025 (the only confirmatory test)
DR vs C2: descriptive (mean paired difference, two-sided 95% t interval, exact two-sided sign-flip p).
Descriptive: tasks solved, refreshes per task, failed repeat exposures, drift errors per task, API calls per task,
documentation-tool calls per task, shares of tasks out of steps and ended by a context overflow, LLM calls and input
tokens per solved task, DR against R on streams 2000-2004.

Usage (repo root): PYTHONPATH=src python experiments/analyze_rq1_followup.py --t <T dir> [--s <S dir>] --dr <zip or dir>
                  --out <dir>
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from eem_acc.stage3.analysis import data as D
from eem_acc.stage3.analysis.mechanism import DRIFT_KINDS, op_pairs
from eem_acc.stage3.analysis.stats import sign_flip_one_sided, sign_flip_two_sided, t_ci, untied

REPO = Path(__file__).resolve().parents[1]
STAMP_KEYS = ("model_digest", "wheel_sha256", "load_params", "sampling", "template_sha256", "platform_fingerprint",
              "prompt_sha256", "prompt_version", "parser_version", "suite_version", "embedder")
STEP_KEYS = ("task", "step", "action", "arg_keys", "status", "format_error", "fallback")

SEEDS = tuple(range(2000, 2014))
R_SEEDS = tuple(range(2000, 2005))
ALPHA = 0.025


def load_t(tdir: Path, conditions=("C0", "C2", "R")) -> list[D.UnitData]:
    from eem_acc.stage3.s35 import analysis_phase
    out = []
    for e in json.loads((tdir / "units.json").read_text()):
        if e.get("status") != "done":
            continue
        r = json.loads((tdir / e["file"]).read_text())
        if r["unit"]["rq"] == "rq1" and r["unit"]["condition"] in conditions and not r["unit"].get("tag"):
            out.append(D.from_result({**r, "unit": {**r["unit"], "phase": analysis_phase(r["unit"]["phase"])}}))
    return out


def _read_export(path: Path) -> tuple[list[str], dict, dict]:
    """(unit texts, session.json, plan.json) of the DR export (zip or extracted folder)."""
    if path.suffix == ".zip":
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
            texts = [z.read(n).decode() for n in sorted(names) if n.startswith("units/") and n.endswith(".json")]
            session = json.loads(z.read("session.json")) if "session.json" in names else {}
            plan = json.loads(z.read("plan.json")) if "plan.json" in names else {}
        return texts, session, plan
    texts = [p.read_text() for p in sorted((path / "units").glob("*.json"))]
    rd = lambda n: json.loads((path / n).read_text()) if (path / n).exists() else {}
    return texts, rd("session.json"), rd("plan.json")


def load_dr(path: Path, raw: bool = False):
    texts, _, _ = _read_export(path)
    out = []
    for t in texts:
        r = json.loads(t)
        r.pop("run", None)
        if r["unit"]["condition"] != "DR" or r["unit"]["rq"] != "rq1":
            raise ValueError(f"not a DR unit: {r['unit']}")
        out.append(r if raw else D.from_result(r))
    return out


def stamp_check(dr_raw: dict, c0_raw: dict) -> list[str]:
    """Fields on which the DR unit's platform or parameters differ from its paired C0 unit (empty = same)."""
    a, b = dr_raw["stamp"], c0_raw["stamp"]
    bad = [k for k in STAMP_KEYS if (a.get("llm", {}).get(k, a.get(k)) != b.get("llm", {}).get(k, b.get(k)))]
    if a.get("params") != b.get("params") or dr_raw["unit"].get("params") != c0_raw["unit"].get("params"):
        bad.append("params")
    if a.get("spec_sha256") != b.get("spec_sha256"):
        bad.append("spec_sha256")
    return bad


def prefix_check(dr_raw: dict, c0_raw: dict) -> bool:
    """DR's prompts equal C0's until its first refresh, so (greedy decoding) its steps up to and including the first
    refreshed step must equal C0's; with no refresh at all the whole step lists must be equal."""
    def key(s):
        return tuple(json.dumps(s.get(k), sort_keys=True) for k in STEP_KEYS) + tuple(
            (c.get("kind"), c.get("n_in"), c.get("n_out")) for c in s.get("llm", []))
    ds, cs = dr_raw["steps"], c0_raw["steps"]
    cut = next((i for i, s in enumerate(ds) if "docs_refresh" in s), None)
    n = len(ds) if cut is None else cut + 1
    return len(cs) >= n and all(key(ds[i]) == key(cs[i]) for i in range(n)) and (cut is not None or len(cs) == n)


def by_seed(units: list[D.UnitData], condition: str) -> dict[int, D.UnitData]:
    d = {u.seed: u for u in units if u.condition == condition}
    return d


def repeat_failures(u: D.UnitData) -> tuple[int, int]:
    """(failed, n) repeat exposures: as stage3.analysis.mechanism.repeat_exposure, for one unit."""
    seen: set[str] = set()
    fail = n = 0
    for t in sorted(u.tasks, key=lambda t: t["pos"]):
        drifted = op_pairs(u.spec, t["pos"])
        for op, kind in (t.get("first_call") or {}).items():
            if op not in drifted:
                continue
            if op in seen:
                n += 1
                fail += kind in DRIFT_KINDS
            seen.add(op)
    return fail, n


def docs_calls(u: D.UnitData) -> int:
    return sum(1 for s in u.raw.get("steps", []) if s.get("action") == "get_api_docs")


def refreshes(u: D.UnitData) -> int:
    return sum(1 for s in u.raw.get("steps", []) if "docs_refresh" in s)


def describe(u: D.UnitData) -> dict:
    f, n = repeat_failures(u)
    tasks = u.tasks
    solved = sum(t["success"] for t in tasks)
    return {"seed": u.seed, "condition": u.condition, "solved": solved, "success": solved / len(tasks),
            "repeat_failed": f, "repeat_n": n, "drift_errors": sum(t.get("drift_errors", 0) for t in tasks),
            "api_calls": sum(t.get("api_calls", 0) for t in tasks), "docs_calls": docs_calls(u),
            "out_of_steps": sum(t.get("reason") == "max_steps" for t in tasks),
            "context_overflow": sum(t.get("reason") == "context_overflow" for t in tasks), "refreshes": refreshes(u),
            "llm_calls": sum(t.get("llm_calls", 0) for t in tasks), "tok_in": sum(t.get("tok_in", 0) for t in tasks),
            "n_tasks": len(tasks)}


def holm(p: dict[str, float]) -> dict[str, float]:
    order = sorted(p, key=p.get)
    out, run = {}, 0.0
    for i, k in enumerate(order):
        run = max(run, min(1.0, (len(order) - i) * p[k]))
        out[k] = run
    return out


def tests(dr: dict[int, D.UnitData], c0: dict[int, D.UnitData], c2: dict[int, D.UnitData]) -> pd.DataFrame:
    """H-DR1 (confirmatory, one-sided) and DR vs C2 (descriptive, two-sided p, no claim)."""
    rows = []
    for name, other, conf in (("H-DR1: DR > C0", c0, True), ("DR - C2 (descriptive)", c2, False)):
        seeds = [s for s in SEEDS if s in dr and s in other]
        if seeds != list(SEEDS):
            raise ValueError(f"{name}: streams missing ({sorted(set(SEEDS) - set(seeds))})")
        d = np.array([dr[s].success_rate() - other[s].success_rate() for s in seeds])
        lo, hi = t_ci(d)
        p = sign_flip_one_sided(d) if conf else sign_flip_two_sided(d)
        rows.append({"comparison": name, "confirmatory": conf, "n_streams": len(d), "untied": untied(d),
                     "mean_diff": float(d.mean()), "mean_diff_tasks_per_stream": float(d.mean() * 20),
                     "ci95_lo": lo, "ci95_hi": hi, "p": p, "sided": "one" if conf else "two",
                     "supported": bool(p <= ALPHA) if conf else None})
    return pd.DataFrame(rows)


def provenance_check(session: dict, plan: dict, dr_raw: list[dict]) -> list[str]:
    """The export's identity check passed at the DR units' commit; the plan's recorded sha256 of the design and of
    this script match the files in this checkout."""
    bad = []
    ident = session.get("identity") or {}
    commits = {r["stamp"].get("llm", {}).get("code_commit") for r in dr_raw}
    if not ident.get("ok"):
        bad.append("identity check not passed")
    if commits != {ident.get("commit")}:
        bad.append(f"DR units' commits {sorted(map(str, commits))} != identity commit {ident.get('commit')}")
    for f, h in ((plan.get("meta") or {}).get("sha256") or {}).items():
        if hashlib.sha256((REPO / f).read_bytes()).hexdigest() != h:
            bad.append(f"{f} changed since the plan was written")
    if not (plan.get("meta") or {}).get("sha256"):
        bad.append("the plan records no sha256 of the design and the analysis")
    return bad


def descriptive(units: list[D.UnitData]) -> pd.DataFrame:
    per = pd.DataFrame([describe(u) for u in units])
    rows = []
    for (cond, subset), g in [((c, "all 14"), per[(per.condition == c) & per.seed.isin(SEEDS)]) for c in ("DR", "C0", "C2")] + \
                             [((c, "2000-2004"), per[(per.condition == c) & per.seed.isin(R_SEEDS)]) for c in ("DR", "C0", "C2", "R")]:
        if g.empty:
            continue
        nt, solved = g.n_tasks.sum(), g.solved.sum()
        rows.append({"condition": cond, "streams": subset, "n_streams": len(g), "solved": int(solved),
                     "success": solved / nt, "failed_repeat_exposures": g.repeat_failed.sum() / max(g.repeat_n.sum(), 1),
                     "repeat_exposures": int(g.repeat_n.sum()), "drift_errors_per_task": g.drift_errors.sum() / nt,
                     "api_calls_per_task": g.api_calls.sum() / nt, "docs_calls_per_task": g.docs_calls.sum() / nt,
                     "out_of_steps_share": g.out_of_steps.sum() / nt,
                     "context_overflow_share": g.context_overflow.sum() / nt, "refreshes_per_task": g.refreshes.sum() / nt,
                     "llm_calls_per_solved": g.llm_calls.sum() / solved if solved else np.nan,
                     "tok_in_per_solved": g.tok_in.sum() / solved if solved else np.nan})
    return pd.DataFrame(rows)


def checks(tdir: Path, dr_path: Path, dr_units: list[D.UnitData]) -> list[str]:
    """Every design-section-3 check; returns the failures (empty = go on)."""
    seeds = sorted(u.seed for u in dr_units)
    if seeds != list(SEEDS):
        return [f"DR export has streams {seeds}, expected {list(SEEDS)}"]
    out = []
    if {u.epoch for u in dr_units} != {0}:
        out.append(f"DR units from platform epochs {sorted({u.epoch for u in dr_units}, key=str)} (design: epoch 0)")
    c0_raw = {}
    for e in json.loads((tdir / "units.json").read_text()):
        u = e["unit"]
        if e.get("status") == "done" and u["rq"] == "rq1" and u["condition"] == "C0" and not u.get("tag"):
            c0_raw[int(u["seed"])] = json.loads((tdir / e["file"]).read_text())
    dr_raw = load_dr(dr_path, raw=True)
    for r in dr_raw:
        s = int(r["unit"]["seed"])
        bad = stamp_check(r, c0_raw[s])
        if bad:
            out.append(f"seed {s}: stamp differs from C0 on {bad}")
        if not prefix_check(r, c0_raw[s]):
            out.append(f"seed {s}: DR's steps before its first refresh differ from C0's")
    _, session, plan = _read_export(dr_path)
    out += provenance_check(session, plan, dr_raw)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--t", required=True, type=Path)
    ap.add_argument("--s", type=Path, default=None, help="S3.5 descriptive export (oracle arm R)")
    ap.add_argument("--dr", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    t_units = load_t(a.t, ("C0", "C2"))
    if a.s is not None:
        t_units += load_t(a.s, ("R",))
    dr_units = load_dr(a.dr)
    stop = checks(a.t, a.dr, dr_units)
    if stop:
        print("STOP:", "; ".join(stop))
        return 2
    t = tests(by_seed(dr_units, "DR"), by_seed(t_units, "C0"), by_seed(t_units, "C2"))
    d = descriptive(dr_units + t_units)
    t.to_csv(a.out / "dr_tests.csv", index=False)
    d.to_csv(a.out / "dr_descriptive.csv", index=False)
    buf = io.StringIO()
    pd.set_option("display.width", 200)
    print(t.to_string(index=False), file=buf)
    print(d.to_string(index=False), file=buf)
    print(buf.getvalue())
    return 0


if __name__ == "__main__":
    sys.exit(main())
