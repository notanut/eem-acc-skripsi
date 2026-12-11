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


@pytest.fixture(autouse=True)
def t_scope(monkeypatch):
    """The T tests run with the S code off (the chain stops at the D212 gate W, as deployed before the S re-pin); the
    S tests turn it on with `s_on`."""
    monkeypatch.setattr(S35, "S_IMPLEMENTED", False)


@pytest.fixture
def s_on(monkeypatch):
    monkeypatch.setattr(S35, "S_IMPLEMENTED", True)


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


S35_FREEZE = "22caee6"   # tag s35-freeze: the code the S3.5 test phase ran with
PRE_FOLLOWUP = "653f343"  # last commit before the RQ2 follow-up (2026-12-10) extended the RQ2 simulator modules


@pytest.fixture
def protocol_at_pre_followup(monkeypatch):
    """The S3.4/S3.5 protocol checks are about the code the chain ran with. After the chain finished, the RQ2
    follow-up extended shared simulator modules (acc/, agent/gateway.py, sim.py, scenarios.py; original RQ2 hashes
    pinned in tests/test_rq2_followup.py), so checks that read the protocol sources read them at PRE_FOLLOWUP."""
    srcs = S34.sources_at(PRE_FOLLOWUP)
    monkeypatch.setattr(S34, "protocol_sources", lambda root=None: dict(srcs))
    monkeypatch.setattr(S35, "protocol_sources", lambda root=None: dict(srcs), raising=False)


def test_d188_s34_code_is_unchanged_since_s34s_last_snapshot(tmp_path, monkeypatch):
    """The real D188 comparison: S3.4's last accepted snapshot is rebuilt from git (its sha256 must match the
    recorded one) and compared with the S3.4 behaviour code AT THE S3.5 FREEZE. Expected: no difference (S3.5 adds
    files only). Fixed 2026-12-10: this compared with the working tree, which the RQ2 follow-up (after the S3.5 test
    phase had finished) legitimately extends (acc/baselines.py, ACC window validation, new regimes; the original RQ2
    hashes are pinned in tests/test_rq2_followup.py). The guarantee D188 gives is about the code the chain ran with."""
    s34_drive(tmp_path)
    ch = TestChainFake(tmp_path).chain
    monkeypatch.setattr(S34, "protocol_sources", lambda root=None: S34.sources_at(S35_FREEZE))
    assert ch._s34_behaviour_diff(S35.s34_inputs(tmp_path)) == []


# the RQ1 follow-up arm DR (docs/rq1_followup_design.md): the only stage3 behaviour code changed after the freeze;
# C0-C3 are unchanged (tests/test_rq1_followup_dr.py; notebook 07 replays a stored C0 unit before any DR unit)
# (hashes pinned at the DR commit: any later change inside these functions fails the test below)
DR_STAGE3_KEYS = {
    "stage3/agent/loop.py:<imports>": "1fc5e74a902b2035e5ccb28193feea52b320575a1cb3a02d9ce4c889a87ccdf6",
    "stage3/agent/loop.py:<module>": "1c40e337d3faa2c05c9ea3ee65470b61ca9a6a09bffaa12e5bd615173ce0f5aa",
    "stage3/agent/loop.py:refresh_block": "e3898901954da5a23fda3cb6447ce1c2c7029b72bcce18afc30bd248871c72c3",
    "stage3/agent/loop.py:Agent.__init__": "8d794b2b61dde3d9a34342ae040710a812ee83481566212a19e14110034af31b",
    "stage3/agent/loop.py:Agent.run_task": "e361c0ba1592306055e151b6cf9241f1583a8d752bdb5bc055c466debe3415e0",
    "stage3/agent/loop.py:run_rq1_unit": "ff618543c0be77486449cdd42ba69fea0df317d473b704a971385989abc22644",
    "stage3/agent/memory.py:<module>": "a7a20cea51fbb5e1d28c466311496f900ee331b5b6adf79654ec7f78b2c148da",
    "stage3/agent/memory.py:make_memory": "8d37f9f7167a2926022ea25526edc3e96c9e12a9fa8f04e1939fbf5087fdc03e"}


DR_COMMIT = "2134dcd"     # the commit the 14 DR units ran at (docs/evidence/rq1_followup_2026-12-11/)

# the RQ1 follow-up 2 arm DRC (docs/rq1_followup2_design.md): the functions it touches after the DR commit, pinned at
# the DRC commit; C0-C3, R and DR are unchanged against DR_COMMIT (tests/test_rq1_followup2_drc.py)
DRC_STAGE3_KEYS = {
    "stage3/agent/loop.py:<module>": "8632a38390f8fd65b8f95d54510e6ae46ac66ca397d19057c56d80937bea8369",
    "stage3/agent/loop.py:Agent.run_task": "91f8f00f594a990beae25f2f3f0bb6980fd3a699d680ddced818fcbbdf37cd19",
    "stage3/agent/loop.py:lookup_envelope": "4e41aa07ff36aaee337f9bd360bb50dbedee0f95d9fda2c50c198c08676a6718",
    "stage3/agent/loop.py:run_rq1_unit": "47738641841d371c03469ff468665355bb07681b38844e7395546903ab39cec7",
    "stage3/agent/memory.py:<module>": "1c7b0298a50891e2a1d83ac4e055499d0a05eb362c81e9cba4a4690bd618db21",
    "stage3/agent/memory.py:make_memory": "72ac94e71dcca2a22410d9575b693ffdda7c5548436b57865c530cdd5825f48d"}


def test_after_the_freeze_only_the_followups_changed_s34_behaviour_modules(tmp_path):
    """Everything that differs from the S3.4 snapshot in the working tree lies in the RQ2 simulator modules the RQ2
    follow-up extends, or is one of the named functions the RQ1 follow-up arms DR and DRC touch; nothing else in
    stage3/. DR's pins hold at the commit its units ran at (DR_COMMIT); DRC's hold in the working tree, and nothing
    else in stage3/ changed between DR_COMMIT and now. (Changed 2026-12-11 for DRC: DR's pins were checked in the
    working tree, which DRC legitimately extends.)"""
    s34_drive(tmp_path)
    ch = TestChainFake(tmp_path).chain
    diff = ch._s34_behaviour_diff(S35.s34_inputs(tmp_path))
    allowed = ("acc/", "agent/gateway.py", "scenarios.py", "sim.py", "analysis.py")
    assert [k for k in diff if not k.startswith(allowed) and k not in DR_STAGE3_KEYS
            and k not in DRC_STAGE3_KEYS] == []
    at_dr = S34.protocol_detail(S34.sources_at(DR_COMMIT))
    assert {k: at_dr.get(k) for k in DR_STAGE3_KEYS} == DR_STAGE3_KEYS
    now = S34.protocol_detail(S34.protocol_sources())
    assert {k: now.get(k) for k in DRC_STAGE3_KEYS} == DRC_STAGE3_KEYS
    changed = {k for k in set(now) | set(at_dr) if k.startswith("stage3/") and now.get(k) != at_dr.get(k)}
    assert changed == set(DRC_STAGE3_KEYS)


# -------------------------------------------------------------------------------------------- the fake platform chain
class TestChainFake:
    """A TestChain on a fake platform: units 'run' instantly with a scripted status (nothing executes)."""
    __test__ = False

    def __init__(self, root, commit=C, used=12.0, runtime="rt-a", fail=None, replay=(True, {}), repin=False,
                 analyse=None, adopt_not=None, adopt_reason="header differs: ['torch']", sigs=None, halt_on=None,
                 repin_for=None, adopt_verdicts=None):
        """`fail`: unit id -> a status (for good) or a list of statuses (one per run; then done); `adopt_not`: unit ids
        a re-pin does not adopt (they then load as not done until they run again); `sigs`: unit id -> its error
        signature; `halt_on`: unit ids whose failure halts the runner (D130); `adopt_verdicts`: unit id -> a replay
        verdict for a re-pin after AP. Like the runner, a run skips done units and failed ones not marked `retry`."""
        self.root, self.used, self.fail = Path(root), used, dict(fail or {})
        self.sigs, self.halt_on, self.adopt_verdicts = dict(sigs or {}), set(halt_on or ()), dict(adopt_verdicts or {})
        self.retry_marked: set[str] = set()
        self._halts: dict[str, str] = {}
        self.archived: list[str] = []
        self.exports: list[int] = []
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
                                   signatures=self.signatures, mark=self.mark,
                                   adopt=self.adopt if (adopt_not is not None or adopt_verdicts) else None,
                                   halts=lambda: dict(self._halts), archive=self.archive,
                                   export_s=self.export_s, repin_for=repin_for)

    def signatures(self, ph, ids):
        out = {}
        for u in ids:
            out[self.sigs.get(u, "ValueError: boom")] = out.get(self.sigs.get(u, "ValueError: boom"), 0) + 1
        return out

    def mark(self, phase, uid, status, **k):
        self.marks.append((phase, uid, status))
        if status == "retry":
            self.retry_marked.add(uid)
        elif status == "failed":
            self.state[uid] = "failed"
            self.retry_marked.discard(uid)

    def archive(self, u, reason):
        self.archived.append(u.unit_id)
        self.state.pop(u.unit_id, None)

    def export_s(self, tiers, accepted, kept=frozenset()):
        self.exports.append(sum(map(len, tiers)))
        self.exported_kept = set(kept)
        return {"s_exported": sum(self.state.get(u.unit_id) == "done" for t in tiers for u in t)}

    def adopt(self, phase, u):
        if self.state.get(u.unit_id) != "done":
            return None, None, None
        if u.unit_id in self.adopt_verdicts:
            return C, "sha", self.adopt_verdicts[u.unit_id]
        if u.unit_id in self.adopt_not:
            self.lost.add(u.unit_id)                      # not adopted: loads as not done until it runs again
            return C, "sha", self.adopt_reason
        return C, "sha", True

    def run_units(self, phase, units, meta, retry=False, load_only=False, continue_after_halt=True):
        if not load_only:
            self.calls.append((phase, len(units), retry))
            self._halts = {}
        out, halted = [], False
        for u in units:
            uid = u.unit_id
            if load_only:
                st = "not_done" if uid in self.lost else self.state.get(uid, "not_done")
            elif halted or (self.state.get(uid) == "done" and uid not in self.lost) or (
                    self.state.get(uid) == "failed" and uid not in self.retry_marked and not retry):
                st = self.state.get(uid, "not_done")       # not run: done, failed without a retry, or after a halt
            else:
                st = self.fail.get(uid)
                if isinstance(st, list):
                    st = st.pop(0) if st else None
                self.lost.discard(uid)
                self.retry_marked.discard(uid)
                self.state[uid] = st or "done"
                if st == "failed" and uid in self.halt_on:
                    self._halts[uid] = self.sigs.get(uid, "ValueError: boom")
                    halted = not continue_after_halt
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


def test_w_gate_then_ap_then_s(tmp_path, no_d188, monkeypatch):
    """D212: W holds until the S code is in; then H again, W, AP, the 11 tiers and G (updated when S arrived: this
    test used to expect a ChainHalt at S)."""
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
    assert f.run() == "done"
    ap = [e for e in f.chain.entries if e["step"] == "AP"][0]
    assert ap["primary_hash"] == "h" * 64 and seen["n"] == 101
    steps = [e["step"] for e in f.chain.entries]
    assert steps[steps.index("AP") - 3:steps.index("AP") + 1] == ["U", "H", "W", "AP"]     # W returns to H (review H1)
    assert steps[steps.index("AP") + 1:] == ["S"] * 11 + ["G"] and f.exports == [70]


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

    def changed(root=None):          # the freeze code (see S35_FREEZE) plus one new function
        out = S34.sources_at(S35_FREEZE)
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
    assert b["adoptions"] == [{"to": D2, "plans": 1, "rerun": 1, "kept": 0}]   # totals; no live 'adopted' count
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


def real_chain(root, commit=C, repin=False, logs=None, runtime=None, repin_for=None):
    pf = real_platform(root, commit, logs)
    sec = Sections(Path(root) / "s35" / "chain.json", stamp={"commit": commit, "nb_version": commit[:4]}, repin=repin)
    return pf.make_chain(sec, runtime or "rt-" + commit[:1], log=(logs.append if logs is not None else lambda m: None),
                         repin_for=repin_for), pf


def test_end_to_end_on_the_real_runner(tmp_path, dev_seeds, monkeypatch, protocol_at_pre_followup):
    s34_drive(tmp_path)
    logs: list = []
    ch, pf = real_chain(tmp_path, logs=logs)
    with pytest.raises(S34.ChainPause):
        ch.run()
    assert [e["step"] for e in ch.entries] == ["P", "T", "T", "T", "T", "H", "W"]
    p = ch.entries[0]
    assert ch.freeze()["d188"]["s34_replay_ok"] is True and ch.freeze()["d188"]["s34_replay"]["units"] == 0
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
    with pytest.raises(S34.ChainRetry, match="halted"):    # S: tier 1's SP units fail here (see the S test below)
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
    # S on the real runner (section 33). Tier 1's SP units use seeds outside SP's pool (dev seeds only here), so they
    # fail for real: two in a row with one signature halt the runner - D199, the start gate, D201, the end and G
    sh = halts(ch.entries)
    assert len(sh) == 1 and sh[0][0]["tier"] == 1 and sh[0][0]["d201"] is False and len(sh[0][2]) == 2
    sig, halted = sh[0][1], set(sh[0][2])
    t1 = ch.tiers()[0]
    assert [u.kind for u in t1] == ["rq1"] * 9 + ["sp"] * 6 and all(pf.run.is_done(u) for u in t1[:9])
    assert pf.run.failed_units("s35-S-t01") == halted                    # the halted units, marked failed
    ch, pf = real_chain(tmp_path, D2, runtime="rt-2")    # session 2, a fresh runtime: the start gate
    with pytest.raises(S34.ChainPause):
        ch.run()
    g = ch.entries[-1]
    assert g["step"] == "GATE" and g["signatures"] == [sig]
    ch.apply_user_decision({"answers": g["n"], "action": "no_fix", "signature": sig}, S34.log_fingerprint(ch.entries))
    with pytest.raises(S34.ChainRetry, match="halted"):    # the retries fail again, with the marked signature
        ch.run()
    acc = accepted(ch.entries)
    assert set(acc) == halted and all("D199" in w[0] for w in acc.values())
    assert halts(ch.entries)[-1][0]["d201"] is True                       # two S sessions in a row
    ch, pf = real_chain(tmp_path, D2, runtime="rt-3")    # session 3: D201 - one attempt each, then S ends
    assert ch.run() == "done"
    s_e = [e for e in ch.entries if e["step"] == "S"]
    assert s_e[0]["tier"] == 1 and s_e[0]["accepted_failed"] == 6 and s_e[1]["skipped"] == list(range(2, 12))
    assert s_e[1]["end"].startswith("D201") and ch.entries[-1]["step"] == "G" and ch.entries[-1]["s_exported"] == 9
    idx = json.loads((tmp_path / "s35" / "export" / "S" / "units.json").read_text())
    assert len(idx) == sum(map(len, ch.tiers())) and sum(x["status"] == "done" for x in idx) == 9 and sum(
        x["status"] == "failed" for x in idx) == 6
    b = S35.blinded_bundle(ch.S.data, "done", D2, ch.progress(), {}, settled=ch.settled_ids())
    assert not IDS.search(json.dumps(b)) and b["progress"]["s_end"].startswith("D201")
    out = S35.close_out(tmp_path)                        # section 16's close-out (no runtime) gives the same export
    assert out["s_exported"] == 9 and json.loads((tmp_path / "s35" / "closeout.json").read_text())["s_units"] == len(idx)
    assert [e.get("used") is not None for e in b["log"] if e["step"] == "G"] == [True]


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
    # S (section 33): REPIN_FOR reaches the chain; the settings check knows the new settings; epochs after AP are
    # allowed automatically; the S export at G; the close-out cell runs only when CLOSE_OUT is set
    assert "repin_for=REPIN_FOR if REPIN else None" in chain and '"REPIN_FOR", "CLOSE_OUT"' in setup
    assert "allowed automatically after AP" in code[5] and "S.zip" in analysis
    close = code[9]
    assert close.splitlines()[2] == "if CLOSE_OUT:" and "S35.close_out(ROOT)" in close and "pip" not in close
    assert "REPIN_FOR = None" in code[0] and "CLOSE_OUT = False" in code[0]


# ================================================================================ S, the descriptive tiers (section 33)
TIERS = S35.s_tiers(SET, CFG)
T1 = [u.unit_id for u in TIERS[0]]
T2 = [u.unit_id for u in TIERS[1]]
D3 = "e" * 40


def halts(entries):
    """(entry, signature, units) per halt in the SF records."""
    return [(e, sig, us) for e in entries if e["step"] == "SF" for sig, us in e.get("halts", {}).items()]


def accepted(entries):
    """{unit: the SF record's 'why' list} for every unit accepted as failed in an SF record."""
    return {u: e["why"] for e in entries if e["step"] == "SF" for u in e.get("accepted", [])}


def ids_of(f, step, key="units"):
    return [u for e in f.chain.entries if e["step"] == step for u in e.get(key, [])]


def test_s_runs_every_tier_then_g(tmp_path, no_d188, s_on):
    f = fake(tmp_path)
    assert f.run() == "done"
    steps = [e["step"] for e in f.chain.entries]
    assert steps[steps.index("AP"):] == ["AP"] + ["S"] * 11 + ["G"]
    s_e = [e for e in f.chain.entries if e["step"] == "S"]
    assert [e["tier"] for e in s_e] == list(range(1, 12)) and s_e[-1]["last"] and f.exports == [70]
    assert f.chain.entries[-1]["s_exported"] == 70 and f.chain.entries[-1]["used"] == 12.0
    assert [c[0] for c in f.calls if c[0].startswith("s35-S")] == [f"s35-S-t{k:02d}" for k in range(1, 12)]
    assert f.chain.settled_ids() >= set(T1) and f.chain.progress()["units_left"] == 0


def test_s_budget_ends_s_at_a_tier_boundary_but_tier1_is_committed(tmp_path, no_d188, s_on):
    """D184: before each tier, used + projected > budget ends S there (no pause, no user choice after AP); tier 1 is
    exempt once the hand-over check committed it (D198)."""
    f = fake(tmp_path)
    f.used = lambda: 59.0 if any(e["step"] == "AP" for e in f.chain.entries) else 12.0     # after the hand-over
    assert f.run() == "done"
    s_e = [e for e in f.chain.entries if e["step"] == "S"]
    assert s_e[0]["tier"] == 1 and not s_e[0].get("skipped")          # 59 h + tier 1 > 60, but it is committed
    assert s_e[1]["skipped"] == list(range(2, 12)) and s_e[1]["end"].startswith("budget") and s_e[1]["last"]
    assert not any(c[0] == "s35-S-t02" for c in f.calls) and f.chain.entries[-1]["step"] == "G"


def test_s_budget_without_the_tier1_commitment(tmp_path, no_d188, s_on):
    f = fake(tmp_path)
    real = f.chain._do_H

    def no_commit():                                      # suppose the hand-over had not committed tier 1
        real()
        f.chain.entries[-1]["tier1_committed"] = False
    f.chain._do_H = no_commit
    f.used = lambda: 58.0 if any(e["step"] == "AP" for e in f.chain.entries) else 12.0     # after the hand-over
    assert f.run() == "done"
    s_e = [e for e in f.chain.entries if e["step"] == "S"]
    assert len(s_e) == 1 and s_e[0]["skipped"] == list(range(1, 12)) and s_e[0]["end"].startswith("budget")
    assert f.exports == []                                # nothing ran in S: no S export


def test_s_retry_rule_sx_gate_no_fix_then_accepted(tmp_path, no_d188, s_on):
    """Section 14: a first failure is retried once in a fresh runtime; failing again is an SX (one more retry after the
    start gate); Claude's no_fix passes the gate; a third failure is accepted as failed (SA)."""
    u = T1[4]
    f = fake(tmp_path, fail={u: "failed"}, sigs={u: "KeyError: x"})
    with pytest.raises(S34.ChainRetry, match="1 units not done"):
        f.run()
    with pytest.raises(S34.ChainRetry, match="fresh runtime"):            # the same runtime: nothing runs
        f.run()
    f.chain.runtime = "rt-b"
    with pytest.raises(S34.ChainRetry, match="1 units not done"):
        f.run()
    sx = [e for e in f.chain.entries if e["step"] == "SF" and e["again"]]
    assert len(sx) == 1 and sx[0]["again"] == [u] and sx[0]["again_sigs"] == {"KeyError: x": 1}
    f.chain.runtime = "rt-c"
    g = run_until_pause(f)
    assert g["step"] == "GATE" and g["signatures"] == ["KeyError: x"]
    with pytest.raises(ValueError, match="no_fix"):
        f.answer(action="rerun")
    with pytest.raises(ValueError, match="signature"):
        f.answer(action="no_fix", signature="other")
    f.answer(action="no_fix", signature="KeyError: x")
    assert f.run() == "done"
    assert accepted(f.chain.entries) == {u: ["failed after the extra retry"]}
    assert f.marks.count(("s35-S-t01", u, "retry")) == 2 and ("s35-S-t01", u, "failed") in f.marks
    t1 = [e for e in f.chain.entries if e["step"] == "S"][0]
    assert t1["accepted_failed"] == 1 and f.chain.s_accepted() == {u}


def test_d199_a_halt_ends_the_session_and_marks_its_signature(tmp_path, no_d188, s_on):
    """D199: a halt ends the session (the rest of the tier waits); its signature is marked, so a later unit failing
    with it is accepted as failed after its first failure; the gate needs a record first."""
    a, b, c = T1[1], T1[2], T1[7]
    f = fake(tmp_path, fail={a: "failed", b: "failed", c: "failed"}, halt_on={b},
             sigs={a: "RuntimeError: z", b: "RuntimeError: z", c: "RuntimeError: z"})
    with pytest.raises(S34.ChainRetry, match="halted"):
        f.run()
    sh = halts(f.chain.entries)
    assert len(sh) == 1 and sh[0][1] == "RuntimeError: z" and sh[0][2] == [b] and not sh[0][0]["d201"]
    assert f.state.get(c) is None                         # not run: the session ended at the halt
    f.chain.runtime = "rt-b"
    assert run_until_pause(f)["step"] == "GATE"
    f.answer(action="no_fix", signature="RuntimeError: z")
    f.halt_on = set()
    assert f.run() == "done"
    sa = accepted(f.chain.entries)
    assert set(sa) == {a, b, c} and all("D199" in w[0] for w in sa.values())       # each after one more failure
    assert not any(m == ("s35-S-t01", c, "retry") for m in f.marks)                 # c: first failure, no retry


def test_d201_two_halts_in_a_row_end_s_after_the_tier(tmp_path, no_d188, s_on):
    us = T1[:6]
    f = fake(tmp_path, fail={u: "failed" for u in us}, halt_on=set(us[:4]), sigs={u: "OSError: q" for u in us})
    with pytest.raises(S34.ChainRetry, match="halted"):
        f.run()
    f.chain.runtime = "rt-b"
    assert run_until_pause(f)["step"] == "GATE"
    f.answer(action="no_fix", signature="OSError: q")
    with pytest.raises(S34.ChainRetry, match="halted"):
        f.run()
    assert [e["d201"] for e, _, _ in halts(f.chain.entries)] == [False, True]
    f.chain.runtime = "rt-c"
    assert f.run() == "done"                              # D201: the rest of tier 1, one attempt each, no halt ends it
    s_e = [e for e in f.chain.entries if e["step"] == "S"]
    assert s_e[0]["tier"] == 1 and s_e[0]["accepted_failed"] == 6
    assert s_e[1]["skipped"] == list(range(2, 12)) and s_e[1]["end"].startswith("D201")
    assert not any(c[0] == "s35-S-t02" for c in f.calls)


def test_verify_mismatch_after_ap(tmp_path, no_d188, s_on):
    """Section 14, Z after AP with no re-pin: a T unit is a deviation only; an S unit re-runs once at the next tier's
    start (counted in its check); a second mismatch keeps it failed."""
    f = fake(tmp_path)
    f.used = lambda: 12.0
    real_do_s = f.chain._do_S
    t_u, s_u = S35.t_blocks(SET, CFG)[0][0].unit_id, T1[3]
    n = {"k": 0}

    def do_s():
        n["k"] += 1
        if n["k"] == 2:                                   # after tier 1: the session-end checks found mismatches
            f.chain.S.save("verified", {t_u: {"verify_replay": False, "key": "a"},
                                        s_u: {"verify_replay": False, "key": "b"}})
        if n["k"] == 3:                                   # the re-run mismatches again
            f.chain.S.save("verified", {t_u: {"verify_replay": False, "key": "a"},
                                        s_u: {"verify_replay": False, "key": "c"}})
        real_do_s()
    f.chain._do_S = do_s
    assert f.run() == "done"
    vm = [e for e in f.chain.entries if e["step"] == "VM"]
    assert vm[0]["t_deviation"] == [t_u] and vm[0]["s_rerun"] == [s_u] and vm[0]["s_failed"] == []
    assert vm[1]["t_deviation"] == [] and vm[1]["s_failed"] == [s_u]
    assert f.archived == [s_u, s_u] and f.chain.s_accepted() == {s_u}
    assert [c[0] for c in f.calls if c[0].startswith("s35-S")][:3] == ["s35-S-t01", "s35-S-t01", "s35-S-t02"]


# ------------------------------------------------------------------------------------------ re-pins after AP (D192)
def to_tier2_with_x(tmp_path, sig="KeyError: x"):
    """A chain whose tier-1 unit T1[4] was accepted as failed with `sig` (three failures), stopped in tier 2."""
    u = T1[4]
    v = TIERS[1][0].unit_id
    f = fake(tmp_path, fail={u: "failed", v: "failed"}, sigs={u: sig, v: "OSError: other"})
    for rt in ("rt-a", "rt-b"):
        f.chain.runtime = rt
        with pytest.raises(S34.ChainRetry):
            f.run()
    f.chain.runtime = "rt-c"
    assert run_until_pause(f)["step"] == "GATE"
    f.answer(action="no_fix", signature=sig)
    with pytest.raises(S34.ChainRetry):                   # tier 1 done (u accepted); tier 2's v fails once
        f.run()
    assert f.chain.s_accepted() == {u}
    return f, u, v


def open_stall(f, kind="start"):
    """D227: a session after AP that could not start an S unit (here: the runtime did not start)."""
    assert S35.note_stall(f.chain.S, kind) and f.chain._open_stall()


def repin(tmp_path, f, commit, rf, runtime="rt-r", **kw):
    kw.setdefault("adopt_not", set())
    g = TestChainFake(tmp_path, commit=commit, repin=True, runtime=runtime, repin_for=rf, **kw)
    g.state, g.fail, g.sigs, g.marks = dict(f.state), dict(f.fail), dict(f.sigs), list(f.marks)
    g.retry_marked = set(f.retry_marked)
    return g


def test_repin_after_ap_needs_repin_for_and_then_a_revert(tmp_path, no_d188, s_on):
    f, u, v = to_tier2_with_x(tmp_path)
    plans = {p.name: p.read_bytes() for p in (tmp_path / "plans").glob("*.json")}
    g = repin(tmp_path, f, D2, None)
    p = run_until_pause(g)
    assert p["step"] == "RF" and "REPIN_FOR is missing" in p["reasons"][0] and p["commit"] == D2
    assert {q.name: q.read_bytes() for q in (tmp_path / "plans").glob("*.json")} == plans      # nothing written
    assert not g.calls
    assert run_until_pause(g)["n"] == p["n"]             # it stays refused at this commit
    h = repin(tmp_path, g, D3, "KeyError: x")             # not a revert: refused again
    q = run_until_pause(h)
    assert q["step"] == "RF" and any("revert" in r for r in q["reasons"])
    k = repin(tmp_path, h, "f" * 40, S35.REVERT)
    with pytest.raises(S34.ChainRetry, match="s35-S-t02"):    # the revert: no unit re-runs; S continues (v's retry)
        k.run()
    rp = [e for e in k.chain.entries if e["step"] == "RP"][0]
    assert rp["for"] == "revert" and rp["revert_of"] == D3
    assert rp["revert_for"] == []                         # D220: both refusals were procedural - no attempt used
    assert "reruns" not in rp and u in k.chain.s_accepted()
    assert R.read_plan(tmp_path, "s35-T-b01")["frozen_commit"] == C                       # T never re-planned
    assert R.read_plan(tmp_path, "s35-S-t03")["frozen_commit"] == "f" * 40
    assert not any(e["step"] == "Z" for e in k.chain.entries)          # the protocol is the accepted one: no Z
    assert k.chain.S.data["freeze_addenda"][-1]["commit"] == "f" * 40


def test_a_fix_repin_reruns_the_signatures_units_once(tmp_path, no_d188, s_on, monkeypatch):
    """An adopted fix for a signature (D202): the S units accepted as failed with it re-run once, at the next tier's
    start (after its check, section 14); the Z is answered automatically; a second fix for it is refused (D202)."""
    f, u, v = to_tier2_with_x(tmp_path)
    real = S35.protocol_sources

    def fixed(root=None):
        out = real(root)
        out["stage3/agent/memory.py"] += "\n\ndef fixed():\n    return 1\n"
        return out
    monkeypatch.setattr(S35, "protocol_sources", fixed)
    g = repin(tmp_path, f, D2, "KeyError: x")
    g.fail.pop(u)                                         # the fix works for u; v's cause went away too
    g.fail.pop(v)
    assert g.run() == "done"
    rp = [e for e in g.chain.entries if e["step"] == "RP"][0]
    assert rp["for"] == "KeyError: x" and rp["reruns"] == [u] and u not in g.chain.s_accepted()
    z = [e for e in g.chain.entries if e["step"] == "Z"][-1]
    assert z["auto"] and not z.get("pause") and "stage3/agent/memory.py:fixed" in z["changed"]["changed_code"]
    runs = [c[0] for c in g.calls if c[0].startswith("s35-S")]
    assert runs[:3] == ["s35-S-t02", "s35-S-t01", "s35-S-t03"]           # u re-runs at tier 3's start
    assert g.state[u] == "done" and g.chain.S.data["s_due"]["s35-S-t03"] == [u]
    assert g.chain.entries[-1]["step"] == "G"
    h = repin(tmp_path, g, D3, "KeyError: x")             # after G nothing is evaluated (review L5)
    assert h.run() == "done"


def test_a_second_fix_for_a_signature_is_refused(tmp_path, no_d188, s_on, monkeypatch):
    f, u, v = to_tier2_with_x(tmp_path)
    g = repin(tmp_path, f, D2, "KeyError: x")             # an adopted fix (no protocol change here)
    with pytest.raises(S34.ChainRetry):                   # tier 2's v still fails (its own rule)
        g.run()
    assert [e["for"] for e in g.chain.entries if e["step"] == "RP"] == ["KeyError: x"]
    h = repin(tmp_path, g, D3, "KeyError: x", runtime="rt-q")
    q = run_until_pause(h)
    assert q["step"] == "RF" and any("D202" in r for r in q["reasons"]) and not q["procedural"]


@pytest.mark.parametrize("path,why", [("stage3/analysis/stats.py", "frozen analysis"),
                                      ("stage3/s35.py", "D203"), ("stage3/s34_platform.py", "D203")])
def test_repin_after_ap_hash_rules_and_d203(tmp_path, no_d188, s_on, monkeypatch, path, why):
    f, u, v = to_tier2_with_x(tmp_path)
    real = S35.protocol_sources

    def changed(root=None):
        out = real(root)
        out[path] += "\n\ndef extra():\n    return 1\n"
        return out
    monkeypatch.setattr(S35, "protocol_sources", changed)
    g = repin(tmp_path, f, D2, "KeyError: x")
    p = run_until_pause(g)
    assert p["step"] == "RF" and any(why in r for r in p["reasons"]) and not p["stall"]


def test_repin_after_ap_d197_replay_mismatch_refuses(tmp_path, no_d188, s_on):
    f, u, v = to_tier2_with_x(tmp_path)
    t_u = S35.t_blocks(SET, CFG)[2][1].unit_id
    g = repin(tmp_path, f, D2, "KeyError: x", adopt_verdicts={t_u: False})
    p = run_until_pause(g)
    assert p["step"] == "RF" and any(r.startswith("D197: 1 finished") for r in p["reasons"])
    assert R.read_plan(tmp_path, "s35-S-t01")["frozen_commit"] == C


def test_repin_after_ap_transient_replay_error_waits(tmp_path, no_d188, s_on):
    f, u, v = to_tier2_with_x(tmp_path)
    t_u = S35.t_blocks(SET, CFG)[2][1].unit_id
    g = repin(tmp_path, f, D2, "KeyError: x", adopt_verdicts={t_u: "OSError: [Errno 5]"})
    with pytest.raises(S34.ChainRetry, match="D197 check"):
        g.run()
    assert R.read_plan(tmp_path, "s35-S-t01")["frozen_commit"] == C and not g.calls
    h = repin(tmp_path, g, D2, None, runtime="rt-other")           # same commit, the next session: REPIN_FOR kept
    h.chain.S.data.setdefault("repin_for", {})
    h.adopt_verdicts = {t_u: "OSError: [Errno 5]"}
    p = run_until_pause(h)                                # still failing in a fresh runtime: a D197 refusal
    assert p["step"] == "RF" and p["for"] == "KeyError: x"


def test_a_refused_stall_fix_stops_s_after_the_revert(tmp_path, no_d188, s_on, monkeypatch):
    f, u, v = to_tier2_with_x(tmp_path)
    open_stall(f)                                         # D227: only a recorded stall makes 'stall:' a stall fix
    real = S35.protocol_sources

    def changed(root=None):
        out = real(root)
        out["stage3/agent/loop.py"] += "\n\ndef extra():\n    return 1\n"
        return out
    monkeypatch.setattr(S35, "protocol_sources", changed)
    g = repin(tmp_path, f, D2, "stall:pip")
    p = run_until_pause(g)
    assert p["step"] == "RF" and p["stall"] and any("D194" in r for r in p["reasons"])
    monkeypatch.setattr(S35, "protocol_sources", real)
    h = repin(tmp_path, g, D3, S35.REVERT)
    assert h.run() == "done"
    s_e = [e for e in h.chain.entries if e["step"] == "S"]
    assert s_e[-1]["skipped"] == list(range(2, 12)) and s_e[-1]["end"].startswith("stall")


def test_an_env_only_stall_fix_is_accepted(tmp_path, no_d188, s_on):
    f, u, v = to_tier2_with_x(tmp_path)
    open_stall(f)
    g = repin(tmp_path, f, D2, "stall:pip")               # no protocol file changed (e.g. llm/t4.py, D216)
    with pytest.raises((S34.ChainRetry, S34.ChainPause)):
        g.run()
    rp = [e for e in g.chain.entries if e["step"] == "RP"]
    assert rp and rp[0]["for"] == "stall:pip" and not any(e["step"] == "RF" for e in g.chain.entries)


def test_backend_change_after_ap_is_accepted_automatically(tmp_path, no_d188, s_on):
    f, u, v = to_tier2_with_x(tmp_path)
    FE["backend_sha256"], FE["backend"] = "b2", {"x": 2}
    try:
        g = TestChainFake(tmp_path, runtime="rt-n")
        g.state, g.fail, g.sigs = dict(f.state), dict(f.fail), dict(f.sigs)
        g.chain.backend_extra = lambda: {"backend": {"x": 2}, "backend_sha256": "b2"}
        with pytest.raises((S34.ChainRetry, S34.ChainPause)):
            g.run()
        z = [e for e in g.chain.entries if e["step"] == "Z"]
        assert z and z[-1]["auto"] and z[-1]["changed"]["backend_sha256"] == ["b", "b2"] and not z[-1].get("pause")
    finally:
        FE["backend_sha256"], FE["backend"] = "b", {"x": 1}


def test_s_bundle_and_progress_stay_blind(tmp_path, no_d188, s_on):
    f, u, v = to_tier2_with_x(tmp_path)
    prog = f.chain.progress()
    assert prog["in_progress"] == "tier 2 of 11" and prog["tiers_done"] == 1 and "next_tier_fits" not in prog
    b = S35.blinded_bundle(f.chain.S.data, "RETRY", C, prog, {}, settled=f.chain.settled_ids())
    text = json.dumps(b)
    assert u not in text and v not in text and not IDS.search(text)
    for e in b["log"]:
        assert set(e) <= set(S35.KEEP) | set(S35.COUNTED) | {"changed", "halts"} | set(S35.HOURS.get(e["step"], ()))
        if e["step"] in ("S", "SF", "GATE", "AP", "W"):
            assert "used" not in e                        # D200: no hours in S until its end
        assert "sig_of" not in e and "runtime" not in e and "keys" not in e
    sf = [e for e in b["log"] if e["step"] == "SF" and e["accepted"]][0]
    assert sf["accepted"] == 1 and sf["accepted_sigs"] == {"KeyError: x": 1}
    assert set(prog) <= {"tiers_done", "tiers", "units_done", "units_accepted_failed", "units_left", "in_progress",
                         "eta_hours_frozen_model", "s_end", "open_signatures", "next_tier_fits"}


def test_the_d212_repin_changes_only_the_chain_and_notebook_06():
    """The re-pin that adds S (D212) must change nothing but `s35.py` and notebook 06 against the frozen commit the T
    sessions run (s35-freeze, 22caee6): no analysis module, no S3.4 protocol file, no other protocol data. So its Z
    names exactly those, and every finished T unit replays identically (no behaviour module changed)."""
    import subprocess
    repo = Path(__file__).resolve().parents[1]
    if subprocess.run(["git", "cat-file", "-e", "22caee6^{commit}"], cwd=repo).returncode:
        pytest.skip("the frozen commit 22caee6 is not in this checkout")
    before = S34.protocol_detail(S35.sources_at("22caee6"))
    now = S34.protocol_detail(S35.sources_at(PRE_FOLLOWUP))    # the re-pinned code, before the RQ2 follow-up
    diff = sorted(k for k in set(before) | set(now) if before.get(k) != now.get(k))
    files = {k.split(":")[0] for k in diff}
    assert files <= {"stage3/s35.py", "notebooks/06_s35.ipynb"}, files
    assert "stage3/s35.py:<module>" in diff                # S_IMPLEMENTED: True


# ------------------------------------------------------------------------------- the S-part review's findings (r6)
def test_h1_a_crash_after_the_rp_record_finishes_the_adoption(tmp_path, no_d188, s_on, monkeypatch):
    """Review H1: a crash between the RP record and the S plan writes; the next session finishes the writes and does
    not decide the re-pin again (no RF at an accepted commit)."""
    f, u, v = to_tier2_with_x(tmp_path)
    real, n = R.write_plan, {"k": 0}

    def flaky(*a, **k):
        n["k"] += 1
        if n["k"] == 1:
            raise OSError("Drive went away")
        return real(*a, **k)
    monkeypatch.setattr(R, "write_plan", flaky)
    g = repin(tmp_path, f, D2, "KeyError: x")
    with pytest.raises(OSError):
        g.run()
    assert [e["step"] for e in g.chain.entries if e["step"] in ("RP", "RF")] == ["RP"]
    h = repin(tmp_path, g, D2, None, runtime="rt-h")
    h.chain.S.data.get("stamp")                           # same commit: no new re-pin, the writes finish
    with pytest.raises(S34.ChainRetry, match="s35-S-t02"):
        h.run()
    assert [e["step"] for e in h.chain.entries if e["step"] in ("RP", "RF")] == ["RP"]
    assert all(R.read_plan(tmp_path, f"s35-S-t{k:02d}")["frozen_commit"] == D2 for k in range(1, 12))
    assert len([a for a in h.chain.S.data["adoptions"] if a["phase"] == "s35-S-t01" and a["to"] == D2]) == 1


def test_m1_a_halt_while_rerunning_an_earlier_tier_records_the_current_tier(tmp_path, no_d188, s_on):
    f, u, v = to_tier2_with_x(tmp_path)
    g = repin(tmp_path, f, D2, "KeyError: x")
    g.fail.pop(v)
    g.halt_on = {u}                                       # the fix did not work: u fails and halts in its re-run
    with pytest.raises(S34.ChainRetry, match="halted"):
        g.run()
    sf = [e for e in g.chain.entries if e["step"] == "SF"][-1]
    assert sf["phase"] == "s35-S-t01" and sf["tier"] == 3 and sf["halts"] == {"KeyError: x": [u]}
    assert sf["accepted"] == [u] and sf["why"] == ["re-run once"]


def test_m2_a_refused_stall_fix_survives_a_refused_revert(tmp_path, no_d188, s_on, monkeypatch):
    f, u, v = to_tier2_with_x(tmp_path)
    open_stall(f)
    real = S35.protocol_sources

    def changed(root=None):
        out = real(root)
        out["stage3/agent/loop.py"] += "\n\ndef extra():\n    return 1\n"
        return out
    monkeypatch.setattr(S35, "protocol_sources", changed)
    g = repin(tmp_path, f, D2, "stall:pip")
    assert run_until_pause(g)["stall"] is True
    h = repin(tmp_path, g, D3, S35.REVERT)                # a bad revert: the change is still there
    q = run_until_pause(h)
    assert q["step"] == "RF" and any("a revert must equal" in r for r in q["reasons"])
    monkeypatch.setattr(S35, "protocol_sources", real)
    k = repin(tmp_path, h, "f" * 40, S35.REVERT)
    assert k.run() == "done"
    rp = [e for e in k.chain.entries if e["step"] == "RP"][-1]
    assert rp["revert_stall"] is True                     # the stall refusal still counts (D194)
    assert [e for e in k.chain.entries if e["step"] == "S"][-1]["end"].startswith("stall")


def test_m3_a_revert_passes_d197_trivially(tmp_path, no_d188, s_on):
    """Section 12: a revert's files equal the accepted ones, so D197 passes trivially - even when finished units can
    no longer be replayed (e.g. after an accepted backend change)."""
    f, u, v = to_tier2_with_x(tmp_path)
    g = repin(tmp_path, f, D2, None)                      # refused (REPIN_FOR missing)
    assert run_until_pause(g)["step"] == "RF"
    t_u = S35.t_blocks(SET, CFG)[0][0].unit_id
    h = repin(tmp_path, g, D3, S35.REVERT, adopt_verdicts={t_u: "header differs: ['llama_cpp']"})
    with pytest.raises(S34.ChainRetry, match="s35-S-t02"):
        h.run()
    assert [e["for"] for e in h.chain.entries if e["step"] == "RP"] == ["revert"]


def test_l1_due_reruns_interrupted_continue_in_the_tiers_next_session(tmp_path, no_d188, s_on):
    f = fake(tmp_path)
    f.used = lambda: 12.0
    s1, s2 = T1[0], T1[1]
    real_do_s, n = f.chain._do_S, {"k": 0}

    def do_s():
        n["k"] += 1
        if n["k"] == 2:                                   # after tier 1: both mismatch -> re-run once, at tier 2
            f.chain.S.save("verified", {s1: {"verify_replay": False, "key": "a"},
                                        s2: {"verify_replay": False, "key": "b"}})
            f.fail[s1], f.sigs[s1], f.halt_on = "failed", "ZeroDivisionError: q", {s1}
        real_do_s()
    f.chain._do_S = do_s
    with pytest.raises(S34.ChainRetry, match="halted"):   # s1's re-run halts: s2 is not reached
        f.run()
    assert f.state.get(s2) is None and f.chain.S.data["s_due"]["s35-S-t02"] == sorted([s1, s2])
    f.chain.runtime = "rt-b"
    assert run_until_pause(f)["step"] == "GATE"
    f.answer(action="no_fix", signature="ZeroDivisionError: q")
    assert f.run() == "done"
    assert f.state[s2] == "done"                          # run in tier 2's next session, before tier 2's units
    i = [c[0] for c in f.calls].index("s35-S-t02")
    assert [c[0] for c in f.calls][i - 1] == "s35-S-t01"


def test_l3_a_stale_decision_at_a_gate_is_ignored(tmp_path, no_d188, s_on):
    """Review L3: a USER_DECISION left in cell 0 from an earlier pause (here the blind 'extend') is recognised as
    already recorded at a later start-gate pause: nothing raises, nothing new is recorded."""
    u = T1[4]
    f = fake(tmp_path, used=55.0, fail={u: "failed"}, sigs={u: "KeyError: x"})
    assert run_until_pause(f)["step"] == "B"
    d0 = {"answers": f.chain.entries[-1]["n"], "action": "extend", "add_hours": 10}
    f.chain.apply_user_decision(d0, S34.log_fingerprint(f.chain.entries))
    for rt in ("rt-a", "rt-b"):
        f.chain.runtime = rt
        with pytest.raises(S34.ChainRetry):
            f.run()
    f.chain.runtime = "rt-c"
    g = run_until_pause(f)
    assert g["step"] == "GATE"
    got = f.chain.apply_user_decision(d0, S34.log_fingerprint(f.chain.entries))
    assert got["decision"]["action"] == "extend" and f.chain.entries[-1]["n"] == g["n"]


def test_d223_d201_accepts_units_that_already_failed(tmp_path, no_d188, s_on):
    """D223: in D201 mode a unit that already failed (waiting for its retry) is accepted without another run."""
    us = T1[:6]
    f = fake(tmp_path, fail={u: "failed" for u in us}, halt_on={us[0]},
             sigs={**{u: "OSError: q" for u in us}, us[1]: "KeyError: other"})
    with pytest.raises(S34.ChainRetry, match="halted"):   # session 1: us[0] fails and halts
        f.run()
    f.chain.runtime, f.halt_on = "rt-b", {us[2]}
    run_until_pause(f)
    f.answer(action="no_fix", signature="OSError: q")
    with pytest.raises(S34.ChainRetry, match="halted"):   # session 2: us[1] fails (another signature), us[2] halts
        f.run()
    assert halts(f.chain.entries)[-1][0]["d201"] is True
    waiting = {u for u in us if f.state.get(u) == "failed"} - f.chain.s_accepted()
    assert waiting == {us[1]}
    f.chain.runtime = "rt-c"
    n_marks = len(f.marks)
    assert f.run() == "done"
    assert accepted(f.chain.entries)[us[1]] == ["D201: already attempted"]
    assert not any(m[2] == "retry" and m[1] == us[1] for m in f.marks[n_marks:])     # not run again


def test_d222_archive_discards_the_result_and_its_cache(tmp_path):
    u = R.Unit("s35-S-t01", "rq1", "dev", "rq1", 1900, "C0", n_tasks=3)
    R.write_plan(tmp_path, u.phase, [u], 1, frozen_commit=C, blind=True)
    pf = real_platform(tmp_path)
    pf.run_units(u.phase, [u], None)
    assert pf.run.is_done(u) and pf.run.cache_path(u).exists()
    pf.archive(u, "verify_mismatch_after_ap")
    assert not pf.run.result_path(u).exists() and not pf.run.cache_path(u).exists() and not pf.run.is_done(u)
    pf.archive(u, "verify_mismatch_after_ap")             # idempotent


# ------------------------------------------------------------------- the S-part second opinion (2026-12-03): D226, D227
def refused_then_revert(tmp_path, f, rt="rt-v", **kw):
    """A refused re-pin (REPIN_FOR missing: procedural), then the mandatory revert re-pin."""
    g = repin(tmp_path, f, D2, None)
    assert run_until_pause(g)["step"] == "RF"
    return repin(tmp_path, g, "f" * 40, S35.REVERT, runtime=rt, **kw)


@pytest.mark.parametrize("reason", ["header differs: ['llama_cpp']", "False"])
def test_d226_a_revert_keeps_a_finished_s_unit_that_does_not_replay(tmp_path, no_d188, s_on, reason):
    """2nd opinion H1: a finished S unit whose replay at the revert commit fails (a backend change, a header
    difference, a divergence) is kept - never re-run, listed in RP.kept, exported flagged - since a revert re-runs
    nothing (section 12)."""
    f, u, v = to_tier2_with_x(tmp_path)
    w = T1[0]
    assert f.state[w] == "done"
    h = refused_then_revert(tmp_path, f, adopt_not={w}, adopt_reason=reason)   # adopt_not: loads as not done
    h.fail.pop(v)
    assert h.run() == "done"
    rp = [e for e in h.chain.entries if e["step"] == "RP"][-1]
    assert rp["for"] == "revert" and rp["kept"] == [w] and h.chain.kept() == {w}
    assert ("s35-S-t01", w, "failed") in h.marks and w not in h.chain.s_accepted()
    assert not any(c[0] == "s35-S-t01" for c in h.calls)            # never re-run (tier 3's start included)
    assert w not in h.chain.S.data["s_due"].get("s35-S-t03", [])
    assert h.exported_kept == {w}
    rec = [a for a in h.chain.S.data["adoptions"] if a["phase"] == "s35-S-t01"][-1]
    assert rec["kept"] == {w: reason} and rec["rerun"] == []
    b = S35.blinded_bundle(h.chain.S.data, "done", "f" * 40, h.chain.progress(), {}, settled=h.chain.settled_ids())
    assert [e["kept"] for e in b["log"] if e["step"] == "RP"] == [1] and w not in json.dumps(b)
    assert b["adoptions"][-1]["kept"] == 1
    assert [e["step"] for e in h.chain.entries].count("G") == 1


def test_d226_a_drive_error_at_a_revert_waits_then_keeps(tmp_path, no_d188, s_on):
    """D217 at a revert: a Drive / I/O error decides nothing (nothing moves, nothing runs); still failing in a fresh
    runtime, the unit is kept (D226)."""
    f, u, v = to_tier2_with_x(tmp_path)
    w = T1[0]
    h = refused_then_revert(tmp_path, f, adopt_not={w}, adopt_reason="OSError: [Errno 5]")
    with pytest.raises(S34.ChainRetry, match="revert: 1 finished"):
        h.run()
    assert R.read_plan(tmp_path, "s35-S-t01")["frozen_commit"] == C and not h.calls
    assert not any(e["step"] == "RP" for e in h.chain.entries)
    k = repin(tmp_path, h, "f" * 40, None, runtime="rt-w", adopt_not={w}, adopt_reason="OSError: [Errno 5]")
    with pytest.raises(S34.ChainRetry, match="s35-S-t02"):
        k.run()
    assert [e["kept"] for e in k.chain.entries if e["step"] == "RP"] == [[w]]
    assert R.read_plan(tmp_path, "s35-S-t01")["frozen_commit"] == "f" * 40


def test_d226_kept_units_are_not_compared_by_a_later_fix(tmp_path, no_d188, s_on):
    """A unit kept after a revert is not compared again by D197 (like a recorded mismatch): a later fix is not
    refused for it."""
    f, u, v = to_tier2_with_x(tmp_path)
    w = T1[0]
    h = refused_then_revert(tmp_path, f, adopt_not={w}, adopt_reason="header differs: ['llama_cpp']")
    with pytest.raises(S34.ChainRetry):
        h.run()
    k = repin(tmp_path, h, D3, "OSError: other", runtime="rt-k", adopt_verdicts={w: "header differs: ['x']"})
    k.state[w] = "done"                                   # its stored result is still on Drive (the real adopt replays it)
    try:
        k.run()
    except (S34.ChainRetry, S34.ChainPause):
        pass
    assert not any(e["step"] == "RF" and e["commit"] == D3 for e in k.chain.entries)
    assert [e["for"] for e in k.chain.entries if e["step"] == "RP"] == ["revert", "OSError: other"]


def test_d228_a_refused_stall_fix_without_an_open_stall_is_procedural(tmp_path, no_d188, s_on, monkeypatch):
    """2nd opinion M1 / D228: a stall fix refused on the merits (D194) while no stall is open is procedural (D220):
    the revert after it does not stop S, so a human cannot end S at will. (Rule changed by D228: it is judged as
    usual, no longer refused for the missing stall alone.)"""
    f, u, v = to_tier2_with_x(tmp_path)
    assert not f.chain._open_stall()
    real = S35.protocol_sources

    def changed(root=None):
        out = real(root)
        out["stage3/agent/loop.py"] += "\n\ndef extra():\n    return 1\n"
        return out
    monkeypatch.setattr(S35, "protocol_sources", changed)
    g = repin(tmp_path, f, D2, "stall:pip")
    p = run_until_pause(g)
    assert p["step"] == "RF" and p["procedural"] and p["stall"]
    assert [r[:5] for r in p["reasons"]] == ["D194:"] and "stops for good" not in p["pause"]
    monkeypatch.setattr(S35, "protocol_sources", real)
    h = repin(tmp_path, g, D3, S35.REVERT)
    h.fail.pop(v)
    assert h.run() == "done"
    assert [e for e in h.chain.entries if e["step"] == "RP"][-1]["revert_stall"] is False
    s_e = [e for e in h.chain.entries if e["step"] == "S"]
    assert len(s_e) == 11 and not any(e.get("skipped") for e in s_e)


def test_d227_when_a_stall_is_recorded_and_when_it_closes(tmp_path, no_d188, s_on):
    assert not S35.stall_due([{"n": 0, "step": "P"}, {"n": 1, "step": "T"}])   # before AP: never (T untouched)
    g = fake(tmp_path / "y")
    g.fail = {T1[0]: "failed"}
    with pytest.raises(S34.ChainRetry):
        g.run()                                           # S started: a unit failed
    assert not S35.note_stall(g.chain.S, "error", S34.ChainHalt("x"))     # a chain rule is no stall
    assert not S35.note_stall(g.chain.S, "error", S34.ChainRetry("x"))
    assert not g.chain.note_stall(OSError("Drive"))       # this session ran a unit: no stall
    assert not g.chain._open_stall()
    g2 = TestChainFake(tmp_path / "y", runtime="rt-2")
    g2.fail = {}
    g2.state = dict(g.state)
    g2.chain.mark = g.chain.mark
    g2.chain._running = True                              # an environment error inside the chain's run
    assert not g2.chain.note_stall(KeyboardInterrupt())   # D229: an interrupt never is (rule changed)
    assert g2.chain.note_stall(ImportError("llama_cpp")) and g2.chain._open_stall()
    st = g2.chain.entries[-1]
    assert st["step"] == "ST" and st["kind"] == "error" and st["error_type"] == "ImportError"
    assert g2.chain.next_step() == "S"
    b = S35.blinded_bundle(g2.chain.S.data, "x", C, {}, {})
    assert b["log"][-1] == {"n": st["n"], "step": "ST", "kind": "error", "error_type": "ImportError"}
    g2.retry_marked = set(g.retry_marked)
    with pytest.raises(S34.ChainRetry):                   # the next session runs units: the stall closes
        g2.chain.runtime = "rt-3"
        g2.fail = {T1[0]: "failed"}
        g2.run()
    assert not g2.chain._open_stall()


def test_d227_no_stall_while_a_pause_is_open_or_after_s_ended(tmp_path, no_d188, s_on):
    f, u, v = to_tier2_with_x(tmp_path)
    f.chain.S.append("log", {"n": len(f.chain.entries), "step": "GATE", "pause": "x", "fix": True})
    assert not S35.note_stall(f.chain.S, "start")
    g = fake(tmp_path / "z")
    assert g.run() == "done"
    assert not S35.note_stall(g.chain.S, "start")


def test_l1_nothing_acts_after_s_has_ended(tmp_path, no_d188, s_on):
    """2nd opinion L1: after S's last entry a backend change or a re-pin is only logged (no Z, no second G), and a
    decision recorded with next 'S' does not run a tier past the last."""
    f = fake(tmp_path)
    assert f.run() == "done"
    n = len(f.chain.entries)
    FE["backend_sha256"], FE["backend"] = "b2", {"x": 2}
    try:
        g = TestChainFake(tmp_path, commit=D2, repin=True, runtime="rt-n", adopt_not=set(), repin_for="x")
        g.state = dict(f.state)
        g.chain.backend_extra = lambda: {"backend": {"x": 2}, "backend_sha256": "b2"}
        assert g.run() == "done"
        assert len(g.chain.entries) == n and not g.calls
        assert any("after S's end" in m for m in g.logs)
    finally:
        FE["backend_sha256"], FE["backend"] = "b", {"x": 1}
    g.chain.S.append("log", {"n": n, "step": "U", "next": "S"})
    assert g.chain.next_step() == "done" and g.run() == "done"
    assert [e["step"] for e in g.chain.entries].count("G") == 1
    assert R.read_plan(tmp_path, "s35-S-t01")["frozen_commit"] == C            # no plan moved after the end


def test_l1_after_the_last_tier_g_comes_even_after_a_z(tmp_path, no_d188, s_on):
    f = fake(tmp_path)
    real = f.chain._do_G
    f.chain._do_G = lambda: (_ for _ in ()).throw(OSError("Drive"))
    with pytest.raises(OSError):
        f.run()
    assert f.chain.entries[-1]["step"] == "S" and f.chain.entries[-1]["last"]
    f.chain.S.append("log", {"n": len(f.chain.entries), "step": "Z", "auto": True})
    f.chain._do_G = real
    assert f.chain.next_step() == "G" and f.run() == "done"
    assert f.chain.entries[-1]["step"] == "G" and f.chain.entries[-1]["commit"] == C


def test_l2_a_crash_after_the_run_still_needs_a_fresh_runtime(tmp_path, no_d188, s_on):
    """2nd opinion L2: an error after the run but before its record (here: reading the signatures) leaves the run
    announced; re-running the cell in the same runtime settles it as that runtime's failure, so the retry still needs
    a fresh runtime, and the failure counts once."""
    u = T1[4]
    f = fake(tmp_path, fail={u: "failed"}, sigs={u: "KeyError: x"})
    real, n = f.chain.signatures, {"k": 0}

    def flaky(phase, ids):
        n["k"] += 1
        if n["k"] == 1:
            raise OSError("Drive went away")
        return real(phase, ids)
    f.chain.signatures = flaky
    with pytest.raises(OSError):
        f.run()
    assert f.chain.S.data["s_pending"]["phase"] == "s35-S-t01"
    assert not any(e["step"] == "SF" for e in f.chain.entries)
    with pytest.raises(S34.ChainRetry, match="fresh runtime"):           # the same runtime: u does not run again
        f.run()
    assert [c[0] for c in f.calls if c[0] == "s35-S-t01"] == ["s35-S-t01"]
    sf = [e for e in f.chain.entries if e["step"] == "SF"]
    assert len(sf) == 1 and sf[0]["failed"] == [u] and sf[0]["runtime"] == "rt-a"
    assert f.chain.S.data["s_pending"] is None
    f.chain.runtime = "rt-b"                              # a fresh runtime: the retry runs; its 2nd failure is an SX
    with pytest.raises(S34.ChainRetry, match="1 units not done"):
        f.run()
    assert [e["again"] for e in f.chain.entries if e["step"] == "SF"][-1] == [u]


def test_l2_a_crash_after_the_revert_record_before_its_marks(tmp_path, no_d188, s_on, monkeypatch):
    """D226 in the crash window: RP (with `kept`) is recorded, then the session dies before the kept unit's mark. The
    next session finishes the revert (marks first, then the plans) and the kept unit never runs."""
    f, u, v = to_tier2_with_x(tmp_path)
    w = T1[0]
    h = refused_then_revert(tmp_path, f, adopt_not={w}, adopt_reason="header differs: ['llama_cpp']")
    real = h.mark

    def dies(phase, uid, status, **k):
        if uid == w:
            raise OSError("Drive went away")
        return real(phase, uid, status, **k)
    h.chain.mark = dies
    with pytest.raises(OSError):
        h.run()
    assert [e["kept"] for e in h.chain.entries if e["step"] == "RP"] == [[w]]
    assert R.read_plan(tmp_path, "s35-S-t01")["frozen_commit"] == C              # nothing moved yet
    k = repin(tmp_path, h, "f" * 40, None, runtime="rt-k2", adopt_not={w},
              adopt_reason="header differs: ['llama_cpp']")
    k.fail.pop(v)
    assert k.run() == "done"
    assert ("s35-S-t01", w, "failed") in k.marks and not any(c[0] == "s35-S-t01" for c in k.calls)
    assert len([a for a in k.chain.S.data["adoptions"] if a["phase"] == "s35-S-t01" and a["to"] == "f" * 40]) == 1

def test_d226_export_flags_kept_units(tmp_path):
    """export_units: a kept unit's stored payload is exported with the status `kept_unverified`; accepted and failed
    units have no file."""
    tiers = S35.s_tiers(SET, CFG)[:1]
    ph = tiers[0][0].phase
    R.write_plan(tmp_path, ph, tiers[0], 1, frozen_commit=C, blind=True)
    k, d, a = tiers[0][0], tiers[0][1], tiers[0][2]
    for u in (k, d):
        f = tmp_path / "units" / ph / f"{u.unit_id}.json"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({"unit": u.to_json()}))
    info = S35.export_units(tmp_path, tiers, {a.unit_id}, "S", lambda u, plan: {} if u == d else None,
                            lambda phase: set(), {k.unit_id})
    idx = {R.Unit.from_json(e["unit"]).unit_id: e for e in
           json.loads((tmp_path / "s35" / "export" / "S" / "units.json").read_text())}
    assert idx[k.unit_id]["status"] == "kept_unverified" and idx[k.unit_id]["file"] == f"{k.unit_id}.json"
    assert idx[d.unit_id]["status"] == "done" and idx[a.unit_id]["status"] == "failed"
    assert info["s_exported"] == 2 and (tmp_path / "s35" / "export" / "S.zip").exists()


def test_l2_a_run_cut_off_is_settled_as_the_runtime_it_ran_in(tmp_path, no_d188, s_on):
    """A run announced in rt-a and cut off is settled in the next session as rt-a's failure: rt-b is a fresh runtime,
    so the retry runs there (its second failure is the SX)."""
    u = T1[4]
    f = fake(tmp_path, fail={u: "failed"}, sigs={u: "KeyError: x"})
    real, n = f.chain.signatures, {"k": 0}

    def flaky(phase, ids):
        n["k"] += 1
        if n["k"] == 1:
            raise OSError("Drive went away")
        return real(phase, ids)
    f.chain.signatures = flaky
    with pytest.raises(OSError):
        f.run()
    f.chain.runtime = "rt-b"
    with pytest.raises(S34.ChainRetry, match="1 units not done"):
        f.run()
    sf = [e for e in f.chain.entries if e["step"] == "SF"]
    assert [e["runtime"] for e in sf] == ["rt-a", "rt-b"] and sf[1]["again"] == [u]


def test_d227_a_session_that_finishes_a_unit_closes_the_stall(tmp_path, no_d188, s_on):
    """A stall closes when a later session finishes or fails an S unit, even if that session then ends by an error
    with no tier or SF record."""
    g = fake(tmp_path, fail={T1[0]: "failed"})
    with pytest.raises(S34.ChainRetry):
        g.run()
    h = TestChainFake(tmp_path, runtime="rt-2")
    h.state, h.retry_marked = dict(g.state), set(g.retry_marked)
    h.chain._running = True                              # an environment error inside run() (delta review M-1)
    assert h.chain.note_stall(OSError("pip")) and h.chain._open_stall()
    k = TestChainFake(tmp_path, runtime="rt-3")
    k.state, k.retry_marked = dict(h.state), set(h.retry_marked)
    real = k.run_units

    def cut(phase, units, meta, retry=False, load_only=False, continue_after_halt=True):
        out = real(phase, units, meta, retry, load_only, continue_after_halt)
        if not load_only:
            raise OSError("Drive went away after the run")
        return out
    k.chain.run_units = cut
    with pytest.raises(OSError):
        k.run()
    n_sf = sum(e["step"] == "SF" for e in k.chain.entries)
    assert not k.chain._open_stall() and not k.chain.note_stall(OSError("x"))
    assert n_sf == sum(e["step"] == "SF" for e in g.chain.entries)        # no SF or S record closed it



# ----------------------------------------------------------------- the fresh-context review of the D226/D227 delta
def test_h1_no_s_after_a_blind_stop_even_after_a_repin_and_revert(tmp_path, no_d188, s_on):
    """Delta review H-1: after a blind stop (AP -> G, D219) a refused re-pin and its revert must not start S."""
    f = fake(tmp_path)
    reserve = S35.projection(S35.s_tiers(SET, CFG)[0], COSTS, setups=1)
    real_do_h = f.chain._do_H

    def over():
        f.used = 60 - reserve + 0.2
        real_do_h()
    f.chain._do_H = over
    assert run_until_pause(f)["step"] == "B"
    f.answer(action="stop")
    assert f.run() == "done"
    n = len(f.chain.entries)
    for commit, rf in ((D2, None), (D3, S35.REVERT)):
        g = repin(tmp_path, f, commit, rf, runtime=f"rt-{commit[0]}")
        g.used = 1.0                                      # tier 1 would fit now
        assert g.run() == "done"
        assert not any(c[0].startswith("s35-S") for c in g.calls) and len(g.chain.entries) == n
        f = g
    assert g.chain.next_step() == "done" and not S35.note_stall(g.chain.S, "start")
    with pytest.raises(S34.ChainHalt, match="blind stop"):
        g.chain._do_S()


def test_h2_verdicts_of_another_commit_and_kept_units_are_no_mismatch(tmp_path, no_d188, s_on):
    """Delta review H-2: a replay verdict stored at a refused commit, or for a unit kept after a revert, is not a
    verify mismatch at the revert commit (nothing archived, no deviation)."""
    f, u, v = to_tier2_with_x(tmp_path)
    w, x, t_u = T1[0], T1[1], S35.t_blocks(SET, CFG)[0][0].unit_id
    h = refused_then_revert(tmp_path, f, adopt_not={w}, adopt_reason="False")
    ver = {w: {"verify_replay": False, "key": "k1", "commit": "f" * 40},       # kept: settled
           x: {"verify_replay": False, "key": "k2", "commit": D2},             # the refused commit's replay
           t_u: {"verify_replay": False, "key": "k3", "commit": D2}}
    h.chain.S.save("verified", ver)
    h.fail.pop(v)
    assert h.run() == "done"
    assert not h.archived and not any(e["step"] == "VM" for e in h.chain.entries)
    h.chain.S.save("verified", {x: {"verify_replay": False, "key": "k4", "commit": "f" * 40}})
    h.chain._verify_mismatches()                          # a verdict at the current commit still counts
    assert [e["s_rerun"] for e in h.chain.entries if e["step"] == "VM"] == [[x]]


def test_m1_a_stray_decision_a_click_or_a_held_lease_is_no_stall(tmp_path, no_d188, s_on):
    """Delta review M-1: errors before run() (a stray USER_DECISION, a wrong EXPECT_LOG), an interrupt before any run
    of S units, and another runtime holding the lease are not stalls."""
    f, u, v = to_tier2_with_x(tmp_path)
    g = TestChainFake(tmp_path, runtime="rt-s")
    g.state, g.retry_marked = dict(f.state), set(f.retry_marked)
    with pytest.raises(ValueError) as e:
        g.answer(action="no_fix", signature="x")          # the chain is not paused
    assert not g.chain.note_stall(e.value)
    assert not g.chain.note_stall(KeyboardInterrupt())    # no run started
    g.chain._running = True
    assert not g.chain.note_stall(KeyboardInterrupt())    # run() started: an interrupt still is none (D229)
    lease = type("LeaseHeld", (RuntimeError,), {})("runtime x holds the lease")
    assert not S35.note_stall(g.chain.S, "start", lease) and not g.chain.note_stall(lease)
    assert not any(e["step"] == "ST" for e in g.chain.entries)
    assert g.chain.note_stall(OSError("pip broke"))       # an environment error inside run(): a stall
    assert g.chain.entries[-1]["kind"] == "error"


def test_l1_a_retried_unit_failing_again_before_an_error_is_progress(tmp_path, no_d188, s_on):
    """Delta review L1: the snapshot is taken after the retry marks, so a retried unit failing again before an error
    counts as progress (no spurious stall)."""
    u = T1[4]
    f = fake(tmp_path, fail={u: "failed"}, sigs={u: "KeyError: x"})
    with pytest.raises(S34.ChainRetry):
        f.run()
    g = TestChainFake(tmp_path, runtime="rt-b", fail={u: "failed"}, sigs={u: "KeyError: x"})
    g.state, g.retry_marked = dict(f.state), set(f.retry_marked)
    for k in list(g.state):                               # only u is open: the run retries it and it fails again
        g.state[k] = "done" if k != u else "failed"
    real = g.run_units

    def cut(phase, units, meta, retry=False, load_only=False, continue_after_halt=True):
        out = real(phase, units, meta, retry, load_only, continue_after_halt)
        if not load_only:
            raise OSError("Drive went away after the run")
        return out
    g.chain.run_units = cut
    with pytest.raises(OSError):
        g.run()
    assert g.state[u] == "failed" and not g.chain.note_stall(OSError("x"))


def test_l2_a_cut_off_run_is_settled_before_a_repin_is_judged(tmp_path, no_d188, s_on):
    """Delta review L2: the next session settles a cut-off run before the re-pin is judged, so a fix for the
    signature first seen in that run is not refused as 'no error signature recorded in S'."""
    f, u, v = to_tier2_with_x(tmp_path)
    w = T2[3]
    g = TestChainFake(tmp_path, runtime="rt-d", fail={v: "failed", w: ["failed", "failed"]},
                      sigs={v: "OSError: other", w: "IndexError: new"}, halt_on={w})
    g.state, g.retry_marked = dict(f.state), set(f.retry_marked)
    g.state.pop(w)                                        # w has not run yet: it fails and halts in this run
    real, n = g.chain.signatures, {"k": 0}

    def flaky(phase, ids):
        n["k"] += 1
        if n["k"] == 1:
            raise OSError("Drive went away")
        return real(phase, ids)
    g.chain.signatures = flaky
    with pytest.raises(OSError):
        g.run()
    assert g.chain.S.data["s_pending"] and "IndexError: new" not in g.chain._s_signatures()
    h = repin(tmp_path, g, D2, "IndexError: new", runtime="rt-e")
    try:
        h.run()
    except (S34.ChainRetry, S34.ChainPause):
        pass
    assert "IndexError: new" in h.chain._s_signatures()
    assert not any(e["step"] == "RF" and e["commit"] == D2 for e in h.chain.entries)
    assert [e["for"] for e in h.chain.entries if e["step"] == "RP"] == ["IndexError: new"]


def test_l3_a_kept_unit_stays_kept_when_a_later_fix_replays_it(tmp_path, no_d188, s_on):
    """Delta review L3 (stated rule): once kept, a unit stays kept - a later re-pin does not adopt it even if it
    replays, so its status and the export never flip."""
    f, u, v = to_tier2_with_x(tmp_path)
    w = T1[0]
    h = refused_then_revert(tmp_path, f, adopt_not={w}, adopt_reason="header differs: ['llama_cpp']")
    with pytest.raises(S34.ChainRetry):
        h.run()
    k = repin(tmp_path, h, D3, "OSError: other", runtime="rt-k3", adopt_verdicts={w: True})
    k.state[w] = "done"                                   # its stored result is still on Drive
    try:
        k.run()
    except (S34.ChainRetry, S34.ChainPause):
        pass
    assert w in k.chain.kept()
    assert all(w not in a["adopted"] for a in k.chain.S.data["adoptions"] if a["to"] == D3)



# ------------------------------------------------------------- the 3rd opinion (on 71a43fb): D228, D229, L1, L2
def test_d228_an_env_only_stall_fix_needs_no_recorded_stall(tmp_path, no_d188, s_on):
    """3rd opinion H1: real stalls (an install, the wheel, the model, the GPU) fail in setup cells and are never
    recorded; their environment-only fix is accepted all the same (D197 still checks every replay)."""
    f, u, v = to_tier2_with_x(tmp_path)
    assert not f.chain._open_stall()
    g = repin(tmp_path, f, D2, "stall:pip")
    g.fail.pop(v)
    assert g.run() == "done"
    assert [e["for"] for e in g.chain.entries if e["step"] == "RP"] == ["stall:pip"]
    assert not any(e["step"] == "RF" for e in g.chain.entries)


def test_d229_an_interrupt_is_never_a_stall(tmp_path, no_d188, s_on, monkeypatch):
    """3rd opinion M1: an interrupt before the chain exists (the module path) or inside a run records no stall, so a
    behaviour-changing 'stall fix' after it is procedural and S continues."""
    f, u, v = to_tier2_with_x(tmp_path)
    assert not S35.note_stall(f.chain.S, "interrupt", KeyboardInterrupt())
    q = TestChainFake(tmp_path, runtime="rt-q")           # a new session: no progress, the run started
    q.chain._running = True
    assert not q.chain.note_stall(KeyboardInterrupt())    # D229 (not vacuous: an error here would be a stall)
    assert not any(e["step"] == "ST" for e in q.chain.entries)
    assert q.chain.note_stall(ImportError("llama_cpp")) and q.chain.entries[-1]["kind"] == "error"
    q.chain.S.append("log", {"n": len(q.chain.entries), "step": "U", "next": "S"})   # close it for what follows
    q.chain.S.save("s_progress_at", len(q.chain.entries))
    assert not f.chain._open_stall()
    real = S35.protocol_sources

    def changed(root=None):
        out = real(root)
        out["stage3/agent/loop.py"] += "\n\ndef extra():\n    return 1\n"
        return out
    monkeypatch.setattr(S35, "protocol_sources", changed)
    g = repin(tmp_path, f, D2, "stall:x")
    p = run_until_pause(g)
    assert p["step"] == "RF" and p["procedural"] and "stops for good" not in p["pause"]
    nb6 = (Path(__file__).resolve().parents[1] / "tools" / "make_nb06.py").read_text()
    block = nb6.split("except KeyboardInterrupt")[1].split("\nprint(")[0]        # the whole except block
    assert "CHAIN_STATE" in block and "stall(" not in block


def test_l1_a_fix_named_before_its_signature_is_recorded_uses_no_attempt(tmp_path, no_d188, s_on):
    """3rd opinion L1: a fix for a signature not yet recorded in S (a first failure only) is refused on procedure: the
    revert does not list it, so the real fix later is not refused under D202."""
    f, u, v = to_tier2_with_x(tmp_path)
    sig = "OSError: other"
    assert sig not in f.chain._s_signatures()
    g = repin(tmp_path, f, D2, sig)
    p = run_until_pause(g)
    assert p["step"] == "RF" and p["procedural"] and p["reasons"][0].startswith("no error signature recorded")
    h = repin(tmp_path, g, D3, S35.REVERT)
    with pytest.raises((S34.ChainRetry, S34.ChainPause)):
        h.run()                                           # v fails again: SX, the start gate
    assert [e for e in h.chain.entries if e["step"] == "RP"][-1]["revert_for"] == []
    assert sig in h.chain._s_signatures()
    k = repin(tmp_path, h, "f" * 40, sig, runtime="rt-z")   # D3 is "e" * 40
    k.fail.pop(v, None)
    try:
        k.run()
    except (S34.ChainRetry, S34.ChainPause):
        pass
    assert [e["for"] for e in k.chain.entries if e["step"] == "RP"][-1] == sig
    assert not any(e["step"] == "RF" and e["commit"] == "f" * 40 for e in k.chain.entries)


def test_l1_a_stray_decision_settles_the_cut_off_run_before_the_repin(tmp_path, no_d188, s_on):
    """3rd opinion L1: S3.4's apply_user_decision judges a re-pin before its 'not paused' error, so a cut-off run is
    settled first there too; the fix for the signature first seen in that run is accepted."""
    f, u, v = to_tier2_with_x(tmp_path)
    w = T2[3]
    g = TestChainFake(tmp_path, runtime="rt-d", fail={v: "failed", w: ["failed", "failed"]},
                      sigs={v: "OSError: other", w: "IndexError: new"}, halt_on={w})
    g.state, g.retry_marked = dict(f.state), set(f.retry_marked)
    g.state.pop(w)
    real, n = g.chain.signatures, {"k": 0}

    def flaky(phase, ids):
        n["k"] += 1
        if n["k"] == 1:
            raise OSError("Drive went away")
        return real(phase, ids)
    g.chain.signatures = flaky
    with pytest.raises(OSError):
        g.run()
    h = repin(tmp_path, g, D2, "IndexError: new", runtime="rt-e")
    with pytest.raises(ValueError):                       # a stray USER_DECISION (the chain is not paused)
        h.answer(action="no_fix", signature="x")
    assert h.chain.S.data["s_pending"] is None            # settled first: its halt signature is recorded
    assert "IndexError: new" in h.chain._s_signatures()
    assert not any(e["step"] in ("RF", "RP") and e["commit"] == D2 for e in h.chain.entries)   # not judged before
    try:
        h.run()
    except (S34.ChainRetry, S34.ChainPause):
        pass
    assert not any(e["step"] == "RF" and e["commit"] == D2 for e in h.chain.entries)
    assert [e["for"] for e in h.chain.entries if e["step"] == "RP"] == ["IndexError: new"]



# ------------------------------------------------------------- the fresh-context review of the 3rd-opinion delta
@pytest.mark.parametrize("bad", [1, 0, [], "", "   "])
def test_a_malformed_or_blank_repin_for_is_a_procedural_refusal(tmp_path, no_d188, s_on, bad):
    """3rd-round review H-a / H-b: REPIN_FOR must be a non-empty text. A non-text value or a blank one is refused on
    procedure (no crash that could be recorded as a stall, no re-pin that names nothing), and S continues."""
    f, u, v = to_tier2_with_x(tmp_path)
    g = repin(tmp_path, f, D2, bad)
    p = run_until_pause(g)
    assert p["step"] == "RF" and p["procedural"] and not p["stall"] and len(p["reasons"]) == 1
    assert p["reasons"][0].startswith("REPIN_FOR must be a text" if not isinstance(bad, str) else "REPIN_FOR is missing")
    assert not any(e["step"] in ("ST", "RP") for e in g.chain.entries)
    h = repin(tmp_path, g, D3, S35.REVERT)
    h.fail.pop(v)
    assert h.run() == "done"
    assert [e for e in h.chain.entries if e["step"] == "RP"][-1]["revert_stall"] is False
    assert len([e for e in h.chain.entries if e["step"] == "S"]) == 11


def test_an_error_while_a_repin_is_judged_is_no_stall(tmp_path, no_d188, s_on, monkeypatch):
    """3rd-round review H-a, second guard: any crash inside the re-pin judgement (here a bug in the rules) is not
    recorded as a stall."""
    f, u, v = to_tier2_with_x(tmp_path)
    g = repin(tmp_path, f, D2, "stall:x")

    def boom(*a, **k):
        raise AttributeError("bug")
    monkeypatch.setattr(S35.TestChain, "_repin_rules", boom)
    with pytest.raises(AttributeError):
        g.run()
    assert not g.chain.note_stall(AttributeError("bug")) and not g.chain._open_stall()


def test_no_stall_in_a_runtime_where_an_s_unit_already_ran(tmp_path, no_d188, s_on):
    """3rd-round review M-a: the chain cell re-run in the same runtime (after an interrupt) builds a new chain object;
    a unit already finished or failed in that runtime, so an error there is no stall. Another runtime can stall."""
    f, u, v = to_tier2_with_x(tmp_path)
    same = TestChainFake(tmp_path, runtime=f.chain.runtime)
    same.chain._running = True
    assert not same.chain._s_progressed and not same.chain.note_stall(OSError("half-written manifest"))
    other = TestChainFake(tmp_path, runtime="rt-other")
    other.chain._running = True
    assert other.chain.note_stall(OSError("pip broke"))


def test_a_refusal_with_no_signature_and_a_merits_reason_is_procedural(tmp_path, no_d188, s_on, monkeypatch):
    """3rd opinion L1 with a merits reason too: a fix for an unrecorded signature attempted nothing, so even a
    behaviour change in it uses no D202 attempt (the revert lists nothing)."""
    f, u, v = to_tier2_with_x(tmp_path)
    real = S35.protocol_sources

    def changed(root=None):
        out = real(root)
        out["stage3/s35.py"] += "\n\ndef extra():\n    return 1\n"
        return out
    monkeypatch.setattr(S35, "protocol_sources", changed)
    g = repin(tmp_path, f, D2, "OSError: other")
    p = run_until_pause(g)
    assert p["procedural"] and any(r.startswith("D203") for r in p["reasons"])
    monkeypatch.setattr(S35, "protocol_sources", real)
    h = repin(tmp_path, g, D3, S35.REVERT)
    with pytest.raises((S34.ChainRetry, S34.ChainPause)):
        h.run()
    assert [e for e in h.chain.entries if e["step"] == "RP"][-1]["revert_for"] == []


# ------------------------------------------------------------------ the 4th opinion (on 29a8563): D230
@pytest.mark.parametrize("stall", [False, True])
def test_d230_an_out_of_order_repin_is_procedural(tmp_path, no_d188, s_on, monkeypatch, stall):
    """D230: while a revert is mandatory, any other re-pin is not judged at all: its refusal is procedural even if it
    also has merits problems - no D202 attempt is used (the revert lists nothing) and, with a stall open, S does not
    stop."""
    f, u, v = to_tier2_with_x(tmp_path)
    sig = "KeyError: x"
    assert sig in f.chain._s_signatures()
    if stall:
        open_stall(f)                                     # a stall is open (no pause may be open when it is recorded)
    g = repin(tmp_path, f, D2, None)                      # REPIN_FOR forgotten: a procedural refusal, revert pending
    assert run_until_pause(g)["procedural"]
    assert g.chain._open_stall() is stall
    real = S35.protocol_sources

    def changed(root=None):
        out = real(root)
        out["stage3/agent/loop.py"] += "\n\ndef extra():\n    return 1\n"     # a behaviour module (D194)
        out["stage3/s35.py"] += "\n\ndef extra():\n    return 1\n"            # chain code (D203)
        return out
    monkeypatch.setattr(S35, "protocol_sources", changed)
    h = repin(tmp_path, g, D3, "stall:x" if stall else sig, runtime="rt-o")
    p = run_until_pause(h)
    assert p["step"] == "RF" and p["procedural"] and len(p["reasons"]) == 1
    assert p["reasons"][0].startswith("the re-pin to") and "stops for good" not in p["pause"]
    monkeypatch.setattr(S35, "protocol_sources", real)
    k = repin(tmp_path, h, "f" * 40, S35.REVERT, runtime="rt-p")
    try:
        k.run()
    except (S34.ChainRetry, S34.ChainPause):
        pass
    rp = [e for e in k.chain.entries if e["step"] == "RP"][-1]
    assert rp["for"] == "revert" and rp["revert_for"] == [] and rp["revert_stall"] is False
    assert not any(e["step"] == "S" and e.get("end") == "stall" for e in k.chain.entries)
