"""RQ2 follow-up runner (docs/rq2_followup_design.md, 2026-12-10). Resumable (finished units are skipped).

Phases
  fdev     adaptive baselines on the ORIGINAL 8 loaded cells, dev seeds 0-4 (design version 2):
           Gradient2-style (270), Vegas-style (243), overload-only AIMD (27): 540 x 8 x 5 = 21,600 units
  fselect  per family, the same selection rule as ACC with the FROZEN dev denominators of configs/rq2_frozen.json
           -> configs/rq2_followup_selected.json
  ftest    original 12 cells, test seeds 100-109: frozen ACC (re-run, reproducibility check), ACC + validation
           ("half", "limited"; frozen parameters, not retuned), each family's selected configuration
  fnew     the four NEW regimes (12 cells), fresh seeds 200-209: the ftest methods + every fixed window and
           token-bucket rate of the original dev grid (oracle and denominators per new cell)

Usage (repo root):  PYTHONPATH=src python experiments/run_rq2_followup.py --phase fdev --root <ROOT> [--workers 2]
Outputs: <ROOT>/results/rq2fu/<phase>/units/*.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import multiprocessing as mp
import sys
import time
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "experiments"))

from eem_acc import scenarios as S                                       # noqa: E402
from eem_acc.analysis import choose, score_methods  # noqa: E402
from eem_acc.sim import SIM_VERSION, run_scenario                        # noqa: E402
from eem_acc.utils import ResultStore, atomic_write_json                 # noqa: E402

import run_rq2  # noqa: E402  (spec_hash, source_hash)

FROZEN_PATH = REPO / "configs" / "rq2_frozen.json"
SELECTED_PATH = REPO / "configs" / "rq2_followup_selected.json"
FAMILIES = ("gradient", "vegas", "aimd_drop")
CODE_FILES = ("src/eem_acc/acc/baselines.py", "src/eem_acc/acc/controller.py", "src/eem_acc/agent/gateway.py",
              "src/eem_acc/metrics.py", "src/eem_acc/sim.py", "src/eem_acc/scenarios.py")


def code_hash() -> str:
    """Hash of the controller code. spec_hash covers the configuration, not the controller code, so a fix to a
    baseline would otherwise keep the same unit ids and hashes (review B1, 2026-12-10)."""
    h = hashlib.sha256()
    for f in CODE_FILES:
        h.update((REPO / f).read_bytes())
    return h.hexdigest()[:16]


# computed ONCE, when the module is imported (before any worker starts), so results are stamped with the code that
# was loaded, not with whatever is on disk later (re-review BUG 1)
CODE_HASH = code_hash()
SOURCE_HASH = run_rq2.source_hash()


def check_results(phase: str, root: Path) -> dict[str, bool]:
    """ONE pass over the phase's result files: every file must belong to the phase's unit list and carry that
    unit's current spec_hash and code hash; otherwise ValueError (use a new --root). Returns {unit_id: True}."""
    expected = {u[0]: u for u in phase_units(phase)}
    store = ResultStore(root / "results" / "rq2fu" / phase / "units")
    ch, sh, ok, bad = code_hash(), run_rq2.source_hash(), {}, []
    for uid, res in store.iter_results():
        meta = res.get("meta", {}) if isinstance(res, dict) else {}
        u = expected.get(uid)
        if (u is not None and meta.get("code_hash") == ch and meta.get("source_hash") == sh
                and meta.get("spec_hash") == run_rq2.spec_hash(*u[1:])):
            ok[uid] = True
        else:
            bad.append(uid)
    if bad:
        raise ValueError(f"{len(bad)} result(s) in {store.root} do not match the current code/configuration or are "
                         f"not part of phase {phase} (e.g. {bad[0]}); use a new --root")
    return ok


def digest(phase: str, root: Path) -> str:
    """Digest of a COMPLETE phase's results (unit ids, spec hashes, code hash), to tie the selection to its runs."""
    done = check_results(phase, root)
    units = phase_units(phase)
    if len(done) != len(units):
        raise ValueError(f"{phase} is not complete ({len(units) - len(done)} units missing)")
    blob = "\n".join(f"{u[0]}:{run_rq2.spec_hash(*u[1:])}" for u in sorted(units)) + "\n" + code_hash()
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


def _frozen() -> dict:
    return json.loads(FROZEN_PATH.read_text())


def _selected() -> dict:
    return json.loads(SELECTED_PATH.read_text())


def _cells(scenarios, loaded_only: bool) -> list[tuple[str, int]]:
    out = []
    for scn in scenarios:
        for m in S.M_LEVELS:
            if not loaded_only or S.is_loaded(scn, m):
                out.append((scn, m))
    return out


def _units(methods: list[dict], cells: list[tuple[str, int]], seeds) -> list[tuple]:
    return [(S.unit_id(scn, m, meth, seed), scn, m, meth, seed) for seed in seeds for (scn, m) in cells
            for meth in methods]


def eval_methods() -> list[dict]:
    """ftest/fnew methods: frozen ACC, ACC + validation (frozen parameters), each family's selected config."""
    a = _frozen()["acc"]
    ms = [S.acc_method(**a)] + [S.acc_method(**a, validation=v) for v in S.VALIDATION_MODES]
    sel = _selected()
    for fam in FAMILIES:
        ms.append(sel[fam]["method"])
    return ms


def phase_units(phase: str) -> list[tuple]:
    if phase == "fdev":
        ms = [m for fam in FAMILIES for m in S.followup_grid_methods()[fam]]
        return _units(ms, _cells(S.SCENARIOS, loaded_only=True), S.DEV_SEEDS)
    if phase == "ftest":
        return _units(eval_methods(), _cells(S.SCENARIOS, loaded_only=False), S.TEST_SEEDS)
    if phase == "fnew":
        statics = [S.fixed_method(w) for w in S.FIXED_W_DEV] + [S.pacer_method(r) for r in S.PACER_RATES_DEV]
        return _units(eval_methods() + statics, _cells(S.NEW_SCENARIOS, loaded_only=False), S.NEW_SEEDS)
    raise ValueError(phase)


def _run_unit(u: tuple) -> tuple[str, dict]:
    uid, scn, m, meth, seed = u
    r = run_scenario(S.build(scn, m, meth, seed))
    return uid, {"meta": {"scenario": scn, "M": m, "method": meth, "seed": seed,
                          "spec_hash": run_rq2.spec_hash(scn, m, meth, seed), "sim_version": SIM_VERSION,
                          "numpy": np.__version__, "source_hash": SOURCE_HASH, "code_hash": CODE_HASH},
                 "metrics": r["metrics"]}


def run_phase(phase: str, root: Path, workers: int = 2, budget_s: float | None = None) -> int:
    units = phase_units(phase)
    store = ResultStore(root / "results" / "rq2fu" / phase / "units")
    done = check_results(phase, root)
    todo = [u for u in units if u[0] not in done]
    print(f"{phase}: {len(units)} units, {len(units) - len(todo)} done, {len(todo)} to run", flush=True)
    t0 = time.time()
    n = 0
    with mp.Pool(workers) as pool:
        for uid, res in pool.imap_unordered(_run_unit, todo, chunksize=4):
            store.save(uid, res)
            n += 1
            if n % 500 == 0:
                print(f"  {n}/{len(todo)} in {time.time() - t0:.0f} s", flush=True)
            if budget_s is not None and time.time() - t0 > budget_s:
                pool.terminate()
                break
    left = len(todo) - n
    print(f"{phase}: ran {n} in {time.time() - t0:.0f} s; {left} left", flush=True)
    return left


def load(root: Path, phase: str):
    from eem_acc.analysis import load_results
    return load_results(root / "results" / "rq2fu" / phase / "units")


def do_select(root: Path) -> dict:
    """Same rule as ACC (analysis.choose) with the frozen dev denominators; if no configuration of a family is
    feasible in all 8 loaded cells, the closest-to-feasible one (most feasible cells, then score)."""
    fdev_digest = digest("fdev", root)           # raises unless fdev is complete and from the current code
    df = load(root, "fdev")
    loaded = S.loaded_cells()
    scored = score_methods(df, loaded, denoms=_frozen()["denominators"])
    out = {"denominators": "configs/rq2_frozen.json (frozen dev denominators)", "n_dev_runs": int(len(df)),
           "sim_version": SIM_VERSION, "fdev_digest": fdev_digest, "code_hash": code_hash()}
    for fam in FAMILIES:
        fs = scored[scored["m_kind"] == fam]
        row = choose(scored, fam)
        how = "feasible"
        if row is None:                  # D34 ordering: most feasible cells, then score, SLO violation, tag
            how = "closest_to_feasible"
            row = fs[fs["complete"]].sort_values(["n_feasible_cells", "score", "mean_slo_violation", "tag"],
                                                 ascending=[False, False, True, True]).iloc[0]
        meth = df[df["tag"] == row["tag"]].iloc[0]
        method = {k[2:]: v for k, v in meth.items() if k.startswith("m_") and v == v}
        method = {k: (int(v) if isinstance(v, (np.integer,)) or (isinstance(v, float) and k in ("n_c", "long_window",
                  "probe_multiplier", "increase")) else v) for k, v in method.items()}
        out[fam] = {"how": how, "tag": row["tag"], "method": method, "score": float(row["score"]),
                    "n_feasible_cells": int(row["n_feasible_cells"]),
                    "n_feasible_configs": int(fs["feasible"].sum()), "n_configs": int(len(fs)),
                    "top5": fs.head(5)[["tag", "score", "n_feasible_cells", "mean_slo_violation",
                                        "mean_throttle_rate"]].to_dict("records")}
    atomic_write_json(SELECTED_PATH, out)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", required=True, choices=("fdev", "fselect", "ftest", "fnew"))
    ap.add_argument("--root", required=True, type=Path)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--budget-s", type=float, default=None, help="stop after this many seconds (resume later)")
    a = ap.parse_args()
    if a.phase in ("ftest", "fnew"):
        if not SELECTED_PATH.exists():
            print("run fselect first", file=sys.stderr)
            return 2
        if _selected().get("fdev_digest") != digest("fdev", a.root):
            print("configs/rq2_followup_selected.json was not made from this root's fdev results", file=sys.stderr)
            return 2
    if a.phase == "fselect":
        print(json.dumps(do_select(a.root), indent=1, default=str)[:4000])
        return 0
    return 0 if run_phase(a.phase, a.root, a.workers, a.budget_s) == 0 else 3


if __name__ == "__main__":
    sys.exit(main())
