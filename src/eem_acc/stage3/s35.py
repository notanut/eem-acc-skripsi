"""S3.5 Part 2: the blinded, interleaved test chain (docs/s35_spec.md r6, sections 10-17, 30-33).

P (preflight: the S3.4 inputs, D188, the freeze, every plan), T (the primary blocks, D63, with the budget rule
D184/D193), H (the hand-over budget check, D196/D198), W (the D212 gate), AP (the primary analysis, D190), S (the
descriptive tiers under D185, D192-D203: every answer automatic or mandatory) and G (the end, the S export).

D212: the S code (section 33) was added during T, while results were blind, through a re-pin whose `Z` the user
accepted (a stated deviation); before it, the chain stopped at `W`.

D213: one plan per block (`s35-T-b01` ... `s35-T-b08`) and per tier (`s35-S-t01` ... `s35-S-t11`); the analysis maps
them back to `s35-T` / `s35-S` (`analysis_phase`).

`TestChain(s34.Chain)` and `TestPlatform(s34_platform.Platform)`; `s34.py`, `s34_platform.py` and `runner.py` are not
changed (D191).
"""
from __future__ import annotations

import dataclasses
import hashlib
import json
import math
import re
import shutil
from pathlib import Path
from typing import Any, Callable

from . import s34 as S34
from .llm import runner as R
from .llm.fsio import log_fingerprint, read_jsonl
from .s34_platform import Platform

ChainPause, ChainHalt, ChainRetry = S34.ChainPause, S34.ChainHalt, S34.ChainRetry

S_IMPLEMENTED = True                   # D212: the S part (D192-D203, section 33) is in this module
SPLIT = "test"                         # the tests run the chain on dev seeds (no agent ever runs on a test seed there)
T_PREFIX, S_PREFIX = "s35-T", "s35-S"
RQ1_SEEDS = tuple(range(2000, 2014))
RQ3_SEEDS = tuple(range(4000, 4010))
SP_SEEDS = tuple(range(3000, 3005))
C2OU_STREAMS = 5
RQ3_CELLS = (("C0", "acc"), ("C2", "acc"), ("C0", "none"), ("C2", "none"))
SENS_SCALE = 1 / 3
SHUFFLE_VERSION = 1                    # spec section 10: fixed, never the plan-file version (a re-pin bumps that)
BUDGET_HOURS = S34.BUDGET_HOURS
S34_EVIDENCE = Path(__file__).resolve().parents[3] / "docs" / "evidence" / "s34_chain_2026-11-27.json"
# the S3.5 protocol (D182): S3.4's files plus the test chain, the frozen analysis, notebook 06 and the analysis pins
S35_FILES = ("stage3/s35.py", "stage3/analysis/*.py")
S35_DATA = ("notebooks/06_s35.ipynb", "configs/s35_pins.json")
# the rules of S, recorded in freeze.json before any test unit (D185, D192-D211; their code arrives under D212)
S_RULES = ("D185", "D192", "D193", "D194", "D195", "D196", "D197", "D198", "D199", "D200", "D201", "D202", "D203",
           "D204", "D205", "D206", "D207", "D208", "D209", "D210", "D211")
FREEZE_PATH = ("s35", "freeze.json")
# D217: adoption failures of a finished T unit that a fresh runtime may clear (Drive / I/O); retried before any re-run
TRANSIENT = ("OSError", "FileNotFoundError", "PermissionError", "TimeoutError", "JSONDecodeError",
             "CacheError: unreadable")
UNVERIFIABLE = ("header differs", "unverifiable after a retry")
COST_CLASSES = ("c0", "c2", "an", "sp", "rq3")
# D203: chain code; after AP a change to it outside MECHANICS refuses the re-pin
CHAIN_CODE = ("stage3/s35.py", "stage3/s34.py", "stage3/s34_platform.py", "stage3/llm/runner.py")
REVERT, STALL = "revert", "stall:"      # REPIN_FOR values besides an error signature (section 12, D194)
S_LOG = ("S", "SF", "RP", "VM", "ST")  # the S steps that are not pauses (ST: a stall, D227)


# ------------------------------------------------------------------------------------------------------------ units
def cost_class(u: R.Unit) -> str:
    """Spec section 13: C0 and R -> c0; AN -> an; SP -> sp; every RQ3 unit -> rq3; every other RQ1 arm -> c2."""
    if u.rq == "rq3":
        return "rq3"
    if u.kind == "sp":
        return "sp"
    return {"C0": "c0", "R": "c0", "AN": "an"}.get(u.condition, "c2")


def _fix(u: R.Unit, phase: str, s: S34.Settings, cfg: dict) -> R.Unit:
    """Spec section 10 (review H2): the plan's phase, the S3.4 params (wording W1, no switch, cfg5; RQ3 sensitivity:
    `llm_time_scale` 1/3) and the S3.4 stream knobs."""
    extra = {**cfg, **({"llm_time_scale": SENS_SCALE} if u.tag == "sens" else {})}
    return dataclasses.replace(u, phase=phase, split=SPLIT, params=s.params(extra), stream=s.stream())


def t_blocks(s: S34.Settings, cfg: dict) -> list[list[R.Unit]]:
    """D63 / D213: the order of `runner.test_phase_units` (shuffle version 1), cut into blocks of 2 RQ1 streams (C0-C3,
    plus C2-OU on the first 5) and 1 RQ3 seed (the 2x2); the tail block holds the RQ3 seeds left."""
    units = R.test_phase_units(list(RQ1_SEEDS), list(RQ3_SEEDS), SHUFFLE_VERSION, c2ou_streams=C2OU_STREAMS,
                               rq3_cells=RQ3_CELLS)
    n_rq1 = math.ceil(len(RQ1_SEEDS) / 2)
    n = n_rq1 + (1 if len(RQ3_SEEDS) > n_rq1 else 0)
    out: list[list[R.Unit]] = [[] for _ in range(n)]
    for u in units:
        k = RQ1_SEEDS.index(u.seed) // 2 if u.rq == "rq1" else min(RQ3_SEEDS.index(u.seed), n_rq1)
        out[k].append(u)
    return [[_fix(u, f"{T_PREFIX}-b{k + 1:02d}", s, cfg) for u in b] for k, b in enumerate(out)]


def s_tiers(s: S34.Settings, cfg: dict) -> list[list[R.Unit]]:
    """Spec section 11 (D183): the descriptive units in tiers, the reverse of the cut order; within a tier grouped by
    seed, each seed's units in the seeded shuffle `s35-S|tier<k>|<seed>`."""
    def rq1(conds, seeds):
        return [R.Unit("s", "rq1", SPLIT, "rq1", sd, c) for sd in seeds for c in conds]

    def sp(seeds):
        return [R.Unit("s", "rq1", SPLIT, "sp", sd, c) for sd in seeds for c in ("C0", "C2")]

    def rq3(cells, seeds, tag=""):
        return [R.Unit("s", "rq3", SPLIT, "rq3", sd, c, w, tag=tag) for sd in seeds for c, w in cells]
    st, rest, sp3, sp5 = RQ1_SEEDS[:3], RQ1_SEEDS[3:5], SP_SEEDS[:3], SP_SEEDS[3:5]
    tiers = [rq1(("R", "A2", "AN"), st) + sp(sp3),               # 1: survives every cut (D193, D198)
             rq1(("F", "A1"), st),                               # 2: restores cut step 10
             rq3((("C2", "fixed4"),), RQ3_SEEDS[:5]),            # 3: 9
             rq3(RQ3_CELLS, RQ3_SEEDS[:3], "sens"),              # 4: 8
             rq3(RQ3_CELLS, RQ3_SEEDS[3:5], "sens"),             # 5: 6
             sp(sp5),                                            # 6: 5
             rq1(("F", "AN"), rest),                             # 7: 4
             rq1(("A1", "A2"), rest),                            # 8: 3
             rq1(("R",), rest),                                  # 9: 2
             rq3((("C2", "fixed4"),), RQ3_SEEDS[5:]),            # 10: 1
             rq3((("C2-private", "acc"),), RQ3_SEEDS[:5])]       # 11: 0
    out = []
    for k, tier in enumerate(tiers, 1):
        ordered = []
        for sd in sorted({u.seed for u in tier}):
            mine = {f"{u.kind}:{u.condition}:{u.window or ''}": u for u in tier if u.seed == sd}
            ordered += [mine[key] for key in R.shuffled(sorted(mine), S_PREFIX, f"tier{k}|{sd}", SHUFFLE_VERSION)]
        out.append([_fix(u, f"{S_PREFIX}-t{k:02d}", s, cfg) for u in ordered])
    return out


def analysis_phase(phase: str) -> str:
    """D213: a block or tier phase as the frozen analysis reads it."""
    for p in (T_PREFIX, S_PREFIX):
        if phase.startswith(p + "-"):
            return p
    return phase


# ------------------------------------------------------------------------------------------------------------- costs
def projection(units: list[R.Unit], costs: dict, setups: int | None = None) -> float:
    """GPU-hours of a block or tier from the frozen S3.4 cost model (never a new measurement; spec section 13): tasks x
    the per-task cost of the unit's class, plus `gap_s` per unit, plus `setup_s` per session the units need (at least
    one; `setups` fixes it, e.g. one for the tier-1 reservation, D196)."""
    per = {"c0": costs["c0"], "c2": costs["c2"], "rq3": costs["rq3"], "an": costs["an"],
           "sp": (costs["c0"] + costs["c2"]) / 2}
    unit_h = sum(u.n_tasks * per[cost_class(u)] for u in units) / 3600
    if setups is None:
        setups = max(1, math.ceil(unit_h / costs["unit_hours_per_session"]))
    return round(unit_h + len(units) * costs["gap_s"] / 3600 + setups * costs["setup_s"] / 3600, 4)


# ------------------------------------------------------------------------------------------------- protocol (D182)
def protocol_sources(root: Path | None = None) -> dict[str, str]:
    """S3.4's protocol sources plus the S3.5 files: the chain, the frozen analysis, notebook 06 and the analysis pins."""
    src = Path(root) if root else Path(__file__).resolve().parents[1]
    out = S34.protocol_sources(src)
    out.update({p.relative_to(src).as_posix(): p.read_text(encoding="utf-8")
                for pat in S35_FILES for p in sorted(src.glob(pat))})
    repo = src.parents[1]
    for rel in S35_DATA:
        if not (repo / rel).exists():
            raise ChainHalt(f"the frozen data file {rel} is missing")
        out[rel] = (repo / rel).read_text(encoding="utf-8")
    return out


def snapshot_file(root: Path, commit: str) -> Path:
    return Path(root) / "s35" / "protocol" / f"{commit}.json"


def sources_at(commit: str) -> dict[str, str]:
    """The S3.5 protocol sources at `commit`, from git: S3.4's lists from that commit's s34.py (`s34.sources_at`) plus
    S35_FILES / S35_DATA as that commit's s35.py defines them."""
    import ast
    import subprocess
    from fnmatch import fnmatchcase
    pkg = Path(__file__).resolve().parents[1]
    repo = pkg.parents[1]
    prefix = pkg.relative_to(repo).as_posix() + "/"

    def git(*a):
        try:
            return subprocess.run(["git", *a], cwd=repo, capture_output=True, encoding="utf-8", check=True).stdout
        except (subprocess.CalledProcessError, OSError) as e:
            raise ChainHalt(f"cannot rebuild the S3.5 protocol snapshot of {commit[:7]} from git ({e}): restore "
                            f"s35/protocol/{commit}.json on Drive, or make the commit reachable (no force-push)")
    out = S34.sources_at(commit)
    found = {}
    for node in ast.parse(git("show", f"{commit}:{prefix}stage3/s35.py")).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) \
                and node.targets[0].id in ("S35_FILES", "S35_DATA"):
            found[node.targets[0].id] = tuple(ast.literal_eval(node.value))
    rels = [n[len(prefix):] for n in sorted(git("ls-tree", "-r", "--name-only", commit).splitlines())
            if n.startswith(prefix)]
    for pattern in found["S35_FILES"]:
        for rel in rels:
            if fnmatchcase(rel, pattern) and rel.count("/") == pattern.count("/"):
                out[rel] = git("show", f"{commit}:{prefix}{rel}")
    for rel in found.get("S35_DATA", ()):
        out[rel] = git("show", f"{commit}:{rel}")
    return out


# --------------------------------------------------------------------------------------------------- S3.4 inputs
def s34_inputs(root: Path, evidence: Path | None = None) -> dict:
    """Spec section 1: the S3.4 chain and freeze on Drive, checked against the committed evidence (the same log, the
    same selection, the same freeze file), and the last gate's frozen cost model."""
    evidence = Path(evidence) if evidence else S34_EVIDENCE
    cf, ff = Path(root) / "s34" / S34.chain_file(1), Path(root) / "s34" / S34.freeze_file(1)
    if not cf.exists() or not ff.exists():
        raise ChainHalt("the S3.4 chain or freeze is missing on Drive (stage3/s34): ask in the chat")
    chain, ev = json.loads(cf.read_text()), json.loads(evidence.read_text())
    freeze = json.loads(ff.read_text())
    log = chain.get("log", [])
    checks = {"log_fingerprint": log_fingerprint(log) == ev["log_fingerprint"],
              "selection": chain.get("selection") == ev["selection"],
              "freeze_file": hashlib.sha256(ff.read_bytes()).hexdigest() == ev["freeze_sha"],
              "settings": freeze.get("settings") == ev["freeze"]["settings"],
              "finished": bool(log) and log[-1]["step"] == "G"}
    if not all(checks.values()):
        raise ChainHalt(f"the S3.4 chain on Drive is not the committed one ({checks}): ask in the chat")
    gate = [e for e in log if e["step"] == "D" and "decision" in e][-1]["decision"]
    if gate.get("cuts") or gate.get("n_tasks") != 20:
        raise ChainHalt(f"the last S3.4 gate has cuts {gate.get('cuts')} / {gate.get('n_tasks')} tasks: S3.5 assumes "
                        "none and 20 (spec section 1)")
    adds = chain.get("freeze_addenda", [])
    snap = adds[-1]["snapshot"] if adds and adds[-1].get("snapshot") else freeze["protocol_snapshot"]
    snap_sha = adds[-1].get("snapshot_sha256") if adds and adds[-1].get("snapshot") else freeze["protocol_sha256"]
    return {"settings": freeze["settings"], "params": chain["selection"]["params"],
            "config": chain["selection"]["config"], "costs": {k: gate["costs"][k] for k in sorted(gate["costs"])},
            "s34_used_at_gate": gate["used"], "s34_log_fingerprint": ev["log_fingerprint"],
            "s34_freeze_sha256": ev["freeze_sha"], "s34_snapshot": snap, "s34_snapshot_sha256": snap_sha,
            "evidence_sha256": hashlib.sha256(evidence.read_bytes()).hexdigest()}


# ------------------------------------------------------------------------------------------------------- the chain
class TestChain(S34.Chain):
    """Steps: P -> T (one per block) -> H -> W -> AP -> S (one per tier) -> G (spec sections 12, 33).
    Extra callbacks: `s34_replay() -> (ok, detail)`: D188, every finished S3.4 unit replayed with the current code;
    `analyse(blocks, accepted_failed) -> dict`: AP (primary.json, its hash, the T export);
    `signatures(phase, unit_ids) -> {signature: count}`: the error signatures of failed units (bundle, section 15);
    `mark(phase, unit_id, status, **fields)`: a runner manifest line (`Runner.mark`): retries are marked per unit, and
    units accepted as failed are marked `failed`, so no `run_phase` re-runs them (review H2);
    S (section 33): `halts() -> {unit_id: signature}`: the units the runner halted in the last `run_units` call;
    `archive(unit, reason)`: moves a result away so the unit runs again (a verify mismatch, section 14);
    `export_s(tiers, accepted) -> dict`: the S export at G; `repin_for`: the notebook's REPIN_FOR (section 12)."""

    __test__ = False                     # not a pytest class

    def __init__(self, *a, s34_replay: Callable[[], tuple[bool, Any]] | None = None,
                 analyse: Callable | None = None, signatures: Callable | None = None,
                 mark: Callable | None = None, halts: Callable | None = None, archive: Callable | None = None,
                 export_s: Callable | None = None, repin_for: str | None = None, **kw):
        super().__init__(*a, **kw)
        self.s34_replay = s34_replay or (lambda: (True, {}))
        self.analyse, self.signatures = analyse, signatures or (lambda phase, ids: {})
        self.mark = mark or (lambda phase, uid, status, **f: None)
        self.halts = halts or (lambda: {})
        self.archive = archive or (lambda u, reason: None)
        self.export_s, self.repin_for = export_s, repin_for
        self._s_progressed = False         # D227: an S unit finished or failed in this session (then no stall)
        self._running = False              # D227: run() started (errors before it, e.g. a stray decision, are no stall)
        self._repin_error = False          # 3rd-round review H-a: the error came while a re-pin was judged

    # ------------------------------------------------------------------------------------------------ state
    def freeze(self) -> dict | None:
        f = self.root.joinpath(*FREEZE_PATH)
        return json.loads(f.read_text()) if f.exists() else None

    def freeze_sha(self) -> str | None:
        return next((e["freeze_sha256"] for e in self.entries if e["step"] == "P"), None)

    def blocks(self) -> list[list[R.Unit]]:
        return [[R.Unit.from_json(u) for u in b] for b in self.freeze()["blocks"]]

    def tiers(self) -> list[list[R.Unit]]:
        return [[R.Unit.from_json(u) for u in t] for t in self.freeze()["tiers"]]

    def budget(self) -> float:
        """BUDGET_HOURS plus every blind `extend` (D184)."""
        return BUDGET_HOURS + sum(e.get("budget_add", 0.0) for e in self.entries if e["step"] == "U")

    def accepted_failed(self) -> set[str]:
        return {u for e in self.entries if e["step"] == "U" for u in e.get("accepted_failed", [])}

    def stopped(self) -> bool:
        """A blind `stop` at a `B` pause: T ends (or has ended) and S does not run (spec section 13)."""
        return any(e["step"] == "U" and e.get("decision", {}).get("action") == "stop" for e in self.entries)

    def _hashes_now(self, s: S34.Settings) -> tuple[dict, dict]:
        """FREEZE_HASHES (S3.4's frozen behaviour: suite, templates, prompts, parser, versions, backend, configs, loop)
        plus the natural long share, and the backend's fields."""
        now_all = {**self.freeze_extra(s), **S34.protocol_hashes()}
        hashes = {k: now_all.get(k) for k in S34.FREEZE_HASHES}
        hashes["natural_long_share"] = self.natural
        return hashes, now_all.get("backend") or {}

    # ---------------------------------------------------------------------------------------------- driver
    def next_step(self) -> str:
        if not self.entries:
            return "P"
        if self._ap_done() and self._s_ended():   # 2nd opinion L1: after S's last entry only G, then nothing
            return "done" if any(e["step"] == "G" for e in self.entries) else "G"
        last = self.entries[-1]
        st = last["step"]
        if st == "U":
            if last.get("next") is None:
                raise ChainHalt("a user decision without a next step: ask in the chat")
            return last["next"]
        if last.get("pause"):                      # review L1: a pause is never mapped to the next step
            raise ChainHalt(f"the pause {st} is still open")
        if st == "T":
            return "H" if last.get("last") else "T"
        if st == "AP":                             # after a blind stop S does not run (spec section 13)
            return "G" if self.stopped() else "S"
        if self._ap_done() and st in S_LOG + ("Z",):          # section 33: S runs tier by tier until its last entry
            return "S"
        nxt = {"P": "T", "H": "W", "W": "AP", "G": "done"}.get(st)
        if nxt is None:
            raise ChainHalt(f"unknown step {st}")
        return nxt

    # ------------------------------------------------------------------------------------------------- P
    def _do_P(self) -> None:
        """Preflight, no GPU (spec section 12): the S3.4 inputs; D188; s35/freeze.json; every plan (D213), each with the
        freeze's sha256 in its meta and `blind` true."""
        inp = s34_inputs(self.root)
        last = self.entries[-1] if self.entries else {}
        diff = self._s34_behaviour_diff(inp)
        ok, detail = self.s34_replay()
        seen = {"diff": diff, "replay_ok": ok is True, "replay": detail}
        accepted = last.get("step") == "U" and last.get("q_accepted", False) and last.get("q_seen") == seen
        if (diff or ok is not True) and not accepted:            # an 'accept' holds only for what the user saw
            self.record({"step": "Q", "before": "P", "fix": True, **seen,
                         "pause": f"D188: the S3.4 behaviour code or data changed ({len(diff)} items) or finished S3.4 "
                                  f"units no longer replay identically (replay ok: {ok is True}): USER_DECISION "
                                  "'accept' records it in the freeze, or re-pin a fix"})
            raise ChainPause(self.entries[-1]["pause"])
        s, cfg = S34.Settings(**inp["settings"]), inp["params"]
        blocks, tiers = t_blocks(s, cfg), s_tiers(s, cfg)
        commit = self.S.data.get("stamp", {}).get("commit")
        sources = protocol_sources()
        snap_sha = self._write_snapshot(commit, sources)
        hashes, backend = self._hashes_now(s)
        detail_now = S34.protocol_detail(sources)
        freeze = {"commit": commit, "s34": inp,
                  "d188": {"s34_behaviour_diff": diff, "s34_replay_ok": ok is True, "s34_replay": detail,
                           "accepted": bool(accepted)},
                  "protocol_snapshot": commit, "protocol_sha256": snap_sha,
                  "protocol_files": {k: hashlib.sha256(v.encode()).hexdigest() for k, v in sorted(sources.items())},
                  "analysis_detail": {k: v for k, v in sorted(detail_now.items()) if k.startswith("stage3/analysis/")},
                  "hashes": hashes, "backend": backend,
                  "blocks": [[u.to_json() for u in b] for b in blocks],
                  "tiers": [[u.to_json() for u in t] for t in tiers],
                  "block_cost": [projection(b, inp["costs"]) for b in blocks],
                  "tier_cost": [projection(t, inp["costs"]) for t in tiers],
                  "reserved_tier1": projection(tiers[0], inp["costs"], setups=1),
                  "budget_hours": BUDGET_HOURS, "s_rules": list(S_RULES), "s_implemented": S_IMPLEMENTED,
                  "shuffle_version": SHUFFLE_VERSION, "split": SPLIT}
        fsha = S34.write_once(self.root.joinpath(*FREEZE_PATH), freeze)
        for units in blocks + tiers:
            if not (self.root / "plans" / f"{units[0].phase}.json").exists():
                R.write_plan(self.root, units[0].phase, units, 1, frozen_commit=commit, blind=True,
                             meta={"freeze_sha256": fsha})
        self.record({"step": "P", "freeze_sha256": fsha, "blocks": len(blocks), "tiers": len(tiers)})
        self.log(f"[s35] preflight done: freeze {fsha[:12]}, {len(blocks)} blocks, {len(tiers)} tiers")

    def _s34_behaviour_diff(self, inp: dict) -> list[str]:
        """D188: S3.4's behaviour modules and data now vs S3.4's last accepted snapshot (mechanics excluded)."""
        sf = S34.snapshot_file(self.root, inp["s34_snapshot"])
        if not sf.exists():
            self.log(f"[s35] the S3.4 snapshot of {inp['s34_snapshot'][:7]} is missing on Drive: rebuilt from git")
            text = S34.canon({"files": S34.sources_at(inp["s34_snapshot"])})
        else:
            text = sf.read_text()
        if inp.get("s34_snapshot_sha256") and hashlib.sha256(text.encode()).hexdigest() != inp["s34_snapshot_sha256"]:
            raise ChainHalt("the S3.4 protocol snapshot differs from its recorded sha256: ask in the chat")
        before = S34.protocol_detail(json.loads(text)["files"])
        now = S34.protocol_detail(S34.protocol_sources())
        return sorted(k for k in set(before) | set(now) if before.get(k) != now.get(k) and not S34.is_mechanics(k))

    # ------------------------------------------------------------------------------------------------- T
    def _t_entries(self) -> list[dict]:
        return [e for e in self.entries if e["step"] == "T"]

    def _sweep(self, upto: int, before: str) -> None:
        """Every recorded block before `upto` through the retry rule: after an accepted re-pin, its units that were not
        adopted re-run here (spec section 12, before AP), and a lost result is repaired."""
        blocks = self.blocks()
        for e in self._t_entries()[:upto]:
            if not e.get("skipped"):
                b = blocks[e["block"] - 1]
                self._units(b[0].phase, b, None, before)

    def _statuses(self, upto: int) -> list[tuple[R.Unit, str]]:
        """(unit, status) of every unit of the recorded, non-skipped blocks before `upto`, loaded only (nothing runs)."""
        blocks, out = self.blocks(), []
        for e in self._t_entries()[:upto]:
            if not e.get("skipped"):
                b = blocks[e["block"] - 1]
                st = {m["unit_id"]: m.get("status", "done")
                      for m in map(self.metrics, self.run_units(b[0].phase, b, None, load_only=True))}
                out += [(u, st.get(u.unit_id, "not_done")) for u in b]
        return out

    def _pending(self, upto: int) -> list[R.Unit]:
        """Units of recorded blocks that are not done and not accepted as failed (after a re-pin: not adopted)."""
        af = self.accepted_failed()
        return [u for u, st in self._statuses(upto) if st != "done" and u.unit_id not in af]

    def _rerun_counts(self) -> dict[str, int]:
        """How many re-pins have made each finished unit due a re-run (adoption records listing it in `rerun` for a
        reason other than 'not finished')."""
        out: dict[str, int] = {}
        for a in self.S.data.get("adoptions", []):
            for uid in a.get("rerun", []):
                if a.get("reasons", {}).get(uid) != "not finished":
                    out[uid] = out.get(uid, 0) + 1
        return out

    @staticmethod
    def _due_key(uid: str, counts: dict[str, int]) -> str:
        """D218: a re-run is counted once per time it becomes due (delta review: a second re-pin makes it due again)."""
        return f"{uid}#{counts.get(uid, 0)}"

    def _block_statuses(self, k: int) -> list[tuple[R.Unit, str]]:
        b = self.blocks()[k]
        st = {m["unit_id"]: m.get("status", "done")
              for m in map(self.metrics, self.run_units(b[0].phase, b, None, load_only=True))}
        return [(u, st.get(u.unit_id, "not_done")) for u in b]

    def _budget_check(self, before: str, block: int | None, proj: float, reruns: int, recheck: bool = False) -> None:
        """Spec section 13 (D184, D193, D218): used + projected + the tier-1 reserve must fit the budget, else `B`."""
        fz, used = self.freeze(), self.used_hours()
        proj = round(proj, 4)
        if used + proj + fz["reserved_tier1"] <= self.budget() + 1e-9:
            return
        where = f"block {block}" if block else "the re-runs before the hand-over"
        self.record({"step": "B", "before": before, "block": block, "used": round(used, 3), "projected": proj,
                     "reruns": reruns, "recheck": recheck, "handover": before == "H",
                     "reserved_tier1": fz["reserved_tier1"], "budget": self.budget(),
                     "pause": f"budget (D184, D193{', D218' if recheck or before == 'H' else ''}): used {used:.2f} h + "
                              f"{where} {proj:.2f} h ({reruns} re-runs) + tier-1 reserve {fz['reserved_tier1']:.2f} h "
                              f"> {self.budget():.2f} h: USER_DECISION 'stop' (no more GPU for the test phase: AP runs "
                              "on the complete streams, S does not run; D219) or 'extend' with 'add_hours' (blind)"})
        raise ChainPause(self.entries[-1]["pause"])

    def _do_T(self) -> None:
        blocks, fz = self.blocks(), self.freeze()
        k = len(self._t_entries())
        if self.stopped():                         # D184 'stop': the blocks left are not run
            self.record({"step": "T", "block": k + 1, "skipped": list(range(k + 1, len(blocks) + 1)), "last": True})
            self.log(f"[s35] T stopped before block {k + 1} (blind stop)")
            return
        units = blocks[k]
        phase = units[0].phase
        started = self.S.data.get("t_started", [])
        pend = self._pending(k)                    # re-runs of earlier units count with this block (section 13)
        counted, counts = self.S.data.get("t_counted", {}), self._rerun_counts()
        if phase not in started:                   # the check runs before the block's first unit (section 13)
            proj = fz["block_cost"][k] + (projection(pend, fz["s34"]["costs"], setups=0) if pend else 0.0)
            self._budget_check("T", k + 1, proj, len(pend))
            self.S.save("t_counted", {**counted, phase: sorted(self._due_key(u.unit_id, counts) for u in pend)})
            self.S.save("t_started", started + [phase])
        else:                                      # D218: re-runs that became due after the check are checked first
            af = self.accepted_failed()
            rest = [u for u, st in self._block_statuses(k) if st != "done" and u.unit_id not in af]
            due = pend + [u for u in rest if counts.get(u.unit_id)]      # this block's re-runs too (delta review)
            seen = set(counted.get(phase, []))
            new = [u for u in due if self._due_key(u.unit_id, counts) not in seen]
            if new:
                todo = list({u.unit_id: u for u in pend + rest}.values())
                self._budget_check("T", k + 1, projection(todo, fz["s34"]["costs"]), len(new), recheck=True)
                self.S.save("t_counted", {**counted, phase: sorted(seen | {self._due_key(u.unit_id, counts)
                                                                          for u in new})})
        self._sweep(k, "T")
        self._units(phase, units, None, "T")
        af = self.accepted_failed()
        self.record({"step": "T", "block": k + 1, "phase": phase, "units": len(units),
                     "accepted_failed": sum(u.unit_id in af for u in units), "last": k + 1 == len(blocks)})
        self.log(f"[s35] block {k + 1} of {len(blocks)} done")       # D189/D200: no hours, no per-unit lines

    def _units(self, phase: str, units: list[R.Unit], meta: dict | None, before: str | None):
        """S3.4's retry rule (first failure -> ChainRetry, retried once in another runtime; failed again -> `X`), with
        the units accepted as failed (D186) counted as settled. Returns only done / failed / not-done states (spec
        section 12): the metrics callback carries no outcome."""
        skip = self.accepted_failed()
        retries = dict(self.S.data.get("retries", {}))
        attempts = [dict(a) for a in retries.get(phase, [])]
        last = self.entries[-1] if self.entries else {}
        user_retry = last.get("step") == "U" and last.get("retry_phase") == phase
        pending = [a for a in attempts if not a.get("retried_by")]
        if pending and self._paused_check:
            raise S34._Deferred(f"{phase}: units wait for their retry; it runs once the pause is answered")
        if pending and not user_retry and all(a["runtime"] == self.runtime for a in pending):
            raise ChainRetry(f"{phase}: units failed in this runtime; Runtime -> Disconnect and delete runtime, "
                             "reconnect and run again (the retry must run in a fresh runtime)")
        if self._paused_check:
            results = self.run_units(phase, units, meta, load_only=True)
        else:
            if user_retry or pending:              # every failed unit but the accepted ones (never retry_failed)
                for m in map(self.metrics, self.run_units(phase, units, meta, load_only=True)):
                    if m.get("status") == "failed" and m["unit_id"] not in skip:
                        self.mark(phase, m["unit_id"], "retry")
            results = self.run_units(phase, units, meta)
        if pending:
            for a in attempts:
                if not a.get("retried_by") and a["runtime"] != self.runtime:
                    a["retried_by"] = self.runtime
            retries[phase] = attempts
            self.S.save("retries", retries)
        ms = [self.metrics(r) for r in results]
        bad = [m["unit_id"] for m in ms if m.get("status", "done") != "done" and m["unit_id"] not in skip]
        if len(ms) == len(units) and not bad:
            return results, ms
        if self._paused_check:
            raise S34._Deferred(f"{phase}: units not done; they are retried once the pause is answered")
        failed = [m["unit_id"] for m in ms if m.get("status") == "failed" and m["unit_id"] not in skip]
        retried = [a for a in attempts if a.get("retried_by")]
        tried_failed = {u for a in retried for u in a.get("failed", a["units"])}
        tried_all = {u for a in retried for u in a["units"]}
        if S34._retry_exhausted(user_retry, failed, bad, tried_failed, tried_all):
            nxt = before or self._next_or_none()
            if nxt is None:
                raise ChainHalt(f"units of the recorded phase {phase} are not done")
            sigs = self.signatures(phase, bad)
            self.record({"step": "X", "before": nxt, "phase": phase, "failed": True, "fix": True, "units": bad,
                         "signatures": sigs,
                         "pause": f"{len(bad)} units failed again after a retry ({_sig_text(sigs)}): a code fix and "
                                  "a re-pin (REPIN), or USER_DECISION 'rerun' (one more retry) or 'accept_failed' "
                                  "(D186: left out, reported by condition)"})
            raise ChainPause(self.entries[-1]["pause"])
        attempts.append({"units": bad, "failed": failed, "runtime": self.runtime})
        retries[phase] = attempts
        self.S.save("retries", retries)
        raise ChainRetry(f"{phase}: {len(bad)} units not done; the next session retries them once in a fresh runtime")

    # ------------------------------------------------------------------------------------------------- H
    def _do_H(self) -> None:
        """D196/D198: T finished (every `X` answered, every retry run), immediately before AP: tier 1 must still fit.
        Re-runs still due are checked before they run (D218); after a blind stop nothing runs (D219)."""
        fz = self.freeze()
        if self.stopped():                         # D219: 'stop' means no more GPU; units not done stay not done
            used = self.used_hours()
            self.record({"step": "H", "stopped": True, "tier1_committed": False, "used": round(used, 3)})
            return
        n = len(self._t_entries())
        pend = self._pending(n)
        counted, counts = self.S.data.get("t_counted", {}), self._rerun_counts()
        seen = set(counted.get("H", []))
        new = [u for u in pend if self._due_key(u.unit_id, counts) not in seen]
        if new:                                    # D214: at least one setup_s (delta review)
            self._budget_check("H", None, projection(pend, fz["s34"]["costs"]), len(new))
            self.S.save("t_counted", {**counted, "H": sorted(seen | {self._due_key(u.unit_id, counts) for u in new})})
        self._sweep(n, "H")
        used = self.used_hours()
        if used + fz["reserved_tier1"] > self.budget() + 1e-9:
            self.record({"step": "B", "before": "H", "handover": True, "used": round(used, 3),
                         "reserved_tier1": fz["reserved_tier1"], "budget": self.budget(),
                         "pause": f"hand-over check (D196): used {used:.2f} h + tier-1 reserve "
                                  f"{fz['reserved_tier1']:.2f} h > {self.budget():.2f} h: USER_DECISION 'stop' (S does "
                                  "not run; reported) or 'extend' with 'add_hours' (blind)"})
            raise ChainPause(self.entries[-1]["pause"])
        self.record({"step": "H", "tier1_committed": True, "used": round(used, 3)})       # D200: T's end
        self.log(f"[s35] T finished: {used:.2f} GPU-hours used; tier 1 committed (D198)")

    def _do_W(self) -> None:
        """D212: the S code must be frozen before AP. After a blind stop S never runs, so the gate is open. The pause
        returns to H (review H1): the re-pin that adds S re-runs the T units it did not adopt and repeats the hand-over
        check before AP."""
        if S_IMPLEMENTED or self.stopped():
            self.record({"step": "W", "s_implemented": S_IMPLEMENTED, "stopped": self.stopped()})
            return
        self.record({"step": "W", "before": "H", "fix": True,
                     "pause": "D212: T is finished; the S part's code must be frozen before the primary analysis (AP): "
                              "ask in the chat - the fix is a re-pin to the commit that adds it"})
        raise ChainPause(self.entries[-1]["pause"])

    # ------------------------------------------------------------------------------------------------ AP
    def _do_AP(self) -> None:
        """Spec section 16: primary.json on the T units (read directly, never through run_units), its canonical hash
        in the log, the T export. The protocol (the analysis included) is the accepted one: checked first."""
        if self.analyse is None:
            raise ChainHalt("no analysis callback")
        self._check_freeze_after_repin()
        n_blocks = len(self._t_entries())
        bad = [u for u, st in self._statuses(n_blocks) if st != "done" and u.unit_id not in self.accepted_failed()]
        if bad and not self.stopped():             # T is final at AP (D192); after a blind stop (D219) units not
            #                                        done are left out by the complete-stream rule (reported)
            raise ChainHalt(f"AP: {len(bad)} T units are neither done nor accepted as failed: ask in the chat")
        info = self.analyse(self.blocks(), self.accepted_failed())
        self.record({"step": "AP", **info})
        self.log(f"[s35] AP: primary.json written, hash {info['primary_hash'][:12]} (the primary results are unblinded)")

    # ------------------------------------------------------------------------------------------------- S
    # Spec sections 11-14 and 33: the descriptive tiers after AP. Every answer here is automatic or mandatory (D185,
    # D192). Each run of a tier's units writes ONE log record (`SF`) with the failures it saw and what they mean, so
    # a crash can never split a failure from its consequence (review L2); the state is derived from the log.
    def _ap_done(self) -> bool:
        return any(e["step"] == "AP" for e in self.entries)

    def _s_entries(self) -> list[dict]:
        return [e for e in self.entries if e["step"] == "S"]

    def _s_ended(self) -> bool:
        """S runs no more: its last entry, G, or (after AP) a blind stop (D219; delta review H-1)."""
        return any((e["step"] == "S" and e.get("last")) or e["step"] == "G" for e in self.entries) or (
            self._ap_done() and self.stopped())

    def kept(self) -> set[str]:
        """D226: finished S units a revert re-pin kept although they did not replay (never re-run; exported flagged)."""
        return s_kept(self.entries)

    def _settled(self) -> set[str]:
        """S units that never run again: accepted as failed, or kept after a revert (D226)."""
        return self.s_accepted() | self.kept()

    def _open_stall(self) -> bool:
        """D227: a stall is open when the last `ST` came after every S unit's progress (a finished or failed unit), every
        tier record and every adopted re-pin."""
        st = [e["n"] for e in self.entries if e["step"] == "ST"]
        if not st:
            return False
        closed = max((e["n"] for e in self.entries if e["step"] in ("SF", "S", "RP")), default=-1)
        return st[-1] > closed and st[-1] >= self.S.data.get("s_progress_at", -1)

    def _progressed(self) -> None:
        """D227: an S unit finished or failed in this session: no stall now, and an earlier one is closed."""
        self._s_progressed = True
        self.S.save("s_progress_at", len(self.entries))
        self.S.save("s_progress_runtime", self.runtime)

    def note_stall(self, error: BaseException | None) -> bool:
        """D227: the notebook calls this when the session ended by an error that is no chain rule: a stall is recorded
        if it came inside the chain's run and no S unit finished or failed in this session. An interrupt is never a
        stall (D229)."""
        if (self._s_progressed or not self._running or self._repin_error
                or self.S.data.get("s_progress_runtime") == self.runtime):
            return False   # delta review M-1: a stray USER_DECISION / EXPECT_LOG is no stall; 3rd-round review: nor an
            #                error while a re-pin is judged (H-a), nor one in a runtime where an S unit already
            #                finished or failed (M-a: the chain cell re-run after an interrupt)
        return note_stall(self.S, "error", error)  # note_stall refuses an interrupt (D229)

    def run(self, max_actions: int = 1000) -> str:
        """S3.4's run, after settling a run of S units cut off in an earlier session (delta review L2: before any
        re-pin is judged, so its signatures count)."""
        self._running = True
        self._settle_if_pending()
        return super().run(max_actions)

    def _settle_if_pending(self) -> None:
        """L2: after AP, with no pause open, a cut-off run of S units is settled before anything judges a re-pin
        (`run()`, and `apply_user_decision`, whose S3.4 rule adopts a re-pin first; 3rd opinion L1)."""
        if self._ap_done() and self.S.data.get("s_pending") and not (self.entries and self.entries[-1].get("pause")):
            self._settle_pending()

    def s_accepted(self) -> set[str]:
        return s_accepted(self.entries)

    def _resets(self) -> dict[str, int]:
        """Per unit, the log index after its last reset: an adopted fix that re-runs it, or a verify mismatch."""
        out: dict[str, int] = {}
        for e in self.entries:
            for u in (e.get("reruns", []) if e["step"] == "RP" else e.get("s_rerun", []) if e["step"] == "VM" else []):
                out[u] = e["n"] + 1
        return out

    def _s_once(self) -> set[str]:
        """Units due to "re-run once": after an adopted fix for their signature, or a verify mismatch (section 14)."""
        return set(self._resets())

    def _fails(self) -> dict[str, list[str]]:
        """Per unit, the runtimes of its S failures since its last reset."""
        resets, out = self._resets(), {}
        for e in self.entries:
            if e["step"] == "SF":
                for u in e["failed"]:
                    if e["n"] >= resets.get(u, 0):
                        out.setdefault(u, []).append(e["runtime"])
        return out

    def _halt_entries(self) -> list[tuple[dict, str]]:
        return [(e, sig) for e in self.entries if e["step"] == "SF" for sig in e.get("halts", {})]

    def _rp_since(self, sig: str) -> int:
        """The log index after the last adopted fix re-pin for `sig` (it clears the D199 mark and the halt count)."""
        return max((e["n"] + 1 for e in self.entries if e["step"] == "RP" and e.get("for") == sig), default=0)

    def _marked(self) -> set[str]:
        """D199: signatures that halted an S session (since their last adopted fix re-pin)."""
        return {sig for e, sig in self._halt_entries() if e["n"] >= self._rp_since(sig)}

    def _halt_run(self, sig: str, now: bool = False, runtime: str | None = None) -> int:
        """D199 / D201: the number of consecutive S sessions, ending with the latest, in which `sig` halted (`now`: it
        has just halted in `runtime` (default: this session's), not yet recorded)."""
        since = self._rp_since(sig)
        halted = {e["runtime"] for e, s in self._halt_entries() if s == sig and e["n"] >= since}
        if now:
            halted.add(runtime or self.runtime)
        k = 0
        for r in reversed(self.S.data.get("s_sessions", [])):
            if r not in halted:
                break
            k += 1
        return k

    def _resolved(self) -> set[str]:
        """Signatures whose start gate is passed (section 12): an adopted fix re-pin for it, Claude's recorded `no_fix`,
        or a revert after a refusal of a fix for it judged on its merits (D220)."""
        out = set()
        for e in self.entries:
            if e["step"] == "RP":
                out.add(e.get("for"))
                out |= set(e.get("revert_for", []))
            elif e["step"] == "U" and e.get("no_fix"):
                out.add(e["no_fix"])
        return {x for x in out if x}

    def _s_signatures(self) -> set[str]:
        """Every error signature that halted, raised an `SX`, or was accepted as failed in S."""
        out = set()
        for e in self.entries:
            if e["step"] == "SF":
                out |= set(e.get("halts", {})) | set(e.get("again_sigs", {})) | set(e.get("accepted_sigs", {}))
        return out

    def open_signatures(self) -> list[str]:
        """The start gate (section 12): signatures with a first halt or `SX` in S and no fix, `no_fix` or revert yet."""
        first = set()
        for e in self.entries:
            if e["step"] == "SF":
                first |= set(e.get("halts", {})) | set(e.get("again_sigs", {}))
        return sorted(first - self._resolved())

    def _d201_tier(self) -> int | None:
        """D201: the tier (0-based) in progress when a signature halted its second S session in a row."""
        return next((e["tier"] - 1 for e in self.entries if e["step"] == "SF" and e.get("d201")), None)

    def _s_end_reason(self, k: int) -> str | None:
        if any(e["step"] == "RP" and e.get("revert_stall") for e in self.entries):
            return "stall: a refused stall fix was reverted (D194); S stops for good"
        d = self._d201_tier()
        if d is not None and k > d:
            return "D201: the same signature halted two S sessions in a row; S ended after that tier"
        return None

    def _tier_statuses(self, j: int) -> list[tuple[R.Unit, str]]:
        t = self.tiers()[j]
        st = {m["unit_id"]: m.get("status", "done")
              for m in map(self.metrics, self.run_units(t[0].phase, t, None, load_only=True))}
        return [(u, st.get(u.unit_id, "not_done")) for u in t]

    def _s_due(self, k: int) -> dict[int, list[R.Unit]]:
        """Units of the recorded, non-skipped tiers before `k` that are neither done nor settled (accepted as failed,
        or kept after a revert, D226): the re-runs after a fix re-pin or a verify mismatch (section 14)."""
        af, out = self._settled(), {}
        for e in self._s_entries():
            if e.get("skipped") or e["tier"] - 1 >= k:
                continue
            due = [u for u, st in self._tier_statuses(e["tier"] - 1) if st != "done" and u.unit_id not in af]
            if due:
                out[e["tier"] - 1] = due
        return out

    def _gate(self) -> None:
        sigs = self.open_signatures()
        if sigs:
            self.record({"step": "GATE", "before": "S", "fix": True, "signatures": sigs,
                         "pause": f"start gate (section 12): {len(sigs)} error signature(s) halted or failed units "
                                  f"twice in S ({'; '.join(sigs)}): the next S session needs a fix re-pin for each "
                                  "(REPIN with REPIN_FOR = the signature; D202, D197) or Claude's finding that no fix "
                                  "passes D197/D203: USER_DECISION {'action': 'no_fix', 'signature': ...}"})
            raise ChainPause(self.entries[-1]["pause"])

    def _verify_mismatches(self) -> None:
        """Section 14, `Z (after AP, no re-pin)`: a finished unit whose replay no longer matches (`verify_replay` False
        in the session-end checks). A T unit: a reported deviation only (T is final, D192). An S unit: its result and
        cache are discarded and it runs once more, fresh (D222), at the next tier's start; a second mismatch keeps it
        failed. One `VM` record holds everything (the keys it handled included), so a crash cannot split it."""
        ver = self.S.data.get("verified", {})
        seen: dict[str, list] = {}
        for e in self.entries:
            if e["step"] == "VM":
                for u, key in e.get("keys", {}).items():
                    seen.setdefault(u, []).append(key)
        t_ids = {u.unit_id for b in self.blocks() for u in b}
        s_units = {u.unit_id: u for t in self.tiers() for u in t}
        cur, kept = self.S.data.get("stamp", {}).get("commit"), self.kept()
        t_dev, s_rerun, s_fail, keys = [], [], [], {}
        for uid, v in sorted(ver.items()):
            if v.get("verify_replay") is not False or v.get("key") in seen.get(uid, []):
                continue
            if v.get("commit") not in (None, cur) or uid in kept:
                continue                           # delta review H-2: a verdict of another commit (e.g. a refused
                #                                    re-pin's replay) is no mismatch here; a kept unit is settled
            keys[uid] = v.get("key")
            if uid in t_ids:
                t_dev.append(uid)
            elif uid in s_units:
                (s_fail if seen.get(uid) else s_rerun).append(uid)
        if not keys:
            return
        for uid in s_rerun + s_fail:               # idempotent: a missing result or cache is skipped
            self.archive(s_units[uid], "verify_mismatch_after_ap")
        for uid in s_fail:
            self.mark(s_units[uid].phase, uid, "failed", reason="second verify mismatch (section 14)")
        self.record({"step": "VM", "keys": keys, "t_deviation": t_dev, "s_rerun": s_rerun, "s_failed": s_fail})
        self.log(f"[s35] verify mismatches after AP: {len(t_dev)} T (deviation), {len(s_rerun)} S re-run once, "
                 f"{len(s_fail)} S failed")

    def _note_s_session(self) -> None:
        sess = list(self.S.data.get("s_sessions", []))
        if not sess or sess[-1] != self.runtime:
            self.S.save("s_sessions", sess + [self.runtime])

    def _statuses_of(self, units: list[R.Unit]) -> dict[str, str]:
        return {m["unit_id"]: m.get("status", "done")
                for m in map(self.metrics, self.run_units(units[0].phase, units, None, load_only=True))}

    def _s_units(self, j: int, units: list[R.Unit], k: int) -> None:
        """The S retry rule for tier j's units, while tier k is in progress (section 33; D199, D201, D223). Returns when
        every unit is done or settled (accepted as failed, or kept after a revert, D226); otherwise ends the session
        (`ChainRetry`). 2nd opinion L2: the run is announced (`s_pending`) before it starts and settled after it in one
        record written before any mark; a run cut off in between is settled when the next `run()` starts. A unit's
        failure already leaves its last manifest status `failed`, so an accepted unit is never re-run even if the
        session dies before its extra mark (delta review L5)."""
        phase = units[0].phase
        d201 = self._d201_tier() is not None
        af, fails = self._settled(), self._fails()
        st = self._statuses_of(units)
        open_ = [u.unit_id for u in units if st.get(u.unit_id, "not_done") != "done" and u.unit_id not in af]
        if not open_:
            return
        if d201:                                   # D223: units that already failed are accepted, not run again
            tried = [u for u in open_ if st.get(u) == "failed" and fails.get(u)]
            if tried:
                self._record_sf(phase, k, [], tried, {u: ("D201: already attempted", self._sig(phase, u))
                                                      for u in tried}, [], {}, False)
                open_ = [u for u in open_ if u not in tried]
                if not open_:
                    return
        stale = [u for u in open_ if st.get(u) == "failed" and fails.get(u) and fails[u][-1] == self.runtime]
        if len(stale) == len(open_):
            raise ChainRetry(f"{phase}: units failed in this runtime; Runtime -> Disconnect and delete runtime, "
                             "reconnect and run again (the retry must run in a fresh runtime)")
        before = dict(st)
        for u in open_:
            if st.get(u) == "failed" and u not in stale:
                self.mark(phase, u, "retry")
                before[u] = "retry"                # delta review L1: failing again is progress, not a stall
        self._note_s_session()
        self.S.save("s_pending", {"phase": phase, "j": j, "k": k, "runtime": self.runtime, "n": len(self.entries),
                                  "d201": d201})
        try:
            results = self.run_units(phase, units, None, continue_after_halt=d201)
        except BaseException:
            self._progress_after_error(units, before)
            raise
        self._progressed()                         # D227: units ran in this session (no stall)
        halts = {u: redact(sig) for u, sig in self.halts().items()}
        self.S.save("s_pending", {**self.S.data["s_pending"], "halts": halts})
        st = {m["unit_id"]: m.get("status", "done") for m in map(self.metrics, results)}
        hs = self._settle(phase, units, k, st, halts, self.runtime, d201)
        af = self._settled()
        bad = [u.unit_id for u in units if st.get(u.unit_id, "not_done") != "done" and u.unit_id not in af]
        if hs:
            raise ChainRetry(f"{phase}: the runner halted (D199: the session ends; its signature is marked); the next "
                             "session continues in a fresh runtime")
        if bad:
            raise ChainRetry(f"{phase}: {len(bad)} units not done; the next session retries them once in a fresh "
                             "runtime")

    def _progress_after_error(self, units: list[R.Unit], before: dict[str, str]) -> None:
        """D227: after an error inside the run, whether a unit finished or failed before it (then it is no stall)."""
        try:
            now = self._statuses_of(units)
        except Exception:                          # noqa: BLE001 - unreadable: no progress can be shown
            return
        if any(now.get(u) in ("done", "failed") and now.get(u) != before.get(u) for u in now):
            self._progressed()

    def _settle(self, phase: str, units: list[R.Unit], k: int, st: dict[str, str], halts: dict, runtime: str,
                d201: bool) -> dict[str, list[str]]:
        """The failures of one run of tier `phase`'s units in `runtime` and what they mean (the S retry rule, D199,
        D201): every signature read first, then ONE `SF` record, then the marks (2nd opinion L2). Returns the halts by
        signature."""
        af, once, marked, fails = self._settled(), self._s_once(), self._marked(), self._fails()
        failed, accept, again, why = [], [], [], {}
        for u in units:
            uid = u.unit_id
            if st.get(uid) != "failed" or uid in af or (fails.get(uid) and fails[uid][-1] == runtime):
                continue
            failed.append(uid)
            sig = self._sig(phase, uid)
            n = len(fails.get(uid, [])) + 1
            rule = ("D201: one attempt per unit" if d201 else "re-run once" if uid in once
                    else "D199: its signature halted a session" if sig in marked
                    else "failed after the extra retry" if n >= 3 else None)
            if rule:
                accept.append(uid)
            elif n == 2:
                again.append(uid)
            why[uid] = (rule, sig)
        hs: dict[str, list[str]] = {}
        if not d201:                               # D199: a halt ends the session and marks its signature
            for u, sig in halts.items():
                hs.setdefault(sig, []).append(u)
        d201_now = any(self._halt_run(sig, now=True, runtime=runtime) >= 2 for sig in hs)
        if failed or hs:
            self._record_sf(phase, k, failed, accept, why, again, hs, d201_now, runtime)
            for u in accept:
                self.mark(phase, u, "failed", reason=f"accepted as failed in S ({why[u][0]})")
        self.S.save("s_pending", None)
        return hs

    def _settle_pending(self) -> None:
        """2nd opinion L2: a run of S units cut off before its `SF` record (an error, a lost runtime) is settled now,
        as the runtime it ran in, so its failures count and a retry still needs a fresh runtime. Halts are known only
        if the run itself returned; otherwise its halted units count as plain failures (stated)."""
        p = self.S.data.get("s_pending")
        if not p:
            return
        if any(e["step"] == "SF" and e["phase"] == p["phase"] and e["runtime"] == p["runtime"] and e["n"] >= p["n"]
               for e in self.entries):
            self.S.save("s_pending", None)         # already recorded (a failure leaves its unit `failed`)
            return
        units = self.tiers()[p["j"]]
        self._settle(p["phase"], units, p["k"], self._statuses_of(units), p.get("halts", {}), p["runtime"],
                     p["d201"])

    def _sig(self, phase: str, uid: str) -> str:
        return next(iter(self.signatures(phase, [uid])), "unknown")

    def _record_sf(self, phase: str, k: int, failed: list, accept: list, why: dict, again: list, halts: dict,
                   d201: bool, runtime: str | None = None) -> None:
        """One atomic record per run of a tier's units: the failures, the units accepted as failed (`SA`), those due
        one more retry after the start gate (`SX`), the halts (`SH`, D199) and the D201 flag."""
        def count(us):
            out: dict[str, int] = {}
            for u in us:
                out[why[u][1]] = out.get(why[u][1], 0) + 1
            return out
        self.record({"step": "SF", "phase": phase, "tier": k + 1, "runtime": runtime or self.runtime, "failed": failed,
                     "accepted": accept, "accepted_sigs": count(accept),
                     "why": sorted({why[u][0] for u in accept if why[u][0]}), "again": again,
                     "again_sigs": count(again), "halts": {s: sorted(us) for s, us in halts.items()},
                     "d201": d201, "sig_of": {u: why[u][1] for u in set(failed) | set(accept)}})

    def _do_S(self) -> None:
        """One tier (section 33): the S end rules, the start gate, the verify mismatches, the budget check at the tier's
        start (tier 1 exempt once committed, D198) with the re-runs due, those re-runs (in every session of the tier
        until settled, review L1), then the tier's units."""
        if self.stopped():                         # D219: never after a blind stop (delta review H-1)
            raise ChainHalt("S after a blind stop (D219): ask in the chat")
        tiers, fz = self.tiers(), self.freeze()
        k = len(self._s_entries())
        end = self._s_end_reason(k)
        if end:
            self.record({"step": "S", "tier": k + 1, "skipped": list(range(k + 1, len(tiers) + 1)), "end": end,
                         "last": True})
            self.log(f"[s35] S ends before tier {k + 1}: {end}")
            return
        self._gate()
        self._verify_mismatches()
        units = tiers[k]
        phase = units[0].phase
        started = self.S.data.get("s_started", [])
        if phase not in started:                   # D184: the check runs once, at the tier's start
            due = self._s_due(k)
            flat = [u for j in sorted(due) for u in due[j]]
            proj = round(fz["tier_cost"][k] + (projection(flat, fz["s34"]["costs"], setups=0) if flat else 0.0), 4)
            committed = k == 0 and any(e["step"] == "H" and e.get("tier1_committed") for e in self.entries)
            if self.used_hours() + proj > self.budget() + 1e-9 and not committed:
                self.record({"step": "S", "tier": k + 1, "skipped": list(range(k + 1, len(tiers) + 1)),
                             "end": "budget (D184): the next tier does not fit", "reruns": len(flat), "last": True})
                self.log(f"[s35] S ends before tier {k + 1}: the budget (D184)")
                return
            self.S.save("s_due", {**self.S.data.get("s_due", {}), phase: sorted(u.unit_id for u in flat)})
            self.S.save("s_started", started + [phase])
        due_ids = set(self.S.data.get("s_due", {}).get(phase, []))
        for j in range(k):                         # the re-runs counted in this tier's check, before its own units
            mine = [u for u in tiers[j] if u.unit_id in due_ids]
            if mine:
                self._s_units(j, tiers[j], k)
        self._s_units(k, units, k)
        af = self.s_accepted()
        self.record({"step": "S", "tier": k + 1, "phase": phase, "units": len(units),
                     "accepted_failed": sum(u.unit_id in af for u in units), "last": k + 1 == len(tiers)})
        self.log(f"[s35] tier {k + 1} of {len(tiers)} done")          # D195: no hours, no per-unit lines

    def _do_G(self) -> None:
        """The end (D200: the hours at S's end) and the S export (section 16)."""
        info = {}
        if self._ap_done() and self.export_s is not None and any(not e.get("skipped") for e in self._s_entries()):
            info = self.export_s(self.tiers(), self.s_accepted(), self.kept())
        used = self.used_hours()
        self.record({"step": "G", "used": round(used, 3), "commit": self.S.data.get("stamp", {}).get("commit"),
                     **info})
        self.log(f"[s35] G: done ({used:.2f} GPU-hours used)")

    # --------------------------------------------------------------------------------------- user decisions
    def apply_user_decision(self, d: dict, expect: str | None = None) -> dict:
        """The S3.5 answers: `Q` accept (D188), `B` stop / extend (D184, D196), `X` accept_failed (D186), `GATE` no_fix
        (Claude's written finding, section 12). Everything else (`Z` accept, `X` / `Q` / `W` rerun, a Z-pre-empted
        answer) is S3.4's rule."""
        self._settle_if_pending()
        p = self.entries[-1] if self.entries else {}
        act = d.get("action")
        if any(e.get("user_decision") == d for e in self.entries):
            return super().apply_user_decision(d, expect)          # review L3: a decision already recorded
        if p.get("step") == "GATE" and act != "no_fix":
            raise ValueError("after a start-gate pause the answer is a fix re-pin (REPIN, REPIN_FOR) or "
                             "{'action': 'no_fix', 'signature': ...}")
        mine = (p.get("pause") and d.get("answers") == p.get("n") and not isinstance(d.get("answers"), bool)
                and (p["step"] == "B" or (p["step"] == "Q" and act == "accept")
                     or (p["step"] == "X" and act == "accept_failed") or (p["step"] == "GATE" and act == "no_fix")))
        if not mine or any(e.get("user_decision") == d for e in self.entries):
            return super().apply_user_decision(d, expect)
        if str(expect) != log_fingerprint(self.entries):
            raise ValueError(f"EXPECT_LOG {expect!r} is not this chain's state {log_fingerprint(self.entries)!r}: the "
                             "decision was written for another chain state (another Drive folder or a stale bundle)")
        self.adopt_repinned()
        self._clear_fixed_pause()
        if self.entries[-1].get("n") != p["n"]:    # review M1: as S3.4 - the re-pin answered it
            self.log(f"[s35] the re-pin already answered pause n={p['n']}; USER_DECISION not needed")
            return self.entries[-1]
        if not p.get("fix"):
            self._check_freeze_after_repin()       # a Z comes first; the pause re-opens after it (S3.4 fix review L5)
        entry: dict[str, Any] = {"step": "U", "answers": p["n"], "decision": d, "user_decision": d,
                                 "next": p["before"]}
        if p["step"] == "Q":
            entry.update(q_accepted=True, q_seen={k: p.get(k) for k in ("diff", "replay_ok", "replay")})
        elif p["step"] == "GATE":
            if d.get("signature") not in p["signatures"]:
                raise ValueError(f"'no_fix' needs 'signature': one of {p['signatures']}")
            entry["no_fix"] = d["signature"]
        elif p["step"] == "B":
            if act not in ("stop", "extend"):
                raise ValueError("after a budget pause the actions are 'stop' and 'extend' (with 'add_hours')")
            if act == "extend":
                h = d.get("add_hours")
                if not isinstance(h, (int, float)) or isinstance(h, bool) or not 0 < h < 1000:
                    raise ValueError("'extend' needs 'add_hours': the GPU-hours added to the budget (> 0)")
                entry["budget_add"] = float(h)
        else:                                      # D186; marked failed so no run_phase re-runs them (review H2)
            for uid in p["units"]:
                self.mark(p["phase"], uid, "failed", reason="accepted as failed (D186)")
            entry["accepted_failed"] = list(p["units"])
        self.record(entry)
        self.log(f"[s35] user decision recorded for pause n={p['n']}: {act}")
        return self.entries[-1]

    # ---------------------------------------------------------------------------------- re-pin and freeze
    def adopt_repinned(self) -> list[dict]:
        """D166 on the S3.5 plans (spec section 12): a plan at another commit gets a new version at the current one,
        keeping its units, `blind` and `meta`; every finished unit that replays identically is adopted, the others
        re-run (before AP)."""
        cur = self.S.data.get("stamp", {}).get("commit")
        if not cur or self.adopt is None:
            return []
        if self._ap_done():                        # D192: after AP, the S rules (section 12)
            try:
                return self._adopt_after_ap(cur)
            except (ChainPause, ChainRetry, ChainHalt):
                raise
            except BaseException:                  # 3rd-round review H-a: a crash while a re-pin is judged is
                self._repin_error = True           # no stall (a malformed setting must not open one)
                raise
        todo = [pf for pf in sorted((self.root / "plans").glob("s35-*.json"))
                if R.read_plan(self.root, pf.stem).get("frozen_commit") not in (None, cur)]
        done, wait = [], []
        tries = dict(self.S.data.get("adopt_retries", {}))
        for pf in todo:
            plan = R.read_plan(self.root, pf.stem)
            units = [R.Unit.from_json(u) for u in plan["units"]]
            verdicts = [(u, *self._adopt_verdict(pf.stem, u)) for u in units]
            key = f"{pf.stem}@{cur}"
            transient = [u for u, frm, _, v in verdicts if frm is not None and v is not True
                         and str(v).startswith(TRANSIENT)]
            if transient and pf.stem.startswith(T_PREFIX):
                # D217, per unit (delta review): a unit whose error was not yet seen in another runtime waits
                waiting = [u for u in transient if tries.get(f"{key}:{u.unit_id}") in (None, self.runtime)]
                if waiting:                        # nothing re-runs; the adoption is retried in a fresh runtime
                    tries.update({f"{key}:{u.unit_id}": self.runtime for u in waiting})
                    self.S.save("adopt_retries", tries)
                    wait.append(pf.stem)
                    continue
            adopted, rerun, reasons = [], [], {}
            for u, frm, sha, verify in verdicts:
                if S34._adoptable(frm, verify):
                    R.record_adoption(self.root, pf.stem, u.unit_id, frm, cur, sha, verify)
                    adopted.append(u.unit_id)
                else:
                    rerun.append(u.unit_id)
                    why = "not finished" if frm is None else str(verify)
                    if u in transient:                     # D217: still failing in a fresh runtime
                        why = f"unverifiable after a retry: {why}"
                    reasons[u.unit_id] = why
            rec = {"phase": pf.stem, "from": plan["frozen_commit"], "to": cur, "adopted": adopted, "rerun": rerun,
                   "reasons": reasons}
            self.S.append("adoptions", rec)        # review L4: the reasons first, then the new plan version
            R.write_plan(self.root, pf.stem, units, plan["version"] + 1, frozen_commit=cur,
                         blind=plan.get("blind", True), meta=plan.get("meta"))
            done.append(rec)
        if done:
            self.log(f"[s35] re-pin: {len(done)} plans moved to {cur[:7]}")       # no per-plan counts (blinding)
        if wait:
            raise ChainRetry(f"re-pin: {len(wait)} T plans could not be verified by replay (a Drive / I/O error); "
                             "nothing re-runs - the next session retries the adoption in a fresh runtime (D217): "
                             "Runtime -> Disconnect and delete runtime, reconnect and run again")
        return done

    # ------------------------------------------------------------------------------------ re-pins after AP (D192)
    def _repin_for(self, cur: str) -> str | None:
        """REPIN_FOR as the session that re-pinned to `cur` gave it (kept, so a later session evaluates the same)."""
        rf = dict(self.S.data.get("repin_for", {}))
        if cur not in rf and self.repin_for is not None:
            rf[cur] = self.repin_for
            self.S.save("repin_for", rf)
        return rf.get(cur)

    def _accepted_state(self) -> tuple[dict, str, str]:
        """The last accepted frozen hashes, protocol snapshot commit and its sha256 (the freeze plus every addendum)."""
        fz = self.freeze()
        base, snap, snap_sha = dict(fz["hashes"]), fz["protocol_snapshot"], fz["protocol_sha256"]
        for a in self.S.data.get("freeze_addenda", []):
            base.update(a.get("hashes", {}))
            snap, snap_sha = a.get("snapshot", snap), a.get("snapshot_sha256", snap_sha)
        return base, snap, snap_sha

    def _pending_refusals(self) -> list[dict]:
        """Every refusal since the last adopted re-pin (review M2: a refused revert keeps the earlier refusal)."""
        last_rp = max((e["n"] for e in self.entries if e["step"] == "RP"), default=-1)
        return [e for e in self.entries if e["step"] == "RF" and e["n"] > last_rp]

    def _repin_rules(self, cur: str, rf: str | None) -> list[str]:
        """Section 12 after AP: REPIN_FOR, the pending revert, the hash rules, D203, D194 and D202. Returns the reasons
        to refuse (empty: the re-pin goes on to D197)."""
        why, pending = [], self._pending_refusals()
        if rf is not None and not isinstance(rf, str):   # 3rd-round review H-a: a malformed value is refused
            return [f"REPIN_FOR must be a text, not {type(rf).__name__}: after AP a re-pin names what it fixes"]
        if rf is None or not rf.strip():          # 3rd-round review H-b: a blank value names nothing
            why.append("REPIN_FOR is missing: after AP a re-pin names what it fixes (an error signature, "
                       "'stall:<cause>', or 'revert')")
            return why
        if pending and rf != REVERT:              # D230: not judged at all, so procedural (no attempt, no stop)
            return [f"the re-pin to {pending[-1]['commit'][:7]} was refused: the way out is a revert commit with "
                    "REPIN_FOR = 'revert' (mandatory)"]
        if rf == REVERT and not pending:
            why.append("REPIN_FOR = 'revert', but no refused re-pin is pending")
        base, snap, snap_sha = self._accepted_state()
        db = S34.protocol_detail(json.loads(self._snapshot_checked(snap, snap_sha).read_text())["files"])
        dn = S34.protocol_detail(protocol_sources())
        diff = sorted(k for k in set(db) | set(dn) if db.get(k) != dn.get(k))
        code = [k for k in diff if not S34.is_mechanics(k)]
        now, _ = self._hashes_now(S34.Settings(**self.freeze()["s34"]["settings"]))
        hashes = sorted(k for k in base if k != "backend_sha256" and base[k] != now.get(k))
        if rf == REVERT:
            if diff or hashes:
                why.append(f"a revert must equal the last accepted protocol files ({len(diff) + len(hashes)} differ)")
            return why
        ana = [k for k in code if k.startswith("stage3/analysis/")]
        data = [k for k in code if not k.split(":")[0].endswith(".py")]
        chain = [k for k in code if k.split(":")[0] in CHAIN_CODE]
        if ana:
            why.append(f"it changes the frozen analysis ({', '.join(ana[:6])})")
        if data or hashes:
            why.append(f"it changes protocol data or frozen hashes ({', '.join((data + hashes)[:6])})")
        if chain:
            why.append(f"D203: it changes chain code ({', '.join(chain[:6])})")
        if rf and rf.startswith(STALL) and code:
            why.append(f"D194: a stall fix may change no behaviour module ({', '.join(code[:6])})")
        if rf and rf not in (REVERT,) and not rf.startswith(STALL):
            if rf not in self._s_signatures():
                why.append(f"no error signature recorded in S: REPIN_FOR {rf!r}")   # procedural (3rd opinion L1)
            elif any(e["step"] == "RP" and (e.get("for") == rf or rf in e.get("revert_for", []))
                     for e in self.entries):
                why.append(f"D202: the one fix attempt for {rf!r} is used")
        return why

    PROCEDURAL = ("REPIN_FOR is missing", "REPIN_FOR must be a text", "the re-pin to",
                  "REPIN_FOR = 'revert', but")   # D220: not on the merits

    def _adopt_after_ap(self, cur: str) -> list[dict]:
        """D192, D194, D197, D202, D203 (section 12): T is never re-planned; a re-pin moves the S plans only, and only
        if every rule passes and every finished unit, T and S, still replays identically - decided over all plans
        before any adoption record or plan version is written. Refused: an `RF` pause, nothing written, no unit runs
        until a revert re-pin. Accepted: an `RP` entry; a fix for a signature re-runs, once, the S units accepted as
        failed with it, and clears its D199 mark and halt count. A revert passes D197 trivially (its files equal the
        accepted ones; review M3) and re-runs nothing (D226): a finished S unit that does not replay at the revert
        commit is kept - never re-run, listed in `RP.kept`, exported flagged; a Drive / I/O error waits (D217)."""
        if self._s_ended():
            return []                              # 2nd opinion L1: after S's last entry nothing runs (G, close-out)
        s_todo = [pf for pf in sorted((self.root / "plans").glob(f"{S_PREFIX}-*.json"))
                  if R.read_plan(self.root, pf.stem).get("frozen_commit") not in (None, cur)]
        if not s_todo:
            return []
        done_rf = [e for e in self.entries if e["step"] == "RF" and e["commit"] == cur]
        if done_rf:                                # refused at this commit: it stays refused
            raise ChainPause(done_rf[-1]["pause"])
        rp = next((e for e in self.entries if e["step"] == "RP" and e["commit"] == cur), None)
        rp_done = rp is not None
        rf = self._repin_for(cur)
        self._clear_fixed_pause()                 # a GATE / RF pause of the old commit: answered by this re-pin
        why = [] if rp_done else self._repin_rules(cur, rf)   # review H1: an accepted re-pin is not decided again
        verdicts: dict[str, list] = {}
        tries, wait = dict(self.S.data.get("adopt_retries", {})), []
        # not compared: units recorded as a verify mismatch, and units kept after a revert (D226)
        skip = {u for e in self.entries if e["step"] == "VM" for u in e.get("t_deviation", []) + e.get("s_failed", [])}
        skip |= self.kept()
        kept: dict[str, str] = {}
        if not why and (rf != REVERT or rp_done):  # D197 over every plan (only the S plans left to move, once decided)
            bad = 0
            names = [pf.stem for pf in s_todo] if rp_done else [
                pf.stem for pf in sorted((self.root / "plans").glob("s35-*.json"))]
            for name in names:
                plan = R.read_plan(self.root, name)
                for uj in plan["units"]:
                    u = R.Unit.from_json(uj)
                    frm, sha, v = self._adopt_verdict(name, u)
                    verdicts.setdefault(name, []).append((u, frm, sha, v))
                    if frm is None or v is True or u.unit_id in skip:
                        continue
                    key = f"{name}@{cur}:{u.unit_id}"
                    if (rp_done or str(v).startswith(TRANSIENT)) and tries.get(key) in (None, self.runtime):
                        tries[key] = self.runtime
                        wait.append(u.unit_id)
                    else:
                        bad += 1
            if wait:                               # D217's rule: nothing is decided on a Drive / I/O error
                self.S.save("adopt_retries", tries)
                raise ChainRetry(f"re-pin: {len(wait)} finished units could not be replayed (a Drive / I/O error); "
                                 "nothing runs - the next session repeats the D197 check in a fresh runtime")
            if bad and rp_done:
                raise ChainHalt(f"re-pin to {cur[:7]} was accepted, but {bad} finished units no longer replay: ask in "
                                "the chat")
            if bad:
                why.append(f"D197: {bad} finished units do not replay identically (or cannot be replayed)")
        elif rf == REVERT and not why:             # its protocol equals the accepted one: adopt what replays, keep
            for pf in s_todo:                      # the rest (D226); a Drive / I/O error waits once (D217)
                plan = R.read_plan(self.root, pf.stem)
                for u in (R.Unit.from_json(x) for x in plan["units"]):
                    frm, sha, v = self._adopt_verdict(pf.stem, u)
                    verdicts.setdefault(pf.stem, []).append((u, frm, sha, v))
                    if frm is None or v is True or u.unit_id in skip:
                        continue
                    key = f"{pf.stem}@{cur}:{u.unit_id}"
                    if str(v).startswith(TRANSIENT) and tries.get(key) in (None, self.runtime):
                        tries[key] = self.runtime
                        wait.append(u.unit_id)
                    else:
                        kept[u.unit_id] = str(v)
            if wait:
                self.S.save("adopt_retries", tries)
                raise ChainRetry(f"revert: {len(wait)} finished units could not be replayed (a Drive / I/O error); "
                                 "nothing runs - the next session repeats the check in a fresh runtime (D217)")
        if why:
            stall = isinstance(rf, str) and rf.startswith(STALL)
            # D220: a refusal that is no merits judgement uses no D202 attempt and stops nothing. 3rd opinion L1: a
            # fix named before its signature was recorded attempted nothing. D228: a refused stall fix stops S only
            # if a stall is open (S really cannot go on); otherwise S continues.
            procedural = (all(r.startswith(self.PROCEDURAL) for r in why)
                          or any(r.startswith("no error signature recorded in S") for r in why)
                          or (stall and not self._open_stall()))
            self.record({"step": "RF", "before": "S", "fix": True, "for": rf, "reasons": why, "stall": stall,
                         "procedural": procedural,
                         "pause": f"re-pin to {cur[:7]} refused ({'; '.join(why)}): no unit runs at this commit; "
                                  "re-pin to a revert commit (its protocol files equal the last accepted ones) with "
                                  "REPIN_FOR = 'revert' (mandatory)" + ("; then S stops for good (D194)"
                                                                         if stall and not procedural else "")})
            raise ChainPause(self.entries[-1]["pause"])
        if not rp_done:
            rp = {"step": "RP", "commit": cur, "for": rf}
            if rf == REVERT:
                pend = self._pending_refusals()
                rp.update(revert_of=pend[-1]["commit"],
                          revert_for=sorted({p["for"] for p in pend if not p.get("procedural") and p.get("for")
                                             and p["for"] != REVERT and not p["for"].startswith(STALL)}),
                          revert_stall=any(p.get("stall") and not p.get("procedural") for p in pend),
                          kept=sorted(kept))
            elif not rf.startswith(STALL):         # a fix for a signature: its accepted units re-run once
                af = self.s_accepted()
                rp["reruns"] = sorted({u for e in self.entries if e["step"] == "SF"
                                       for u in e.get("accepted", []) if u in af and e["sig_of"].get(u) == rf})
            self.record(rp)
            rp = self.entries[-1]
        keep_ids, was_kept = set(rp.get("kept", [])), self.kept() - set(rp.get("kept", []))
        done = []
        for pf in s_todo:                          # T plans stay at their commit (D192)
            plan = R.read_plan(self.root, pf.stem)
            ids = {R.Unit.from_json(x).unit_id for x in plan["units"]}
            adopted, keep = [], {}
            for u, frm, sha, v in verdicts.get(pf.stem, []):
                if frm is not None and v is True and u.unit_id not in was_kept:   # kept stays kept (delta L3)
                    R.record_adoption(self.root, pf.stem, u.unit_id, frm, cur, sha, v)
                    adopted.append(u.unit_id)
                elif u.unit_id in keep_ids:        # D226: the runner skips a `failed` unit, so it never re-runs
                    self.mark(pf.stem, u.unit_id, "failed", reason="kept: unverified after a revert (D226)")
                    keep[u.unit_id] = str(v)
            rerun = [u for u in rp.get("reruns", []) if u in ids]       # 2nd opinion H1: the real lists
            rec = {"phase": pf.stem, "from": plan["frozen_commit"], "to": cur, "adopted": adopted, "rerun": rerun,
                   "reasons": {u: "not finished" for u in rerun}, "kept": keep}
            if not any(a["phase"] == pf.stem and a["to"] == cur for a in self.S.data.get("adoptions", [])):
                self.S.append("adoptions", rec)    # delta review L4: once, after a crash before the plan write
            R.write_plan(self.root, pf.stem, [R.Unit.from_json(x) for x in plan["units"]], plan["version"] + 1,
                         frozen_commit=cur, blind=plan.get("blind", True), meta=plan.get("meta"))
            done.append(rec)
        self.log(f"[s35] re-pin after AP accepted ({rf}): {len(done)} S plans moved to {cur[:7]}"
                 + (f"; {len(keep_ids)} finished units kept unverified (D226)" if keep_ids else ""))
        return done

    def _adopt_verdict(self, phase: str, u: R.Unit) -> tuple:
        """`adopt`, with a Drive / I/O exception raised while reading the stored result turned into a transient
        verdict (delta review): (an unknown commit, no sha, the error text). Any other exception propagates."""
        try:
            return self.adopt(phase, u)
        except Exception as e:                    # noqa: BLE001 - classified below
            v = f"{type(e).__name__}: {e}"
            if v.startswith(TRANSIENT):
                return "unknown", None, v
            raise

    def _check_freeze_after_repin(self) -> None:
        """S3.4's freeze check on the S3.5 freeze (spec sections 9.6, 12): after P, the frozen behaviour hashes, the
        backend and the protocol (S3.4's files plus the S3.5 files, the analysis included) now vs the last accepted
        state, and every finished unit's replay after a re-pin. Mechanics are recorded; anything else is a `Z`."""
        fz = self.freeze()
        if fz is None or not any(e["step"] == "P" for e in self.entries):
            return
        cur = self.S.data.get("stamp", {}).get("commit")
        adds = self.S.data.get("freeze_addenda", [])
        if self._ap_done() and self._s_ended():   # 2nd opinion L1: nothing runs any more; no Z, so no second G
            if fz["commit"] != cur and not any(a["commit"] == cur for a in adds):
                self.log(f"[s35] {cur[:7]} after S's end: nothing is checked or adopted (G and the close-out only)")
            return
        if fz["commit"] == cur or any(a["commit"] == cur for a in adds):
            now_b = self.backend_extra()["backend_sha256"] if self.backend_extra else fz["hashes"]["backend_sha256"]
            if now_b == self._accepted_backend_sha():
                return
        base, snap, snap_sha = dict(fz["hashes"]), fz["protocol_snapshot"], fz["protocol_sha256"]
        base_backend = dict(fz.get("backend") or {})
        for a in adds:
            base.update(a.get("hashes", {}))
            snap, snap_sha = a.get("snapshot", snap), a.get("snapshot_sha256", snap_sha)
            base_backend = a.get("backend", base_backend)
        sf = self._snapshot_checked(snap, snap_sha)
        now, now_backend = self._hashes_now(S34.Settings(**fz["s34"]["settings"]))
        now = {k: now.get(k) for k in base}
        changed: dict[str, Any] = {k: [base[k], now[k]] for k in base if base[k] != now[k]}
        if "backend_sha256" in changed:
            changed["backend_fields"] = sorted(k for k in set(base_backend) | set(now_backend)
                                               if base_backend.get(k) != now_backend.get(k))
        db = S34.protocol_detail(json.loads(sf.read_text())["files"])
        dn = S34.protocol_detail(protocol_sources())
        diff = sorted(k for k in set(db) | set(dn) if db.get(k) != dn.get(k))
        mech = [k for k in diff if S34.is_mechanics(k)]
        code = [k for k in diff if not S34.is_mechanics(k)]
        if code:
            changed["changed_code"] = code
        seen = {u for a in adds if a["commit"] == cur for k in ("replay_diverged", "replay_unverifiable")
                for u in a.get("changed", {}).get(k, [])}
        diverged, unverifiable = set(), set()      # sets: a record appended twice after a crash counts once (2nd L1)
        for a in self.S.data.get("adoptions", []):
            if a["to"] != cur:
                continue
            for u, why in a.get("reasons", {}).items():
                why = str(why)
                if u in seen or why == "not finished":
                    continue
                if a["phase"].startswith(T_PREFIX) and why.startswith(UNVERIFIABLE):
                    unverifiable.add(u)            # D217: a finished held-out unit never re-runs without a Z
                elif a["phase"].startswith(T_PREFIX) or not why.startswith(S34.IO_REASONS):
                    diverged.add(u)
        diverged, unverifiable = sorted(diverged), sorted(unverifiable)
        if diverged:                               # stored for the re-runs; the pause and the bundle give the count
            changed["replay_diverged"] = diverged
        if unverifiable:
            changed["replay_unverifiable"] = unverifiable
        cur_sha = self._write_snapshot(cur)
        if not changed:
            self.S.append("freeze_addenda", {"commit": cur, "changed": {}, "mechanics_changed": mech, "hashes": now,
                                             "backend": now_backend, "snapshot": cur, "snapshot_sha256": cur_sha})
            self.log(f"[s35] re-pin: frozen material unchanged at {cur[:7]}"
                     + (f" (mechanics changed: {len(mech)})" if mech else "") + " (addendum recorded)")
            return
        if self._ap_done():                        # section 14: after AP every Z is answered automatically, since
            #                                        the re-pin passed D197 and the hash rules (or none happened and
            #                                        only the backend changed: recorded, the epochs decide)
            if changed.get("replay_diverged") or changed.get("replay_unverifiable"):
                raise ChainHalt("after AP a re-pin with units that replay differently was not refused: ask in the chat")
            self.S.append("freeze_addenda", {"commit": cur, "changed": changed, "mechanics_changed": mech,
                                             "hashes": now, "backend": now_backend, "snapshot": cur,
                                             "snapshot_sha256": cur_sha, "auto": True})
            self.record({"step": "Z", "auto": True, "changed": changed, "mechanics_changed": mech, "snapshot": cur})
            self.log(f"[s35] after AP: the change at {cur[:7]} accepted automatically (section 14)")
            return
        what = sorted(k for k in changed if k not in ("changed_code", "replay_diverged", "replay_unverifiable",
                                                     "backend_fields"))
        if changed.get("backend_fields"):
            what.append("backend: " + ", ".join(changed["backend_fields"]))
        if code:
            ana = [k for k in code if k.startswith("stage3/analysis/")]
            what.append(f"code: {', '.join(code[:12])}" + (" ..." if len(code) > 12 else ""))
            if ana:
                what.append(f"the frozen analysis changes ({len(ana)} items): a deviation from the pre-registration")
        if diverged:
            what.append(f"{len(diverged)} finished units replay differently (they re-run on 'accept')")
        if unverifiable:
            what.append(f"{len(unverifiable)} finished T units cannot be verified (another backend build, or Drive / "
                        "I/O errors in two runtimes): on 'accept' they re-run, reported as a deviation (D217); or "
                        "restore the backend / Drive and re-pin")
        last = self.entries[-1] if self.entries else {}
        resume = last if last.get("pause") and not last.get("fix") else None
        entry = {"step": "Z", "before": None if resume else self.next_step(), "fix": True, "changed": changed,
                 "hashes": now, "backend": now_backend, "mechanics_changed": mech, "snapshot": cur,
                 "snapshot_sha256": cur_sha,
                 "pause": f"at {cur[:7]} the frozen material differs ({'; '.join(what)}): USER_DECISION 'accept' "
                          "records it as a freeze addendum (a stated deviation), or another fix and re-pin"}
        if resume:
            entry["resume_pause"] = resume["n"]
        if last.get("step") == "U" and last.get("retry_phase"):
            entry["retry_phase"] = last["retry_phase"]
        self.record(entry)
        raise ChainPause(self.entries[-1]["pause"])

    def _write_snapshot(self, commit: str, sources: dict | None = None) -> str:
        from .llm.fsio import atomic_write
        sf = snapshot_file(self.root, commit)
        text = S34.canon({"files": sources if sources is not None else protocol_sources()})
        if sf.exists() and sf.read_text() != text:
            raise ChainHalt(f"the S3.5 protocol snapshot of {commit[:7]} on Drive differs from the sources: ask in "
                            "the chat")
        if not sf.exists():
            sf.parent.mkdir(parents=True, exist_ok=True)
            atomic_write(sf, text)
        return hashlib.sha256(text.encode()).hexdigest()

    def _snapshot_checked(self, commit: str, sha: str | None) -> Path:
        sf = snapshot_file(self.root, commit)
        if not sf.exists():
            self.log(f"[s35] the S3.5 protocol snapshot of {commit[:7]} is missing on Drive: rebuilt from git")
            self._write_snapshot(commit, sources_at(commit))
        if sha and hashlib.sha256(sf.read_bytes()).hexdigest() != sha:
            raise ChainHalt(f"the S3.5 protocol snapshot of {commit[:7]} differs from its recorded sha256: ask in "
                            "the chat")
        return sf

    def _accepted_backend_sha(self) -> str | None:
        fz = self.freeze()
        b = fz["hashes"].get("backend_sha256") if fz else None
        for a in self.S.data.get("freeze_addenda", []):
            b = a.get("hashes", {}).get("backend_sha256", b)
        return b

    def verify_log(self) -> None:
        """Spec section 12: the S3.5 log has no outcome-based decision, so the re-check is the freeze (its recorded
        sha256) and every plan written in P (its unit list and `meta`, not its sha256, which a re-pin changes)."""
        if not any(e["step"] == "P" for e in self.entries):
            return
        ff = self.root.joinpath(*FREEZE_PATH)
        if not ff.exists() or hashlib.sha256(ff.read_bytes()).hexdigest() != self.freeze_sha():
            raise ChainHalt("s35/freeze.json is missing or differs from its recorded sha256: ask in the chat")
        fz = self.freeze()
        for units in fz["blocks"] + fz["tiers"]:
            phase = units[0]["phase"]
            pf = self.root / "plans" / f"{phase}.json"
            if not pf.exists():
                raise ChainHalt(f"{phase}: the plan written in P is missing: ask in the chat")
            plan = R.read_plan(self.root, phase)
            if plan["units"] != units or plan.get("meta") != {"freeze_sha256": self.freeze_sha()} or not plan.get(
                    "blind"):
                raise ChainHalt(f"{phase}: the plan differs from the freeze (units, meta or blind): ask in the chat")

    def _s_progress(self, fz: dict) -> dict:
        return _s_progress_impl(self, fz)

    # ------------------------------------------------------------------------------------------------ progress
    def settled_ids(self) -> set[str]:
        """The units of the completed (recorded, non-skipped) T blocks and S tiers: the bundle's verify / audit totals
        cover these only (2nd opinion L2)."""
        if not self.freeze():
            return set()
        blocks, tiers = self.blocks(), self.tiers()
        return ({u.unit_id for e in self._t_entries() if not e.get("skipped") for u in blocks[e["block"] - 1]}
                | {u.unit_id for e in self._s_entries() if not e.get("skipped") for u in tiers[e["tier"] - 1]})

    def progress(self) -> dict:
        """Spec section 15: as of the last completed block (units done, accepted as failed, left), the block in
        progress, whether the next block (or the hand-over) fits - a yes/no, no hours (D200) - and the ETA from the
        frozen cost model."""
        fz = self.freeze()
        if fz is None:
            return {"step": "P"}
        if self._ap_done():
            return self._s_progress(fz)
        ts = [e for e in self._t_entries() if not e.get("skipped")]
        n_blocks = len(fz["blocks"])
        k = len(self._t_entries())
        t_done = bool(self._t_entries()) and self._t_entries()[-1].get("last")
        out = {"blocks_done": len(ts), "blocks": n_blocks,
               "units_done": sum(e["units"] - e["accepted_failed"] for e in ts),
               "units_accepted_failed": sum(e["accepted_failed"] for e in ts),
               "units_left": sum(len(b) for b in fz["blocks"][k:]) if not t_done else 0,
               "in_progress": None if t_done else f"block {k + 1} of {n_blocks}",
               "eta_hours_frozen_model": round(sum(fz["block_cost"][k:]) if not t_done else 0.0, 1)}
        if not t_done and not self.stopped() and fz["blocks"][k][0]["phase"] not in self.S.data.get("t_started", []):
            pend = self._pending(k)                # 2nd opinion L3: the re-runs the check will count
            proj = fz["block_cost"][k] + (projection(pend, fz["s34"]["costs"], setups=0) if pend else 0.0)
            out["next_block_fits"] = (self.used_hours() + proj + fz["reserved_tier1"]
                                      <= self.budget() + 1e-9)      # review L2: only at a block boundary
        return out


def s_accepted(log: list[dict]) -> set[str]:
    """S units accepted as failed (`SF.accepted`, `VM.s_failed`), less those an adopted fix re-pin re-runs (`RP`)
    after their acceptance."""
    out: set[str] = set()
    for e in log:
        if e["step"] == "SF":
            out |= set(e.get("accepted", []))
        elif e["step"] == "VM":
            out |= set(e.get("s_failed", []))
        elif e["step"] == "RP":
            out -= set(e.get("reruns", []))
    return out


def s_kept(log: list[dict]) -> set[str]:
    """D226: the S units a revert re-pin kept although their replay at the revert commit failed (`RP.kept`)."""
    return {u for e in log if e["step"] == "RP" for u in e.get("kept", [])}


NO_STALL = ("LeaseHeld",)   # D227: another runtime holds the lease (a second tab): that session runs, nothing stalls


def stall_due(log: list[dict]) -> bool:
    """D227: a stall can be recorded only while S runs: after AP, before S's last entry and G, without a blind stop,
    and not while a pause is open (that session would run no unit anyway)."""
    if not any(e["step"] == "AP" for e in log):
        return False
    if any(e["step"] == "G" or (e["step"] == "S" and e.get("last")) for e in log):
        return False
    if any(e["step"] == "U" and e.get("decision", {}).get("action") == "stop" for e in log):
        return False
    return not (log and log[-1].get("pause"))


def note_stall(S, kind: str, error: BaseException | None = None) -> bool:
    """D227: an `ST` log entry when an S session cannot start a unit - the runtime did not start or the kernel probe
    stopped it (`kind` 'start'), or an error that is no chain rule ended the chain's run before any S unit finished or
    failed ('error'). Never an interrupt (D229). D228: a stall fix needs no recorded stall; an open stall only makes
    a stall fix refused on the merits stop S for good (D194). Never raises: the bundle cell must still run."""
    if (isinstance(error, (ChainPause, ChainRetry, ChainHalt, KeyboardInterrupt))
            or type(error).__name__ in NO_STALL):
        return False                             # D229: an interrupt is never a stall (one click is no evidence)
    try:
        log = S.data.get("log", [])
        if not stall_due(log):
            return False
        S.append("log", {"n": len(log), "step": "ST", "kind": kind,
                         "error_type": type(error).__name__ if error is not None else None})
        print(">>> recorded as a stall (D194, D227): an environment-only re-pin with REPIN_FOR = 'stall:<cause>' "
              "may fix it; refused on the merits, S stops for good <<<")
        return True
    except Exception as x:                       # noqa: BLE001 - reported, never raised
        print(">>> the stall could not be recorded:", type(x).__name__, "<<<")
        return False


def export_units(root: Path, groups: list[list[R.Unit]], accepted: set[str], name: str, load: Callable,
                 failed_of: Callable, kept: set[str] = frozenset()) -> dict:
    """Section 16: an export of every unit of `groups` - the payload files of the done ones (no caches) and units.json
    with every unit's status (failed: the runner's last status or accepted as failed; else not done) - to
    s35/export/<name>/ and s35/export/<name>.zip. D226: a unit kept after a revert is exported with its stored payload
    and the status `kept_unverified` (made at the last accepted commit; its replay at the revert commit failed)."""
    exp = Path(root) / "s35" / "export" / name
    exp.mkdir(parents=True, exist_ok=True)
    index, n_files = [], 0
    for g in groups:
        phase = g[0].phase
        plan = R.read_plan(root, phase)
        failed = set(failed_of(phase)) | set(accepted)
        for u in g:
            src = Path(root) / "units" / u.phase / f"{u.unit_id}.json"
            if u.unit_id in kept and src.exists():
                shutil.copyfile(src, exp / src.name)
                index.append({"unit": u.to_json(), "status": "kept_unverified", "file": src.name})
                n_files += 1
                continue
            if load(u, plan) is None:
                index.append({"unit": u.to_json(), "status": "failed" if u.unit_id in failed else "not_done"})
                continue
            shutil.copyfile(src, exp / src.name)
            index.append({"unit": u.to_json(), "status": "done", "file": src.name})
            n_files += 1
    (exp / "units.json").write_text(json.dumps(index, indent=1))
    shutil.make_archive(str(exp), "zip", exp)
    return {"s_exported": n_files, "s_units": len(index)}


class _Files:
    """The runner's file checks without a runtime (the close-out: no GPU, nothing installed)."""
    result_path, cache_path = R.Runner.result_path, R.Runner.cache_path
    stored_matches, is_done = R.Runner.stored_matches, R.Runner.is_done
    last_status, failed_units = R.Runner.last_status, R.Runner.failed_units

    def __init__(self, root: Path):
        self.root = Path(root)

    def load(self, u: R.Unit, plan: dict | None = None) -> dict | None:
        p = self.result_path(u)
        if not self.is_done(u, plan=plan) or not p.exists():
            return None
        payload, run = R.split_result(json.loads(p.read_text()))
        return {**payload, "run": run}


def close_out(root: Path) -> dict:
    """Section 16: the close-out when S has stopped for good and no session can run (no GPU, nothing installed): the S
    export from Drive as it stands, and the GPU-hours at S's end, to s35/closeout.json."""
    import time
    from .llm.ledger import summarise
    root = Path(root)
    fz = json.loads(root.joinpath(*FREEZE_PATH).read_text())
    log = json.loads((root / "s35" / "chain.json").read_text()).get("log", [])
    files = _Files(root)
    tiers = [[R.Unit.from_json(u) for u in t] for t in fz["tiers"]]
    info = export_units(root, tiers, s_accepted(log), "S", files.load, files.failed_units, s_kept(log))
    rec = {"closed_out_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "log_entries": len(log),
           "gpu_hours": round(summarise(root)["gpu_hours"], 3), **info}
    (root / "s35" / "closeout.json").write_text(json.dumps(rec, indent=1))
    return rec


def _s_progress_impl(ch: "TestChain", fz: dict) -> dict:
    """Section 15 for S (D195): as of the last completed tier, the tier in progress, a yes/no for whether the next tier
    fits (only at a tier boundary), the ETA from the frozen model; no hours (D200: only at S's end)."""
    ss = ch._s_entries()
    done = [e for e in ss if not e.get("skipped")]
    k, n = len(ss), len(fz["tiers"])
    s_done = (bool(ss) and ss[-1].get("last")) or ch.stopped()          # D219: after a blind stop S never runs
    out = {"tiers_done": len(done), "tiers": n, "units_done": sum(e["units"] - e["accepted_failed"] for e in done),
           "units_accepted_failed": sum(e["accepted_failed"] for e in done),
           "units_left": 0 if s_done else sum(len(t) for t in fz["tiers"][k:]),
           "in_progress": None if s_done else f"tier {k + 1} of {n}",
           "eta_hours_frozen_model": 0.0 if s_done else round(sum(fz["tier_cost"][k:]), 1),
           "s_end": (ss[-1].get("end") if ss else "a blind stop (D219)") if s_done else None,
           "open_signatures": len(ch.open_signatures())}
    if not s_done and fz["tiers"][k][0]["phase"] not in ch.S.data.get("s_started", []):
        committed = k == 0 and any(e["step"] == "H" and e.get("tier1_committed") for e in ch.entries)
        due = [u for us in ch._s_due(k).values() for u in us]          # review L4: the re-runs the check counts
        proj = fz["tier_cost"][k] + (projection(due, fz["s34"]["costs"], setups=0) if due else 0.0)
        out["next_tier_fits"] = committed or ch.used_hours() + proj <= ch.budget() + 1e-9
    return out


def _sig_text(sigs: dict) -> str:
    return "; ".join(f"{n} x {s}" for s, n in sorted(sigs.items())) or "no signature"


def units_from_export(exp: Path) -> list:
    """Spec section 16: the T units as AP read them, from the export alone (`units.json` lists every T unit with its
    status, review H4): done units from their payload files, the others as D186 placeholders or not done."""
    from .analysis import data as D
    out = []
    for e in json.loads((Path(exp) / "units.json").read_text()):
        if e["status"] == "done":
            r, _ = R.split_result(json.loads((Path(exp) / e["file"]).read_text()))
        else:
            r = {"unit": e["unit"], "status": e["status"]}
        out.append(D.from_result({**r, "unit": {**r["unit"], "phase": analysis_phase(r["unit"]["phase"])}}))
    return out


# ------------------------------------------------------------------------------------------- the blinded bundle (D189)
# a unit id, also with its digits replaced by '#' as `runner.error_signature` does (review H3)
UNIT_ID = re.compile(r"s(?:3[45]|#)-[\w#-]*?-rq[13#]-[\w.+#-]*")
KEEP = ("n", "step", "block", "phase", "last", "skipped", "stopped", "before", "answers", "next", "fix",
        "freeze_sha256", "blocks", "tiers", "tier1_committed", "reruns", "recheck", "handover", "budget", "commit", "q_accepted", "diff",
        "replay_ok", "replay", "mechanics_changed", "snapshot", "retry_phase", "repeat_of", "resume_pause",
        "s_implemented", "primary_hash", "primary_sha256", "versions", "n_units", "n_done", "n_failed", "n_not_done",
        "exported", "pause", "decision", "user_decision", "z_decision", "signatures", "budget_add",
        # section 33 (S): tiers, halts, gate, re-pins after AP, verify mismatches
        "tier", "end", "d201", "why", "for", "reasons", "stall", "procedural", "revert_of", "revert_for",
        "revert_stall", "no_fix", "auto", "s_exported", "s_units", "accepted_sigs", "again_sigs",
        "kind", "error_type")                  # D227: a stall's kind and error type (no message, no unit)
COUNTED = ("units", "accepted_failed", "reruns", "t_deviation", "s_rerun", "s_failed", "failed", "accepted", "again",
           "kept")
#   unit-id lists -> lengths; never kept: SF `sig_of` and `runtime`, VM `keys` (unit ids)
HOURS = {"B": ("used", "projected", "reserved_tier1"), "H": ("used",), "G": ("used",)}      # D200 (S: only at G)
BUNDLE_KEYS = ("log", "log_fingerprint", "state", "commit", "stamp", "progress", "retries", "adoptions", "repins",
               "freeze_addenda", "runtimes", "allowed_epochs", "not_verified", "verify_missing", "audit_hits",
               "freeze_sha256",
               "chain_sha256")


def redact(v):
    if isinstance(v, str):
        return UNIT_ID.sub("<unit>", v)
    if isinstance(v, list):
        return [redact(x) for x in v]
    if isinstance(v, dict):
        return {redact(k): redact(x) for k, x in v.items()}
    return v


def show_error(e: BaseException, root: Path | None = None) -> str:
    """D215: an error as the notebook prints it during the test phase: its type and redacted message only, since a
    traceback's frames could name a condition's code path (e.g. the memory module). The full traceback is kept on
    Drive under s35/errors/ for after the test phase."""
    import os
    import time
    import traceback
    if root is not None:
        try:
            d = Path(root) / "s35" / "errors"
            d.mkdir(parents=True, exist_ok=True)
            (d / f"{time.strftime('%Y%m%d-%H%M%S')}-{os.getpid()}-{id(e):x}.txt").write_text(
                "".join(traceback.format_exception(type(e), e, e.__traceback__)))
        except OSError:
            pass
    return redact(f"{type(e).__name__}: {e}")


def _bundle_entry(e: dict) -> dict:
    out = {k: redact(e[k]) for k in KEEP if k in e}
    for k in COUNTED:
        if k in e:
            out[k] = len(e[k]) if isinstance(e[k], list) else e[k]
    if "changed" in e:
        out["changed"] = {k: (len(v) if k in ("replay_diverged", "replay_unverifiable") else redact(v))
                          for k, v in e["changed"].items() if k != "backend_sha256"}
    if "halts" in e:                                       # SF: {signature: [unit ids]} -> {signature: count}
        out["halts"] = {redact(k): len(v) for k, v in e["halts"].items()}
    for k in HOURS.get(e["step"], ()):
        if k in e:
            out[k] = e[k]
    return out


def blinded_bundle(data: dict, state: str | None, commit: str, progress: dict, verified: dict,
                   chain_sha256: str | None = None, settled: set[str] | None = None) -> dict:
    """Spec section 15 (D189, D195, D200): built from a whitelist. Log entries keep the keys above (unit ids
    redacted; lists of units become counts; GPU-hours only on `B`, `H` and `G` entries); retries and re-pins become
    counts and commits; adoptions become totals per re-pin (2nd opinion L2); verify and audit become totals over the
    units of completed blocks only (`settled`; never a live count of finished units); no ledger, no per-unit or
    per-condition figure."""
    log = data.get("log", [])
    ver = {u: v for u, v in verified.items() if u in settled} if settled is not None else None
    by_to: dict[str, dict] = {}
    for a in data.get("adoptions", []):                  # no 'adopted' total: a live count of finished units
        t = by_to.setdefault(a["to"], {"to": a["to"], "plans": 0, "rerun": 0, "kept": 0})
        t["plans"] += 1
        t["kept"] += len(a.get("kept", {}))      # D226: a count only
        t["rerun"] += sum(1 for u in a["rerun"] if a.get("reasons", {}).get(u) != "not finished")
    return {"log": [_bundle_entry(e) for e in log], "log_fingerprint": log_fingerprint(log), "state": redact(state),
            "commit": commit, "stamp": data.get("stamp"), "progress": redact(progress),
            "retries": {ph: [len(a["units"]) for a in att] for ph, att in data.get("retries", {}).items()},
            "adoptions": list(by_to.values()),
            "repins": [{"from": r.get("from", {}).get("commit"), "to": r.get("to", {}).get("commit")}
                       for r in data.get("repins", [])],
            "freeze_addenda": [{"commit": a["commit"], "user": a.get("user", False),
                                "changed": sorted(a.get("changed", {}))} for a in data.get("freeze_addenda", [])],
            "runtimes": [{"epoch": r.get("epoch"), "canary": r.get("canary")} for r in data.get("runtimes", [])],
            "allowed_epochs": data.get("allowed_epochs", []),
            # over the units of completed blocks only; None when they are unknown (never a false all-clear)
            "not_verified": None if ver is None else sum(1 for v in ver.values() if v.get("verify_replay") is not True),
            "verify_missing": None if ver is None else len(settled) - len(ver),
            "audit_hits": None if ver is None else sum(len(v.get("audit_hits", [])) for v in ver.values()),
            "freeze_sha256": next((e["freeze_sha256"] for e in log if e["step"] == "P"), None),
            "chain_sha256": chain_sha256}


# -------------------------------------------------------------------------------------------------------- platform
class TestPlatform(Platform):
    """S3.4's platform on the S3.5 plans (spec section 12): the prefix `s35-`, no per-unit progress line (D189), a
    status-only metrics callback, the D188 replay of S3.4, the error signatures, and AP."""

    __test__ = False

    def __init__(self, root: Path, run: R.Runner, commit: str, replay_tools: Callable, log: Callable = print,
                 verified: dict | None = None):
        super().__init__(root, run, commit, replay_tools, version=1, log=lambda m: log(redact(m)), verified=verified)
        self.prefix = "s35-"
        run.progress_line = lambda *a, **k: None   # D189: the runner's per-unit line (GPU-hours, ETA) is never shown
        inner = run.log                            # D215: no unit id in the notebook's own output either
        run.log = lambda m: None if m is None else inner(redact(m))

    def run_units(self, phase: str, units: list[R.Unit], meta: dict | None, retry: bool = False,
                  load_only: bool = False, continue_after_halt: bool = True) -> list[dict]:
        """S3.4's run_units, continued after a runner halt (review H2; spec section 12's runner facts): units halted by
        D130 ("two failures in a row") or by "diverged twice" are marked `failed` with their signature, and the rest
        of the block runs in the same session, so a halt never leaves units unrun. Their retry follows the chain's
        rule (one more attempt in a fresh runtime, then `X`). In S (`continue_after_halt` False, D199) the call stops
        at the first halt; `halts()` gives the halted units and their signatures."""
        self.last_halts = {}
        if load_only or retry:
            return super().run_units(phase, units, meta, retry, load_only)
        ids = {u.unit_id for u in units}
        out = []
        for _ in range(len(units) + 1):
            self.run.halted_units.clear()
            out = super().run_units(phase, units, meta)
            new = (self.run.halted_marked(phase) | self.run.halted_units) & ids
            if not new:
                return out
            for uid in sorted(new):
                sig = self._last_error(phase, uid) or "divergence"
                self.last_halts[uid] = sig
                self.run.mark(phase, uid, "failed", error=sig,
                              reason="halted (D130 or diverged twice)" + ("; the block continues"
                                                                          if continue_after_halt else ""))
            if not continue_after_halt:
                return [r if "status" not in r else {**r, "status": "failed" if R.Unit.from_json(r["unit"]).unit_id
                                                     in new else r["status"]} for r in out]
        return out

    def halts(self) -> dict:
        return dict(getattr(self, "last_halts", {}))

    def archive(self, u: R.Unit, reason: str) -> None:
        """Discards a finished result and its cache (D222: the unit runs again fresh, section 14); a missing result or
        cache is skipped (idempotent)."""
        if self.run.cache_path(u).exists():
            self.run._discard(u, reason, result_too=True)
        else:
            self.run._archive_result(u, reason)

    def export_s(self, tiers: list[list[R.Unit]], accepted: set[str], kept: set[str] = frozenset()) -> dict:
        """Section 16: the S export (payloads, no caches; units.json with every S unit's status) to s35/export/S and
        s35/export/S.zip."""
        return export_units(self.root, tiers, accepted, "S", self.load, self.run.failed_units, kept)

    def mark(self, phase: str, uid: str, status: str, **fields) -> None:
        self.run.mark(phase, uid, status, **fields)

    def _last_error(self, phase: str, uid: str) -> str | None:
        last = (0.0, None)
        for f in sorted((self.root / "manifest" / phase).glob("*.jsonl")):
            for e in read_jsonl(f):
                if e["unit"] == uid and e.get("error") and e.get("t", 0) >= last[0]:
                    last = (e.get("t", 0), str(e["error"]))
        return last[1]

    def metrics(self, r: dict) -> dict:
        """Status only (spec section 12): the chain decides from done / failed / not done, never from outcomes."""
        return {"unit_id": R.Unit.from_json(r["unit"]).unit_id, "status": r.get("status", "done")}

    def signatures(self, phase: str, ids: list[str]) -> dict:
        """The error signature of each unit's last `failed` / `halted` manifest line, counted (no unit ids)."""
        out: dict[str, int] = {}
        for u in ids:
            s = redact(self._last_error(phase, u) or "not run")
            out[s] = out.get(s, 0) + 1
        return out

    def s34_replay(self) -> tuple[bool, dict]:
        """D188: every finished S3.4 unit replayed with the current code (verify_replay; the S3.4 platform's own
        loop). The S3.4 units are dev data: their counts may be shown."""
        p34 = Platform(self.root, self.run, self.commit, self.replay_tools, version=1, log=self.log)
        v = p34.verify_finished({})
        bad = sorted(k for k, x in v.items() if x.get("verify_replay") is not True)
        return not bad, {"units": len(v), "not_identical": len(bad),
                         "audit_hits": sum(len(x.get("audit_hits", [])) for x in v.values())}

    def analyse(self, blocks: list[list[R.Unit]], accepted_failed: set[str]) -> dict:
        """AP (spec section 16, D190): every T unit read directly (`load`), mapped to the phase `s35-T` (D213); a failed
        unit becomes the D186 placeholder, a unit never run (after a blind stop) is not done; `report.primary`
        (numpy + scipy only) to s35/analysis/primary.json, its canonical hash (D210); the T export (payloads, no
        caches) to s35/export/T and s35/export/T.zip."""
        from .analysis import data as D, report
        units, files, index = [], [], []
        for b in blocks:
            phase = b[0].phase
            plan = R.read_plan(self.root, phase)
            failed = self.run.failed_units(phase) | self.run.halted_marked(phase) | accepted_failed
            for u in b:
                r = self.load(u, plan)
                if r is None:
                    r = {"unit": u.to_json(), "status": "failed" if u.unit_id in failed else "not_done"}
                    index.append({"unit": u.to_json(), "status": r["status"]})
                else:
                    files.append(self.run.result_path(u))
                    index.append({"unit": u.to_json(), "status": "done", "file": files[-1].name})
                units.append(D.from_result({**r, "unit": {**r["unit"], "phase": analysis_phase(phase)}}))
        prim = report.primary(units)
        out = self.root / "s35" / "analysis"
        out.mkdir(parents=True, exist_ok=True)
        sha = report.write(prim, out / "primary.json")
        exp = self.root / "s35" / "export" / "T"
        exp.mkdir(parents=True, exist_ok=True)
        for f in files:
            shutil.copyfile(f, exp / f.name)
        (exp / "primary.json").write_text((out / "primary.json").read_text())
        (exp / "units.json").write_text(json.dumps(index, indent=1))     # review H4: every T unit and its status
        shutil.make_archive(str(exp), "zip", exp)
        return {"primary_hash": report.primary_hash(prim), "primary_sha256": sha,
                "versions": report.versions(("numpy", "scipy")), "n_units": len(units),
                "n_done": sum(u.status == "done" for u in units), "n_failed": sum(u.status == "failed" for u in units),
                "n_not_done": sum(u.status == "not_done" for u in units), "exported": len(files)}

    def make_chain(self, sections, runtime: str, log: Callable = print, repin_for: str | None = None) -> TestChain:
        """The chain with its frozen inputs: used GPU-hours from the ledger since the benchmark start (as in the S3.4
        gate, spec section 13), the status-only metrics, the freeze extras, adoption and the backend check."""
        from .llm.ledger import summarise
        return TestChain(sections, self.root, self.run_units, self.metrics, self.checks,
                         lambda: summarise(self.root)["gpu_hours"], lambda: {}, self.freeze_extra,
                         log=lambda m: log(redact(m)),
                         version=1, runtime=runtime, adopt=self.adopt, backend_extra=self.backend_extra,
                         s34_replay=self.s34_replay, analyse=self.analyse, signatures=self.signatures,
                         mark=self.mark, halts=self.halts, archive=self.archive, export_s=self.export_s,
                         repin_for=repin_for)
