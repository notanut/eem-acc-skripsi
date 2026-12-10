"""Tests for experiments/analyze_rq2_followup.py on small synthetic result tables."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "experiments"))

import analyze_rq2_followup as A  # noqa: E402
from eem_acc import scenarios as S  # noqa: E402


def _rows(tag, kind, cells, seeds, goodput, slo=0.01, succ=1.0, thr=0.0, **extra):
    out = []
    for (s, m) in cells:
        for sd in seeds:
            g = goodput(s, m, sd) if callable(goodput) else goodput
            out.append({"scenario": s, "M": m, "seed": sd, "tag": tag, "m_kind": kind, "goodput": g,
                        "slo_violation_rate": slo, "call_success_rate": succ, "throttle_rate": thr,
                        "e2e_p95_censored": 1.0, "queue_mean": 0.0, **extra})
    return out


def test_tags_cover_acc_validation_and_families():
    frozen = {"acc": {"alpha": 0.25, "beta": 0.25, "epsilon": 0.05, "kappa": 0.8, "n_c": 32}}
    selected = {f: {"tag": f"{f}_x"} for f in A.FAMILIES}
    t = A._tags(frozen, selected)
    assert t["ACC"] == "acc_a0.25_b0.25_e0.05_n32_k0.8"
    assert set(t) == {"ACC", "ACC + half", "ACC + limited", "gradient", "vegas", "aimd_drop"}
    assert len(set(t.values())) == len(t)          # validation variants have their own tags


def test_per_seed_score_uses_given_denominators_and_skips_missing():
    cells = [("A", 32), ("B", 96)]
    df = pd.DataFrame(_rows("x", "acc", cells, [0, 1], lambda s, m, sd: 10.0 * (sd + 1)))
    dn = {"A|32": 20.0}                             # B unscored
    s = A.per_seed_score(df, "x", cells, dn)
    assert s.loc[0] == pytest.approx(0.5) and s.loc[1] == pytest.approx(1.0)


def test_reproducibility_detects_mismatch_and_missing_cells():
    cells = [("A", 32), ("B", 96)]
    ftest = pd.DataFrame(_rows("acc", "acc", cells, list(S.TEST_SEEDS), 10.0))
    stored = pd.DataFrame([{"scenario": s, "M": m, "tag": "acc", "goodput": 10.0, "slo_violation_rate": 0.01,
                            "call_success_rate": 1.0, "throttle_rate": 0.0} for s, m in cells])
    rep = A.reproducibility(ftest, "acc", stored)
    assert rep["max_absdiff"].max() == 0.0
    stored.loc[0, "goodput"] = 10.5
    assert A.reproducibility(ftest, "acc", stored)["max_absdiff"].max() == pytest.approx(0.5)
    with pytest.raises(SystemExit):
        A.reproducibility(ftest[ftest["scenario"] == "A"], "acc", stored)
    stored.loc[0, "goodput"] = 10.0
    short = ftest[ftest["seed"] != 100]                       # a seed missing -> mismatch
    assert np.isinf(A.reproducibility(short, "acc", stored)["max_absdiff"]).any()
    nan = ftest.copy()
    nan.loc[nan["scenario"] == "A", "throttle_rate"] = np.nan   # cell_means fills NaN overload with 1.0 -> mismatch
    assert A.reproducibility(nan, "acc", stored)["max_absdiff"].max() > 0


def test_f2_denominator_is_best_feasible_and_infeasible_cells_unscored(monkeypatch):
    cells = [("N1", 32), ("N2", 96)]
    monkeypatch.setattr(S, "new_loaded_cells", lambda: cells)
    df = pd.DataFrame(
        _rows("good", "acc", cells, [200, 201], 50.0)
        + _rows("fast_bad", "fixed", cells, [200, 201], 80.0, slo=0.5)        # higher goodput but infeasible
        + _rows("fixed_w8", "fixed", [("N1", 32)], [200, 201], 40.0)
        + _rows("fixed_w8", "fixed", [("N2", 96)], [200, 201], 40.0, slo=0.2))
    out, per_cell = A.f2(df, {"ACC": "good"})
    good = out[out["tag"] == "good"].iloc[0]
    assert good["score"] == pytest.approx(1.0) and good["n_feasible_cells"] == 2
    bad = out[out["tag"] == "fast_bad"].iloc[0]
    assert bad["score"] == pytest.approx(1.6) and bad["n_feasible_cells"] == 0
    c1 = per_cell[per_cell["cell"] == "N1|32"].iloc[0]
    assert c1["denominator"] == 50.0 and c1["best_fixed_w"] == "fixed_w8" and c1["best_fixed_norm"] == pytest.approx(0.8)
    c2 = per_cell[per_cell["cell"] == "N2|96"].iloc[0]
    assert pd.isna(c2["best_fixed_w"])          # no feasible fixed window in N2 (pandas stores None as NaN)


def test_f2_cell_without_feasible_method_is_unscored(monkeypatch):
    cells = [("N1", 32), ("N2", 96)]
    monkeypatch.setattr(S, "new_loaded_cells", lambda: cells)
    df = pd.DataFrame(_rows("a", "acc", [("N1", 32)], [200], 50.0)
                      + _rows("a", "acc", [("N2", 96)], [200], 50.0, slo=0.9))
    out, per_cell = A.f2(df, {"ACC": "a"})
    assert out.iloc[0]["score"] == pytest.approx(1.0)          # mean over the scored cell only
    assert np.isnan(per_cell[per_cell["cell"] == "N2|96"].iloc[0]["denominator"])


def _ftest_frame(acc_good, variant_overload):
    """ACC, two validation variants and three family configs on 2 loaded cells x 10 test seeds + CAP-drop/CAP-burst
    M = 32 event-window columns."""
    rows = []
    cells = [("CAP-drop", 32), ("CAP-burst", 32)]
    tags = {"ACC": "acc", "ACC + half": "acc_h", "ACC + limited": "acc_l", "gradient": "g", "vegas": "v",
            "aimd_drop": "a"}
    for lab, tag in tags.items():
        good = acc_good if lab == "ACC" else (lambda s, m, sd: 9.0)
        ov = 0.10 if lab == "ACC" else variant_overload
        rows += _rows(tag, "acc" if lab.startswith("ACC") else lab, cells, list(S.TEST_SEEDS), good,
                      win_during_throttle_rate=ov, win_during_slo_violation_rate=0.05, window_mean=10.0,
                      window_max=20.0, recovery_status="recovered", recovery_time=5.0)
    return pd.DataFrame(rows), tags, cells


def test_f1_paired_difference_and_holm():
    ftest, tags, cells = _ftest_frame(lambda s, m, sd: 10.0, 0.05)
    frozen = {"criterion": {"loaded_cells": [f"{s}|{m}" for s, m in cells]},
              "denominators": {f"{s}|{m}": 10.0 for s, m in cells}}
    selected = {f: {"tag": tags[f], "n_configs": 3, "n_feasible_configs": 1, "how": "feasible", "score": 0.9,
                    "n_feasible_cells": 2} for f in A.FAMILIES}
    out, desc = A.f1(ftest, frozen, selected, tags)
    assert list(out["family"]) == list(A.FAMILIES)
    assert np.allclose(out["diff_acc_minus_family"], 0.1)          # 1.0 - 0.9 every seed
    assert np.allclose(out["p_raw"], 2 / 1024)                      # all 10 signs positive, two-sided
    assert (out["p_holm"] >= out["p_raw"]).all()
    assert set(desc["method"]) == set(tags)


def test_f3_tests_only_capdrop_overload_with_holm_over_two():
    ftest, tags, cells = _ftest_frame(lambda s, m, sd: 10.0, 0.05)
    frozen = {"criterion": {"loaded_cells": [f"{s}|{m}" for s, m in cells]}}
    t, summ = A.f3(ftest, ftest, tags, frozen)                  # no new-regime cells in this frame
    pre = t[t["pre_specified_test"]]
    assert len(pre) == 2 and set(pre["scenario"]) == {"CAP-drop"} and set(pre["metric"]) == {"throttle_rate"}
    assert np.allclose(pre["diff"], -0.05)
    assert t.loc[~t["pre_specified_test"], "p_holm"].isna().all()
    assert summ.loc[summ["method"] == "ACC", "capdrop32_recovered"].iloc[0] == 10
