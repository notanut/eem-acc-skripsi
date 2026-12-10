"""Analysis of the RQ2 follow-up (docs/rq2_followup_design.md, section 4). Pre-specified outcomes:

  check  ftest re-run of the frozen ACC reproduces the stored RQ2 test cell table (8 loaded cells; goodput, SLO
         violation, overload, call success; tolerance 1e-9). A mismatch stops the analysis.
  F1     per adaptive family: dev feasibility and selection (configs/rq2_followup_selected.json); test feasibility
         and score with the FROZEN dev denominators; paired score difference ACC - family over the 10 test seeds,
         exact two-sided sign-flip test, 95% t interval, Holm over the 3 families.
  F2     the four new regimes on fresh seeds: per method, loaded new cells feasible (of 8), worst-cell SLO
         violation, mean overload and call success, score (denominator = best goodput of any method feasible in the
         cell on the fresh seeds; unscored if none), mean e2e p95. Per-cell best fixed window as an oracle.
         Descriptive, no tests.
  F3     ACC + validation ("half", "limited") - ACC: CAP-drop M = 32 event-window ("during") overload rate, paired
         over the 10 test seeds, exact two-sided sign-flip test, Holm over the 2 variants (the pre-specified
         tests); the SLO violation in that window, CAP-burst M = 32, feasibility in the original and the new loaded
         cells, recovery time and mean window are descriptive.

Usage (repo root): PYTHONPATH=src python experiments/analyze_rq2_followup.py --root <ROOT> --out <DIR>
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[1]

from eem_acc import scenarios as S                                                    # noqa: E402
from eem_acc.analysis import (cell_means, holm, load_results, sign_flip_test, t_ci,   # noqa: E402
                              test_descriptive)

sys.path.insert(0, str(REPO / "experiments"))
import run_rq2_followup as RF  # noqa: E402

FAMILIES = ("gradient", "vegas", "aimd_drop")
CORE = ["goodput", "slo_violation_rate", "call_success_rate", "throttle_rate"]


def _tags(frozen: dict, selected: dict) -> dict[str, str]:
    a = frozen["acc"]
    out = {"ACC": S.method_tag(S.acc_method(**a))}
    for v in S.VALIDATION_MODES:
        out[f"ACC + {v}"] = S.method_tag(S.acc_method(**a, validation=v))
    for fam in FAMILIES:
        out[fam] = selected[fam]["tag"]
    return out


def reproducibility(ftest: pd.DataFrame, acc_tag: str, stored: pd.DataFrame) -> pd.DataFrame:
    cm = cell_means(ftest[ftest["tag"] == acc_tag])
    st = stored[stored["tag"] == acc_tag]
    m = st.merge(cm, on=["scenario", "M"], suffixes=("_stored", "_rerun"))
    if len(m) != len(st) or len(st) == 0:
        raise SystemExit(f"reproducibility check: {len(m)} of {len(st)} stored cells found in the re-run")
    for k in CORE:
        m[f"{k}_absdiff"] = (m[f"{k}_stored"] - m[f"{k}_rerun"]).abs()
    m["max_absdiff"] = m[[f"{k}_absdiff" for k in CORE]].max(axis=1, skipna=False).fillna(np.inf)   # NaN = mismatch
    nseed = "n_seeds_rerun" if "n_seeds_rerun" in m else "n_seeds"
    m["n_seeds"] = m[nseed]
    m.loc[m["n_seeds"] != len(S.TEST_SEEDS), "max_absdiff"] = np.inf
    return m[["scenario", "M", "n_seeds", "max_absdiff"] + [f"{k}_{s}" for k in CORE for s in ("stored", "rerun")]]


def per_seed_score(df: pd.DataFrame, tag: str, cells: list[tuple[str, int]], dn: dict) -> pd.Series:
    """Mean over the loaded cells of goodput / frozen denominator, per seed (cells without a denominator skipped)."""
    d = df[(df["tag"] == tag)]
    keys = {f"{s}|{m}" for s, m in cells}
    d = d[[f"{s}|{int(m)}" in keys for s, m in zip(d["scenario"], d["M"])]].copy()
    d["norm"] = [g / dn.get(f"{s}|{int(m)}", np.nan) for g, s, m in zip(d["goodput"], d["scenario"], d["M"])]
    return d.groupby("seed")["norm"].mean()


def f1(ftest: pd.DataFrame, frozen: dict, selected: dict, tags: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    desc = test_descriptive(ftest, frozen)
    loaded = [(s, int(m)) for s, m in (x.split("|") for x in frozen["criterion"]["loaded_cells"])]
    dn = frozen["denominators"]
    acc = per_seed_score(ftest, tags["ACC"], loaded, dn)
    rows, pv = [], {}
    for fam in FAMILIES:
        sel = selected[fam]
        r = desc[desc["tag"] == sel["tag"]].iloc[0]
        other = per_seed_score(ftest, sel["tag"], loaded, dn)
        d = (acc - other).dropna().to_numpy()
        lo, hi = t_ci(d)
        pv[fam] = sign_flip_test(d)
        rows.append({"family": fam, "n_configs": sel["n_configs"], "n_feasible_dev": sel["n_feasible_configs"],
                     "selected": sel["tag"], "how": sel["how"], "dev_score": sel["score"],
                     "dev_feasible_cells": sel["n_feasible_cells"], "test_feasible_cells": int(r["n_feasible_cells"]),
                     "test_score": float(r["score"]), "test_worst_cell_slo": float(r["worst_cell_slo_violation"]),
                     "test_mean_overload": float(r["mean_overload_rate"]),
                     "test_mean_success": float(r["mean_call_success"]),
                     "test_mean_e2e_p95": float(r.get("mean_e2e_p95_censored", np.nan)),
                     "diff_acc_minus_family": float(d.mean()), "ci_lo": lo, "ci_hi": hi, "n_seeds": len(d),
                     "p_raw": pv[fam]})
    adj = holm(pv)
    out = pd.DataFrame(rows)
    out["p_holm"] = out["family"].map(adj)
    keep = desc[desc["tag"].isin(tags.values())].copy()
    keep["method"] = keep["tag"].map({t: k for k, t in tags.items()})
    return out, keep


def f2(fnew: pd.DataFrame, tags: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    loaded = S.new_loaded_cells()
    cm = cell_means(fnew)
    cm["key"] = cm["scenario"] + "|" + cm["M"].astype(int).astype(str)
    lk = {f"{s}|{m}" for s, m in loaded}
    cm = cm[cm["key"].isin(lk)].copy()
    dn = {k: float(g.loc[g["cell_feasible"], "goodput"].max()) for k, g in cm.groupby("key") if g["cell_feasible"].any()}
    cm["norm"] = cm["key"].map(dn)
    cm["norm"] = cm["goodput"] / cm["norm"]
    g = cm.groupby("tag")
    out = pd.DataFrame({"kind": g["m_kind"].first(), "n_feasible_cells": g["cell_feasible"].sum().astype(int),
                        "n_cells": g.size(), "score": g["norm"].mean(),
                        "worst_cell_slo_violation": g["slo_violation_rate"].max(),
                        "mean_overload_rate": g["throttle_rate"].mean(),
                        "worst_cell_overload_rate": g["throttle_rate"].max(),
                        "mean_call_success": g["call_success_rate"].mean(),
                        "mean_e2e_p95_censored": g["e2e_p95_censored"].mean()}).reset_index()
    inv = {t: k for k, t in tags.items()}
    out["method"] = out["tag"].map(inv).fillna(out["tag"])
    out = out.sort_values(["n_feasible_cells", "score"], ascending=[False, False]).reset_index(drop=True)
    cells = []
    for key, gcell in cm.groupby("key"):
        fx = gcell[(gcell["m_kind"] == "fixed") & gcell["cell_feasible"]]
        best_fx = fx.sort_values("goodput", ascending=False).iloc[0] if len(fx) else None
        row = {"cell": key, "denominator": dn.get(key, np.nan), "n_feasible_methods": int(gcell["cell_feasible"].sum()),
               "best_fixed_w": best_fx["tag"] if best_fx is not None else None,
               "best_fixed_norm": float(best_fx["norm"]) if best_fx is not None else np.nan}
        for lab in tags:
            r = gcell[gcell["tag"] == tags[lab]]
            if len(r):
                r = r.iloc[0]
                row[f"{lab}: feasible"] = bool(r["cell_feasible"])
                row[f"{lab}: norm"] = float(r["norm"])
                row[f"{lab}: slo"] = float(r["slo_violation_rate"])
                row[f"{lab}: overload"] = float(r["throttle_rate"])
        cells.append(row)
    return out, pd.DataFrame(cells)


def f3(ftest: pd.DataFrame, fnew: pd.DataFrame, tags: dict, frozen: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    rows, pv = [], {}
    for v in S.VALIDATION_MODES:
        lab = f"ACC + {v}"
        for scn in ("CAP-drop", "CAP-burst"):
            for metric in ("throttle_rate", "slo_violation_rate"):
                col = f"win_during_{metric}"
                a = ftest[(ftest["tag"] == tags["ACC"]) & (ftest["scenario"] == scn) & (ftest["M"] == 32)].set_index("seed")[col]
                b = ftest[(ftest["tag"] == tags[lab]) & (ftest["scenario"] == scn) & (ftest["M"] == 32)].set_index("seed")[col]
                d = (b - a).dropna().to_numpy()
                lo, hi = t_ci(d)
                p = sign_flip_test(d)
                primary = scn == "CAP-drop" and metric == "throttle_rate"
                if primary:
                    pv[lab] = p
                rows.append({"variant": lab, "scenario": scn, "M": 32, "window": "during", "metric": metric,
                             "acc": float(a.mean()), "variant_value": float(b.mean()), "diff": float(d.mean()),
                             "ci_lo": lo, "ci_hi": hi, "p_raw": p, "pre_specified_test": primary})
    out = pd.DataFrame(rows)
    adj = holm(pv)
    out["p_holm"] = [adj.get(v) if pre else np.nan for v, pre in zip(out["variant"], out["pre_specified_test"])]
    orig_loaded = [(s, int(m)) for s, m in (x.split("|") for x in frozen["criterion"]["loaded_cells"])]
    summ = []
    for lab in ("ACC",) + tuple(f"ACC + {v}" for v in S.VALIDATION_MODES):
        rec = {"method": lab}
        for name, df, loaded in (("original", ftest, orig_loaded), ("new", fnew, S.new_loaded_cells())):
            cm = cell_means(df[df["tag"] == tags[lab]])
            keys = {f"{s}|{m}" for s, m in loaded}
            cm = cm[[f"{s}|{int(m)}" in keys for s, m in zip(cm["scenario"], cm["M"])]]
            rec[f"{name}_feasible_cells"] = f"{int(cm['cell_feasible'].sum()) if len(cm) else 0}/{len(loaded)}"
        g = ftest[(ftest["tag"] == tags[lab]) & (ftest["scenario"] == "CAP-drop") & (ftest["M"] == 32)]
        rec["capdrop32_window_mean"] = float(g["window_mean"].mean())
        rec["capdrop32_window_max"] = float(g["window_max"].mean())
        for st in ("recovered", "no_degradation", "censored"):
            rec[f"capdrop32_{st}"] = int((g["recovery_status"] == st).sum())
        rec["capdrop32_median_recovery_s"] = float(g.loc[g["recovery_status"] == "recovered", "recovery_time"].median())
        summ.append(rec)
    return out, pd.DataFrame(summ)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    frozen = json.loads((REPO / "configs" / "rq2_frozen.json").read_text())
    selected = json.loads((REPO / "configs" / "rq2_followup_selected.json").read_text())
    tags = _tags(frozen, selected)
    if selected.get("fdev_digest") != RF.digest("fdev", a.root):
        print("STOP: the selection file was not made from this root's fdev results")
        return 2
    for ph in ("ftest", "fnew"):
        RF.digest(ph, a.root)            # raises unless the phase is complete and from the current code
    base = a.root / "results" / "rq2fu"
    ftest = load_results(base / "ftest" / "units")
    fnew = load_results(base / "fnew" / "units")
    stored = pd.read_csv(REPO / "docs" / "evidence" / "rq2_v2_analysis_2026-12-08" / "cell_table.csv")
    rep = reproducibility(ftest, tags["ACC"], stored)
    rep.to_csv(a.out / "check_reproducibility.csv", index=False)
    worst = float(rep["max_absdiff"].max())
    print(f"reproducibility: max abs diff {worst:.3g} over {len(rep)} cells")
    if worst > 1e-9:
        print("STOP: the frozen ACC re-run does not reproduce the stored RQ2 test results")
        return 2
    f1t, f1d = f1(ftest, frozen, selected, tags)
    f1t.to_csv(a.out / "f1_adaptive_baselines.csv", index=False)
    f1d.to_csv(a.out / "f1_test_descriptive.csv", index=False)
    f2t, f2c = f2(fnew, tags)
    f2t.to_csv(a.out / "f2_new_regimes_methods.csv", index=False)
    f2c.to_csv(a.out / "f2_new_regimes_cells.csv", index=False)
    f3t, f3s = f3(ftest, fnew, tags, frozen)
    f3t.to_csv(a.out / "f3_validation_tests.csv", index=False)
    f3s.to_csv(a.out / "f3_validation_summary.csv", index=False)
    pd.set_option("display.width", 220)
    pd.set_option("display.max_columns", 30)
    for name, t in (("F1", f1t), ("F1 test descriptive", f1d), ("F2 methods", f2t.head(20)), ("F3 tests", f3t),
                    ("F3 summary", f3s)):
        print(f"\n== {name}\n{t.to_string(index=False)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
