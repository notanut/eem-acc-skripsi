"""S3.4 automatic chain (docs/s34_spec.md r2): rules, gate, freeze, chain end to end on a scripted fake."""
import dataclasses
import json
import os
from pathlib import Path

import pytest

from eem_acc.stage3 import s34 as S
from eem_acc.stage3.llm import runner as R
from eem_acc.stage3.llm.t4 import Sections


# ------------------------------------------------------------------------------------------------ helpers
def m(seed=1000, cond="C0", tag="", n=20, solved=10, api=5, tok=1000, first=100, fb=0, actions=None, trunc=0,
      cost=200.0, unfinished=0, rq="rq1", status="done", window=None):
    tasks = [{"pos": i, "success": i < solved, "api_calls": api, "tok_in": tok, "unfinished": i < unfinished}
             for i in range(n)]
    return {"unit_id": f"u-{seed}-{cond}-{tag}-{window}", "rq": rq, "condition": cond, "window": window, "tag": tag,
            "seed": seed, "tasks": tasks, "first_actions": first, "fallbacks": fb,
            "action_replies": actions if actions is not None else first + fb, "truncated_actions": trunc,
            "reflections": 10, "reflections_at_cap": 0, "format_errors": 0, "overflows": 0, "llm_calls": 150,
            "cost_seconds": cost, "status": status}


# ------------------------------------------------------------------------------------------------- rules
def test_choose_wording_ties():
    ms = [m(s, "C0", w, solved=k) for s in (1000, 1001) for w, k in (("W1", 8), ("W2", 10), ("W3", 9))]
    assert S.choose_wording(ms)["wording"] == "W2"
    tie = [m(s, "C0", w, solved=10, api=a) for s in (1000, 1001) for w, a in (("W1", 6), ("W2", 5), ("W3", 5))]
    d = S.choose_wording(tie)
    assert d["wording"] == "W2" and d["decided_by"] == "default"          # W2 = W3 on API calls; W1 not tied
    tie2 = [m(s, "C0", w, solved=10, api=5) for s in (1000, 1001) for w in ("W1", "W2", "W3")]
    assert S.choose_wording(tie2)["wording"] == "W1"
    none = [m(s, "C0", w, solved=0) for s in (1000, 1001) for w in ("W1", "W2", "W3")]
    assert S.choose_wording(none) == {"wording": "W1", "solved": {"W1": 0, "W2": 0, "W3": 0}, "decided_by": "default"}
    by_api = [m(s, "C0", w, solved=10, api=a) for s in (1000, 1001) for w, a in (("W1", 6), ("W2", 4), ("W3", 5))]
    assert S.choose_wording(by_api) == {"wording": "W2", "solved": {"W1": 20, "W2": 20, "W3": 20},
                                        "decided_by": "api_calls"}


@pytest.mark.parametrize("fb0,fb2,tr0,tr2,g,c", [
    (5, 5, 0, 0, False, False),          # 5.0% pooled: not above
    (6, 5, 0, 0, True, False),           # 5.5% pooled
    (0, 3, 0, 0, False, False),          # 3 pp exactly: not above
    (12, 7, 0, 0, False, False),         # C0 12/300 = 4%, C2 7/100 = 7%: 3 pp exactly, pooled 4.75% (floats say
                                         # 0.07 - 0.04 > 0.03; exact arithmetic says not above, review M1)
    (0, 4, 0, 0, True, False),           # 4 pp
    (0, 0, 1, 0, False, False),          # 1% truncation exactly: not above
    (0, 0, 0, 2, False, True)])
def test_switch_boundaries(fb0, fb2, tr0, tr2, g, c):
    n0 = 300 if (fb0, fb2) == (12, 7) else 100
    sw = S.switch_check([m(first=n0, fb=fb0, actions=100, trunc=tr0)], [m(cond="C2", first=100, fb=fb2, actions=100,
                                                                           trunc=tr2)])
    if (fb0, fb2) == (12, 7):
        assert 7 / 100 - 12 / 300 > 0.03                          # the float trap this case guards against
    assert (sw["grammar_always"], sw["cap640"]) == (g, c)


@pytest.mark.parametrize("solved,verdict", [(19, "hard"), (20, "ok"), (80, "ok"), (81, "easy")])
def test_acceptance_boundaries(solved, verdict):
    ms = [m(1002 + i, solved=min(20, max(0, solved - 20 * i))) for i in range(5)]
    assert S.acceptance(ms)["verdict"] == verdict


def test_ladder_steps_and_bounds():
    nat = 0.225806
    s1, nxt, sk = S.ladder_step(S.Settings(), "hard", 0, nat)
    assert s1.long_share == round(nat - 0.1, 6) and nxt == 1 and sk == []
    s2, nxt, _ = S.ladder_step(s1, "hard", 1, nat)
    assert s2.n_distractors == 1 and nxt == 2
    s3, nxt, _ = S.ladder_step(s2, "hard", 2, nat)
    assert s3.n_distractors == 0 and nxt == 3
    assert S.ladder_step(s3, "hard", 3, nat)[0] is None
    edge, nxt, sk = S.ladder_step(S.Settings(long_share=0.05), "hard", 0, nat)     # 0.05 - 0.1 < 0: skipped
    assert sk == [0] and edge.n_distractors == 1 and edge.long_share == 0.05 and nxt == 2
    e1, _, _ = S.ladder_step(S.Settings(), "easy", 0, nat)
    assert e1.long_share == round(nat + 0.1, 6)


def test_select_config_rule():
    def sweep(spec):        # cfg -> (solved per stream, api, tok)
        return [m(1007 + i, "C2", c, solved=s, api=a, tok=t) for c, (s, a, t) in spec.items() for i in range(4)]
    d = S.select_config(sweep({"cfg1": (12, 5, 1000), "cfg2": (10, 5, 1000), "cfg3": (15, 6, 1000)}), 4)
    assert d["config"] == "cfg3" and d["decided_by"] == "success"        # cfg1 is 12 tasks behind (> 4)
    d = S.select_config(sweep({"cfg1": (15, 5, 1000), "cfg3": (14, 4, 1000), "cfg5": (12, 3, 900)}), 4)
    assert d["config"] == "cfg3" and d["decided_by"] == "api_calls"     # cfg5 12 behind; cfg3 within 4 and cheaper
    d = S.select_config(sweep({"cfg1": (15, 5, 1000), "cfg3": (15, 5, 900)}), 4)
    assert d["config"] == "cfg3" and d["decided_by"] == "prompt_tokens"
    d = S.select_config(sweep({"cfg2": (15, 5, 1000), "cfg6": (15, 5, 1000)}), 4)
    assert d["config"] == "cfg2" and d["decided_by"] == "default"
    d = S.select_config(sweep({"cfg4": (15, 5, 1000), "cfg3": (15, 5, 1000)}), 4)
    assert d["config"] == "cfg3"                                          # smaller k first
    d = S.select_config(sweep({"cfg5": (15, 5, 1000), "cfg4": (15, 5, 1000)}), 4)
    assert d["config"] == "cfg5"                                          # same k: theta closest to 0.65
    d = S.select_config(sweep({"cfg1": (15, 5, 1000), "cfg3": (15, 5, 1000)}), 4)
    assert d["config"] == "cfg1"                                          # 0.5 and 0.8 equally close: lower index


def test_wiring_check():
    ok = [m(5001, "C2", rq="rq3", window="acc"), m(5001, "C0", rq="rq3", window="none")]
    assert S.wiring_check(ok, True, 0)["ok"]
    assert not S.wiring_check([m(5001, "C2", rq="rq3", unfinished=1), ok[1]], True, 0)["ok"]
    w = S.wiring_check(ok, False, 0)
    assert not w["ok"] and not w["sane"]
    assert not S.wiring_check(ok, True, 2)["sane"]


# --------------------------------------------------------------------------------------------------- gate
COSTS = S.Costs(c0=40.0, c2=80.0, rq3=90.0, an=96.0, setup_s=600.0, gap_s=10.0, unit_hours_per_session=3.0)


def test_gate_fits_without_cuts():
    g = S.budget_gate(1.0, dataclasses.replace(COSTS, c0=10, c2=20, rq3=20, an=24), selection_done=False)
    assert g["fits"] and g["cuts"] == [] and g["n_tasks"] == 20


def test_gate_cuts_in_order_skips_no_saving_and_reduces_tasks():
    full = S.projection(COSTS, S.workload(20, frozenset(), 24, True, 4))["total"]     # no cuts
    g = S.budget_gate(60.0 - full + 0.01, COSTS)                         # just over: the first saving cut suffices
    assert g["cuts"] == [0] and g["fits"]
    g = S.budget_gate(40.0, COSTS, selection_done=True, d60_reserve=False)   # cut 11 saves nothing once F is done
    assert 11 in g["skipped_cuts"] and 11 not in g["cuts"] and list(range(11)) == g["cuts"]
    hard = S.budget_gate(40.0, COSTS)
    assert hard["cuts"] == list(range(12)) and hard["n_tasks"] in (19, 18, 17, 16)
    over = S.budget_gate(58.0, COSTS)
    assert not over["fits"] and over["n_tasks"] == 16 and "D57" in over["pause"]
    only17 = S.budget_gate(40.0, COSTS, exposure_ok=lambda n: n != 19 and n != 18)
    assert only17["n_tasks"] in (17, 16)


def test_gate_keeps_earlier_cuts_and_task_count():
    g = S.budget_gate(0.0, COSTS, cuts=(0, 1), n_tasks=18, selection_done=True, d60_reserve=False)
    assert {0, 1} <= set(g["cuts"]) and g["n_tasks"] <= 18


def test_workload_cut_effects():
    w = {name: (u, t) for name, u, t, _ in S.workload(20, frozenset({0, 2, 7, 10}), 24, True, 4)}
    assert "rq3_private" not in w and "A1" not in w and "F" not in w
    assert w["R"] == (3, 15) and w["C2-OU"] == (5, 20) and w["rq1_C2"] == (14, 20)
    assert w["d60_c0"] == (5, 20) and w["selection"] == (24, 20)


def test_prefix_exposure_ok_on_planned_streams():
    for n in (19, 18, 17, 16):
        assert S.prefix_exposure_ok(n, S.Settings())


# ---------------------------------------------------------------------------------------------- the chain
class Fake:
    """Scripted platform: metrics are a pure function of the unit (its params and stream knobs)."""

    def __init__(self, root, c0=lambda s: 10, fallback=lambda s, u: 0, trunc=lambda s, u: 0, unfinished=0,
                 cfg_solved=None, crash_at=None, used=1.0, c2_cost=80.0, cfg_cost=None):
        self.root, self.c0, self.fallback, self.trunc = Path(root), c0, fallback, trunc
        self.unfinished, self.cfg_solved = unfinished, cfg_solved or {}
        self.crash_at, self.calls, self.phases, self.used, self.c2_cost = crash_at, 0, [], used, c2_cost
        self.cfg_cost, self.retries, self.fail, self.heal_on_retry = cfg_cost or {}, [], set(), True
        self.statuses = None                               # (phase, unit, retry) -> None | "failed" | "not_done"
        self.loads = []

    def settings_of(self, u):
        p, st = dict(u.params), dict(u.stream)
        return S.Settings(wording=p.get("docs_wording", "W1"), grammar_always=p.get("grammar_always", False),
                          action_max_tokens=p.get("action_max_tokens", 320),
                          n_distractors=st.get("n_distractors", 2), long_share=st.get("long_share"))

    def metric(self, u):
        s = self.settings_of(u)
        if u.rq == "rq3":
            return m(u.seed, u.condition, rq="rq3", window=u.window, unfinished=self.unfinished, cost=1800)
        if u.condition == "C0":
            solved = self.c0(s) + (1 if u.tag == "W2" else 0)
        else:
            solved = self.cfg_solved.get(u.tag, 12)
        return m(u.seed, u.condition, u.tag, n=u.n_tasks, solved=min(u.n_tasks, solved), first=100,
                 fb=self.fallback(s, u), trunc=self.trunc(s, u), cost=40.0 * u.n_tasks if u.condition == "C0"
                 else self.cfg_cost.get(u.tag, self.c2_cost) * u.n_tasks / 20)

    def run_units(self, phase, units, meta, retry=False, load_only=False):
        if load_only:                                      # nothing runs: the stored results only
            self.loads.append(phase)
        else:
            self.calls += 1
        if self.crash_at and self.calls == self.crash_at:
            raise KeyboardInterrupt("runtime lost")
        if not (self.root / "plans" / f"{phase}.json").exists():          # as the notebook: a plan is written once
            R.write_plan(self.root, phase, units, 1, frozen_commit="c" * 40, meta=meta)
        else:
            assert [u["unit_id"] if "unit_id" in u else R.Unit.from_json(u).unit_id
                    for u in R.read_plan(self.root, phase)["units"]] == [u.unit_id for u in units]
        self.phases.append(phase)
        if retry:
            self.retries.append(phase)
            if self.heal_on_retry:
                self.fail = {k for k in self.fail if k[0] != phase}
        out = []
        for u in units:
            mt = dict(self.metric(u), unit_id=u.unit_id)
            st = self.statuses(phase, u, retry) if self.statuses else None
            if st:
                out.append({"unit": u.to_json(), "m": dict(mt, status=st), "status": st})
            elif (phase, u.condition) in self.fail:        # a transient failure: no result
                out.append({"unit": u.to_json(), "m": dict(mt, status="failed"), "status": "failed"})
            else:
                out.append({"unit": u.to_json(), "m": mt})
        return out

    def chain(self, runtime="rt1", commit="c" * 40, repin=False, checks=None, adopt=None, freeze_extra=None):
        sec = Sections(self.root / "chain.json", stamp={"commit": commit, "nb_version": "v" + commit[:1]}, repin=repin)
        return S.Chain(sec, self.root, self.run_units, lambda r: r["m"], checks or (lambda rs: (True, 0)),
                       lambda: self.used, lambda: {"setup_s": 300.0, "gap_s": 10.0, "unit_hours_per_session": 3.0},
                       freeze_extra=freeze_extra or (lambda s: {"template_set_sha256": S.template_set_sha()}),
                       exposure_ok=lambda n, s: True, log=lambda msg: None, runtime=runtime, adopt=adopt)


def steps(f):
    return [(e["step"], e.get("round")) for e in json.loads((f.root / "chain.json").read_text())["log"]]


def test_chain_happy_path(tmp_path):
    f = Fake(tmp_path, cfg_solved={"cfg5": 16})
    assert f.chain().run() == "done"
    assert [s for s, _ in steps(f)] == ["A", "B", "C", "D", "E", "F", "D", "G"]
    data = json.loads((tmp_path / "chain.json").read_text())
    assert data["selection"]["config"] == "cfg5" and data["log"][0]["decision"]["wording"] == "W2"
    freeze = json.loads((tmp_path / "s34" / "freeze.json").read_text())
    assert freeze["settings"]["wording"] == "W2" and freeze["commit"] == "c" * 40
    assert R.read_plan(tmp_path, "s34-F-r1")["meta"] == {"freeze_sha": data["freeze_sha"]}   # review M6
    f_units = [R.Unit.from_json(u) for u in R.read_plan(tmp_path, "s34-F-r1")["units"]]
    assert len(f_units) == 24 and all(dict(u.params)["docs_wording"] == "W2" for u in f_units)
    gates = [e["decision"] for e in data["log"] if e["step"] == "D"]          # derived from the log (review L2)
    assert len(gates) == 2 and gates[-1]["fits"] and "gates" not in data


def test_switch_fires_reruns_wording_and_pilot_with_c2(tmp_path):
    f = Fake(tmp_path, fallback=lambda s, u: 0 if s.grammar_always else 10)
    f.chain().run()
    st = steps(f)
    assert st[:5] == [("A", 1), ("B", 1), ("A", 2), ("B", 2), ("C", 1)]
    b2 = [R.Unit.from_json(u) for u in R.read_plan(tmp_path, "s34-B-r2")["units"]]
    assert {u.condition for u in b2} == {"C0", "C2"} and all(dict(u.params)["grammar_always"] for u in b2)
    log = json.loads((tmp_path / "chain.json").read_text())["log"]
    assert "acceptance" not in log[1]["decision"] and log[3]["decision"]["acceptance"]["verdict"] == "ok"


def test_second_switch_after_a_ladder_step_is_still_checked(tmp_path):            # review H1
    f = Fake(tmp_path, c0=lambda s: 2 if s.long_share is None else 10,
             trunc=lambda s, u: 3 if (s.long_share is not None and s.action_max_tokens == 320) else 0)
    f.chain().run()
    log = json.loads((tmp_path / "chain.json").read_text())["log"]
    bs = [e for e in log if e["step"] == "B"]
    assert bs[0]["decision"].get("ladder") and bs[1]["decision"]["fired"] == ["cap640"]
    assert bs[2]["decision"]["acceptance"]["verdict"] == "ok"
    freeze = json.loads((tmp_path / "s34" / "freeze.json").read_text())
    assert freeze["switches"]["action_max_tokens"] == 640 and freeze["knobs"]["long_share"] is not None


def test_ladder_exhausted_pauses(tmp_path):
    f = Fake(tmp_path, c0=lambda s: 1)
    with pytest.raises(S.ChainPause, match="after 3 ladder steps"):
        f.chain().run()
    with pytest.raises(S.ChainPause):                    # a later session stays paused
        f.chain().run()
    assert [s for s, _ in steps(f)] == ["A", "B"] * 4


def test_ladder_overshoot_pauses(tmp_path):
    f = Fake(tmp_path, c0=lambda s: 1 if s.long_share is None else 19)
    with pytest.raises(S.ChainPause, match="overshot"):
        f.chain().run()


def test_rq3_unfinished_pauses(tmp_path):
    f = Fake(tmp_path, unfinished=1)
    with pytest.raises(S.ChainPause, match="unfinished at T_max"):
        f.chain().run()


def test_d60_round_and_reported_acceptance(tmp_path):
    f = Fake(tmp_path, cfg_solved={"cfg2": 15},
             fallback=lambda s, u: 0 if (s.grammar_always or u.phase.startswith("s34-B") or u.condition == "C0")
             else 12)
    assert f.chain().run() == "done"
    st = [s for s, _ in steps(f)]
    assert st == ["A", "B", "C", "D", "E", "F", "H", "D", "G"]
    data = json.loads((tmp_path / "chain.json").read_text())
    d60 = [e["decision"] for e in data["log"] if e["step"] == "H"]
    assert d60[0]["acceptance"]["verdict"] == "ok" and not d60[0]["fired"]
    h = [R.Unit.from_json(u) for u in R.read_plan(tmp_path, "s34-H-r1")["units"]]
    assert {(u.rq, u.condition, u.tag) for u in h} == {("rq1", "C2", "cfg2"), ("rq1", "C0", ""), ("rq3", "C2", ""),
                                                      ("rq3", "C0", "")}
    assert all(dict(u.params).get("grammar_always") for u in h)
    freeze = json.loads((tmp_path / "s34" / "freeze.json").read_text())
    assert freeze["switches"]["grammar_always"] is False                  # the freeze is immutable (review H2)


def test_resume_after_lost_runtime_gives_the_same_chain(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    fa = Fake(a, fallback=lambda s, u: 0 if s.grammar_always else 10)
    fa.chain().run()
    fb = Fake(b, fallback=lambda s, u: 0 if s.grammar_always else 10, crash_at=4)
    with pytest.raises(KeyboardInterrupt):
        fb.chain().run()
    fb.crash_at = None
    assert fb.chain().run() == "done"
    la = json.loads((a / "chain.json").read_text())["log"]
    lb = json.loads((b / "chain.json").read_text())["log"]
    assert [(e["step"], e.get("decision")) for e in la] == [(e["step"], e.get("decision")) for e in lb]


def test_recomputed_decision_that_differs_halts(tmp_path):
    f = Fake(tmp_path, crash_at=3)
    with pytest.raises(KeyboardInterrupt):
        f.chain().run()                                  # A and B recorded, C interrupted
    f.crash_at, f.c0 = None, (lambda s: 11)              # stored results "change"
    with pytest.raises(S.ChainHalt, match="differs"):
        f.chain().run()


def test_failed_unit_retries_once_then_pauses_for_a_code_fix(tmp_path):        # second opinion M3
    f = Fake(tmp_path)
    f.heal_on_retry = False
    f.fail = {("s34-B-r1", "C2")}
    with pytest.raises(S.ChainRetry, match="retries them once"):
        f.chain().run()
    with pytest.raises(S.ChainRetry, match="fresh runtime"):      # the same runtime may not retry
        f.chain().run()
    with pytest.raises(S.ChainPause, match="after a retry"):
        f.chain(runtime="rt2").run()
    assert f.retries == ["s34-B-r1"]
    log = json.loads((tmp_path / "chain.json").read_text())["log"]
    assert log[-1]["step"] == "X" and log[-1]["before"] == "B" and log[-1]["failed"] and log[-1]["phase"] == "s34-B-r1"


def test_budget_pause_and_cuts_in_chain(tmp_path):
    f = Fake(tmp_path, used=59.5)
    with pytest.raises(S.ChainPause, match="D57"):
        f.chain().run()
    g = [e["decision"] for e in json.loads((tmp_path / "chain.json").read_text())["log"] if e["step"] == "D"][0]
    assert g["cuts"] == list(range(12)) and g["n_tasks"] == 16


def test_write_once(tmp_path):
    p = tmp_path / "x.json"
    sha = S.write_once(p, {"a": 1})
    assert S.write_once(p, {"a": 1}) == sha
    with pytest.raises(S.ChainHalt, match="immutable"):
        S.write_once(p, {"a": 2})


# ------------------------------------------------------------------------------------------- units, knobs
def test_unit_stream_knobs_in_identity_and_spec():
    plain = R.Unit("s34-B-r1", "rq1", "dev", "rq1", 1002, "C0")
    assert "stream" not in plain.to_json() and plain.unit_id == "s34-B-r1-rq1-s1002-C0"
    k = dataclasses.replace(plain, stream=(("n_distractors", 1),))
    assert k.unit_id.startswith("s34-B-r1-rq1-s1002-C0-x") and R.Unit.from_json(k.to_json()) == k
    assert k.spec()["n_distractors"] == 1 and plain.spec()["n_distractors"] == 2
    r3 = R.Unit("s34-C-r1", "rq3", "dev", "rq3", 5001, "C2", "acc", stream=(("long_share", 0.3),))
    assert r3.spec()["long_share"] == 0.3 and r3.spec()["kind"] == "rq3"


def test_audit_uses_the_units_knobs():
    from eem_acc.stage3.llm.audit import audit_result
    u = R.Unit("s34-B-r1", "rq1", "dev", "rq1", 1002, "C2", stream=(("n_distractors", 0),))
    assert audit_result({"unit": u.to_json(), "final_notes": [], "tasks": [], "trajectories": []}) == []


def test_ledger_profile(tmp_path):
    from eem_acc.stage3.llm.ledger import Ledger, profile
    t = [1000.0]
    led = Ledger(tmp_path, "s34-1", "rt1", clock=lambda: t[0])
    led.start(model_load_seconds=20, vm_boot=900.0)                      # VM booted 100 s before the first cell
    t[0] = 1500.0
    led.event("unit", unit="s34-A-r1-x", wall_seconds=300.0)              # unit 1200-1500: setup = 300 s
    t[0] = 1900.0
    led.event("unit", unit="s34-A-r1-y", wall_seconds=350.0)              # unit 1550-1900: gap 50 s
    t[0] = 1960.0
    led.heartbeat()                                                       # 60 s after the last unit: gap
    led.event("unit", unit="smoke-z", wall_seconds=10.0)                  # not S3.4: ignored
    p = profile(tmp_path, "s34-")
    assert p["runtimes"] == 1 and p["setup_s"] == 300.0
    assert p["gap_s"] == (760.0 - 650.0) / 2 and abs(p["unit_hours_per_session"] - 650 / 3600) < 1e-9
    assert profile(tmp_path, "none-")["runtimes"] == 0



def test_resume_after_the_selection_recomputes_it(tmp_path):
    f = Fake(tmp_path, cfg_solved={"cfg4": 17})
    with pytest.raises(KeyboardInterrupt):
        f.crash_at = 5                     # calls: A, B, C, F, then the pilot reload inside F (lost before F's record)
        f.chain().run()
    f.crash_at = None
    assert f.chain().run() == "done"
    data = json.loads((tmp_path / "chain.json").read_text())
    assert data["selection"]["config"] == "cfg4"
    assert [s for s, _ in steps(f)] == ["A", "B", "C", "D", "E", "F", "D", "G"]
    f.cfg_solved = {"cfg4": 10}                           # a later session sees different stored results: halt
    with pytest.raises(S.ChainHalt):
        f.chain().verify_log()



# ------------------------------------------------------------------------------------- code review additions
def test_unit_metrics_from_records():
    u = R.Unit("s34-B-r1", "rq1", "dev", "rq1", 1002, "C2", params=(("docs_wording", "W1"),))
    recs = [{"kind": "action", "grammar": None, "finish_reason": "stop", "n_out": 40},
            {"kind": "action", "grammar": "envelope_cap300", "finish_reason": "length", "n_out": 320},
            {"kind": "action", "grammar": None, "finish_reason": "stop", "n_out": 30},
            {"kind": "reflection", "grammar": None, "finish_reason": "length", "n_out": 60},
            {"kind": "embed"}]
    res = {"unit": u.to_json(), "tasks": [{"task": 0, "success": True, "api_calls": 3, "tok_in": 900,
                                           "format_errors": 1, "reason": "success"},
                                          {"task": 1, "success": False, "api_calls": 4, "tok_in": 800,
                                           "reason": "context_overflow"}],
           "run": {"wall_seconds": 100.0, "calls_fresh": 2, "calls_replayed": 2}}
    mt = S.unit_metrics(res, recs)
    assert (mt["first_actions"], mt["fallbacks"], mt["action_replies"], mt["truncated_actions"]) == (2, 1, 3, 1)
    assert mt["reflections_at_cap"] == 1 and mt["llm_calls"] == 4 and mt["overflows"] == 1 and mt["format_errors"] == 1
    assert mt["cost_seconds"] == 200.0                               # resumed: scaled to all calls
    ga = dataclasses.replace(u, params=(("docs_wording", "W1"), ("grammar_always", True)))
    mt = S.unit_metrics({**res, "unit": ga.to_json()}, recs)
    assert mt["first_actions"] == 3 and mt["fallbacks"] == 0         # grammar always: no fallbacks (review L4)
    assert S.unit_metrics({**res, "run": {"wall_seconds": 1.0, "calls_fresh": 0, "calls_replayed": 9}},
                          recs)["cost_seconds"] is None              # fully replayed: no cost
    r3 = R.Unit("s34-C-r1", "rq3", "dev", "rq3", 5001, "C2", "acc")
    mt = S.unit_metrics({"unit": r3.to_json(), "tasks": [{"task": 0, "success": False, "unfinished_at_t_max": True}],
                         "run": {"wall_seconds": 10.0, "calls_fresh": 5}}, [])
    assert mt["tasks"][0]["unfinished"] and mt["window"] == "acc"
    assert S.condition_summary([dict(mt, cost_seconds=None), m(cost=100.0)])["seconds_per_task"] == 5.0


def test_both_switches_in_successive_rounds(tmp_path):
    f = Fake(tmp_path, fallback=lambda s, u: 0 if s.grammar_always else 10,
             trunc=lambda s, u: 3 if (s.grammar_always and s.action_max_tokens == 320) else 0)
    f.chain().run()
    bs = [e for e in json.loads((tmp_path / "chain.json").read_text())["log"] if e["step"] == "B"]
    assert [b["decision"]["fired"] for b in bs] == [["grammar_always"], ["cap640"], []]
    assert bs[2]["decision"]["acceptance"]["verdict"] == "ok"


def test_two_d60_rounds_then_gate(tmp_path):
    f = Fake(tmp_path, cfg_solved={"cfg2": 15},
             fallback=lambda s, u: 12 if (u.phase.startswith("s34-F") and not s.grammar_always) else 0,
             trunc=lambda s, u: 3 if (u.phase == "s34-H-r1" and u.condition == "C2") else 0)
    orig = f.metric                                       # grammar always is slower: H re-measures C2's cost
    f.metric = lambda u: dict(orig(u), cost_seconds=orig(u)["cost_seconds"] * 1.36) \
        if (u.phase.startswith("s34-H") and u.condition == "C2" and u.rq == "rq1") else orig(u)
    assert f.chain().run() == "done"
    assert [s for s, _ in steps(f)] == ["A", "B", "C", "D", "E", "F", "H", "H", "D", "G"]
    log = json.loads((tmp_path / "chain.json").read_text())["log"]
    hs = [e for e in log if e["step"] == "H"]
    assert hs[0]["decision"]["fired"] == ["cap640"] and hs[1]["decision"]["fired"] == []
    final_gate = [e for e in log if e["step"] == "D"][-1]["decision"]                       # review M4
    assert final_gate["costs"]["c2"] == hs[1]["decision"]["c2_seconds_per_task"] != \
        [e for e in log if e["step"] == "D"][0]["decision"]["costs"]["c2"]
    h2 = [R.Unit.from_json(u) for u in R.read_plan(tmp_path, "s34-H-r2")["units"]]
    assert all(dict(u.params).get("action_max_tokens") == 640 for u in h2)


def test_h_wiring_pause(tmp_path):
    f = Fake(tmp_path, fallback=lambda s, u: 12 if (u.phase.startswith("s34-F") and not s.grammar_always) else 0)
    orig = f.metric
    f.metric = lambda u: dict(orig(u), tasks=[dict(t, unfinished=True) for t in orig(u)["tasks"]]) \
        if (u.rq == "rq3" and u.phase.startswith("s34-H")) else orig(u)
    with pytest.raises(S.ChainPause, match="after D60"):
        f.chain().run()


def test_crash_after_freeze_before_record_still_records_e(tmp_path, monkeypatch):     # review L1
    f = Fake(tmp_path)
    ch = f.chain()
    real = ch.record

    def boom(entry):
        if entry["step"] == "E":
            raise KeyboardInterrupt("lost after the freeze was written")
        real(entry)
    ch.record = boom
    with pytest.raises(KeyboardInterrupt):
        ch.run()
    assert (tmp_path / "s34" / "freeze.json").exists()
    assert f.chain().run() == "done"
    assert [s for s, _ in steps(f)] == ["A", "B", "C", "D", "E", "F", "D", "G"]


def test_failed_checks_pause_c(tmp_path):
    f = Fake(tmp_path)
    sec = Sections(tmp_path / "chain.json", stamp={"commit": "c" * 40, "nb_version": "v"})
    ch = S.Chain(sec, tmp_path, f.run_units, lambda r: r["m"], lambda rs: (False, 0), lambda: 1.0,
                 lambda: {"setup_s": 300.0, "gap_s": 10.0, "unit_hours_per_session": 3.0},
                 exposure_ok=lambda n, s: True, log=lambda msg: None)
    with pytest.raises(S.ChainPause, match="wiring not sane"):
        ch.run()


def test_new_chain_version_after_a_code_fix(tmp_path):                                # review H1
    f = Fake(tmp_path)
    orig = f.metric
    f.metric = lambda u: dict(orig(u), status="failed") if u.phase == "s34-B-r1" and u.condition == "C2" else orig(u)
    with pytest.raises(S.ChainRetry):
        f.chain().run()
    with pytest.raises(S.ChainPause, match="units not done"):
        f.chain(runtime="rt2").run()
    f.metric = orig                                       # the fix
    sec2 = Sections(tmp_path / S.chain_file(2), stamp={"commit": "d" * 40, "nb_version": "v2"})
    ch2 = S.Chain(sec2, tmp_path, f.run_units, lambda r: r["m"], lambda rs: (True, 0), lambda: 1.0,
                  lambda: {"setup_s": 300.0, "gap_s": 10.0, "unit_hours_per_session": 3.0},
                  exposure_ok=lambda n, s: True, log=lambda msg: None, version=2)
    assert ch2.run() == "done"
    assert (tmp_path / "plans" / "s34v2-A-r1.json").exists() and (tmp_path / "s34" / "freeze-v2.json").exists()
    assert not (tmp_path / "s34" / "freeze.json").exists()
    assert json.loads((tmp_path / "chain.json").read_text())["log"][-1].get("pause")      # v1 kept as evidence


def test_save_once_refuses_a_change(tmp_path):
    ch = Fake(tmp_path).chain()
    ch.save_once("selection", {"config": "cfg2"})
    ch.save_once("selection", {"config": "cfg2"})
    with pytest.raises(S.ChainHalt, match="write-once"):
        ch.save_once("selection", {"config": "cfg3"})


def test_prefix_exposure_checks_the_sp_midpoint(monkeypatch):
    from eem_acc.stage3.apisuite import streams as ST
    real = ST.exposures
    assert S.prefix_exposure_ok(17, S.Settings())
    # the re-drifted op keeps a valid start pattern (3 early exposures) but none after the midpoint: only the SP
    # check can fail
    monkeypatch.setattr(ST, "exposures", lambda spec, op: [0, 1, 2] if spec.get("sp_op") == op else real(spec, op))
    assert not S.prefix_exposure_ok(17, S.Settings())


# ------------------------------------------------------------------------- S3.4 code second opinion (D165-D168)
def log_of(f):
    return json.loads((f.root / "chain.json").read_text())["log"]


def answer(f, d, **kw):
    ch = f.chain(**kw)
    return ch.apply_user_decision(d, S.log_fingerprint(ch.entries))


def test_transient_failure_retried_in_a_fresh_runtime_heals(tmp_path):              # second opinion M3
    f = Fake(tmp_path)
    f.fail = {("s34-B-r1", "C2")}
    with pytest.raises(S.ChainRetry):
        f.chain().run()
    assert f.chain(runtime="rt2").run() == "done"
    data = json.loads((tmp_path / "chain.json").read_text())
    (a,) = data["retries"]["s34-B-r1"]
    assert f.retries == ["s34-B-r1"] and a["runtime"] == "rt1" and a["retried_by"] == "rt2" and len(a["units"]) == 5
    assert [s for s, _ in steps(f)] == ["A", "B", "C", "D", "E", "F", "D", "G"]   # no pause, no extra round


def test_failed_units_pause_user_rerun_retries_the_same_phase(tmp_path):            # D165
    f = Fake(tmp_path)
    f.heal_on_retry = False
    f.fail = {("s34-C-r1", "C0")}
    with pytest.raises(S.ChainRetry):
        f.chain().run()
    with pytest.raises(S.ChainPause):
        f.chain(runtime="rt2").run()
    n = log_of(f)[-1]["n"]
    with pytest.raises(ValueError, match="only action is 'rerun'"):
        answer(f, {"answers": n, "action": "accept"})
    f.heal_on_retry = True
    answer(f, {"answers": n, "action": "rerun"})
    assert f.chain(runtime="rt2").run() == "done"
    assert f.retries == ["s34-C-r1", "s34-C-r1"] and not (tmp_path / "plans" / "s34-C-r2.json").exists()
    assert [e["step"] for e in log_of(f)][:5] == ["A", "B", "X", "U", "C"]


def test_repin_clears_a_fix_pause_and_retries(tmp_path):                            # D166
    f = Fake(tmp_path)
    f.heal_on_retry = False
    f.fail = {("s34-B-r1", "C2")}
    with pytest.raises(S.ChainRetry):
        f.chain().run()
    with pytest.raises(S.ChainPause):
        f.chain(runtime="rt2").run()
    with pytest.raises(S.ChainPause):                    # not re-pinned: stays paused
        f.chain(runtime="rt3").run()
    f.fail = set()                                       # the fix
    ch = f.chain(runtime="rt3", commit="d" * 40, repin=True, adopt=lambda ph, u: ("c" * 40, "sha", True))
    assert ch.run() == "done"
    log = log_of(f)
    u = [e for e in log if e["step"] == "U"][0]
    assert u["decision"] == {"action": "repin", "to": "d" * 40} and u["retry_phase"] == "s34-B-r1"
    assert json.loads((tmp_path / "chain.json").read_text())["repins"][0]["to"]["commit"] == "d" * 40


def test_adopt_repinned_replans_and_records(tmp_path):                              # D166
    f = Fake(tmp_path)
    with pytest.raises(S.ChainRetry):
        f.fail = {("s34-C-r1", "C0")}
        f.heal_on_retry = False
        f.chain().run()
    verdict = {"s34-A-r1": True, "s34-B-r1": True, "s34-C-r1": "ReplayDivergence: x"}
    ch = f.chain(commit="d" * 40, repin=True,
                 adopt=lambda ph, u: ("c" * 40, f"sha-{u.unit_id}", verdict[ph]))
    done = ch.adopt_repinned()
    assert [d["phase"] for d in done] == ["s34-A-r1", "s34-B-r1", "s34-C-r1"]
    for ph in ("s34-A-r1", "s34-B-r1", "s34-C-r1"):
        plan = R.read_plan(tmp_path, ph)
        assert plan["frozen_commit"] == "d" * 40 and plan["version"] == 2
    ad = R.adoptions(tmp_path, "s34-A-r1")
    assert len(ad) == 6 and all(v[0]["from"] == "c" * 40 and v[0]["to"] == "d" * 40 for v in ad.values())
    assert R.adoptions(tmp_path, "s34-C-r1") == {} and len(done[2]["rerun"]) == 2
    assert ch.adopt_repinned() == []                     # idempotent: every plan is at the current commit
    assert [a["phase"] for a in json.loads((tmp_path / "chain.json").read_text())["adoptions"]] == \
        ["s34-A-r1", "s34-B-r1", "s34-C-r1"]                                                   # per phase (L2)


def test_repin_that_changes_a_decided_result_halts(tmp_path):                      # D166
    f = Fake(tmp_path, crash_at=3)
    with pytest.raises(KeyboardInterrupt):
        f.chain().run()
    f.crash_at, f.c0 = None, (lambda s: 11)              # the fix changed what the units produce
    ch = f.chain(commit="d" * 40, repin=True, adopt=lambda ph, u: ("c" * 40, "x", False))
    with pytest.raises(S.ChainHalt, match="the code fix changed a decided result"):
        ch.run()


def test_user_accepts_a_paused_pilot_round(tmp_path):                              # D165
    f = Fake(tmp_path, c0=lambda s: 1)
    with pytest.raises(S.ChainPause, match="after 3 ladder steps"):
        f.chain().run()
    p = log_of(f)[-1]
    answer(f, {"answers": p["n"], "action": "accept"})
    assert f.chain().run() == "done"
    log = log_of(f)
    assert [e["step"] for e in log][-8:] == ["B", "U", "C", "D", "E", "F", "D", "G"]
    gate = [e for e in log if e["step"] == "D"][0]["decision"]
    assert gate["costs"]["c0"] == p["decision"]["summary"]["C0"]["seconds_per_task"]     # the accepted round's cost


def test_user_settings_after_a_pause_and_a_second_miss_pauses_again(tmp_path):     # D165
    f = Fake(tmp_path, c0=lambda s: 10 if (s.n_distractors == 0 and s.long_share == 0.4) else 1)
    with pytest.raises(S.ChainPause):
        f.chain().run()
    n = log_of(f)[-1]["n"]
    with pytest.raises(ValueError, match="non-empty subset"):
        answer(f, {"answers": n, "action": "settings", "settings": {"bogus": 1}})
    answer(f, {"answers": n, "action": "settings", "settings": {"n_distractors": 1, "long_share": 0.4}})
    with pytest.raises(S.ChainPause, match="under the user's settings"):
        f.chain().run()
    b = [e for e in log_of(f) if e["step"] == "B"][-1]
    u = R.Unit.from_json(R.read_plan(tmp_path, b["phase"])["units"][0])
    assert dict(u.stream) == {"n_distractors": 1, "long_share": 0.4}
    n = log_of(f)[-1]["n"]                               # a user answer that works: accepted directly
    answer(f, {"answers": n, "action": "settings", "settings": {"n_distractors": 0}})
    assert f.chain().run() == "done"


def test_user_decisions_on_c_and_h_pauses(tmp_path):                               # D165
    f = Fake(tmp_path, unfinished=1)
    with pytest.raises(S.ChainPause, match="unfinished"):
        f.chain().run()
    answer(f, {"answers": log_of(f)[-1]["n"], "action": "rerun"})
    with pytest.raises(S.ChainPause, match="unfinished"):
        f.chain().run()
    assert (tmp_path / "plans" / "s34-C-r2.json").exists()
    answer(f, {"answers": log_of(f)[-1]["n"], "action": "accept"})
    assert f.chain().run() == "done"
    g = Fake(tmp_path / "h", fallback=lambda s, u: 12 if (u.phase.startswith("s34-F") and not s.grammar_always) else 0)
    orig = g.metric
    g.metric = lambda u: dict(orig(u), tasks=[dict(t, unfinished=True) for t in orig(u)["tasks"]]) \
        if (u.rq == "rq3" and u.phase.startswith("s34-H")) else orig(u)
    with pytest.raises(S.ChainPause, match="after D60"):
        g.chain().run()
    answer(g, {"answers": log_of(g)[-1]["n"], "action": "accept"})
    assert g.chain().run() == "done"
    assert [e["step"] for e in log_of(g)][-4:] == ["H", "U", "D", "G"]


def test_user_gate_decision_after_a_d57_pause(tmp_path):                           # D165
    f = Fake(tmp_path, used=59.5)
    with pytest.raises(S.ChainPause, match="D57"):
        f.chain().run()
    n = log_of(f)[-1]["n"]
    with pytest.raises(ValueError, match="cut numbers"):
        answer(f, {"answers": n, "action": "gate", "cuts": [12], "n_tasks": 16})
    answer(f, {"answers": n, "action": "gate", "cuts": list(range(12)), "n_tasks": 16})
    f.used = 1.0
    assert f.chain().run() == "done"
    log = log_of(f)
    d = [e for e in log if e["step"] == "D"]
    assert d[1]["user"] and d[1]["decision"]["n_tasks"] == 16 and not d[1].get("pause")
    freeze = json.loads((tmp_path / "s34" / "freeze.json").read_text())
    assert freeze["n_tasks"] == 16 and freeze["cuts"] == list(range(12))
    assert f.chain().verify_log() is None                # a user gate entry is not recomputed


def test_apply_user_decision_guards(tmp_path):                                      # D165, second opinion M6
    f = Fake(tmp_path)
    with pytest.raises(ValueError, match="not paused"):
        answer(f, {"answers": 0, "action": "accept"})
    g = Fake(tmp_path / "g", unfinished=1)
    with pytest.raises(S.ChainPause):
        g.chain().run()
    n = log_of(g)[-1]["n"]
    ch = g.chain()
    with pytest.raises(ValueError, match="EXPECT_LOG"):
        ch.apply_user_decision({"answers": n, "action": "accept"}, "3:000000000000")
    with pytest.raises(ValueError, match="current pause is n="):
        answer(g, {"answers": n - 1, "action": "accept"})
    with pytest.raises(ValueError, match="not allowed after a C pause"):
        answer(g, {"answers": n, "action": "settings"})
    d = {"answers": n, "action": "accept"}
    e1 = answer(g, d)
    assert g.chain().apply_user_decision(d, None) == e1                     # already recorded: no-op, no check
    assert sum(e["step"] == "U" for e in log_of(g)) == 1


def test_replay_gate_before_the_freeze_and_after_selection(tmp_path):              # D168
    f = Fake(tmp_path)
    bad = {"on": True}
    checks = lambda rs: (not (bad["on"] and rs and rs[0]["unit"]["phase"].startswith(("s34-A", "s34-B"))), 0)
    with pytest.raises(S.ChainPause, match="replay check before E"):
        f.chain(checks=checks).run()
    assert not (tmp_path / "s34" / "freeze.json").exists()
    with pytest.raises(ValueError, match="only action is 'rerun'"):
        answer(f, {"answers": log_of(f)[-1]["n"], "action": "accept"}, checks=checks)
    answer(f, {"answers": log_of(f)[-1]["n"], "action": "rerun"}, checks=checks)      # review M4: transient?
    with pytest.raises(S.ChainPause, match="replay check before E"):
        f.chain(checks=checks).run()                     # still failing: paused again
    bad["on"] = False
    ch = f.chain(commit="d" * 40, repin=True, checks=checks, adopt=lambda ph, u: ("c" * 40, "s", True))
    assert ch.run() == "done"
    g = Fake(tmp_path / "g")
    with pytest.raises(S.ChainPause, match="replay check before F"):
        g.chain(checks=lambda rs: (not rs[0]["unit"]["phase"].startswith("s34-F"), 0)).run()
    assert "selection" not in json.loads((tmp_path / "g" / "chain.json").read_text())


def test_final_gate_prices_c2_at_the_selected_config(tmp_path):                    # D167
    f = Fake(tmp_path, cfg_solved={"cfg5": 16}, cfg_cost={"cfg5": 120.0})
    assert f.chain().run() == "done"
    d = [e["decision"] for e in log_of(f) if e["step"] == "D"]
    assert d[0]["costs"]["c2"] == 4.0 and d[1]["costs"]["c2"] == 6.0             # seconds per task
    assert d[0]["costs"]["an"] == pytest.approx(4.8) and d[1]["costs"]["an"] == pytest.approx(7.2)
    w = {name: per for name, _, _, per in S.workload(20, frozenset(), 0, False, 4)}
    assert w["AN"] == "an" and w["C2-OU"] == "c2"


def test_missing_costs_fall_back(tmp_path):                                         # second opinion M2
    f = Fake(tmp_path)
    orig = f.metric
    f.metric = lambda u: dict(orig(u), cost_seconds=None) if u.rq == "rq3" else orig(u)
    assert f.chain().run() == "done"
    d = [e["decision"] for e in log_of(f) if e["step"] == "D"][0]
    assert d["costs"]["rq3"] == d["costs"]["c2"]
    g = Fake(tmp_path / "g")
    orig_g = g.metric
    g.metric = lambda u: dict(orig_g(u), cost_seconds=None) if u.phase.startswith("s34-B") else orig_g(u)
    with pytest.raises(S.ChainHalt, match="no measurable cost"):
        g.chain().run()


def test_verify_log_h_ignores_timing_and_checks_d_and_freeze(tmp_path):           # second opinion M1, Low 3
    f = Fake(tmp_path, cfg_solved={"cfg2": 15},
             fallback=lambda s, u: 0 if (s.grammar_always or u.phase.startswith("s34-B") or u.condition == "C0")
             else 12)
    assert f.chain().run() == "done"
    f.c2_cost = 999.0                                    # a re-run unit's timing differs: no halt (M1)
    f.chain().verify_log()
    sec = tmp_path / "chain.json"
    data = json.loads(sec.read_text())
    i = [k for k, e in enumerate(data["log"]) if e["step"] == "D"][0]
    data["log"][i]["decision"]["n_tasks"] = 17
    sec.write_text(json.dumps(data))
    with pytest.raises(S.ChainHalt, match="recomputed gate"):
        f.chain().verify_log()
    data["log"][i]["decision"]["n_tasks"] = 20
    sec.write_text(json.dumps(data))
    f.chain().verify_log()
    (tmp_path / "s34" / "freeze.json").write_text("{}")
    with pytest.raises(S.ChainHalt, match="freeze file"):
        f.chain().verify_log()


def test_verify_log_checks_the_d60_switches_of_f(tmp_path):                         # second opinion Low 3
    f = Fake(tmp_path, cfg_solved={"cfg2": 15},
             fallback=lambda s, u: 0 if (s.grammar_always or u.phase.startswith("s34-B") or u.condition == "C0")
             else 12)
    assert f.chain().run() == "done"
    f.fallback = lambda s, u: 0                          # F's stored results no longer fire the switch
    with pytest.raises(S.ChainHalt, match="s34-F-r1"):
        f.chain().verify_log()


def test_h_rq3_unit_runs_the_selected_config(tmp_path):                            # second opinion Low 1
    f = Fake(tmp_path, cfg_solved={"cfg5": 15},
             fallback=lambda s, u: 0 if (s.grammar_always or u.phase.startswith("s34-B") or u.condition == "C0")
             else 12)
    assert f.chain().run() == "done"
    h = {(u.rq, u.condition): u for u in map(R.Unit.from_json, R.read_plan(tmp_path, "s34-H-r1")["units"])}
    p = dict(h[("rq3", "C2")].params)
    assert all(p[k] == v for k, v in S.CONFIGS["cfg5"].items())
    assert not set(S.CONFIGS["cfg5"]) & set(dict(h[("rq3", "C0")].params)) - set(S.Settings().params())


def test_log_fingerprint():
    assert S.log_fingerprint([]) == "0:" + __import__("hashlib").sha256(b"[]").hexdigest()[:12]
    a, b = S.log_fingerprint([{"n": 0, "step": "A"}]), S.log_fingerprint([{"n": 0, "step": "B"}])
    assert a != b and a.startswith("1:")


def test_realised_long_share_reported_per_pilot_round(tmp_path):                 # second opinion Low 7
    nat = S.natural_long_share()
    base = S.realised_long_share(S.pilot_units("s34-B-r1", S.Settings()))
    more = S.realised_long_share(S.pilot_units("s34-B-r2", S.Settings(long_share=round(nat + 0.1, 6))))
    assert 0 < base < 1 and more > base
    f = Fake(tmp_path, c0=lambda s: 2 if s.long_share is None else 10)
    assert f.chain().run() == "done"
    bs = [e["decision"]["realised_long_share"] for e in log_of(f) if e["step"] == "B"]
    assert len(bs) == 2 and bs[1] < bs[0]                # "hard": the ladder lowered the long share


def test_expect_log_refuses_a_stale_or_foreign_chain_before_any_write(tmp_path):    # second opinion M6, review H1
    from eem_acc.stage3.llm.fsio import StaleView
    f = Fake(tmp_path, unfinished=1)
    with pytest.raises(S.ChainPause):
        f.chain().run()
    path = tmp_path / "chain.json"
    log = json.loads(path.read_text())["log"]
    stamp = {"commit": "c" * 40, "nb_version": "vc"}
    for ok in (None, S.log_fingerprint(log), len(log) - 1, S.log_fingerprint(log[:2])):   # a longer log is fine
        Sections(path, stamp=stamp, expect_log=ok)
    before = path.read_bytes()
    with pytest.raises(StaleView, match="not caught up"):
        Sections(path, stamp={"commit": "d" * 40, "nb_version": "vd"}, repin=True, expect_log=f"{len(log) + 1}:abc")
    with pytest.raises(ValueError, match="does not start with"):
        Sections(path, stamp=stamp, expect_log="2:000000000000")
    assert path.read_bytes() == before                    # the re-pin write never happened


# ------------------------------------------------------------------- fresh-context review of the fixes (2026-11-26)
def test_a_recorded_phase_that_fails_on_reload_retries_then_pauses(tmp_path):    # review H2
    f = Fake(tmp_path, crash_at=4)
    with pytest.raises(KeyboardInterrupt):
        f.chain().run()                                  # A-D recorded; lost in E's replay check
    f.crash_at, f.heal_on_retry = None, False
    f.fail = {("s34-A-r1", "C0")}                        # e.g. a lost result is repaired and the GPU fails
    with pytest.raises(S.ChainRetry):
        f.chain().run()                                  # no false "the code fix changed a decided result" halt
    with pytest.raises(S.ChainPause, match="after a retry"):
        f.chain(runtime="rt2").run()
    x = log_of(f)[-1]
    assert x["step"] == "X" and x["phase"] == "s34-A-r1" and x["before"] == "E"
    f.heal_on_retry = True
    answer(f, {"answers": x["n"], "action": "rerun"}, runtime="rt2")
    assert f.chain(runtime="rt2").run() == "done"
    assert [e["step"] for e in log_of(f)][:7] == ["A", "B", "C", "D", "X", "U", "E"]


def test_retry_recorded_only_after_it_ran_and_new_failures_get_their_own(tmp_path):   # review M1
    f = Fake(tmp_path)
    f.fail = {("s34-B-r1", "C2")}
    with pytest.raises(S.ChainRetry):
        f.chain().run()
    real = f.run_units

    def lost(phase, units, meta, retry=False, load_only=False):
        if retry:
            raise KeyboardInterrupt("lost during the retry")
        return real(phase, units, meta, retry)
    f.run_units = lost
    with pytest.raises(KeyboardInterrupt):
        f.chain(runtime="rt2").run()
    f.run_units = real
    (a,) = json.loads((tmp_path / "chain.json").read_text())["retries"]["s34-B-r1"]
    assert "retried_by" not in a                         # the lost retry is not counted
    f.heal_on_retry = False
    f.fail = {("s34-B-r1", "C0")}                        # the retry heals C2, but C0 now fails for the first time
    with pytest.raises(S.ChainRetry, match="units not done"):
        f.chain(runtime="rt3").run()
    f.heal_on_retry = True
    assert f.chain(runtime="rt4").run() == "done"


def test_h_rerun_does_not_use_up_the_d60_rounds(tmp_path):                       # review M3
    f = Fake(tmp_path, fallback=lambda s, u: 12 if (u.phase.startswith("s34-F") and not s.grammar_always) else 0,
             trunc=lambda s, u: 3 if (u.phase == "s34-H-r2" and u.condition == "C2") else 0)
    orig = f.metric
    f.metric = lambda u: dict(orig(u), tasks=[dict(t, unfinished=True) for t in orig(u)["tasks"]]) \
        if (u.rq == "rq3" and u.phase == "s34-H-r1") else orig(u)
    with pytest.raises(S.ChainPause, match="after D60"):
        f.chain().run()
    answer(f, {"answers": log_of(f)[-1]["n"], "action": "rerun"})
    assert f.chain().run() == "done"
    hs = [e for e in log_of(f) if e["step"] == "H"]
    assert [h["decision"]["fired"] for h in hs] == [[], ["cap640"], []] and hs[1]["again"]
    h3 = [R.Unit.from_json(u) for u in R.read_plan(tmp_path, "s34-H-r3")["units"]]
    assert all(dict(u.params).get("action_max_tokens") == 640 for u in h3)       # re-measured under the cap


def test_user_gate_is_monotone_and_its_projection_recomputed(tmp_path, monkeypatch):   # review M5
    real = S.budget_gate

    def gate(*a, **k):                                   # first gate: cuts 0, 1 at 18 tasks; the final gate pauses
        g = real(*a, **k)
        if k.get("budget", S.BUDGET_HOURS) != S.BUDGET_HOURS:
            return g                                     # the user's gate: unchanged
        if not k["selection_done"]:
            return {**g, "cuts": sorted(set(g["cuts"]) | {0, 1}), "n_tasks": min(g["n_tasks"], 18)}
        return {**g, "fits": False, "pause": "the budget does not fit at 16 tasks per stream (D57, D160)"}
    monkeypatch.setattr(S, "budget_gate", gate)
    f = Fake(tmp_path, cfg_solved={"cfg2": 15})
    with pytest.raises(S.ChainPause, match="D57"):
        f.chain().run()
    n = log_of(f)[-1]["n"]
    for bad in ({"cuts": [0], "n_tasks": 16}, {"cuts": [0, 1], "n_tasks": 19}):
        with pytest.raises(ValueError, match="only ever added"):
            answer(f, {"answers": n, "action": "gate", **bad})
    answer(f, {"answers": n, "action": "gate", "cuts": [0, 1, 2], "n_tasks": 16})
    g = [e for e in log_of(f) if e["step"] == "D"][-1]["decision"]
    exp = S.projection(S.Costs(**g["costs"]), S.workload(16, frozenset({0, 1, 2}), 0, False, 4))
    assert g["user"] and g["cuts"] == [0, 1, 2] and g["projected"]["total"] == pytest.approx(exp["total"])
    assert f.chain().run() == "done"


def test_user_settings_are_validated(tmp_path):                                  # review L5
    f = Fake(tmp_path, c0=lambda s: 1)
    with pytest.raises(S.ChainPause):
        f.chain().run()
    n = log_of(f)[-1]["n"]
    for bad in ({"long_share": 1.5}, {"long_share": -0.1}, {"n_distractors": "1"}, {"n_distractors": 5}):
        with pytest.raises(ValueError, match="invalid settings"):
            answer(f, {"answers": n, "action": "settings", "settings": bad})
    for other in ({"grammar_always": True}, {"action_max_tokens": 640}, {"wording": "W2"}):   # 2nd opinion #2 L1
        with pytest.raises(ValueError, match="non-empty subset"):
            answer(f, {"answers": n, "action": "settings", "settings": other})
    answer(f, {"answers": n, "action": "settings", "settings": {"n_distractors": 4}})    # the ladder's "easy" end


def test_freeze_written_before_a_repin_is_kept(tmp_path):                       # review L3
    f = Fake(tmp_path)
    ch = f.chain()
    real = ch.record

    def boom(entry):
        if entry["step"] == "E":
            raise KeyboardInterrupt("lost after the freeze was written")
        real(entry)
    ch.record = boom
    with pytest.raises(KeyboardInterrupt):
        ch.run()
    before = (tmp_path / "s34" / "freeze.json").read_bytes()
    ch2 = f.chain(commit="d" * 40, repin=True, adopt=lambda ph, u: ("c" * 40, "s", True))
    assert ch2.run() == "done"
    assert (tmp_path / "s34" / "freeze.json").read_bytes() == before
    e = [x for x in log_of(f) if x["step"] == "E"][0]
    assert e["freeze_sha"] == __import__("hashlib").sha256(before).hexdigest()


# --------------------------------------------------------------------- second opinion #2 on the fixes (2026-11-26)
def test_accept_only_for_a_sane_wiring(tmp_path):                                   # 2nd opinion #2, M3
    f = Fake(tmp_path)
    leaky = lambda rs: (True, 3 if rs and rs[0]["unit"]["phase"].startswith("s34-C") else 0)
    with pytest.raises(S.ChainPause, match="wiring not sane"):
        f.chain(checks=leaky).run()
    n = log_of(f)[-1]["n"]
    with pytest.raises(ValueError, match="not sane"):
        answer(f, {"answers": n, "action": "accept"}, checks=leaky)
    answer(f, {"answers": n, "action": "rerun"}, checks=leaky)
    assert f.chain().run() == "done"                     # the fixed checks pass on the re-run
    g = Fake(tmp_path / "g", fallback=lambda s, u: 12 if (u.phase.startswith("s34-F") and not s.grammar_always) else 0)
    bad_h = lambda rs: (not (rs and rs[0]["unit"]["phase"].startswith("s34-H")), 0)
    with pytest.raises(S.ChainPause, match="after D60"):
        g.chain(checks=bad_h).run()
    with pytest.raises(ValueError, match="not sane"):
        answer(g, {"answers": log_of(g)[-1]["n"], "action": "accept"}, checks=bad_h)


def test_repin_past_the_freeze_checks_the_frozen_material(tmp_path):              # 2nd opinion #2, M2
    f = Fake(tmp_path)
    assert f.chain().run() == "done"
    same = f.chain(commit="d" * 40, repin=True, adopt=lambda ph, u: ("c" * 40, "s", True))
    assert same.run() == "done"
    data = json.loads((tmp_path / "chain.json").read_text())
    (add,) = data["freeze_addenda"]
    assert add["commit"] == "d" * 40 and add["changed"] == {} and add["hashes"]["natural_long_share"] == S.natural_long_share()
    other = lambda s: {"template_set_sha256": "changed-templates"}
    ch = f.chain(commit="e" * 40, repin=True, adopt=lambda ph, u: ("c" * 40, "s", True), freeze_extra=other)
    with pytest.raises(S.ChainPause, match="changes frozen material"):
        ch.run()
    z = log_of(f)[-1]
    assert z["step"] == "Z" and z["changed"]["template_set_sha256"][1] == "changed-templates"
    with pytest.raises(ValueError, match="only action is 'accept'"):
        answer(f, {"answers": z["n"], "action": "rerun"}, commit="e" * 40, freeze_extra=other)
    answer(f, {"answers": z["n"], "action": "accept"}, commit="e" * 40, freeze_extra=other)
    assert f.chain(commit="e" * 40, freeze_extra=other).run() == "done"
    adds = json.loads((tmp_path / "chain.json").read_text())["freeze_addenda"]
    assert adds[-1]["commit"] == "e" * 40 and adds[-1]["user"] and adds[-1]["changed"]
    assert json.loads((tmp_path / "s34" / "freeze.json").read_text())["commit"] == "c" * 40   # never rewritten


def test_units_a_halt_left_unrun_get_their_own_retry(tmp_path):                    # 2nd opinion #2, Low 2
    f = Fake(tmp_path)
    first = {"s34-B-r1-rq1-s1002"}

    def st(phase, u, retry):
        if phase != "s34-B-r1" or u.condition != "C2":
            return None
        key = f"{u.phase}-{u.rq}-s{u.seed}"
        if not f.retries:                                # session 1: seed 1002 fails, the halt leaves the rest unrun
            return "failed" if key in first else "not_done"
        if len(f.retries) == 1:                          # the retry: 1002 succeeds, 1004 fails for the first time
            return "failed" if u.seed == 1004 else None
        return None
    f.statuses = st
    with pytest.raises(S.ChainRetry):
        f.chain().run()
    with pytest.raises(S.ChainRetry, match="units not done"):  # not a pause: 1004 never had its own retry
        f.chain(runtime="rt2").run()
    assert f.chain(runtime="rt3").run() == "done"


def test_paused_chain_shows_a_changed_decision_right_after_the_repin(tmp_path):   # 2nd opinion #2, Low 3
    f = Fake(tmp_path, c0=lambda s: 1)
    with pytest.raises(S.ChainPause, match="after 3 ladder steps"):
        f.chain().run()
    f.c0 = lambda s: 1 if s.long_share is not None or s.n_distractors != 2 else 2      # the fix changes A/B results
    with pytest.raises(S.ChainHalt, match="code fix changed a decided result"):
        f.chain(commit="d" * 40, repin=True, adopt=lambda ph, u: ("c" * 40, "s", True)).run()
    g = Fake(tmp_path / "g", c0=lambda s: 1)
    with pytest.raises(S.ChainPause):
        g.chain().run()
    g.statuses = lambda phase, u, retry: "failed" if phase == "s34-A-r1" and u.tag == "W1" else None
    n_log = len(log_of(g))
    with pytest.raises(S.ChainPause, match="after 3 ladder steps"):   # deferred: nothing recorded during the pause
        g.chain(commit="d" * 40, repin=True, adopt=lambda ph, u: ("c" * 40, "s", True)).run()
    assert len(log_of(g)) == n_log and "retries" not in json.loads((tmp_path / "g" / "chain.json").read_text())


def test_final_gate_scales_rq3_to_the_selected_config(tmp_path):                 # D171
    f = Fake(tmp_path, cfg_solved={"cfg5": 16}, cfg_cost={"cfg5": 120.0})
    assert f.chain().run() == "done"
    d = [e["decision"] for e in log_of(f) if e["step"] == "D"]
    assert d[0]["costs"]["rq3"] == 90.0 and d[1]["costs"]["rq3"] == pytest.approx(90.0 * 6.0 / 4.0)


# --------------------------------------------------------------- fresh-context review of round 2 (2026-11-26)
def test_x_then_repin_with_a_freeze_change_keeps_the_retry(tmp_path):             # fix review M2
    f = Fake(tmp_path, cfg_solved={"cfg2": 15})
    f.heal_on_retry = False
    f.fail = {("s34-F-r1", "C2")}
    with pytest.raises(S.ChainRetry):
        f.chain().run()
    with pytest.raises(S.ChainPause, match="after a retry"):
        f.chain(runtime="rt2").run()
    other = lambda s: {"template_set_sha256": "changed"}
    kw = dict(commit="d" * 40, freeze_extra=other)
    with pytest.raises(S.ChainPause, match="changes frozen material"):
        f.chain(runtime="rt3", repin=True, adopt=lambda ph, u: ("c" * 40, "s", True), **kw).run()
    z = log_of(f)[-1]
    assert z["step"] == "Z" and z["retry_phase"] == "s34-F-r1"
    f.heal_on_retry = True
    answer(f, {"answers": z["n"], "action": "accept"}, runtime="rt3", **kw)
    assert f.chain(runtime="rt3", **kw).run() == "done"
    assert set(f.retries) == {"s34-F-r1"} and len(f.retries) >= 2   # the fixed code retried the units (the F replay
                                                                    # check reloads the phase with the retry flag too)


def test_freeze_kept_across_a_repin_is_checked_before_f(tmp_path):                # fix review L3
    f = Fake(tmp_path)
    ch = f.chain()
    real = ch.record

    def boom(entry):
        if entry["step"] == "E":
            raise KeyboardInterrupt("lost after the freeze was written")
        real(entry)
    ch.record = boom
    with pytest.raises(KeyboardInterrupt):
        ch.run()
    with pytest.raises(S.ChainPause, match="changes frozen material"):
        f.chain(commit="d" * 40, repin=True, adopt=lambda ph, u: ("c" * 40, "s", True),
                freeze_extra=lambda s: {"template_set_sha256": "changed"}).run()
    assert [e["step"] for e in log_of(f)][-2:] == ["E", "Z"] and log_of(f)[-1]["before"] == "F"
    assert not (tmp_path / "plans" / "s34-F-r1.json").exists()


def test_accepted_freeze_change_is_the_new_baseline(tmp_path):                    # fix review L6
    f = Fake(tmp_path)
    assert f.chain().run() == "done"
    other = lambda s: {"template_set_sha256": "changed"}
    with pytest.raises(S.ChainPause, match="changes frozen material"):
        f.chain(commit="d" * 40, repin=True, adopt=lambda ph, u: ("c" * 40, "s", True), freeze_extra=other).run()
    answer(f, {"answers": log_of(f)[-1]["n"], "action": "accept"}, commit="d" * 40, freeze_extra=other)
    assert f.chain(commit="d" * 40, freeze_extra=other).run() == "done"
    ch = f.chain(commit="e" * 40, repin=True, adopt=lambda ph, u: ("d" * 40, "s", True), freeze_extra=other)
    assert ch.run() == "done"                            # the same change again: no second pause
    assert json.loads((tmp_path / "chain.json").read_text())["freeze_addenda"][-1]["changed"] == {}


def test_paused_recompute_runs_nothing_and_survives_a_lost_session(tmp_path):     # fix review L4, L7
    f = Fake(tmp_path, c0=lambda s: 1)
    with pytest.raises(S.ChainPause):
        f.chain().run()
    ch = f.chain(commit="d" * 40, repin=True, adopt=lambda ph, u: ("c" * 40, "s", True))
    ch.adopt_repinned()                                  # the session is lost right after the re-plan
    f.c0 = lambda s: 1 if s.long_share is not None or s.n_distractors != 2 else 2
    with pytest.raises(S.ChainHalt, match="code fix changed a decided result"):
        f.chain(commit="d" * 40).run()                   # the next session still recomputes
    g = Fake(tmp_path / "g", c0=lambda s: 1)
    with pytest.raises(S.ChainPause):
        g.chain().run()
    calls = g.calls
    with pytest.raises(S.ChainPause, match="after 3 ladder steps"):
        g.chain(commit="d" * 40, repin=True, adopt=lambda ph, u: ("c" * 40, "s", "ReplayDivergence")).run()
    assert g.calls == calls                              # units to re-run: nothing runs while paused
    adds = json.loads((tmp_path / "g" / "chain.json").read_text())["adoptions"]
    assert all(set(a["reasons"].values()) == {"ReplayDivergence"} for a in adds)          # fix review L8


def test_repin_that_changes_the_natural_long_share_pauses(tmp_path, monkeypatch):  # fix review nit
    f = Fake(tmp_path)
    assert f.chain().run() == "done"
    monkeypatch.setattr(S, "natural_long_share", lambda: 0.3)
    with pytest.raises(S.ChainPause, match="natural_long_share"):
        f.chain(commit="d" * 40, repin=True, adopt=lambda ph, u: ("c" * 40, "s", True)).run()


# ------------------------------------------------------------------------ second opinion #3 (2026-11-26)
def edited_sources(monkeypatch, rel, old, new):
    real = S.protocol_sources

    def fake(root=None):
        src = real(root)
        assert src[rel].count(old) == 1
        return {**src, rel: src[rel].replace(old, new)}
    monkeypatch.setattr(S, "protocol_sources", fake)


def test_repin_that_changes_behaviour_code_pauses_and_names_it(tmp_path, monkeypatch):   # 2nd op. #3 M1, 4th M2
    f = Fake(tmp_path)
    assert f.chain().run() == "done"
    freeze = json.loads((tmp_path / "s34" / "freeze.json").read_text())
    assert {"configs_sha256", "loop_sha256", "protocol_snapshot", "protocol_sha256"} <= set(freeze)
    assert "protocol_detail" not in freeze and "python" not in freeze                    # 4th opinion L3, L4
    snap = json.loads(S.snapshot_file(tmp_path, "c" * 40).read_text())["files"]
    assert "stage3/feasibility.py" in snap and "configs/rq2_frozen.json" in snap         # 4th opinion M1
    edited_sources(monkeypatch, "stage3/s34.py", "rnd = self._round(\"H\")", "rnd = self._round(\"H\") + 0")
    with pytest.raises(S.ChainPause, match=r"code: stage3/s34.py:Chain._do_H"):
        f.chain(commit="d" * 40, repin=True, adopt=lambda ph, u: ("c" * 40, "s", True)).run()
    assert log_of(f)[-1]["changed"]["changed_code"] == ["stage3/s34.py:Chain._do_H"]


def test_mechanics_changes_are_recorded_without_a_pause(tmp_path, monkeypatch):     # D174, 4th opinion M2
    f = Fake(tmp_path)
    assert f.chain().run() == "done"
    edited_sources(monkeypatch, "stage3/llm/runner.py", 'f"GPU-hours {s[\'gpu_hours\']:.1f} / 60")',
                   'f"GPU-h {s[\'gpu_hours\']:.1f} / 60")')
    assert f.chain(commit="d" * 40, repin=True, adopt=lambda ph, u: ("c" * 40, "s", True)).run() == "done"
    add = json.loads((tmp_path / "chain.json").read_text())["freeze_addenda"][-1]
    assert add["changed"] == {} and add["mechanics_changed"] == ["stage3/llm/runner.py:Runner.progress_line"]
    assert add["snapshot"] == "d" * 40 and S.snapshot_file(tmp_path, "d" * 40).exists()


def test_import_order_does_not_count(tmp_path):                                    # 4th opinion M2
    a = S.protocol_detail({"m.py": "import os\nimport json\nX = 1\n"})
    b = S.protocol_detail({"m.py": "import json\nimport os\nX = 1\n"})
    c = S.protocol_detail({"m.py": "import json\nimport os\nX = 2\n"})
    assert a == b and a["m.py:<module>"] != c["m.py:<module>"]


def test_repin_whose_replays_diverge_pauses(tmp_path):                             # fix review M-b
    f = Fake(tmp_path)
    assert f.chain().run() == "done"
    adopt = lambda ph, u: ("c" * 40, "s", False if ph == "s34-B-r1" else True)
    with pytest.raises(S.ChainPause, match="10 finished units replay differently"):
        f.chain(commit="d" * 40, repin=True, adopt=adopt).run()
    assert len(log_of(f)[-1]["changed"]["replay_diverged"]) == 10


def test_protocol_detail_ignores_comments_and_docstrings_only():                 # 2nd opinion #3, M1
    da = S.protocol_detail({"a.py": '"""m"""\nX = 1\ndef f(x):\n    """doc"""\n    return x + 1   # one\n'})
    db = S.protocol_detail({"a.py": '# c\nX = 1\ndef f(x):\n    """other"""\n    # a comment\n    return x + 1\n'})
    dc = S.protocol_detail({"a.py": 'X = 1\ndef f(x):\n    return x + 2\n'})
    assert da["a.py:f"] == db["a.py:f"] != dc["a.py:f"] and da["a.py:<module>"] == dc["a.py:<module>"]
    k = S.protocol_detail({"a.py": "class K:\n    A = 1\n    def m(self):\n        return 1\n    def n(self):\n"
                                   "        return 2\n"})
    k2 = S.protocol_detail({"a.py": "class K:\n    A = 1\n    def m(self):\n        return 1\n    def n(self):\n"
                                    "        return 3\n"})
    assert [x for x in k if k[x] != k2[x]] == ["a.py:K.n"]                               # 4th opinion M2


PINNED_AST_SHA = "26436a84789897a757fdcb26e8650ac217b61da710d118f32f12e86f17ae7186"   # computed on 3.11/3.12/3.13


def test_canonical_ast_is_pinned():                                               # fix review M-a
    import ast
    src = 'def g(a: int, *, b=None) -> str:\n    return f"{a:>{b}} {a!r:{b}}" if a else ""\n'
    assert S._ast_sha(ast.parse(src)) == PINNED_AST_SHA                # same on Python 3.11, 3.12 and 3.13


def test_paused_recompute_only_loads(tmp_path):                                     # 2nd opinion #3, Low 1
    f = Fake(tmp_path, c0=lambda s: 1)
    with pytest.raises(S.ChainPause):
        f.chain().run()
    calls = f.calls
    with pytest.raises(S.ChainPause, match="after 3 ladder steps"):
        f.chain(commit="d" * 40, repin=True, adopt=lambda ph, u: ("c" * 40, "s", True)).run()
    assert f.calls == calls and f.loads                  # recomputed from stored results; nothing ran


@pytest.mark.parametrize("py", ["python3.11", "python3.12", "python3.13"])
def test_protocol_hashes_equal_across_python_versions(py):                       # fix review M-a
    import shutil
    import subprocess
    exe = shutil.which(py)
    if exe is None:
        pytest.skip(f"{py} is not installed")
    src = Path(S.__file__).resolve().parents[2]
    code = ("import hashlib; from eem_acc.stage3 import s34 as S; "
            "print(hashlib.sha256(S.canon(S.protocol_detail(S.protocol_sources())).encode()).hexdigest())")
    out = subprocess.run([exe, "-c", code],
                         env={"PYTHONPATH": str(src), "PATH": "/usr/bin:/bin"}, capture_output=True, text=True)
    if out.returncode and "ModuleNotFoundError" in out.stderr:
        pytest.skip(f"{py} lacks the project's dependencies")
    import hashlib
    want = hashlib.sha256(S.canon(S.protocol_detail(S.protocol_sources())).encode()).hexdigest()
    assert out.stdout.strip() == want, out.stderr[-500:]


INFRA = {"__init__.py", "stage3/__init__.py", "stage3/agent/__init__.py", "stage3/agent/scripted.py",
         "stage3/llm/__init__.py", "stage3/llm/fsio.py", "stage3/llm/t4.py", "stage3/llm/unit_worker.py",
         "stage3/llm/embed_setup.py", "utils/*.py"}   # I/O, session setup (its backend is frozen), re-exports (6th M1)
#         "__init__.py" also corrects the simulator's clock on Windows; it does nothing on Linux, where the study ran


def _closure(starts):
    """eem_acc files imported (transitively) by `starts`, relative to the package."""
    import ast
    pkg = Path(S.__file__).resolve().parents[1]
    seen, todo = set(), list(starts)
    while todo:
        rel = todo.pop()
        if rel in seen or not (pkg / rel).exists():
            continue
        seen.add(rel)
        here = (pkg / rel).parent
        for node in ast.walk(ast.parse((pkg / rel).read_text())):
            mods = []
            if isinstance(node, ast.ImportFrom):
                base = here
                for _ in range(max(node.level - 1, 0)):
                    base = base.parent
                if node.level == 0:
                    if not (node.module or "").startswith("eem_acc"):
                        continue
                    base, parts = pkg.parent, node.module.split(".")
                else:
                    parts = (node.module or "").split(".") if node.module else []
                target = base.joinpath(*parts)
                mods.append(target)
                mods += [target / a.name for a in node.names]
            elif isinstance(node, ast.Import):
                mods += [pkg.parent.joinpath(*a.name.split(".")) for a in node.names if a.name.startswith("eem_acc")]
            for m in mods:
                for cand in (m.with_suffix(".py"), m / "__init__.py"):
                    if cand.exists() and cand.name in os.listdir(cand.parent):   # exact case, also on Windows
                        todo.append(cand.relative_to(pkg).as_posix())
    return seen


def test_every_behaviour_module_is_frozen():                                      # 4th opinion M1
    from fnmatch import fnmatch
    covered = set(S.protocol_sources())
    missing = sorted(f for f in _closure(["stage3/s34.py", "stage3/s34_platform.py", "stage3/rq3.py",
                                          "stage3/agent/loop.py", "stage3/llm/embed.py", "stage3/llm/llama_backend.py",
                                          "stage3/llm/t4.py"])
                     if f not in covered and not any(fnmatch(f, g) for g in INFRA))
    assert missing == []


def test_an_io_error_during_adoption_is_not_a_divergence(tmp_path):              # 4th opinion L1
    f = Fake(tmp_path)
    assert f.chain().run() == "done"
    adopt = lambda ph, u: ("c" * 40, "s", "CacheError: unreadable cache: OSError" if ph == "s34-B-r1" else True)
    assert f.chain(commit="d" * 40, repin=True, adopt=adopt).run() == "done"     # the units re-ran; no Z
    assert json.loads((tmp_path / "chain.json").read_text())["freeze_addenda"][-1]["changed"] == {}


def test_e_entry_records_python_not_the_freeze(tmp_path):                         # 4th opinion L4
    f = Fake(tmp_path)
    assert f.chain().run() == "done"
    e = [x for x in log_of(f) if x["step"] == "E"][0]
    import platform
    assert e["python"] == platform.python_version()



# ------------------------------------------------------------- fresh-context review of round 4 (2026-11-26)
def repin_d(f, **kw):
    return f.chain(commit="d" * 40, repin=True, adopt=kw.pop("adopt", lambda ph, u: ("c" * 40, "s", True)), **kw)


def test_rule_guards_and_the_checker_are_not_mechanics(tmp_path, monkeypatch):   # fix review M2
    for rel, old, new, name in (
            ("stage3/s34.py", "or d[\"n_tasks\"] > applied[-1][\"n_tasks\"]", "or d[\"n_tasks\"] > 99",
             "stage3/s34.py:_check_gate_answer"),
            ("stage3/s34.py", "return made is not None and verify is True", "return made is not None",
             "stage3/s34.py:_adoptable"),
            ("stage3/s34.py", "if not str(why).startswith(IO_REASONS))", "if False)",
             "stage3/s34.py:Chain._check_freeze_after_repin"),
            ("stage3/llm/llama_backend.py", "def truncate(self, text: str, n: int) -> str:",
             "def truncate(self, text: str, n: int = 1) -> str:", "stage3/llm/llama_backend.py:LlamaTokenizer.truncate")):
        root = tmp_path / name.replace("/", "_").replace(":", "_")
        f = Fake(root)
        assert f.chain().run() == "done"
        with monkeypatch.context() as m:
            edited_sources(m, rel, old, new)
            with pytest.raises(S.ChainPause, match="changes frozen material"):
                repin_d(f).run()
        assert log_of(f)[-1]["changed"]["changed_code"] == [name]


def test_any_replay_failure_but_io_counts_as_divergence(tmp_path):              # fix review M3
    for why, pauses in (("LeftoverRecords: the unit ended early", True), ("KeyError: 'thought'", True),
                        ("OSError: [Errno 5]", False), ("CacheError: unreadable cache: OSError", False)):
        f = Fake(tmp_path / str(abs(hash(why))))
        assert f.chain().run() == "done"
        ch = repin_d(f, adopt=lambda ph, u, w=why: ("c" * 40, "s", w if ph == "s34-A-r1" else True))
        if pauses:
            with pytest.raises(S.ChainPause, match="replay differently"):
                ch.run()
        else:
            assert ch.run() == "done"


def test_snapshot_integrity_and_rebuild(tmp_path, monkeypatch):                 # fix review L1, L2
    f = Fake(tmp_path)
    assert f.chain().run() == "done"
    sf = S.snapshot_file(tmp_path, "c" * 40)
    good = sf.read_text()
    sf.write_text(good.replace("def ", "def  ", 1))                 # edited on Drive after the freeze
    with pytest.raises(S.ChainHalt, match="differs from its recorded sha256"):
        repin_d(f).run()
    sf.unlink()                                                     # lost: rebuilt from git at that commit
    real = S.protocol_sources
    monkeypatch.setattr(S, "sources_at", lambda commit: real())
    assert repin_d(f).run() == "done" and sf.read_text() == good
    other = json.loads(good)
    other["files"]["stage3/s34.py"] += "\n"
    sf.write_text(S.canon(other))
    with pytest.raises(S.ChainHalt, match="differs from the sources"):
        f.chain(commit="d" * 40)._write_snapshot("c" * 40)


def test_sources_at_matches_the_working_tree_for_committed_files():             # fix review L2
    import subprocess
    repo = Path(S.__file__).resolve().parents[3]
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain"], cwd=repo, capture_output=True, text=True).stdout
    a, b = S.sources_at(head), S.protocol_sources()
    if "src/eem_acc/stage3/s34.py" not in dirty:          # the file lists come from that commit's s34.py
        assert set(a) == set(b)
    assert all(a[k] == b[k] for k in a if f"src/eem_acc/{k}" not in dirty and k not in dirty)


def test_missing_data_file_halts(tmp_path, monkeypatch):                           # fix review L3
    monkeypatch.setattr(S, "PROTOCOL_DATA", ("configs/missing.json",))
    with pytest.raises(S.ChainHalt, match="missing"):
        S.protocol_sources()


def test_same_name_definitions_get_their_own_keys():                               # fix review L4
    d1 = S.protocol_detail({"a.py": "def f():\n    return 1\ndef f():\n    return 2\n"})
    d2 = S.protocol_detail({"a.py": "def f():\n    return 9\ndef f():\n    return 2\n"})
    assert set(d1) == {"a.py:f", "a.py:f#2", "a.py:<imports>", "a.py:<module>"} and d1["a.py:f"] != d2["a.py:f"]


def test_a_decision_after_a_repin_past_the_freeze_waits_for_the_z(tmp_path, monkeypatch):   # fix review L5
    real = S.budget_gate

    def gate(*a, **k):                                   # the final gate (after F) pauses
        g = real(*a, **k)
        if k.get("budget", S.BUDGET_HOURS) == S.BUDGET_HOURS and k["selection_done"]:
            return {**g, "fits": False, "pause": "the budget does not fit at 16 tasks per stream (D57, D160)"}
        return g
    monkeypatch.setattr(S, "budget_gate", gate)
    f = Fake(tmp_path, cfg_solved={"cfg2": 15})
    with pytest.raises(S.ChainPause, match="D57"):
        f.chain().run()
    d_pause = log_of(f)[-1]
    edited_sources(monkeypatch, "stage3/s34.py", "def _gate_for(self, paused: dict, cuts: list, n_tasks: int)",
                   "def _gate_for(self, paused: dict, cuts: list, n_tasks: int = 16)")
    ch = repin_d(f)
    with pytest.raises(S.ChainPause, match="Chain._gate_for"):
        ch.apply_user_decision({"answers": d_pause["n"], "action": "gate", "cuts": list(range(12)), "n_tasks": 16},
                               S.log_fingerprint(ch.entries))
    z = log_of(f)[-1]
    assert z["step"] == "Z" and z["resume_pause"] == d_pause["n"] and z["before"] is None
    ch = f.chain(commit="d" * 40)
    ch.apply_user_decision({"answers": z["n"], "action": "accept"}, S.log_fingerprint(ch.entries))
    again = log_of(f)[-1]
    assert again["repeat_of"] == d_pause["n"] and again["pause"] == d_pause["pause"]
    ch = f.chain(commit="d" * 40)
    ch.apply_user_decision({"answers": again["n"], "action": "gate", "cuts": list(range(12)), "n_tasks": 16},
                           S.log_fingerprint(ch.entries))
    assert f.chain(commit="d" * 40).run() == "done"



# ---------------------------------------------------------------------- fifth second opinion (2026-11-26)
def test_result_affecting_methods_are_not_mechanics():                            # D175, 5th opinion M1
    for name in ("stage3/s34_platform.py:Platform._memo", "stage3/s34_platform.py:Platform.verify",
                 "stage3/s34_platform.py:Platform.load", "stage3/s34_platform.py:Platform.run_units",
                 "stage3/s34.py:Chain._units", "stage3/s34.py:Chain._clear_fixed_pause",
                 "stage3/s34.py:Chain.adopt_repinned", "stage3/s34.py:Chain.apply_user_decision",
                 "stage3/s34.py:Chain.record", "stage3/llm/runner.py:code_identity",
                 "stage3/llm/runner.py:Runner._session_mismatch", "stage3/llm/runner.py:write_plan"):
        assert not S.is_mechanics(name), name
    for name in ("stage3/llm/runner.py:Lease.acquire", "stage3/llm/runner.py:Runner.progress_line",
                 "stage3/llm/cache.py:archive", "stage3/llm/canary.py:FileLock.__enter__"):
        assert S.is_mechanics(name), name
    for name in ("stage3/s34.py:write_once", "stage3/s34.py:Chain.save_once", "stage3/llm/cache.py:UnitCache.call",
                 "stage3/llm/cache.py:CachedEmbedder.embed", "stage3/llm/ledger.py:summarise",
                 "stage3/llm/ledger.py:profile", "stage3/llm/canary.py:session_env",
                 "stage3/llm/canary.py:EpochStore.resolve"):                                 # 6th opinion M1, L4
        assert not S.is_mechanics(name), name
    keys = set(S.protocol_detail(S.protocol_sources()))
    assert all(any(__import__("fnmatch").fnmatchcase(k, m) for k in keys) for m in S.MECHANICS)   # no dead entries


def _paused_at_final_gate(tmp_path, monkeypatch):
    real = S.budget_gate

    def gate(*a, **k):
        g = real(*a, **k)
        if k.get("budget", S.BUDGET_HOURS) == S.BUDGET_HOURS and k["selection_done"]:
            return {**g, "fits": False, "pause": "the budget does not fit at 16 tasks per stream (D57, D160)"}
        return g
    monkeypatch.setattr(S, "budget_gate", gate)
    f = Fake(tmp_path, cfg_solved={"cfg2": 15})
    with pytest.raises(S.ChainPause, match="D57"):
        f.chain().run()
    return f, log_of(f)[-1]


def test_interrupting_z_then_another_repin_reopens_the_pause(tmp_path, monkeypatch):   # 5th opinion M2
    f, d_pause = _paused_at_final_gate(tmp_path, monkeypatch)
    with monkeypatch.context() as m:
        edited_sources(m, "stage3/s34.py", "def _gate_for(self, paused: dict, cuts: list, n_tasks: int)",
                       "def _gate_for(self, paused: dict, cuts: list, n_tasks: int = 16)")
        with pytest.raises(S.ChainPause, match="Chain._gate_for"):
            repin_d(f).run()
    z = log_of(f)[-1]
    assert z["step"] == "Z" and z["resume_pause"] == d_pause["n"]
    ch = f.chain(commit="e" * 40, repin=True, adopt=lambda ph, u: ("d" * 40, "s", True))   # the fix is reverted
    with pytest.raises(S.ChainPause, match="D57"):
        ch.run()
    again = log_of(f)[-1]
    assert again["repeat_of"] == d_pause["n"] and again["answers"] == z["n"] and again["z_decision"]["action"] == "repin"
    ch = f.chain(commit="e" * 40)
    ch.apply_user_decision({"answers": again["n"], "action": "gate", "cuts": list(range(12)), "n_tasks": 16},
                           S.log_fingerprint(ch.entries))
    assert f.chain(commit="e" * 40).run() == "done"


def test_repin_and_decision_in_one_session_still_see_divergence(tmp_path, monkeypatch):   # 5th opinion M3
    f, d_pause = _paused_at_final_gate(tmp_path, monkeypatch)
    ch = f.chain(commit="d" * 40, repin=True, adopt=lambda ph, u: ("c" * 40, "s", False if ph == "s34-B-r1" else True))
    with pytest.raises(S.ChainPause, match="10 finished units replay differently"):
        ch.apply_user_decision({"answers": d_pause["n"], "action": "gate", "cuts": list(range(12)), "n_tasks": 16},
                               S.log_fingerprint(ch.entries))


def test_x_pause_answered_by_repin_and_rerun_together(tmp_path):                 # 5th opinion L1
    f = Fake(tmp_path)
    f.heal_on_retry = False
    f.fail = {("s34-B-r1", "C2")}
    with pytest.raises(S.ChainRetry):
        f.chain().run()
    with pytest.raises(S.ChainPause):
        f.chain(runtime="rt2").run()
    x = log_of(f)[-1]
    f.heal_on_retry = True
    ch = f.chain(runtime="rt3", commit="d" * 40, repin=True, adopt=lambda ph, u: ("c" * 40, "s", True))
    e = ch.apply_user_decision({"answers": x["n"], "action": "rerun"}, S.log_fingerprint(ch.entries))
    assert e["decision"]["action"] == "repin"          # the re-pin already answered it; no halt
    assert f.chain(runtime="rt3", commit="d" * 40).run() == "done"


def test_backend_change_after_the_freeze_pauses(tmp_path):                        # 5th opinion M4
    f = Fake(tmp_path)
    fx = lambda b: (lambda s: {"template_set_sha256": S.template_set_sha(), "backend_sha256": b})
    assert f.chain(freeze_extra=fx("n_batch=512")).run() == "done"
    with pytest.raises(S.ChainPause, match="backend_sha256"):
        repin_d(f, freeze_extra=fx("n_batch=256")).run()


def test_sources_at_an_unreachable_commit_halts_clearly():                        # 5th opinion L2
    with pytest.raises(S.ChainHalt, match="restore s34/protocol/"):
        S.sources_at("0" * 40)


def test_a_decision_answered_by_a_repin_stays_a_no_op_later(tmp_path):            # 5th opinion L1 (follow-up)
    f = Fake(tmp_path)
    f.heal_on_retry = False
    f.fail = {("s34-B-r1", "C2")}
    with pytest.raises(S.ChainRetry):
        f.chain().run()
    with pytest.raises(S.ChainPause):
        f.chain(runtime="rt2").run()
    x = log_of(f)[-1]
    f.heal_on_retry = True
    ch = f.chain(runtime="rt3", commit="d" * 40, repin=True, adopt=lambda ph, u: ("c" * 40, "s", True))
    d = {"answers": x["n"], "action": "rerun"}
    ch.apply_user_decision(d, S.log_fingerprint(ch.entries))
    assert f.chain(runtime="rt3", commit="d" * 40).run() == "done"
    later = f.chain(runtime="rt4", commit="d" * 40)              # USER_DECISION still set in the notebook
    assert later.apply_user_decision(d, "stale")["decision"]["action"] == "repin"


def test_double_reopen_keeps_a_clean_copy_and_superseded_decision_is_a_no_op(tmp_path, monkeypatch):  # review
    f, d_pause = _paused_at_final_gate(tmp_path, monkeypatch)
    gate = {"answers": d_pause["n"], "action": "gate", "cuts": list(range(12)), "n_tasks": 16}
    with monkeypatch.context() as m:
        edited_sources(m, "stage3/s34.py", "def _gate_for(self, paused: dict, cuts: list, n_tasks: int)",
                       "def _gate_for(self, paused: dict, cuts: list, n_tasks: int = 16)")
        ch = repin_d(f)
        with pytest.raises(S.ChainPause, match="Chain._gate_for"):
            ch.apply_user_decision(gate, S.log_fingerprint(ch.entries))     # the Z pre-empts the gate answer
        z1 = log_of(f)[-1]
        assert f.chain(commit="d" * 40).apply_user_decision(gate, "stale")["n"] == z1["n"]   # a no-op later
        ch = f.chain(commit="d" * 40)
        acc = {"answers": z1["n"], "action": "accept"}
        r1 = ch.apply_user_decision(acc, S.log_fingerprint(ch.entries))
        assert f.chain(commit="d" * 40).apply_user_decision(acc, "stale")["n"] == r1["n"]     # re-sent accept: no-op
    with monkeypatch.context() as m:
        edited_sources(m, "stage3/s34.py", "def _gate_for(self, paused: dict, cuts: list, n_tasks: int)",
                       "def _gate_for(self, paused: dict, cuts: list, n_tasks: int = 15)")
        with pytest.raises(S.ChainPause, match="Chain._gate_for"):
            f.chain(commit="e" * 40, repin=True, adopt=lambda ph, u: ("d" * 40, "s", True)).run()
    with monkeypatch.context() as m:                     # back to the accepted state: the pause re-opens
        edited_sources(m, "stage3/s34.py", "def _gate_for(self, paused: dict, cuts: list, n_tasks: int)",
                       "def _gate_for(self, paused: dict, cuts: list, n_tasks: int = 16)")
        with pytest.raises(S.ChainPause, match="D57"):
            f.chain(commit="g" * 40, repin=True, adopt=lambda ph, u: ("e" * 40, "s", True)).run()
    r2 = log_of(f)[-1]
    assert r2["repeat_of"] == d_pause["n"] and "user_decision" not in r2 and r2["z_decision"]["action"] == "repin"



# ---------------------------------------------------------------------- sixth second opinion (2026-11-27)
def test_fix_pause_after_a_code_change_can_be_answered_with_rerun(tmp_path, monkeypatch):   # 6th opinion M2
    f = Fake(tmp_path)
    assert f.chain().run() == "done"
    f.heal_on_retry = False
    f.statuses = lambda phase, u, retry: "failed" if phase == "s34-B-r1" and u.condition == "C2" else None
    edited_sources(monkeypatch, "stage3/s34.py", "rnd = self._round(\"H\")", "rnd = self._round(\"H\") + 0")
    adopt = lambda ph, u: ("c" * 40, "s", "False" if ph == "s34-B-r1" else True)
    with pytest.raises(S.ChainRetry):
        repin_d(f, adopt=adopt).run()
    with pytest.raises(S.ChainPause, match="after a retry"):
        f.chain(commit="d" * 40, runtime="rt2").run()
    x = log_of(f)[-1]
    f.statuses = None
    ch = f.chain(commit="d" * 40, runtime="rt2")
    ch.apply_user_decision({"answers": x["n"], "action": "rerun"}, S.log_fingerprint(ch.entries))   # no halt
    with pytest.raises(S.ChainPause, match="Chain._do_H"):        # the Z comes after the step re-ran
        f.chain(commit="d" * 40, runtime="rt2").run()


def test_backend_compared_every_session_after_the_freeze(tmp_path):             # 6th opinion L2 (D176)
    f = Fake(tmp_path)
    fx = lambda w: (lambda s: {"template_set_sha256": S.template_set_sha(), "backend_sha256": w,
                               "backend": {"wheel_sha256": w}})
    assert f.chain(freeze_extra=fx("w1")).run() == "done"
    assert f.chain(freeze_extra=fx("w1")).run() == "done"          # same commit, same backend: nothing
    with pytest.raises(S.ChainPause, match=r"this session at c{7} differs in frozen material \(backend_sha256; "
                                           r"backend: wheel_sha256 \(wheel_sha256 differs"):
        f.chain(freeze_extra=fx("w2")).run()                       # same commit, rebuilt wheel
    z = log_of(f)[-1]
    answer(f, {"answers": z["n"], "action": "accept"}, freeze_extra=fx("w2"))
    assert f.chain(freeze_extra=fx("w2")).run() == "done"


def test_decision_without_answers_is_refused_and_reopened_number_named(tmp_path, monkeypatch):   # 6th L3
    f, d_pause = _paused_at_final_gate(tmp_path, monkeypatch)
    with pytest.raises(ValueError, match="needs 'answers'"):
        f.chain().apply_user_decision({"action": "accept"}, None)
    logs = []
    with monkeypatch.context() as m:
        edited_sources(m, "stage3/s34.py", "def _gate_for(self, paused: dict, cuts: list, n_tasks: int)",
                       "def _gate_for(self, paused: dict, cuts: list, n_tasks: int = 16)")
        with pytest.raises(S.ChainPause):
            repin_d(f).run()
        z = log_of(f)[-1]
        answer(f, {"answers": z["n"], "action": "accept"}, commit="d" * 40)
        ch = f.chain(commit="d" * 40)
        ch.log = logs.append
        ch.apply_user_decision({"answers": d_pause["n"], "action": "gate", "cuts": list(range(12)), "n_tasks": 16},
                               "stale")
    assert any(f"open again as n={log_of(f)[-1]['n']}" in m for m in logs)



def test_accepted_divergence_not_listed_again_and_new_modules_grouped(tmp_path, monkeypatch):   # round-6 review
    f = Fake(tmp_path)
    fx = lambda w: (lambda s: {"template_set_sha256": S.template_set_sha(), "backend_sha256": w,
                               "backend": {"wheel_sha256": w}})
    assert f.chain(freeze_extra=fx("w1")).run() == "done"
    adopt = lambda ph, u: ("c" * 40, "s", "False" if ph == "s34-A-r1" else True)
    with pytest.raises(S.ChainPause, match="6 finished units replay differently"):
        repin_d(f, adopt=adopt, freeze_extra=fx("w1")).run()
    answer(f, {"answers": log_of(f)[-1]["n"], "action": "accept"}, commit="d" * 40, freeze_extra=fx("w1"))
    with pytest.raises(S.ChainPause) as e:                       # the wheel is rebuilt later at the same commit
        f.chain(commit="d" * 40, freeze_extra=fx("w2")).run()
    assert "replay differently" not in str(e.value) and "wheel_sha256" in str(e.value)
    g = Fake(tmp_path / "g")
    assert g.chain().run() == "done"
    real = S.protocol_sources
    monkeypatch.setattr(S, "protocol_sources", lambda root=None: {**real(root), "stage3/llm/new_mod.py": "def f():\n"
                                                                  "    return 1\n"})
    with pytest.raises(S.ChainPause, match="newly frozen: new_mod.py") as e:
        repin_d(g).run()
    assert "code:" not in str(e.value)


def test_reopened_twice_names_the_last_open_pause(tmp_path, monkeypatch):           # round-6 review L3
    f, d_pause = _paused_at_final_gate(tmp_path, monkeypatch)
    gate = {"answers": d_pause["n"], "action": "gate", "cuts": list(range(12)), "n_tasks": 16}
    with monkeypatch.context() as m:
        edited_sources(m, "stage3/s34.py", "def _gate_for(self, paused: dict, cuts: list, n_tasks: int)",
                       "def _gate_for(self, paused: dict, cuts: list, n_tasks: int = 16)")
        with pytest.raises(S.ChainPause):
            repin_d(f).run()
        z1 = log_of(f)[-1]
        ch = f.chain(commit="d" * 40)
        r1 = ch.apply_user_decision({"answers": z1["n"], "action": "accept"}, S.log_fingerprint(ch.entries))
    with monkeypatch.context() as m:
        edited_sources(m, "stage3/s34.py", "def _gate_for(self, paused: dict, cuts: list, n_tasks: int)",
                       "def _gate_for(self, paused: dict, cuts: list, n_tasks: int = 15)")
        with pytest.raises(S.ChainPause):
            f.chain(commit="e" * 40, repin=True, adopt=lambda ph, u: ("d" * 40, "s", True)).run()
    with monkeypatch.context() as m:
        edited_sources(m, "stage3/s34.py", "def _gate_for(self, paused: dict, cuts: list, n_tasks: int)",
                       "def _gate_for(self, paused: dict, cuts: list, n_tasks: int = 16)")
        with pytest.raises(S.ChainPause):
            f.chain(commit="g" * 40, repin=True, adopt=lambda ph, u: ("e" * 40, "s", True)).run()
        r2 = log_of(f)[-1]
        logs = []
        ch = f.chain(commit="g" * 40)
        ch.log = logs.append
        ch.apply_user_decision(gate, "stale")
        assert logs == [f"[s34] USER_DECISION for pause n={d_pause['n']}: the pause is open again as n={r2['n']}; "
                        "answer that number"]
        logs.clear()
        ch.apply_user_decision({**gate, "answers": r1["n"]}, "stale")
        assert f"open again as n={r2['n']}" in logs[0]


# --------------------------------------------------------------------- seventh second opinion (2026-11-27)
def test_notebook_is_frozen():                                                    # 7th opinion M1, 8th L1
    src = S.protocol_sources()
    assert {"notebooks/05_s34.ipynb", "configs/canary_prompts.json", "configs/t4_pins.json"} <= set(src)


def test_canary_rerun_is_frozen_and_fresh():                                      # 8th opinion L2
    from eem_acc.stage3.llm import canary as C
    calls = []

    class B:
        def generate(self, messages, kind, grammar, max_tokens):
            calls.append(kind)
            return type("G", (), {"text": "x", "n_in": 1, "n_out": 1, "finish_reason": "stop"})()
    prompts = [{"messages": [{"role": "user", "content": "a"}], "kind": "action", "grammar": None,
                "max_tokens": 8}] * 2
    fp = C.rerun_fingerprint(B(), prompts)
    assert len(fp) == 64 and len(calls) >= 2 and not S.is_mechanics("stage3/llm/canary.py:rerun_fingerprint")


def test_backend_z_cleared_by_restoring_and_accept_records_current(tmp_path):    # 7th opinion L1
    f = Fake(tmp_path)
    fx = lambda w: (lambda s: {"template_set_sha256": S.template_set_sha(), "backend_sha256": w,
                               "backend": {"wheel_sha256": w}})

    def chain(w, cur=None):
        ch = f.chain(freeze_extra=fx(w))
        ch.backend_extra = lambda: {"backend_sha256": cur or w, "backend": {"wheel_sha256": cur or w}}
        return ch
    assert chain("w1").run() == "done"
    with pytest.raises(S.ChainPause, match="wheel_sha256"):
        chain("w2").run()
    assert chain("w1").run() == "done"                   # the original wheel is back: the Z is cleared, no accept
    assert log_of(f)[-1]["step"] in ("U", "G") and "freeze_addenda" not in json.loads((tmp_path / "chain.json")
                                                                                        .read_text())
    with pytest.raises(S.ChainPause, match="wheel_sha256"):
        chain("w2").run()
    z = log_of(f)[-1]
    ch = chain("w3")                                     # accepted in a session with yet another wheel
    ch.apply_user_decision({"answers": z["n"], "action": "accept"}, S.log_fingerprint(ch.entries))
    add = json.loads((tmp_path / "chain.json").read_text())["freeze_addenda"][-1]
    assert add["hashes"]["backend_sha256"] == "w2"       # what the user saw, not w3 (review r7 M1)
    with pytest.raises(S.ChainPause, match="wheel_sha256"):
        chain("w3").run()                                # w3 is shown in its own Z
    z = log_of(f)[-1]
    ch = chain("w2")                                     # accepted while w2 (the accepted one) is back in use
    ch.apply_user_decision({"answers": z["n"], "action": "accept"}, S.log_fingerprint(ch.entries))
    assert json.loads((tmp_path / "chain.json").read_text())["freeze_addenda"][-1]["hashes"]["backend_sha256"] == "w2"


def test_session_env_retries_the_gpu_query(monkeypatch):                         # 7th opinion L2
    import subprocess as sp
    import eem_acc.stage3.llm.canary as C
    import pathlib
    out = iter(["", "Tesla T4, 550.54"])
    monkeypatch.setattr(sp, "run", lambda *a, **k: type("R", (), {"stdout": next(out), "returncode": 0})())
    import os
    monkeypatch.setattr(pathlib.Path, "exists", lambda self: True if self.as_posix() == "/dev/nvidia0" else
                        os.path.exists(str(self)))
    monkeypatch.setattr("time.sleep", lambda s: None)
    env = C.session_env()
    assert env["gpu"] == "Tesla T4" and env["driver"] == "550.54"
    for bad in ("", "NVIDIA-SMI has failed because it couldn't communicate, with the driver"):   # review r7 L3
        monkeypatch.setattr(sp, "run", lambda *a, b=bad, **k: type("R", (), {"stdout": b, "returncode": 0})())
        with pytest.raises(RuntimeError, match="three times on a GPU runtime"):
            C.session_env()
    monkeypatch.setattr(sp, "run", lambda *a, **k: type("R", (), {"stdout": "Tesla T4, 1", "returncode": 9})())
    with pytest.raises(RuntimeError):
        C.session_env()


def test_notebook_hash_is_per_code_cell_without_markdown_or_nb_version():          # review r7 L4
    nb = lambda md, ver, code: json.dumps({"cells": [{"cell_type": "markdown", "source": md},
                                                     {"cell_type": "code", "source": f"NB_VERSION = '{ver}'\nX = 1"},
                                                     {"cell_type": "code", "source": code}]})
    a = S.protocol_detail({"n.ipynb": nb("intro", "v1", "print(1)  # c")})
    b = S.protocol_detail({"n.ipynb": nb("other intro", "v2", "print(1)")})
    c = S.protocol_detail({"n.ipynb": nb("intro", "v1", "print(2)")})
    assert a == b and [k for k in a if a[k] != c[k]] == ["n.ipynb:cell1"]


def test_sources_at_uses_that_commits_own_lists():                                 # review r7 L2
    files, data = S._lists_at('PROTOCOL_FILES = ("a.py", "b/*.py")\nPROTOCOL_DATA = ("c.json",)\nX = 1\n')
    assert files == ("a.py", "b/*.py") and data == ("c.json",)
    import subprocess
    repo = Path(S.__file__).resolve().parents[3]
    r = subprocess.run(["git", "cat-file", "-e", "6ad55ac"], cwd=repo, capture_output=True)
    if r.returncode:
        pytest.skip("6ad55ac is not in this checkout")
    assert "notebooks/05_s34.ipynb" not in S.sources_at("6ad55ac") and "stage3/llm/cache.py" not in S.sources_at(
        "6ad55ac")

