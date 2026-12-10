"""experiments/analyze_rq1_followup.py (RQ1 follow-up arm DR): tests, Holm, loading."""
import json
import sys
import zipfile
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "experiments"))

import analyze_rq1_followup as A  # noqa: E402
from eem_acc.stage3.analysis.data import UnitData  # noqa: E402


def _u(cond, seed, solved, n=20):
    tasks = [{"pos": i, "success": i < solved} for i in range(n)]
    return UnitData(rq="rq1", kind="rq1", seed=seed, condition=cond, window=None, tag="", tasks=tasks)


def test_holm_two():
    assert A.holm({"a": 0.01, "b": 0.03}) == {"a": 0.02, "b": 0.03}
    assert A.holm({"a": 0.02, "b": 0.015}) == {"b": 0.03, "a": 0.03}


def test_h_dr1_one_sided_and_dr_vs_c2_descriptive_two_sided():
    dr = {s: _u("DR", s, 6) for s in A.SEEDS}
    c0 = {s: _u("C0", s, 4) for s in A.SEEDS}
    c2 = {s: _u("C2", s, 6 if s % 2 else 5) for s in A.SEEDS}
    t = A.tests(dr, c0, c2).set_index("comparison")
    h1, d2 = t.loc["H-DR1: DR > C0"], t.loc["DR - C2 (descriptive)"]
    assert h1["confirmatory"] and not d2["confirmatory"]
    assert h1["mean_diff"] == pytest.approx(0.1) and h1["mean_diff_tasks_per_stream"] == pytest.approx(2.0)
    assert h1["p"] == pytest.approx(2 ** -14) and h1["untied"] == 14 and h1["supported"]
    assert d2["untied"] == 7 and d2["p"] == pytest.approx(2 * 2 ** -7) and d2["sided"] == "two"
    assert d2["supported"] is None                                           # descriptive: no claim


def test_tests_refuse_missing_streams():
    dr = {s: _u("DR", s, 6) for s in A.SEEDS[:-1]}
    c = {s: _u("C0", s, 4) for s in A.SEEDS}
    with pytest.raises(ValueError):
        A.tests(dr, c, c)


def test_load_dr_reads_zip_and_rejects_other_conditions(tmp_path, monkeypatch):
    monkeypatch.setattr(A.D, "from_result", lambda r: r["unit"])
    z = tmp_path / "x.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("units/a.json", json.dumps({"unit": {"rq": "rq1", "condition": "DR", "seed": 2000}, "run": {}}))
        f.writestr("session.json", "{}")
    assert A.load_dr(z) == [{"rq": "rq1", "condition": "DR", "seed": 2000}]
    with zipfile.ZipFile(z, "a") as f:
        f.writestr("units/b.json", json.dumps({"unit": {"rq": "rq1", "condition": "C0", "seed": 2001}}))
    with pytest.raises(ValueError):
        A.load_dr(z)


T_EXPORT = Path("/home/claude/s35x/T")


@pytest.mark.skipif(not T_EXPORT.exists(), reason="the S3.5 test export is not on this machine")
def test_c0_descriptives_reproduce_the_paper_values():
    t = A.load_t(T_EXPORT, ("C0", "C2"))
    d = A.descriptive(t).set_index(["condition", "streams"])
    c0, c2 = d.loc[("C0", "all 14")], d.loc[("C2", "all 14")]
    assert (c0["solved"], c2["solved"]) == (60, 48)
    assert round(c0["failed_repeat_exposures"], 3) == 0.993 and round(c2["failed_repeat_exposures"], 3) == 0.815
    assert round(c0["api_calls_per_task"], 2) == 9.76 and round(c2["docs_calls_per_task"], 2) == 0.34
    assert np.isclose(c0["drift_errors_per_task"], 4.0107, atol=1e-3)


def _raw(cond, steps, **llm):
    base = {"model_digest": "m", "wheel_sha256": "w", "load_params": {"n_ctx": 8192}, "sampling": {"t": 0},
            "template_sha256": "t", "platform_fingerprint": "f", "prompt_sha256": "p", "code_commit": "c"}
    return {"unit": {"rq": "rq1", "condition": cond, "seed": 2000, "params": [["k", 5]]},
            "stamp": {"params": {"k": 5}, "spec_sha256": "s", "prompt_sha256": "p", "llm": {**base, **llm}},
            "steps": steps}


def _st(i, action="op", **kw):
    return {"task": 0, "step": i, "action": action, "arg_keys": ["a"], "status": 400,
            "llm": [{"kind": "action", "n_in": 100 + i, "n_out": 9}], **kw}


def test_stamp_check_flags_platform_and_parameter_differences():
    c0 = _raw("C0", [])
    assert A.stamp_check(_raw("DR", []), c0) == []
    assert A.stamp_check(_raw("DR", [], model_digest="other"), c0) == ["model_digest"]
    dr = _raw("DR", [])
    dr["unit"]["params"] = [["k", 3]]
    assert A.stamp_check(dr, c0) == ["params"]
    assert A.stamp_check(_raw("DR", [], code_commit="new"), c0) == []          # the commit may differ


def test_prefix_check_up_to_and_including_the_first_refresh():
    c0 = _raw("C0", [_st(0), _st(1), _st(2, action="finish")])
    ok = _raw("DR", [_st(0), _st(1, docs_refresh="op"), _st(2, action="other_after_refresh")])
    assert A.prefix_check(ok, c0)
    bad = _raw("DR", [_st(0, action="x"), _st(1, docs_refresh="op")])
    assert not A.prefix_check(bad, c0)
    no_refresh_same = _raw("DR", [_st(0), _st(1), _st(2, action="finish")])
    assert A.prefix_check(no_refresh_same, c0)
    no_refresh_short = _raw("DR", [_st(0), _st(1)])
    assert not A.prefix_check(no_refresh_short, c0)
    tokens = _raw("DR", [_st(0), {**_st(1, docs_refresh="op"), "llm": [{"kind": "action", "n_in": 1, "n_out": 9}]}])
    assert not A.prefix_check(tokens, c0)


def test_provenance_check(tmp_path, monkeypatch):
    monkeypatch.setattr(A, "REPO", tmp_path)
    (tmp_path / "d.md").write_text("design")
    import hashlib
    h = hashlib.sha256(b"design").hexdigest()
    units = [_raw("DR", [], code_commit="X")]
    good = A.provenance_check({"identity": {"ok": True, "commit": "X"}}, {"meta": {"sha256": {"d.md": h}}}, units)
    assert good == []
    assert A.provenance_check({"identity": {"ok": False, "commit": "X"}}, {"meta": {"sha256": {"d.md": h}}}, units)
    assert A.provenance_check({"identity": {"ok": True, "commit": "Y"}}, {"meta": {"sha256": {"d.md": h}}}, units)
    (tmp_path / "d.md").write_text("changed")
    assert A.provenance_check({"identity": {"ok": True, "commit": "X"}}, {"meta": {"sha256": {"d.md": h}}}, units)
    assert A.provenance_check({"identity": {"ok": True, "commit": "X"}}, {}, units)


@pytest.mark.skipif(not T_EXPORT.exists(), reason="the S3.5 test export is not on this machine")
def test_checks_stop_on_missing_streams_and_wrong_epoch(tmp_path):
    (tmp_path / "units").mkdir()
    for e in json.loads((T_EXPORT / "units.json").read_text()):
        u = e["unit"]
        if e.get("status") == "done" and u["rq"] == "rq1" and u["condition"] == "C0":
            r = json.loads((T_EXPORT / e["file"]).read_text())
            r["unit"] = {**u, "phase": "fu-DR", "condition": "DR"}
            r["stamp"]["llm"]["code_commit"] = "X"
            (tmp_path / "units" / f"{u['seed']}.json").write_text(json.dumps(r))
    (tmp_path / "session.json").write_text(json.dumps({"identity": {"ok": True, "commit": "X"}}))
    import hashlib
    sha = {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest()
           for f in ("docs/rq1_followup_design.md", "experiments/analyze_rq1_followup.py")}
    (tmp_path / "plan.json").write_text(json.dumps({"meta": {"sha256": sha}}))
    assert A.checks(T_EXPORT, tmp_path, A.load_dr(tmp_path)) == []      # C0 relabelled passes every check
    one = tmp_path / "units" / "2003.json"
    r = json.loads(one.read_text())
    r["stamp"]["llm"]["platform_epoch"] = 1
    one.write_text(json.dumps(r))
    assert any("epoch" in m for m in A.checks(T_EXPORT, tmp_path, A.load_dr(tmp_path)))
    one.unlink()
    assert "expected" in A.checks(T_EXPORT, tmp_path, A.load_dr(tmp_path))[0]
