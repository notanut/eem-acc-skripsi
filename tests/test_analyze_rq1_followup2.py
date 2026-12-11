"""experiments/analyze_rq1_followup2.py (RQ1 follow-up 2 arm DRC): tests, checks, loading."""
import copy
import hashlib
import json
import sys
import zipfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "experiments"))

import analyze_rq1_followup2 as A  # noqa: E402
from eem_acc.stage3.agent.backend import BagOfWordsEmbedder, StubTokenizer  # noqa: E402
from eem_acc.stage3.agent.loop import run_rq1_unit  # noqa: E402
from eem_acc.stage3.agent.scripted import ScriptedBackend  # noqa: E402
from eem_acc.stage3.analysis.data import UnitData  # noqa: E402
from eem_acc.stage3.apisuite import sample_stream  # noqa: E402

TOK = StubTokenizer()


def _u(cond, seed, solved, n=20):
    tasks = [{"pos": i, "task": i, "success": i < solved} for i in range(n)]
    return UnitData(rq="rq1", kind="rq1", seed=seed, condition=cond, window=None, tag="", tasks=tasks)


def test_dr_analysis_script_is_unchanged():
    """The DR analysis is pinned in the DR plan; this script imports it and never changes it."""
    import subprocess
    r = subprocess.run(["git", "diff", "--quiet", "cedd1cf", "--", "experiments/analyze_rq1_followup.py"], cwd=REPO)
    if r.returncode not in (0, 1):
        pytest.skip("commit cedd1cf is not in this checkout")
    assert r.returncode == 0


def test_h_drc1_one_sided_and_descriptive_comparisons():
    drc = {s: _u("DRC", s, 5) for s in A.SEEDS}
    c0 = {s: _u("C0", s, 4 if s % 2 else 5) for s in A.SEEDS}
    dr = {s: _u("DR", s, 7) for s in A.SEEDS}
    c2 = {s: _u("C2", s, 3) for s in A.SEEDS}
    t = A.tests(drc, c0, dr, c2).set_index("comparison")
    h = t.loc["H-DRC1: DRC > C0"]
    assert h["confirmatory"] and h["untied"] == 7 and h["smallest_attainable_p"] == pytest.approx(2 ** -7)
    assert h["p"] == pytest.approx(2 ** -7) and h["supported"]
    d = t.loc["DRC - DR (descriptive)"]
    assert not d["confirmatory"] and d["supported"] is None and d["sided"] == "two"
    assert d["mean_diff_tasks_per_stream"] == pytest.approx(-2.0)


def test_h_drc1_cannot_be_supported_with_five_untied_streams():
    drc = {s: _u("DRC", s, 5 if s < 2005 else 4) for s in A.SEEDS}
    c0 = {s: _u("C0", s, 4) for s in A.SEEDS}
    t = A.tests(drc, c0, c0, c0).set_index("comparison").loc["H-DRC1: DRC > C0"]
    assert t["untied"] == 5 and t["p"] == pytest.approx(2 ** -5) and not t["supported"]


def test_tests_refuse_missing_streams():
    drc = {s: _u("DRC", s, 6) for s in A.SEEDS[:-1]}
    c = {s: _u("C0", s, 4) for s in A.SEEDS}
    with pytest.raises(ValueError):
        A.tests(drc, c, c, c)


def test_lost_share():
    drc = {s: _u("DRC", s, 5) for s in A.SEEDS}
    c0 = {s: _u("C0", s, 4) for s in A.SEEDS}
    dr = {s: _u("DR", s, 8) for s in A.SEEDS}
    out = A.lost_share(drc, c0, dr)
    assert (out["solved_DRC"], out["solved_C0"], out["solved_DR"]) == (70, 56, 112)
    assert out["share_of_dr_lead_lost"] == pytest.approx(42 / 56)


def test_budget_table_reads_the_step_budget_csv():
    drc = {s: _u("DRC", s, 5) for s in A.SEEDS}
    b = A.budget_table(drc)
    assert list(b.seed) == list(A.SEEDS) and b.dr_budget_only_counterfactual.sum() == 69
    assert (b.drc_solved == 5).all()


def test_load_reads_zip_and_rejects_other_conditions(tmp_path, monkeypatch):
    monkeypatch.setattr(A.D, "from_result", lambda r: r["unit"])
    z = tmp_path / "x.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("units/a.json", json.dumps({"unit": {"rq": "rq1", "condition": "DRC", "seed": 2000}, "run": {}}))
    assert A.load(z, "DRC") == [{"rq": "rq1", "condition": "DRC", "seed": 2000}]
    with pytest.raises(ValueError):
        A.load(z, "DR")


# ------------------------------------------------------------------------------- checks on scripted DRC/C0 units
@pytest.fixture(scope="module")
def scripted():
    spec = sample_stream(1000, "dev")
    drc = run_rq1_unit(spec, "DRC", ScriptedBackend(TOK, "docs"), BagOfWordsEmbedder(), TOK, n_tasks=6)
    c0 = run_rq1_unit(spec, "C0", ScriptedBackend(TOK, "docs"), BagOfWordsEmbedder(), TOK, n_tasks=6)
    assert any("forced_lookup" in s for s in drc["steps"])
    return spec, drc, c0


def test_mechanism_check_passes_on_a_real_drc_unit(scripted):
    spec, drc, _ = scripted
    assert A.mechanism_check({**drc, "spec": spec}) == []


def test_mechanism_check_catches_tampering(scripted):
    spec, drc, _ = scripted
    i = next(i for i, s in enumerate(drc["steps"]) if "forced_lookup" in s)
    # a forced lookup removed (its trigger then has no lookup and the history count is off)
    r = copy.deepcopy(drc)
    del r["steps"][i]["forced_lookup"]
    assert A.mechanism_check({**r, "spec": spec})
    # the trigger marker removed
    r = copy.deepcopy(drc)
    del r["steps"][i - 1]["lookup_due"]
    assert A.mechanism_check({**r, "spec": spec})
    # the history shows other text
    r = copy.deepcopy(drc)
    ti = r["steps"][i]["task"]
    k = [t["task"] for t in r["tasks"]].index(ti)
    r["trajectories"][k] = [(a, o + " x") if a.startswith('{"thought": "[automatic] ') else (a, o)
                            for a, o in r["trajectories"][k]]
    assert A.mechanism_check({**r, "spec": spec})
    # an LLM call on the forced step
    r = copy.deepcopy(drc)
    r["steps"][i]["llm"] = [{"kind": "action", "n_in": 1, "n_out": 1}]
    assert A.mechanism_check({**r, "spec": spec})


def test_prefix_check_on_scripted_units(scripted):
    _, drc, c0 = scripted
    assert A.prefix_check(drc, c0)
    r = copy.deepcopy(drc)
    r["steps"][0]["status"] = 999
    assert not A.prefix_check(r, c0)


def test_provenance_check(tmp_path):
    sha = {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest()
           for f in ("docs/rq1_followup2_design.md", "experiments/analyze_rq1_followup2.py",
                     "docs/evidence/rq1_followup_2026-12-11/step_budget.csv")}
    ok_ = {"ok": True, "commit": "abc"}
    ident = {**{f"s35-T-b01-rq1-s{s}-C0-p1": ok_ for s in A.SEEDS}, **{f"fu-DR-rq1-s{s}-DR-p1": ok_ for s in A.SEEDS}}
    raw = [{"stamp": {"llm": {"code_commit": "abc"}}}]
    ok = A.provenance_check({"identity": ident, "identity_commit": "abc"}, {"meta": {"sha256": sha}}, raw)
    assert ok == []
    bad_ident = dict(ident, **{"fu-DR-rq1-s2000-DR-p1": {"ok": False, "commit": "abc"}})
    assert A.provenance_check({"identity": bad_ident, "identity_commit": "abc"}, {"meta": {"sha256": sha}}, raw)
    stale = dict(ident, **{"fu-DR-rq1-s2000-DR-p1": {"ok": True, "commit": "old"}})       # checked at another commit
    assert A.provenance_check({"identity": stale, "identity_commit": "abc"}, {"meta": {"sha256": sha}}, raw)
    missing = {k: v for k, v in ident.items() if "s2013-C0" not in k}
    assert A.provenance_check({"identity": missing, "identity_commit": "abc"}, {"meta": {"sha256": sha}}, raw)
    assert A.provenance_check({"identity": ident, "identity_commit": "xyz"}, {"meta": {"sha256": sha}}, raw)
    assert A.provenance_check({"identity": ident, "identity_commit": "abc"},
                              {"meta": {"sha256": dict(sha, **{"docs/rq1_followup2_design.md": "0"})}}, raw)


# ------------------------------------------------------------------ edge cases of the mechanism check (code review)
def _one(replies):
    from test_rq1_followup_dr import ListBackend
    spec = sample_stream(1000, "dev")
    return spec, run_rq1_unit(spec, "DRC", ListBackend(replies), BagOfWordsEmbedder(), TOK, n_tasks=1)


def _cases():
    from test_rq1_followup_dr import _drifted, env_json
    from eem_acc.stage3.agent.loop import LOOKUP_THOUGHT
    from eem_acc.stage3.apisuite import min_calls
    from eem_acc.stage3.apisuite.oracle import MAX_STEPS_EXTRA
    spec = sample_stream(1000, "dev")
    op, fin = _drifted(spec), env_json("finish", {"summary": "x"})
    n = min_calls(spec["tasks"][0]) + MAX_STEPS_EXTRA
    copy = lambda action, args: json.dumps({"thought": LOOKUP_THOUGHT, "action": action, "args": args})
    return {
        "last-step trigger": ([env_json("no_such_op", {"i": i}) for i in range(n - 1)] + [env_json(op, {"x": 1})], 1),
        "lookup uses the last step": ([env_json("no_such_op", {"i": i}) for i in range(n - 2)]
                                      + [env_json(op, {"x": 1})], 0),
        "repeat failure": ([env_json(op, {"x": 1}), env_json(op, {"x": 2}), fin], 0),
        "agent lookup first": ([env_json("get_api_docs", {"operation": op}), env_json(op, {"x": 1}), fin], 0),
        "format errors after the lookup": ([env_json(op, {"x": 1}), "garbage", "garbage", fin], 0),
        "agent copies the thought on a lookup": ([env_json(op, {"x": 1}), copy("get_api_docs", {"operation": op}), fin], 0),
        "agent copies the thought on an operation": ([env_json(op, {"x": 1}), copy(op, {"x": 2}), fin], 0),
    }


@pytest.mark.parametrize("name", list(_cases()))
def test_mechanism_check_edge_cases_pass(name):
    replies, n_unserved = _cases()[name]
    spec, u = _one(replies)
    assert A.mechanism_check({**u, "spec": spec}) == []
    assert A.unserved(UnitData(rq="rq1", kind="rq1", seed=1000, condition="DRC", window=None, tag="", tasks=[],
                               raw=u)) == n_unserved


def test_mechanism_check_on_a_copied_thought_counts_agent_lookups_apart():
    replies, _ = _cases()["agent copies the thought on a lookup"]
    spec, u = _one(replies)
    ud = UnitData(rq="rq1", kind="rq1", seed=1000, condition="DRC", window=None, tag="", tasks=[], raw=u)
    assert A.forced(ud) == 1 and A.agent_lookups(ud) == 1


def test_main_end_to_end_on_scripted_exports(tmp_path, monkeypatch, capsys):
    """Fake T / DR / DRC exports from scripted 20-task units on the 14 seeds: checks pass and all CSVs are written."""
    sys.path.insert(0, str(REPO / "tools"))
    import make_nb08 as NB8
    from eem_acc.stage3.agent.loop import LoopConfig
    from eem_acc.stage3.llm import runner as R
    tdir = tmp_path / "T"
    tdir.mkdir()
    entries, zdrc, zdr = [], {}, {}
    commit = "abc"
    for seed in A.SEEDS:
        for cond, phase in (("C0", "s35-T-b01"), ("C2", "s35-T-b01"), ("DR", "fu-DR"), ("DRC", "fu2-DRC")):
            u = R.Unit(phase, "rq1", "test", "rq1", seed, cond, params=NB8.T_PARAMS)
            r = run_rq1_unit(u.spec(), cond, ScriptedBackend(TOK, "docs"), BagOfWordsEmbedder(), TOK,
                             LoopConfig(**dict(u.params)), n_tasks=4)
            r["stamp"]["llm"] = {"platform_epoch": 0, "code_commit": commit}
            r["unit"] = {**u.to_json(), "n_tasks": 4}
            txt = json.dumps(r, default=str)
            if cond in ("C0", "C2"):
                (tdir / f"{u.unit_id}.json").write_text(txt)
                entries.append({"unit": r["unit"], "status": "done", "file": f"{u.unit_id}.json"})
            else:
                (zdr if cond == "DR" else zdrc)[u.unit_id] = txt
    (tdir / "units.json").write_text(json.dumps(entries))
    sha = {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in NB8.PROVENANCE}
    dr_sha = {"experiments/analyze_rq1_followup.py":
              hashlib.sha256((REPO / "experiments/analyze_rq1_followup.py").read_bytes()).hexdigest()}
    ident = {k: {"ok": True, "commit": commit} for k in
             [f"s35-T-b01-rq1-s{s}-C0-p1" for s in A.SEEDS] + [f"fu-DR-rq1-s{s}-DR-p1" for s in A.SEEDS]}
    for name, d, plan, sess in (("dr.zip", zdr, dr_sha, {}),
                                ("drc.zip", zdrc, sha, {"identity": ident, "identity_commit": commit})):
        with zipfile.ZipFile(tmp_path / name, "w") as z:
            for k, v in d.items():
                z.writestr(f"units/{k}.json", v)
            z.writestr("plan.json", json.dumps({"meta": {"sha256": plan}}))
            z.writestr("session.json", json.dumps(sess))
    out = tmp_path / "out"
    monkeypatch.setattr(sys, "argv", ["x", "--t", str(tdir), "--dr", str(tmp_path / "dr.zip"),
                                      "--drc", str(tmp_path / "drc.zip"), "--out", str(out)])
    assert A.main() == 0, capsys.readouterr().out
    for f in ("drc_tests.csv", "drc_descriptive.csv", "drc_lead_lost.csv", "drc_budget_counterfactual.csv"):
        assert (out / f).exists()
    import pandas as pd
    d = pd.read_csv(out / "drc_descriptive.csv").set_index(["condition", "streams"])
    assert d.loc[("DRC", "all 14"), "forced_lookups_per_task"] > 0
    assert d.loc[("DR", "all 14"), "forced_lookups_per_task"] == 0
    assert d.loc[("DRC", "all 14"), "refreshes_per_task"] == 0
    # a tampered DRC unit stops the analysis
    with zipfile.ZipFile(tmp_path / "drc.zip") as z, zipfile.ZipFile(tmp_path / "bad.zip", "w") as w:
        for n in z.namelist():
            data = z.read(n)
            if n.startswith("units/") and "s2003" in n:
                r = json.loads(data)
                i = next(i for i, s in enumerate(r["steps"]) if "forced_lookup" in s)
                r["steps"][i]["llm"] = [{"kind": "action", "n_in": 1, "n_out": 1}]
                data = json.dumps(r).encode()
            w.writestr(n, data)
    monkeypatch.setattr(sys, "argv", ["x", "--t", str(tdir), "--dr", str(tmp_path / "dr.zip"),
                                      "--drc", str(tmp_path / "bad.zip"), "--out", str(out)])
    assert A.main() == 2
