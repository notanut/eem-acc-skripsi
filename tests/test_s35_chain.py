"""S3.5 Part 2 (docs/s35_spec.md sections 10-18): units and plans, the preflight (D188), the budget rule (D184, D193,
D196), accept_failed (D186), the W gate (D212), AP, the blinded bundle (D189, D200), re-pins (D166, Z), and an end-to-end
CPU run on the real runner with the scripted backend.

No agent runs on a held-out test seed here: rule tests use a fake platform (nothing runs), and the end-to-end run
patches the seeds to dev seeds 1900-1903 / 5090-5092 with split 'dev'."""
import json
import re
from pathlib import Path

import pytest

from eem_acc.stage3 import s34 as S34
from eem_acc.stage3 import s35 as S35
from eem_acc.stage3.agent import ScriptedBackend
from eem_acc.stage3.analysis import data as D, report
from eem_acc.stage3.llm import runner as R
from eem_acc.stage3.llm.t4 import Sections

from test_s33_runner import TOK, header, runner

EV = json.loads(S35.S34_EVIDENCE.read_text())
SET = S34.Settings(**EV["freeze"]["settings"])
CFG = EV["selection"]["params"]
COSTS = [e for e in EV["log"] if e["step"] == "D" and "decision" in e][-1]["decision"]["costs"]
C, D2 = "c" * 40, "d" * 40
FE = {"suite_version": "s", "template_set_sha256": "t", "system_prompt_sha256": "p", "backend_sha256": "b",
      "prompt_sha256": "q", "parser_version": "v", "rq3_version": "r", "sim_version": "6", "backend": {"x": 1}}
IDS = re.compile(r"-rq[13]-(?:sp)?s\d{4}")


def s34_drive(root: Path) -> None:
    """The S3.4 chain and freeze on Drive as the committed evidence records them."""
    (root / "s34").mkdir(parents=True, exist_ok=True)
    (root / "s34" / "chain.json").write_text(json.dumps({"log": EV["log"], "selection": EV["selection"],
                                                         "freeze_addenda": EV["freeze_addenda"]}))
    (root / "s34" / "freeze.json").write_text(json.dumps(EV["freeze"], indent=1, sort_keys=True))


@pytest.fixture
def no_d188(monkeypatch):
    monkeypatch.setattr(S35.TestChain, "_s34_behaviour_diff", lambda self, inp: [])


# ------------------------------------------------------------------------------------------------------- units (10, 11)
def test_t_blocks_follow_d63_and_the_runner_order():
    blocks = S35.t_blocks(SET, CFG)
    assert len(blocks) == 8 and sum(map(len, blocks)) == 101
    flat = [(u.rq, u.seed, u.condition, u.window) for b in blocks for u in b]
    ref = [(u.rq, u.seed, u.condition, u.window) for u in R.test_phase_units(list(S35.RQ1_SEEDS),
                                                                              list(S35.RQ3_SEEDS), 1)]
    assert flat == ref                                    # the runner's order with shuffle version 1, cut into blocks
    for k, b in enumerate(blocks[:7]):
        assert {u.seed for u in b if u.rq == "rq1"} == {2000 + 2 * k, 2001 + 2 * k}
        assert {u.seed for u in b if u.rq == "rq3"} == {4000 + k}
        assert [u.rq for u in b] == sorted([u.rq for u in b])            # 2 streams, then the RQ3 seed
    assert {u.seed for u in blocks[7]} == {4007, 4008, 4009} and {u.rq for u in blocks[7]} == {"rq3"}
    ou = sorted(u.seed for b in blocks for u in b if u.condition == "C2-OU")
    assert ou == [2000, 2001, 2002, 2003, 2004]
    for k, b in enumerate(blocks, 1):
        for u in b:                                       # spec section 10: cfg5, W1, the plan's phase, no tag
            assert u.phase == f"s35-T-b{k:02d}" and u.split == "test" and u.tag == "" and u.n_tasks == 20
            assert dict(u.params) == {"docs_wording": "W1", "k": 5, "k_s": 3, "theta_link": 0.65}
            assert u.stream == SET.stream() == ()
    cells = {(u.seed, u.condition, u.window) for b in blocks for u in b if u.rq == "rq3"}
    assert cells == {(s, c, w) for s in S35.RQ3_SEEDS for c, w in S35.RQ3_CELLS}


def test_s_tiers_are_the_spec_table():
    tiers = S35.s_tiers(SET, CFG)
    want = [{("rq1", c, s) for c in ("R", "A2", "AN") for s in (2000, 2001, 2002)}
            | {("sp", c, s) for c in ("C0", "C2") for s in (3000, 3001, 3002)},
            {("rq1", c, s) for c in ("F", "A1") for s in (2000, 2001, 2002)},
            {("rq3", "C2+fixed4", s) for s in range(4000, 4005)},
            {("rq3s", f"{c}+{w}", s) for c, w in S35.RQ3_CELLS for s in (4000, 4001, 4002)},
            {("rq3s", f"{c}+{w}", s) for c, w in S35.RQ3_CELLS for s in (4003, 4004)},
            {("sp", c, s) for c in ("C0", "C2") for s in (3003, 3004)},
            {("rq1", c, s) for c in ("F", "AN") for s in (2003, 2004)},
            {("rq1", c, s) for c in ("A1", "A2") for s in (2003, 2004)},
            {("rq1", "R", s) for s in (2003, 2004)},
            {("rq3", "C2+fixed4", s) for s in range(4005, 4010)},
            {("rq3", "C2-private+acc", s) for s in range(4000, 4005)}]

    def key(u):
        k = "rq3s" if u.tag == "sens" else u.kind
        return (k, u.condition if u.rq == "rq1" else f"{u.condition}+{u.window}", u.seed)
    assert [{key(u) for u in t} for t in tiers] == want
    assert [len(t) for t in tiers] == [len(w) for w in want] and sum(map(len, tiers)) == 70
    for k, t in enumerate(tiers, 1):
        seeds = [u.seed for u in t]
        assert seeds == sorted(seeds)                     # grouped by seed
        for u in t:
            assert u.phase == f"s35-S-t{k:02d}"
            p = dict(u.params)
            assert p.pop("llm_time_scale", None) == (1 / 3 if u.tag == "sens" else None)
            assert p == {"docs_wording": "W1", "k": 5, "k_s": 3, "theta_link": 0.65}
    assert S35.s_tiers(SET, CFG) == tiers                 # the seeded shuffle is repeatable
    # the totals of spec section 10's table, with T: 171 units
    allu = [u for t in tiers for u in t] + [u for b in S35.t_blocks(SET, CFG) for u in b]
    assert len(allu) == 171 and len({u.unit_id for u in allu}) == 171


def test_projection_by_hand():
    us = [R.Unit("p", "rq1", "test", "rq1", 1, "C0"), R.Unit("p", "rq1", "test", "rq1", 1, "AN"),
          R.Unit("p", "rq1", "test", "sp", 1, "C2"), R.Unit("p", "rq3", "test", "rq3", 1, "C0", "acc")]
    c = {"c0": 36.0, "c2": 72.0, "an": 90.0, "rq3": 54.0, "gap_s": 18.0, "setup_s": 360.0,
         "unit_hours_per_session": 0.5}
    tasks_h = 20 * (36 + 90 + 54 + 54) / 3600             # sp = (36 + 72) / 2
    assert S35.projection(us, c) == round(tasks_h + 4 * 18 / 3600 + 3 * 360 / 3600, 4)   # 1.3 h -> 3 sessions
    assert S35.projection(us, c, setups=1) == round(tasks_h + 4 * 18 / 3600 + 360 / 3600, 4)
    assert [S35.cost_class(u) for u in us] == ["c0", "an", "sp", "rq3"]
    assert S35.cost_class(R.Unit("p", "rq1", "test", "rq1", 1, "R")) == "c0"
    assert S35.cost_class(R.Unit("p", "rq1", "test", "rq1", 1, "C2-OU")) == "c2"


def test_analysis_phase_maps_blocks_and_tiers():
    assert S35.analysis_phase("s35-T-b03") == "s35-T" and S35.analysis_phase("s35-S-t11") == "s35-S"
    assert S35.analysis_phase("s34-B-r1") == "s34-B-r1"


# ---------------------------------------------------------------------------------------------- S3.4 inputs (section 1)
def test_s34_inputs_checked_against_the_evidence(tmp_path):
    s34_drive(tmp_path)
    inp = S35.s34_inputs(tmp_path)
    assert inp["settings"] == EV["freeze"]["settings"] and inp["params"] == CFG and inp["config"] == "cfg5"
    assert inp["costs"] == COSTS and inp["s34_snapshot"] == EV["freeze_addenda"][-1]["snapshot"]
    f = tmp_path / "s34" / "freeze.json"
    f.write_text(f.read_text().replace('"n_tasks": 20', '"n_tasks": 20 '))          # another file: refused
    with pytest.raises(S34.ChainHalt, match="freeze_file"):
        S35.s34_inputs(tmp_path)
    s34_drive(tmp_path)
    ch = json.loads((tmp_path / "s34" / "chain.json").read_text())
    ch["log"] = ch["log"][:-1]
    (tmp_path / "s34" / "chain.json").write_text(json.dumps(ch))
    with pytest.raises(S34.ChainHalt, match="log_fingerprint"):
        S35.s34_inputs(tmp_path)


def test_d188_s34_code_is_unchanged_since_s34s_last_snapshot(tmp_path):
    """The real D188 comparison: S3.4's last accepted snapshot is rebuilt from git (its sha256 must match the
    recorded one) and compared with the current S3.4 behaviour code. Expected: no difference (S3.5 adds files only)."""
    s34_drive(tmp_path)
    ch = TestChainFake(tmp_path).chain
    assert ch._s34_behaviour_diff(S35.s34_inputs(tmp_path)) == []


# -------------------------------------------------------------------------------------------- the fake platform chain
class TestChainFake:
    """A TestChain on a fake platform: units 'run' instantly with a scripted status (nothing executes)."""
    __test__ = False

    def __init__(self, root, commit=C, used=12.0, runtime="rt-a", fail=None, replay=(True, {}), repin=False,
                 analyse=None, adopt_not=None, adopt_reason="header differs: ['torch']"):
        """`fail`: unit id -> a status (for good) or a list of statuses (one per run; then done); `adopt_not`: unit ids
        a re-pin does not adopt (they then load as not done until they run again)."""
        self.root, self.used, self.fail = Path(root), used, dict(fail or {})
        self.calls: list[tuple[str, int, bool]] = []
        self.marks: list[tuple] = []
        self.adopt_not, self.lost, self.adopt_reason = set(adopt_not or ()), set(), adopt_reason
        self.state: dict[str, str] = {}                   # unit id -> status of its last run (what a load sees)
        sec = Sections(self.root / "s35" / "chain.json", stamp={"commit": commit, "nb_version": commit[:4]},
                       repin=repin)
        self.logs: list[str] = []
        self.chain = S35.TestChain(sec, self.root, self.run_units, self.metrics, lambda r: (True, 0),
                                   lambda: self.used() if callable(self.used) else self.used, lambda: {},
                                   lambda s: dict(FE), log=self.logs.append,
                                   runtime=runtime, s34_replay=lambda: replay, analyse=analyse or fake_analyse,
                                   signatures=lambda ph, ids: {"ValueError: boom": len(ids)},
                                   mark=lambda *a, **k: self.marks.append(a),
                                   adopt=self.adopt if adopt_not is not None else None)

    def adopt(self, phase, u):
        if u.unit_id in self.adopt_not:
            self.lost.add(u.unit_id)                      # not adopted: loads as not done until it runs again
            return C, "sha", self.adopt_reason
        return C, "sha", True

    def run_units(self, phase, units, meta, retry=False, load_only=False):
        if not load_only:
            self.calls.append((phase, len(units), retry))
        out = []
        for u in units:
            if load_only:
                st = "not_done" if u.unit_id in self.lost else self.state.get(u.unit_id, "not_done")
            else:
                st = self.fail.get(u.unit_id)
                if isinstance(st, list):
                    st = st.pop(0) if st else None
                self.lost.discard(u.unit_id)
                self.state[u.unit_id] = st or "done"
            st = None if st == "done" else st
            out.append({"unit": u.to_json(), "status": st} if st else {"unit": u.to_json(), "run": {}})
        return out

    @staticmethod
    def metrics(r):
        return {"unit_id": R.Unit.from_json(r["unit"]).unit_id, "status": r.get("status", "done")}

    def run(self):
        return self.chain.run()

    def answer(self, **d):
        p = self.chain.entries[-1]
        return self.chain.apply_user_decision({"answers": p["n"], **d}, S34.log_fingerprint(self.chain.entries))


def fake_analyse(blocks, accepted):
    return {"primary_hash": "h" * 64, "primary_sha256": "s" * 64, "versions": {}, "n_units": sum(map(len, blocks)),
            "n_done": 0, "n_failed": 0, "n_not_done": 0, "exported": 0}


def fake(root, **kw):
    s34_drive(Path(root))
    return TestChainFake(root, **kw)


def run_until_pause(f):
    with pytest.raises(S34.ChainPause):
        f.run()
    return f.chain.entries[-1]


def test_preflight_writes_the_freeze_and_every_plan(tmp_path, no_d188):
    f = fake(tmp_path)
    p = run_until_pause(f)
    assert p["step"] == "W"                               # T and H ran (nothing over budget), then the D212 gate
    steps = [e["step"] for e in f.chain.entries]
    assert steps == ["P"] + ["T"] * 8 + ["H", "W"]
    fz = json.loads((tmp_path / "s35" / "freeze.json").read_text())
    fsha = f.chain.entries[0]["freeze_sha256"]
    assert fz["commit"] == C and fz["s34"]["costs"] == COSTS and fz["s_rules"][0] == "D185"
    assert fz["reserved_tier1"] == S35.projection(S35.s_tiers(SET, CFG)[0], COSTS, setups=1)
    assert fz["block_cost"] == [S35.projection(b, COSTS) for b in S35.t_blocks(SET, CFG)]
    assert set(fz["protocol_files"]) >= {"stage3/s35.py", "stage3/analysis/report.py", "notebooks/06_s35.ipynb",
                                         "configs/s35_pins.json", "stage3/s34.py"}
    assert fz["analysis_detail"] and all(k.startswith("stage3/analysis/") for k in fz["analysis_detail"])
    plans = sorted((tmp_path / "plans").glob("s35-*.json"))
    assert [p.stem for p in plans] == [f"s35-S-t{k:02d}" for k in range(1, 12)] + [f"s35-T-b{k:02d}"
                                                                                  for k in range(1, 9)]
    for pf in plans:                                      # D182: the freeze's sha in every plan's meta; blind
        plan = json.loads(pf.read_text())
        assert plan["blind"] is True and plan["meta"] == {"freeze_sha256": fsha} and plan["frozen_commit"] == C
    assert [c[0] for c in f.calls] == [f"s35-T-b{j:02d}" for k in range(1, 9) for j in range(1, k + 1)] + \
        [f"s35-T-b{k:02d}" for k in range(1, 9)]          # each block once, earlier blocks swept again; H sweeps all
    assert not any(c[0].startswith("s35-S") for c in f.calls)
    f.chain.verify_log()


def test_verify_log_refuses_a_changed_plan_or_freeze(tmp_path, no_d188):
    f = fake(tmp_path)
    run_until_pause(f)
    pf = tmp_path / "plans" / "s35-S-t03.json"
    plan = json.loads(pf.read_text())
    R.write_plan(tmp_path, "s35-S-t03", [R.Unit.from_json(u) for u in plan["units"]], 2, frozen_commit=C,
                 blind=True, meta={"freeze_sha256": "x"})
    with pytest.raises(S34.ChainHalt, match="s35-S-t03"):
        f.chain.verify_log()
    R.write_plan(tmp_path, "s35-S-t03", [R.Unit.from_json(u) for u in plan["units"]], 3, frozen_commit=C,
                 blind=False, meta=plan["meta"])
    with pytest.raises(S34.ChainHalt, match="blind"):
        f.chain.verify_log()
    R.write_plan(tmp_path, "s35-S-t03", [R.Unit.from_json(u) for u in plan["units"]], 4, frozen_commit=C,
                 blind=True, meta=plan["meta"])
    f.chain.verify_log()
    ff = tmp_path / "s35" / "freeze.json"
    ff.write_text(ff.read_text() + " ")
    with pytest.raises(S34.ChainHalt, match="freeze"):
        f.chain.verify_log()


def test_d188_pause_and_accept(tmp_path, no_d188):
    f = fake(tmp_path, replay=(False, {"units": 3, "not_identical": 1}))
    p = run_until_pause(f)
    assert p["step"] == "Q" and p["before"] == "P" and p["replay_ok"] is False
    assert not (tmp_path / "s35" / "freeze.json").exists() and not f.calls        # nothing written, nothing run
    f.answer(action="rerun")                              # S3.4's rule: P runs again (a transient replay error)
    assert run_until_pause(f)["step"] == "Q"
    f.answer(action="accept")
    assert run_until_pause(f)["step"] == "W"
    fz = json.loads((tmp_path / "s35" / "freeze.json").read_text())
    assert fz["d188"] == {"s34_behaviour_diff": [], "s34_replay_ok": False,
                          "s34_replay": {"units": 3, "not_identical": 1}, "accepted": True}


def test_budget_pause_before_a_block_counts_the_tier1_reserve(tmp_path, no_d188):
    f = fake(tmp_path)
    blocks = S35.t_blocks(SET, CFG)
    reserve = S35.projection(S35.s_tiers(SET, CFG)[0], COSTS, setups=1)
    edge = 60 - S35.projection(blocks[0], COSTS) - reserve
    f.used = edge + 0.01
    p = run_until_pause(f)
    assert p["step"] == "B" and p["block"] == 1 and p["before"] == "T" and not f.calls     # before any unit
    assert p["used"] == round(edge + 0.01, 3) and p["reserved_tier1"] == reserve and p["budget"] == 60
    with pytest.raises(ValueError, match="add_hours"):
        f.answer(action="extend")
    with pytest.raises(ValueError, match="add_hours"):
        f.answer(action="extend", add_hours=True)
    with pytest.raises(ValueError, match="actions are"):
        f.answer(action="accept")
    f.answer(action="extend", add_hours=2.5)
    assert f.chain.budget() == 62.5
    f.used = edge - 0.01 + 2.5 - 0.5                      # fits the new budget; later blocks: used stays put
    assert run_until_pause(f)["step"] == "W"


def test_budget_stop_ends_t_and_skips_s(tmp_path, no_d188):
    f = fake(tmp_path)
    f.used = 55.0
    with pytest.raises(S34.ChainPause):
        f.run()
    assert f.chain.entries[-1]["step"] == "B" and f.chain.entries[-1]["block"] == 1
    f.answer(action="stop")
    assert f.run() == "done" and not f.calls              # no unit ran; W open (S never runs), AP, then G
    assert [e["step"] for e in f.chain.entries][-5:] == ["T", "H", "W", "AP", "G"]
    assert f.chain.entries[-1]["used"] == 55.0            # D200: the hours at the end
    t = [e for e in f.chain.entries if e["step"] == "T"]
    assert t == [t[0]] and t[0]["skipped"] == list(range(1, 9)) and t[0]["last"] is True
    h = [e for e in f.chain.entries if e["step"] == "H"][0]
    assert h["stopped"] is True and h["tier1_committed"] is False
    assert f.chain.progress()["units_left"] == 0 and f.chain.stopped()


def test_budget_check_runs_once_per_block(tmp_path, no_d188):
    """A block already started is never paused by the budget check again (after an X answer, its partial cost is in
    `used` already)."""
    first = S35.t_blocks(SET, CFG)[0][0].unit_id
    f = fake(tmp_path, fail={first: ["failed", "failed"]})
    with pytest.raises(S34.ChainRetry):
        f.run()
    f.chain.runtime = "rt-b"
    p = run_until_pause(f)
    assert p["step"] == "X" and p["units"] == [first] and p["signatures"] == {"ValueError: boom": 1}
    f.used = 59.0                                         # far over: the started block still finishes
    f.answer(action="accept_failed")
    p = run_until_pause(f)
    assert p["step"] == "B" and p["block"] == 2           # the next block is checked


def test_accept_failed_is_settled_and_counted(tmp_path, no_d188):
    u = S35.t_blocks(SET, CFG)[1][3].unit_id
    f = fake(tmp_path, fail={u: "failed"})                # fails for good
    with pytest.raises(S34.ChainRetry, match="1 units not done"):
        f.run()
    assert f.chain.S.data["retries"]["s35-T-b02"][0]["units"] == [u]
    with pytest.raises(S34.ChainRetry, match="fresh runtime"):            # same runtime: no retry here
        f.run()
    f.chain.runtime = "rt-b"
    p = run_until_pause(f)
    assert p["step"] == "X" and p["phase"] == "s35-T-b02" and p["before"] == "T" and "1 units failed" in p["pause"]
    assert u not in p["pause"]                                             # no unit id in the pause text
    f.answer(action="accept_failed")
    assert f.chain.accepted_failed() == {u}
    assert f.marks[-1] == ("s35-T-b02", u, "failed")       # marked failed: no later run_phase re-runs it
    assert run_until_pause(f)["step"] == "W"
    assert ("s35-T-b02", u, "retry") not in f.marks[f.marks.index(("s35-T-b02", u, "failed")):]
    t2 = [e for e in f.chain.entries if e["step"] == "T" and e.get("block") == 2][0]
    assert t2["units"] == 14 and t2["accepted_failed"] == 1
    prog = f.chain.progress()
    assert prog["units_done"] == 100 and prog["units_accepted_failed"] == 1 and prog["blocks_done"] == 8


def test_x_rerun_retries_once_more(tmp_path, no_d188):
    u = S35.t_blocks(SET, CFG)[0][0].unit_id
    f = fake(tmp_path, fail={u: ["failed", "failed"]})
    with pytest.raises(S34.ChainRetry):
        f.run()
    f.chain.runtime = "rt-b"
    assert run_until_pause(f)["step"] == "X"
    f.answer(action="rerun")                              # S3.4's rule: one more retry, now done
    assert run_until_pause(f)["step"] == "W"
    assert f.chain.accepted_failed() == set()
    assert [m for m in f.marks if m[2] == "retry"] == [("s35-T-b01", u, "retry")] * 2    # the retry, then the rerun
    assert not any(c[2] for c in f.calls)                 # never run_phase(retry_failed=True) (review H2)


def test_a_repin_in_the_same_session_answers_the_x_first(tmp_path, no_d188):
    """Review M1: the notebook carries REPIN and an X answer; the re-pin clears the fix pause first (S3.4's rule), so
    the answer is not needed and nothing raises (the session still runs the chain)."""
    u = S35.t_blocks(SET, CFG)[0][0].unit_id
    f = fake(tmp_path, fail={u: "failed"})
    with pytest.raises(S34.ChainRetry):
        f.run()
    f.chain.runtime = "rt-b"
    x = run_until_pause(f)
    assert x["step"] == "X"
    f2 = TestChainFake(tmp_path, commit=D2, repin=True, runtime="rt-c", fail={u: "failed"})
    f2.state = dict(f.state)
    got = f2.chain.apply_user_decision({"answers": x["n"], "action": "accept_failed"},
                                       S34.log_fingerprint(f2.chain.entries))
    assert got["step"] == "U" and got["decision"] == {"action": "repin", "to": D2} and got["retry_phase"] == "s35-T-b01"
    assert f2.chain.accepted_failed() == set()


def test_handover_check(tmp_path, no_d188):
    """D196: when T is finished, used + reserve(tier 1) > budget pauses with B before AP; extend lets it pass."""
    f = fake(tmp_path)
    reserve = S35.projection(S35.s_tiers(SET, CFG)[0], COSTS, setups=1)
    f.used = 12.0
    real_do_h = f.chain._do_H

    def over():
        f.used = 60 - reserve + 0.2                       # T's real cost ran over
        real_do_h()
    f.chain._do_H = over
    p = run_until_pause(f)
    assert p["step"] == "B" and p["handover"] is True and p["before"] == "H"
    f.answer(action="extend", add_hours=1.0)
    assert run_until_pause(f)["step"] == "W"
    h = [e for e in f.chain.entries if e["step"] == "H"][0]
    assert h["tier1_committed"] is True and h["used"] == round(60 - reserve + 0.2, 3)


def test_w_gate_then_ap_and_s_not_implemented(tmp_path, no_d188, monkeypatch):
    seen = {}

    def analyse(blocks, accepted):
        seen["n"] = sum(map(len, blocks))
        return {"primary_hash": "h" * 64, "primary_sha256": "s" * 64, "versions": {"numpy": "2", "scipy": "1"},
                "n_units": 101, "n_done": 101, "n_failed": 0, "n_not_done": 0, "exported": 101}
    f = fake(tmp_path, analyse=analyse)
    p = run_until_pause(f)
    assert p["step"] == "W" and p["fix"] and "D212" in p["pause"]
    f.answer(action="rerun")                              # still not implemented: W again
    assert run_until_pause(f)["step"] == "W"
    assert not any(e["step"] == "AP" for e in f.chain.entries)
    monkeypatch.setattr(S35, "S_IMPLEMENTED", True)
    f.answer(action="rerun")
    with pytest.raises(S34.ChainHalt, match="D212"):      # AP ran; S arrives with its code
        f.run()
    ap = [e for e in f.chain.entries if e["step"] == "AP"][0]
    assert ap["primary_hash"] == "h" * 64 and seen["n"] == 101
    assert [e["step"] for e in f.chain.entries][-4:] == ["U", "H", "W", "AP"]       # W returns to H (review H1)


# -------------------------------------------------------------------------------------------------- the bundle (15)
def test_bundle_is_a_whitelist_without_unit_ids_or_hours(tmp_path, no_d188):
    u = S35.t_blocks(SET, CFG)[1][3].unit_id
    f = fake(tmp_path, fail={u: ["failed", "failed"]})
    with pytest.raises(S34.ChainRetry) as e:
        f.run()
    f.chain.runtime = "rt-b"
    with pytest.raises(S34.ChainPause) as e:
        f.run()
    data = f.chain.S.data
    assert u in json.dumps(data)                          # the chain file keeps it (Drive, never read by Claude) ...
    other = S35.t_blocks(SET, CFG)[0][0].unit_id
    ver = {u: {"verify_replay": "x"}, other: {"verify_replay": "y", "audit_hits": [1]}}
    b = S35.blinded_bundle(data, f"PAUSE: {e.value} {u}", C, f.chain.progress(), ver,
                           settled=f.chain.settled_ids())
    assert f.chain.settled_ids() == {x.unit_id for x in S35.t_blocks(SET, CFG)[0]}       # block 1 only
    # completed blocks only, no live count (2nd L2): u (block 2) is left out; 'other' fails; 13 have no entry
    assert b["not_verified"] == 1 and b["verify_missing"] == 13 and b["audit_hits"] == 1
    unknown = S35.blinded_bundle(data, "x", C, {}, ver)                    # settled unknown: never a false all-clear
    assert unknown["not_verified"] is None and unknown["audit_hits"] is None and unknown["verify_missing"] is None
    text = json.dumps(b)
    assert not IDS.search(text) and u not in text         # ... the bundle does not
    assert set(b) == set(S35.BUNDLE_KEYS)
    x = b["log"][-1]
    assert x["step"] == "X" and x["units"] == 1 and x["signatures"] == {"ValueError: boom": 1}
    assert b["retries"] == {"s35-T-b02": [1]}
    for entry in b["log"]:                                # D200: hours only on B, H and G entries
        assert set(entry) <= set(S35.KEEP) | set(S35.COUNTED) | {"changed"} | set(S35.HOURS.get(entry["step"], ()))
        if entry["step"] not in S35.HOURS:
            assert not {"used", "projected", "reserved_tier1"} & set(entry)
    assert not {"gpu_hours", "ledger"} & set(b)
    assert set(b["progress"]) <= {"blocks_done", "blocks", "units_done", "units_accepted_failed", "units_left",
                                  "in_progress", "eta_hours_frozen_model", "next_block_fits"}
    assert "next_block_fits" not in b["progress"]        # block 2 is under way: no mid-block bit (review L2)
    assert b["progress"]["in_progress"] == "block 2 of 8"


def test_bundle_shows_hours_at_a_b_pause_and_t_end(tmp_path, no_d188):
    f = fake(tmp_path)
    f.used = 55.0
    with pytest.raises(S34.ChainPause):
        f.run()
    b = S35.blinded_bundle(f.chain.S.data, "PAUSE", C, f.chain.progress(), {})
    assert b["log"][-1]["step"] == "B" and b["log"][-1]["used"] == 55.0 and b["log"][-1]["projected"] > 0
    assert "next_block_fits" in b["progress"] and b["progress"]["next_block_fits"] is False
    f.answer(action="extend", add_hours=40)
    with pytest.raises(S34.ChainPause):
        f.run()
    b = S35.blinded_bundle(f.chain.S.data, "PAUSE", C, f.chain.progress(), {})
    h = [e for e in b["log"] if e["step"] == "H"][0]
    assert h["used"] == 55.0 and all("used" not in e for e in b["log"] if e["step"] == "T")
    assert b["log"][-1]["step"] == "W" and "used" not in b["log"][-1]


def test_redact_catches_every_unit_id_shape():
    us = [u for b in S35.t_blocks(SET, CFG) for u in b] + [u for t in S35.s_tiers(SET, CFG) for u in t]
    for u in us:
        assert S35.redact(f"x {u.unit_id}: y") == "x <unit>: y", u.unit_id
        assert S35.redact([{"a": u.unit_id}]) == [{"a": "<unit>"}]
    assert S35.redact("s35-T-b01 done") == "s35-T-b01 done"             # a phase name is not a unit


# ------------------------------------------------------------------------------------------------------ re-pin and Z
def test_z_on_an_analysis_change_before_ap(tmp_path, no_d188, monkeypatch):
    f = fake(tmp_path)
    assert run_until_pause(f)["step"] == "W"
    real = S35.protocol_sources

    def changed(root=None):
        out = real(root)
        out["stage3/analysis/stats.py"] = out["stage3/analysis/stats.py"] + "\n\ndef extra():\n    return 1\n"
        return out
    monkeypatch.setattr(S35, "protocol_sources", changed)
    f2 = TestChainFake(tmp_path, commit=D2, repin=True)
    p = run_until_pause(f2)
    assert p["step"] == "Z" and "stage3/analysis/stats.py:extra" in p["changed"]["changed_code"]
    assert "frozen analysis changes" in p["pause"]
    f2.answer(action="accept")
    adds = f2.chain.S.data["freeze_addenda"]
    assert adds[-1]["commit"] == D2 and adds[-1]["user"] is True
    assert run_until_pause(f2)["step"] == "W"              # the re-pin cleared W, which pauses again (S missing)
    steps = [e["step"] for e in f2.chain.entries]
    assert steps[steps.index("Z"):] == ["Z", "U", "H", "W"]   # after the Z: H again (sweep, hand-over), then W


def test_repin_with_unchanged_protocol_records_an_addendum(tmp_path, no_d188):
    f = fake(tmp_path)
    assert run_until_pause(f)["step"] == "W"
    f2 = TestChainFake(tmp_path, commit=D2, repin=True)
    assert run_until_pause(f2)["step"] == "W"
    adds = f2.chain.S.data["freeze_addenda"]
    assert adds == [{**adds[0], "commit": D2, "changed": {}}] and (tmp_path / "s35" / "protocol" /
                                                                    f"{D2}.json").exists()
    assert [e["decision"]["action"] for e in f2.chain.entries if e["step"] == "U"] == ["repin"]
    assert f2.chain.entries[-1]["n"] - 1 == [e for e in f2.chain.entries if e["step"] == "H"][-1]["n"]


def test_a_changed_backend_is_a_z_and_the_paused_b_comes_back(tmp_path, no_d188):
    f = fake(tmp_path, used=55.0)
    b = run_until_pause(f)
    assert b["step"] == "B"
    FE["backend_sha256"], FE["backend"] = "b2", {"x": 2}
    try:
        f2 = TestChainFake(tmp_path, used=55.0)
        f2.chain.backend_extra = lambda: {"backend": {"x": 2}, "backend_sha256": "b2"}
        p = run_until_pause(f2)
        assert p["step"] == "Z" and p["changed"]["backend_sha256"] == ["b", "b2"] and p["resume_pause"] == b["n"]
        assert p["changed"]["backend_fields"] == ["x"]
        f2.answer(action="accept")
        again = f2.chain.entries[-1]
        assert again["step"] == "B" and again["repeat_of"] == b["n"] and again["pause"]
        assert f2.chain._accepted_backend_sha() == "b2"
        f2.answer(action="stop")
        assert f2.run() == "done"
    finally:
        FE["backend_sha256"], FE["backend"] = "b", {"x": 1}


def test_repin_at_w_reruns_units_not_adopted_and_repeats_the_handover(tmp_path, no_d188, monkeypatch):
    """Review H1 and D217: the D212 re-pin at W. A finished T unit the re-pin cannot verify ('header differs') is a
    Z (never a silent re-run); on 'accept' it re-runs in H's sweep before the hand-over check and before AP; AP
    refuses a T unit that is still not done."""
    u = S35.t_blocks(SET, CFG)[4][5].unit_id
    f = fake(tmp_path)
    assert run_until_pause(f)["step"] == "W"
    f2 = TestChainFake(tmp_path, commit=D2, repin=True, adopt_not={u})
    f2.state = dict(f.state)
    z = run_until_pause(f2)
    assert z["step"] == "Z" and z["changed"]["replay_unverifiable"] == [u] and "1 finished T units cannot be" in z["pause"]
    assert "replay_diverged" not in z["changed"] and not f2.calls                     # nothing ran
    ad = [a for a in f2.chain.S.data["adoptions"] if a["phase"] == "s35-T-b05"][0]
    assert ad["rerun"] == [u] and "header differs" in ad["reasons"][u]
    f2.answer(action="accept")
    assert run_until_pause(f2)["step"] == "W"
    assert ("s35-T-b05", 12, False) in f2.calls and f2.state[u] == "done"          # re-run in H's sweep
    steps = [e["step"] for e in f2.chain.entries]
    assert steps[-6:] == ["W", "U", "Z", "U", "H", "W"] and f2.chain.entries[-5]["decision"]["action"] == "repin"
    monkeypatch.setattr(S35, "S_IMPLEMENTED", True)
    f2.state[u] = "not_done"                              # suppose it were still not done at AP
    with pytest.raises(S34.ChainHalt, match="neither done nor accepted"):
        f2.chain._do_AP()


def test_reruns_count_with_the_next_block(tmp_path, no_d188):
    """Spec section 13: re-runs of earlier units (after a re-pin, units not adopted) count with the next block's cost
    in its check, which runs before they re-run."""
    u1 = S35.t_blocks(SET, CFG)[0][1].unit_id
    f = fake(tmp_path)
    f.used = lambda: 12.0 if len(f.calls) < 1 else 55.0  # block 1 runs; block 2 is over budget
    p = run_until_pause(f)
    assert p["step"] == "B" and p["block"] == 2 and p["reruns"] == 0
    f2 = TestChainFake(tmp_path, commit=D2, repin=True, adopt_not={u1}, used=55.0)
    f2.state = dict(f.state)
    z = run_until_pause(f2)                               # D217: the unverifiable unit is a Z, which pre-empts the B
    assert z["step"] == "Z" and z["resume_pause"] == p["n"] and z["changed"]["replay_unverifiable"] == [u1]
    f2.answer(action="accept")
    assert f2.chain.entries[-1]["step"] == "B" and f2.chain.entries[-1]["repeat_of"] == p["n"]
    f2.answer(action="extend", add_hours=3.0)            # enough for block 2 alone, not with the re-run
    p3 = run_until_pause(f2)
    rerun_h = S35.projection([R.Unit.from_json(x) for b in f2.chain.freeze()["blocks"][:1] for x in b
                              if R.Unit.from_json(x).unit_id == u1], COSTS, setups=0)
    assert p3["step"] == "B" and p3["block"] == 2 and p3["reruns"] == 1
    assert p3["projected"] == round(f2.chain.freeze()["block_cost"][1] + rerun_h, 4)
    assert u1 in f2.lost and not any(c[0] == "s35-T-b01" for c in f2.calls)     # nothing ran before the check


def test_d217_a_transient_adoption_error_is_retried_and_nothing_reruns(tmp_path, no_d188):
    """D217 (2nd opinion M1): a Drive / I/O error while verifying a finished T unit leaves that plan unchanged and
    asks for a fresh runtime; nothing re-runs. Cleared there: adopted, no Z."""
    u = S35.t_blocks(SET, CFG)[2][0].unit_id
    f = fake(tmp_path)
    assert run_until_pause(f)["step"] == "W"
    f2 = TestChainFake(tmp_path, commit=D2, repin=True, adopt_not={u}, adopt_reason="OSError: [Errno 5] I/O error")
    f2.state = dict(f.state)
    with pytest.raises(S34.ChainRetry, match="D217"):
        f2.run()
    plan = R.read_plan(tmp_path, "s35-T-b03")
    assert plan["frozen_commit"] == C and not [a for a in f2.chain.S.data.get("adoptions", [])
                                               if a["phase"] == "s35-T-b03"]
    assert R.read_plan(tmp_path, "s35-T-b04")["frozen_commit"] == D2         # the other plans moved
    with pytest.raises(S34.ChainRetry, match="fresh runtime"):              # same runtime: not again here
        f2.run()
    assert not f2.calls
    f3 = TestChainFake(tmp_path, commit=D2, runtime="rt-z")                  # a fresh runtime; the error is gone
    f3.chain.adopt = lambda phase, x: (C, "sha", True)
    f3.state = dict(f.state)
    assert run_until_pause(f3)["step"] == "W" and R.read_plan(tmp_path, "s35-T-b03")["frozen_commit"] == D2
    assert not any(e["step"] == "Z" for e in f3.chain.entries)
    ad = [x for x in f3.chain.S.data["adoptions"] if x["phase"] == "s35-T-b03"][0]
    assert u in ad["adopted"] and not ad["rerun"]          # adopted by replay: its result is kept, nothing re-ran


def test_d217_still_failing_in_a_fresh_runtime_is_a_z(tmp_path, no_d188):
    u = S35.t_blocks(SET, CFG)[2][0].unit_id
    f = fake(tmp_path)
    assert run_until_pause(f)["step"] == "W"
    f2 = TestChainFake(tmp_path, commit=D2, repin=True, adopt_not={u}, adopt_reason="OSError: [Errno 5] I/O error")
    f2.state = dict(f.state)
    with pytest.raises(S34.ChainRetry):
        f2.run()
    f3 = TestChainFake(tmp_path, commit=D2, runtime="rt-z", adopt_not={u}, adopt_reason="OSError: [Errno 5] I/O")
    f3.state = dict(f.state)
    z = run_until_pause(f3)
    assert z["step"] == "Z" and z["changed"]["replay_unverifiable"] == [u] and not f3.calls
    ad = [a for a in f3.chain.S.data["adoptions"] if a["phase"] == "s35-T-b03"][0]
    assert ad["reasons"][u].startswith("unverifiable after a retry: OSError")


def test_d218_reruns_due_mid_block_are_checked_and_d219_stop_runs_nothing(tmp_path, no_d188):
    """2nd opinion M2: block 2 started, then an X; a re-pin leaves a block-1 unit unverifiable and its Z is accepted.
    Its re-run is checked (with block 2's unfinished units) before it runs: B. D219: 'stop' then runs nothing more."""
    b = S35.t_blocks(SET, CFG)
    u1, u2 = b[0][1].unit_id, b[1][0].unit_id
    f = fake(tmp_path, fail={u2: "failed"})
    with pytest.raises(S34.ChainRetry):
        f.run()
    f.chain.runtime = "rt-b"
    assert run_until_pause(f)["step"] == "X"
    f2 = TestChainFake(tmp_path, commit=D2, repin=True, adopt_not={u1}, used=59.9, fail={u2: "failed"})
    f2.state = dict(f.state)
    z = run_until_pause(f2)
    assert z["step"] == "Z" and z["changed"]["replay_unverifiable"] == [u1]
    f2.answer(action="accept")
    p = run_until_pause(f2)
    assert p["step"] == "B" and p["recheck"] is True and p["block"] == 2 and p["reruns"] == 1
    rest = [x for x in b[1] if x.unit_id == u2]          # block 2's only unit not done
    assert p["projected"] == S35.projection([x for x in b[0] if x.unit_id == u1] + rest, COSTS)
    assert not f2.calls                                   # nothing ran before the check
    f2.answer(action="stop")
    assert f2.run() == "done" and not f2.calls and u1 in f2.lost          # D219: no more GPU, the re-run never ran
    steps = [e["step"] for e in f2.chain.entries]
    assert steps[-5:] == ["T", "H", "W", "AP", "G"] and f2.chain.entries[-4]["stopped"] is True


def test_d218_reruns_before_the_handover_are_checked_before_h_runs_them(tmp_path, no_d188):
    u = S35.t_blocks(SET, CFG)[3][2].unit_id
    f = fake(tmp_path)
    assert run_until_pause(f)["step"] == "W"
    reserve = f.chain.freeze()["reserved_tier1"]
    f2 = TestChainFake(tmp_path, commit=D2, repin=True, adopt_not={u}, used=60 - reserve - 0.1)
    f2.state = dict(f.state)
    assert run_until_pause(f2)["step"] == "Z"
    f2.answer(action="accept")
    p = run_until_pause(f2)                               # the 0.26 h re-run does not fit: B before H's sweep
    assert p["step"] == "B" and p["before"] == "H" and p["handover"] is True and p["reruns"] == 1
    assert not f2.calls and u in f2.lost
    f2.answer(action="extend", add_hours=1.0)
    assert run_until_pause(f2)["step"] == "W" and u not in f2.lost      # then it re-ran, and H passed


def test_d218_a_rerun_in_the_current_block_is_checked(tmp_path, no_d188):
    """Delta review: block 2 started; its finished unit b02[1] becomes unverifiable at a re-pin and its Z is accepted.
    Its re-run (within block 2) is checked before it runs."""
    b = S35.t_blocks(SET, CFG)
    bad, fin = b[1][0].unit_id, b[1][1].unit_id
    f = fake(tmp_path, fail={bad: "failed"})
    with pytest.raises(S34.ChainRetry):
        f.run()
    f.chain.runtime = "rt-b"
    assert run_until_pause(f)["step"] == "X" and f.state[fin] == "done"
    f2 = TestChainFake(tmp_path, commit=D2, repin=True, adopt_not={fin}, used=59.9, fail={bad: "failed"})
    f2.state = dict(f.state)
    z = run_until_pause(f2)
    assert z["step"] == "Z" and z["changed"]["replay_unverifiable"] == [fin]
    f2.answer(action="accept")
    p = run_until_pause(f2)
    assert p["step"] == "B" and p["recheck"] is True and p["block"] == 2 and p["reruns"] == 1 and not f2.calls
    assert p["projected"] == S35.projection([x for x in b[1] if x.unit_id in (bad, fin)], COSTS)


def test_d218_a_unit_due_twice_is_checked_twice(tmp_path, no_d188):
    """Delta review: a re-run counted and run once is checked again when a second re-pin makes it due again."""
    u = S35.t_blocks(SET, CFG)[3][2].unit_id
    D3 = "e" * 40
    f = fake(tmp_path)
    assert run_until_pause(f)["step"] == "W"
    f2 = TestChainFake(tmp_path, commit=D2, repin=True, adopt_not={u})
    f2.state = dict(f.state)
    assert run_until_pause(f2)["step"] == "Z"
    f2.answer(action="accept")
    assert run_until_pause(f2)["step"] == "W" and u not in f2.lost         # checked (fits), re-run in H
    f3 = TestChainFake(tmp_path, commit=D3, repin=True, adopt_not={u}, used=59.9)
    f3.state = dict(f2.state)
    assert run_until_pause(f3)["step"] == "Z"
    f3.answer(action="accept")
    p = run_until_pause(f3)
    assert p["step"] == "B" and p["before"] == "H" and p["reruns"] == 1 and u in f3.lost and not f3.calls


def test_d217_the_fresh_runtime_retry_is_per_unit(tmp_path, no_d188):
    """Delta review: a unit whose I/O error first appears in the second runtime waits for its own retry; an
    exception raised by `adopt` itself (reading the stored result) is a transient verdict too."""
    x, y = S35.t_blocks(SET, CFG)[2][0].unit_id, S35.t_blocks(SET, CFG)[2][1].unit_id
    f = fake(tmp_path)
    assert run_until_pause(f)["step"] == "W"

    def adopt_failing(*ids, raise_=False):
        def adopt(phase, u):
            if u.unit_id in ids:
                if raise_:
                    raise OSError(5, "Input/output error")
                return C, "sha", "OSError: [Errno 5] I/O error"
            return C, "sha", True
        return adopt
    for rt, adopt in (("rt-a", adopt_failing(x)), ("rt-b", adopt_failing(y, raise_=True))):
        g = TestChainFake(tmp_path, commit=D2, repin=rt == "rt-a", runtime=rt)
        g.chain.adopt, g.state = adopt, dict(f.state)
        with pytest.raises(S34.ChainRetry, match="D217"):
            g.run()
        assert R.read_plan(tmp_path, "s35-T-b03")["frozen_commit"] == C and not g.calls
    g = TestChainFake(tmp_path, commit=D2, runtime="rt-c")
    g.chain.adopt, g.state = adopt_failing(), dict(f.state)
    assert run_until_pause(g)["step"] == "W" and not any(e["step"] == "Z" for e in g.chain.entries)
    assert R.read_plan(tmp_path, "s35-T-b03")["frozen_commit"] == D2


def test_d217_a_retry_raised_while_answering_records_nothing(tmp_path, no_d188):
    """The ChainRetry of D217 can come from `apply_user_decision` (it re-pins first): nothing is recorded, and the same
    answer applies in the next session."""
    u = S35.t_blocks(SET, CFG)[0][0].unit_id
    f = fake(tmp_path, used=55.0)
    b = run_until_pause(f)
    assert b["step"] == "B" and b["block"] == 1
    f2 = TestChainFake(tmp_path, commit=D2, repin=True, used=55.0)
    f2.chain.adopt = lambda phase, x: (C, "sha", "OSError: gone") if x.unit_id == u else (C, "sha", True)
    f2.state = dict(f.state)
    f2.state[u] = "done"                                  # suppose block 1 had a finished unit
    fp = S34.log_fingerprint(f2.chain.entries)
    with pytest.raises(S34.ChainRetry, match="D217"):
        f2.chain.apply_user_decision({"answers": b["n"], "action": "stop"}, fp)
    assert S34.log_fingerprint(f2.chain.entries) == fp
    f3 = TestChainFake(tmp_path, commit=D2, runtime="rt-z", used=55.0)
    f3.chain.adopt, f3.state = (lambda phase, x: (C, "sha", True)), dict(f2.state)
    got = f3.chain.apply_user_decision({"answers": b["n"], "action": "stop"}, fp)
    assert got["decision"]["action"] == "stop" and f3.run() == "done"


def test_stop_at_the_handover_pause(tmp_path, no_d188):
    f = fake(tmp_path)
    reserve = S35.projection(S35.s_tiers(SET, CFG)[0], COSTS, setups=1)
    real_do_h = f.chain._do_H

    def over():
        f.used = 60 - reserve + 0.2
        real_do_h()
    f.chain._do_H = over
    p = run_until_pause(f)
    assert p["step"] == "B" and p["handover"] is True
    f.answer(action="stop")
    assert f.run() == "done"
    h = [e for e in f.chain.entries if e["step"] == "H"]
    assert len(h) == 1 and h[0]["stopped"] is True and h[0]["tier1_committed"] is False
    assert [e["step"] for e in f.chain.entries][-4:] == ["H", "W", "AP", "G"]


def test_next_block_fits_counts_the_pending_reruns(tmp_path, no_d188):
    """2nd opinion L3: at a block boundary the yes/no includes the re-runs the check will count."""
    u1 = S35.t_blocks(SET, CFG)[0][1].unit_id
    f = fake(tmp_path)
    f.used = lambda: 12.0 if len(f.calls) < 1 else 55.0
    assert run_until_pause(f)["step"] == "B"
    fz = f.chain.freeze()
    edge = 60 - fz["block_cost"][1] - fz["reserved_tier1"]
    f.used = edge - 0.01                                  # block 2 alone fits ...
    assert f.chain.progress()["next_block_fits"] is True
    f.lost.add(u1)                                        # ... a pending re-run of 0.26 h does not
    assert f.chain.progress()["next_block_fits"] is False


def test_q_accept_holds_only_for_what_the_user_saw(tmp_path, no_d188):
    f = fake(tmp_path, replay=(False, {"not_identical": 1}))
    assert run_until_pause(f)["step"] == "Q"
    f.answer(action="accept")
    f2 = TestChainFake(tmp_path, replay=(False, {"not_identical": 2}))     # P re-runs and sees something else
    q2 = run_until_pause(f2)
    assert q2["step"] == "Q" and q2["replay"] == {"not_identical": 2} and not (tmp_path / "s35" / "freeze.json").exists()
    f2.answer(action="accept")
    assert run_until_pause(f2)["step"] == "W"


def test_a_crash_between_the_freeze_and_the_p_record_resumes(tmp_path, no_d188, monkeypatch):
    real, n = R.write_plan, {"k": 0}

    def flaky(*a, **k):
        n["k"] += 1
        if n["k"] == 3:
            raise OSError("Drive went away")
        return real(*a, **k)
    monkeypatch.setattr(R, "write_plan", flaky)
    f = fake(tmp_path)
    with pytest.raises(OSError):
        f.run()
    assert (tmp_path / "s35" / "freeze.json").exists() and not f.chain.entries
    f2 = TestChainFake(tmp_path)
    assert run_until_pause(f2)["step"] == "W"             # P again: the same freeze (write-once), the missing plans
    assert len(list((tmp_path / "plans").glob("s35-*.json"))) == 19
    f2.chain.verify_log()


def test_sources_at_head_rebuilds_the_s35_protocol():
    """2nd opinion L3: the git rebuild of an S3.5 snapshot names exactly the files `protocol_sources` names, with the
    same text for every file the working tree has not changed since HEAD."""
    import subprocess
    repo = Path(__file__).resolve().parents[1]
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True, check=True).stdout.strip()
    now, then = S35.protocol_sources(), S35.sources_at(head)
    dirty = set(subprocess.run(["git", "diff", "--name-only", "HEAD"], cwd=repo, capture_output=True, text=True,
                               check=True).stdout.split())
    assert set(now) - set(then) <= {k for k in now if f"src/eem_acc/{k}" in dirty or k in dirty}
    assert set(then) <= set(now)
    for k in now:
        if f"src/eem_acc/{k}" not in dirty and k not in dirty and k in then:
            assert then[k] == now[k], k
    assert "stage3/s35.py" in then and "notebooks/06_s35.ipynb" in then and "stage3/analysis/report.py" in then


def test_d188_finds_a_changed_s34_behaviour_module(tmp_path, monkeypatch):
    s34_drive(tmp_path)
    real = S34.protocol_sources

    def changed(root=None):
        out = real(root)
        out["stage3/agent/memory.py"] += "\n\ndef extra():\n    return 2\n"
        return out
    monkeypatch.setattr(S34, "protocol_sources", changed)
    ch = TestChainFake(tmp_path).chain
    assert ch._s34_behaviour_diff(S35.s34_inputs(tmp_path)) == ["stage3/agent/memory.py:extra"]


def test_redact_catches_ids_inside_error_signatures():
    """Review H3: `runner.error_signature` replaces digits with '#'; a unit id inside an error (a Drive path) must
    still be redacted, so no condition or window reaches the bundle."""
    us = [u for b in S35.t_blocks(SET, CFG) for u in b] + [u for t in S35.s_tiers(SET, CFG) for u in t]
    for u in us:
        e = OSError(5, "Input/output error", f"/content/drive/MyDrive/Skripsi/stage3/units/{u.phase}/{u.unit_id}.json")
        out = S35.redact(R.error_signature(e))
        assert "<unit>" in out and u.condition.split("-")[0][:1] + "#" not in out.split("<unit>")[1], out
        assert not re.search(r"-rq[#13]-", out) and "OU" not in out and "private" not in out, out
        assert not re.search(r"-(acc|none|fixed#)\b", out), out


def test_bundle_counts_replay_divergence_and_adoptions(tmp_path):
    ids = [u.unit_id for u in S35.t_blocks(SET, CFG)[0][:3]]
    data = {"log": [{"n": 0, "step": "P", "freeze_sha256": "f"},
                    {"n": 1, "step": "Z", "fix": True, "pause": f"x {ids[0]}", "changed": {
                        "replay_diverged": ids, "changed_code": ["stage3/analysis/stats.py:t_ci"],
                        "backend_sha256": ["a", "b"]}, "hashes": {"h": 1}, "snapshot": D2}],
            "adoptions": [{"phase": "s35-T-b01", "from": C, "to": D2, "adopted": ids[1:], "rerun": ids[:1],
                           "reasons": {ids[0]: "False"}}],
            "retries": {"s35-T-b01": [{"units": ids, "failed": ids, "runtime": "r"}]},
            "repins": [{"from": {"commit": C}, "to": {"commit": D2}}]}
    b = S35.blinded_bundle(data, "PAUSE", D2, {}, {})
    text = json.dumps(b)
    assert not any(i in text for i in ids) and not IDS.search(text)
    assert b["log"][1]["changed"] == {"replay_diverged": 3, "changed_code": ["stage3/analysis/stats.py:t_ci"]}
    assert b["adoptions"] == [{"to": D2, "plans": 1, "rerun": 1}]          # totals; no live 'adopted' count
    assert b["retries"] == {"s35-T-b01": [3]} and b["repins"] == [{"from": C, "to": D2}]
    assert "hashes" not in b["log"][1]


# ---------------------------------------------------------------------------------- the real runner, end to end (18)
class PerUnitScripted(ScriptedBackend):
    def register_tasks(self, tasks):
        self.by_instruction = {t["instruction"]: t for t in tasks}


@pytest.fixture
def dev_seeds(monkeypatch):
    """Dev seeds and split: no agent runs on a held-out test seed. SP seeds 3060-3064 are only written into the S
    plans (S never runs here); they are not the retired 3050-3054 (D207)."""
    monkeypatch.setattr(S35, "SPLIT", "dev")
    monkeypatch.setattr(S35, "RQ1_SEEDS", (1900, 1901, 1902, 1903, 1904))
    monkeypatch.setattr(S35, "RQ3_SEEDS", tuple(range(5090, 5096)))
    monkeypatch.setattr(S35, "SP_SEEDS", (3060, 3061, 3062, 3063, 3064))
    monkeypatch.setattr(S35, "C2OU_STREAMS", 1)


def real_platform(root, commit=C, logs=None):
    run = runner(root, PerUnitScripted(TOK, "memory"), hdr={**header(), "code_commit": commit})
    logs = [] if logs is None else logs
    run.log = logs.append
    return S35.TestPlatform(root, run, commit, lambda u: (PerUnitScripted(TOK, "memory"), TOK), log=logs.append)


def real_chain(root, commit=C, repin=False, logs=None):
    pf = real_platform(root, commit, logs)
    sec = Sections(Path(root) / "s35" / "chain.json", stamp={"commit": commit, "nb_version": commit[:4]}, repin=repin)
    return pf.make_chain(sec, "rt-" + commit[:1], log=(logs.append if logs is not None else lambda m: None)), pf


def test_end_to_end_on_the_real_runner(tmp_path, dev_seeds, monkeypatch):
    s34_drive(tmp_path)
    logs: list = []
    ch, pf = real_chain(tmp_path, logs=logs)
    with pytest.raises(S34.ChainPause):
        ch.run()
    assert [e["step"] for e in ch.entries] == ["P", "T", "T", "T", "T", "H", "W"]
    p = ch.entries[0]
    assert ch.freeze()["d188"]["s34_replay_ok"] is True and ch.freeze()["d188"]["s34_replay"]["units"] == 0
    print("\n".join(map(str, logs)))
    assert not any(m and "ETA" in str(m) for m in logs)                  # D189: no runner progress line
    assert not any(m and IDS.search(str(m)) for m in logs)                # D215: no unit id in any output line
    blocks = ch.blocks()
    assert [len(b) for b in blocks] == [13, 12, 8, 12]
    for b in blocks:                                      # every unit done at the freeze commit, blind plans
        plan = R.read_plan(tmp_path, b[0].phase)
        assert all(pf.run.is_done(u, plan=plan) for u in b) and plan["blind"]
    # a re-pin with the protocol unchanged: every unit adopted by replay; plans keep blind and meta (D166)
    fsha = ch.freeze_sha()
    before = {p.name: p.read_bytes() for p in sorted((tmp_path / "units").rglob("*.json"))}
    ch, pf = real_chain(tmp_path, D2, repin=True)
    with pytest.raises(S34.ChainPause):
        ch.run()
    assert ch.entries[-1]["step"] == "W"                  # the protocol is unchanged: no Z
    t_ad = [a for a in ch.S.data["adoptions"] if a["phase"].startswith("s35-T")]
    assert len(t_ad) == 4 and all(not a["rerun"] and a["to"] == D2 for a in t_ad)
    for pf_file in sorted((tmp_path / "plans").glob("s35-*.json")):
        plan = json.loads(pf_file.read_text())
        assert plan["frozen_commit"] == D2 and plan["version"] == 2 and plan["blind"] is True
        assert plan["meta"] == {"freeze_sha256": fsha}
    assert {p.name: p.read_bytes() for p in sorted((tmp_path / "units").rglob("*.json"))} == before
    ch.verify_log()
    # D212 -> AP (the S code 'added'): primary.json, its hash, the export
    monkeypatch.setattr(S35, "S_IMPLEMENTED", True)
    ch.apply_user_decision({"answers": ch.entries[-1]["n"], "action": "rerun"}, S34.log_fingerprint(ch.entries))
    with pytest.raises(S34.ChainHalt, match="D212"):
        ch.run()
    ap = [e for e in ch.entries if e["step"] == "AP"][0]
    assert ap["n_units"] == 45 and ap["n_done"] == 45 and ap["exported"] == 45
    prim = json.loads((tmp_path / "s35" / "analysis" / "primary.json").read_text())
    assert report.primary_hash(prim) == ap["primary_hash"]
    # Claude's reproduction (section 16): from the export alone, the same exact part and floats
    exp = tmp_path / "s35" / "export" / "T"
    assert (tmp_path / "s35" / "export" / "T.zip").exists()
    units = S35.units_from_export(exp)                   # 2nd opinion L3: the helper Claude uses, on done units
    assert len(units) == 45 and all(x.status == "done" and x.phase == "s35-T" for x in units)
    again = report.primary(units)
    assert report.primary_hash(again) == ap["primary_hash"] and not report.float_mismatches(prim, again)
    assert prim["rq1"] and prim["rq3"]                    # computed on the 5 dev streams and 6 dev seeds


def test_ap_counts_accepted_failed_as_d186_placeholders(tmp_path, dev_seeds):
    """AP on blocks without results (nothing runs): an accepted-failed unit is a D186 placeholder (failed), every
    other unit is not done; the counts and the primary.json write follow."""
    blocks = S35.t_blocks(SET, CFG)
    for b in blocks:
        R.write_plan(tmp_path, b[0].phase, b, 1, frozen_commit=C, blind=True)
    pf = real_platform(tmp_path)
    gone = blocks[0][2].unit_id
    info = pf.analyse(blocks, {gone})
    n = sum(map(len, blocks))
    assert info["n_units"] == n and info["n_failed"] == 1 and info["n_done"] == 0 and info["n_not_done"] == n - 1
    assert info["exported"] == 0 and (tmp_path / "s35" / "analysis" / "primary.json").exists()
    prim = json.loads((tmp_path / "s35" / "analysis" / "primary.json").read_text())
    assert report.primary_hash(prim) == info["primary_hash"]
    again = S35.units_from_export(tmp_path / "s35" / "export" / "T")        # review H4: from the export alone
    assert len(again) == n and sum(x.status == "failed" for x in again) == 1
    assert report.primary_hash(report.primary(again)) == info["primary_hash"]


class FailFirst(PerUnitScripted):
    """Raises on the first `n` generations: with two attempts per unit, the first n/2 units fail."""

    def __init__(self, n, *a, **k):
        super().__init__(*a, **k)
        self.n = n

    def generate(self, *a, **k):
        if self.n > 0:
            self.n -= 1
            raise ValueError("boom 17")
        return super().generate(*a, **k)


def test_platform_continues_the_block_after_a_runner_halt(tmp_path):
    """Review H2: two units failing in a row halt the runner (D130); TestPlatform marks them failed with their
    signature and runs the rest of the block in the same call, so no unit is left unrun."""
    us = [R.Unit("s35-T-b01", "rq1", "dev", "rq1", 1900, c, n_tasks=3) for c in ("C0", "C1", "C2")]
    R.write_plan(tmp_path, "s35-T-b01", us, 1, frozen_commit=C, blind=True)
    pf = real_platform(tmp_path)
    pf.run.ctx.backend = FailFirst(4, TOK, "memory")
    out = pf.run_units("s35-T-b01", us, None)
    assert [pf.metrics(r)["status"] for r in out] == ["failed", "failed", "done"]
    assert pf.run.failed_units("s35-T-b01") == {us[0].unit_id, us[1].unit_id}
    assert pf.signatures("s35-T-b01", [us[0].unit_id, us[1].unit_id]) == {"ValueError: boom #": 2}
    pf.mark("s35-T-b01", us[0].unit_id, "retry")          # the chain's retry: only the marked unit is re-enabled
    assert pf.run.failed_units("s35-T-b01") == {us[1].unit_id}


def test_platform_metrics_are_status_only(tmp_path):
    pf = real_platform(tmp_path)
    u = R.Unit("s35-T-b01", "rq1", "dev", "rq1", 1900, "C0")
    assert pf.metrics({"unit": u.to_json(), "tasks": [{"success": True}], "run": {}}) == {"unit_id": u.unit_id,
                                                                                          "status": "done"}
    assert pf.metrics({"unit": u.to_json(), "status": "failed"})["status"] == "failed"
    assert pf.run.progress_line("p", 1, 2, 0) is None and pf.prefix == "s35-"


def test_show_error_prints_type_and_redacted_message_and_keeps_the_traceback(tmp_path):
    u = R.Unit("s35-T-b02", "rq3", "dev", "rq3", 5090, "C2", "none")
    try:
        raise OSError(5, "Input/output error", f"/content/drive/x/units/{u.phase}/{u.unit_id}.json")
    except OSError as e:
        out = S35.show_error(e, tmp_path)
    assert out.startswith("OSError: [Errno 5]") and "<unit>" in out and u.unit_id not in out
    kept = list((tmp_path / "s35" / "errors").glob("*.txt"))
    assert len(kept) == 1 and "Traceback" in kept[0].read_text() and u.unit_id in kept[0].read_text()
    assert S35.show_error(ValueError("plain")) == "ValueError: plain"        # no root: nothing written


def test_platform_and_runner_output_has_no_unit_ids(tmp_path):
    """D215: the runner's 'FAILED twice' lines and the platform's halt lines are redacted in the notebook output."""
    logs: list = []
    pf = real_platform(tmp_path, logs=logs)
    u = R.Unit("s35-T-b01", "rq1", "dev", "rq1", 1900, "C2-OU")
    pf.run.log(f"[{u.phase}] {u.unit_id} FAILED twice: ValueError: boom")
    pf.log(f">>> RunHalted: {u.unit_id} diverged twice <<<")
    pf.run.log(None)
    assert logs == ["[s35-T-b01] <unit> FAILED twice: ValueError: boom", ">>> RunHalted: <unit> diverged twice <<<"]


def test_notebook_06_static_checks():
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
    import make_nb06
    nb = make_nb06.build()
    committed = json.loads((Path(__file__).resolve().parents[1] / "notebooks" / "06_s35.ipynb").read_text())
    assert nb == committed                                # the committed notebook is the generated one
    code = ["".join(c["source"]) if isinstance(c["source"], list) else c["source"] for c in nb["cells"]
            if c["cell_type"] == "code"]
    setup, chain, analysis, end = code[1], code[6], code[7], code[8]
    assert '"stage3" / "s35" / CHAIN_FILE' in setup and "06_s35.ipynb" in setup and "BLINDING" in setup
    assert "TestPlatform" in chain and "S35.redact(CHAIN_STATE)" in chain
    for c in (code[5], chain, analysis, end):             # D215: errors as type + redacted message, never raw
        assert "print_exc" not in c and "format_exc" not in c and "S35.show_error(e, ROOT)" in c
    assert "S35.redact(STOP)" in code[5]
    assert all("print_exc" not in c for c in code)
    assert 'e["step"] == "AP"' in analysis
    assert "blinded_bundle" in end and "summarise" not in end and "gpu_hours" not in end
    assert 'session_id="s35"' in code[5]
