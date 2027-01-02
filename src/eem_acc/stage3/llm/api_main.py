"""The main DeepSeek experiment (docs/api_main_experiment_plan.md): rehearsal, test and the follow-up with a larger step
limit. What may run is written in configs/api_main_test.json; nothing can be chosen on the command line.

    results/api_main/<kind>/<run id>/   as in api_runner.py, plus
        closed.json   why the run was closed, and the sha256 of each of its files
        void.json     why the run does not count

The spend limit and the deadline cover all runs of one kind together. Progress and cost are shown per finished stream only,
because the cost after each unit would show the cost of each arm. Scores are never printed here.
"""
from __future__ import annotations

import hashlib
import json
import random
import uuid
from datetime import datetime, timedelta
from pathlib import Path

from ..apisuite.streams import sample_stream
from .api_runner import (Ledger, Run, RunError, _git, _now, append_line, check_same_code, clean_commit, environment, mend_tail,
                         read_json, read_jsonl, run_lock, write_json)
from .openrouter_backend import BudgetExceeded

CONFIG = "configs/api_main_test.json"
EVIDENCE = "docs/evidence/api_main"
KINDS = ("rehearsal", "test", "longer")
ANALYSIS = "experiments/analyze_api_main.py"           # may be corrected after the freeze; the report then says so
MAX_TEST_RUNS = 2                                          # one repeat after a voided run


class DeadlinePassed(BudgetExceeded):
    """Too late for another call; like the spend limit, this is not the unit's fault."""


def williams(n: int) -> list[list[int]]:
    """Orders of n arms in which each arm is equally often in each position and equally often follows each other arm."""
    base = [0]
    for j in range(1, n):
        base.append((j + 1) // 2 if j % 2 else n - j // 2)
    rows = [[(b + i) % n for b in base] for i in range(n)]
    return rows + [r[::-1] for r in rows] if n % 2 else rows


def balanced_order(seeds: list[int], conditions: list[str]) -> list[tuple[int, str]]:
    conds, rows = sorted(conditions), williams(len(conditions))
    random.Random("api-main-order").shuffle(rows)
    return [(s, conds[j]) for i, s in enumerate(seeds) for j in rows[i % len(rows)]]


def is_pushed(root: Path, commit: str) -> bool:
    """As far as this computer knows: remote branches move here only by a push or a fetch."""
    return bool(_git(root, "for-each-ref", "--contains", commit, "refs/remotes/origin"))


def check_frozen_streams(config: dict, kind: str) -> None:
    """Before anything is paid: a wrong fingerprint would make the analysis refuse the finished run."""
    plan = config["runs"][kind]
    wrong = [s for s in plan["seeds"] if sample_stream(s, plan["split"])["sha256"] != config["stream_sha256"].get(str(s))]
    if wrong:
        raise RunError(f"these streams are not the ones in {CONFIG}: {wrong}")


def file_hashes(folder: Path) -> dict[str, str]:
    files = [folder / n for n in ("run.json", "ledger.jsonl", "attempts.jsonl")] + sorted((folder / "units").glob("*.json"))
    return {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in files if p.is_file()}


class DatedLedger(Ledger):
    """The limit and the deadline of all runs of this kind together."""

    def __init__(self, path: Path, max_usd: float, earlier: float, first: datetime | None, days: float | None):
        super().__init__(path, max_usd)
        self.earlier, self.first, self.days = earlier, first, days

    @property
    def total(self) -> float:
        return self.earlier + sum(self.charged.values())

    def late(self) -> bool:
        return bool(self.first and self.days) and datetime.now().astimezone() > self.first + timedelta(days=self.days)

    def start(self, bound: float, **info) -> str:
        if self.late():
            raise DeadlinePassed(f"the {self.days:g} days of this phase are over")
        try:
            cid = super().start(bound, **info)
        except BudgetExceeded:                             # without the amount, which would show the cost inside a stream
            raise BudgetExceeded("the next call could pass the spend limit") from None
        self.first = self.first or datetime.now().astimezone()
        return cid


class MainRun(Run):
    may_change = (ANALYSIS,)
    damaged = "restore it from a backup, or move it away; the unit then counts as missing and is not paid again"

    def __init__(self, folder: Path, root: Path, tokenizer, embedder, out=print):
        self.split = read_json(Path(folder) / "run.json")["split"]
        super().__init__(folder, root, tokenizer, embedder, out)
        self.kind = self.spec["kind"]

    # ---- create
    @classmethod
    def start(cls, kind: str, runs_dir: Path, root: Path, tokenizer, embedder, settings: dict, out=print) -> "MainRun":
        config = read_json(Path(root) / CONFIG)
        if kind not in KINDS:
            raise RunError(f"the phase must be one of {', '.join(KINDS)}")
        plan = config["runs"][kind]
        commit = clean_commit(root)
        runs = all_runs(runs_dir, kind)
        if any(not (f / "void.json").exists() for f in runs):
            raise RunError(f"there is already a {kind} run; continue it, or void it if its code was wrong")
        if kind == "test":
            if config["test_approved"] is not True:
                raise RunError(f"the test is not approved yet (test_approved in {CONFIG})")
            if len(runs) >= MAX_TEST_RUNS:
                raise RunError("the test was voided twice, so the plan ends it here")
            if not is_pushed(root, commit):
                raise RunError("push this commit to GitHub first: the plan freezes it before the first test call")
        if kind == "longer":
            tests = [f for f in all_runs(runs_dir, "test") if (f / "closed.json").exists() and not (f / "void.json").exists()]
            if not tests:
                raise RunError("the follow-up runs only after the test is closed")
            check_same_code(root, read_json(tests[0] / "run.json")["code_commit"], (ANALYSIS,))
        check_frozen_streams(config, kind)
        run_id = datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
        folder = Path(runs_dir) / kind / run_id
        folder.mkdir(parents=True)
        write_json(folder / "run.json", {
            "run_id": run_id, "created": _now(), "kind": kind, "code_commit": commit,
            **{k: plan[k] for k in ("split", "seeds", "conditions", "n_tasks", "steps_extra", "max_usd")},
            "max_reruns": settings["max_reruns"], "model": settings["model"], "provider": settings["provider"],
            "prices": settings["prices"], "loop": settings["loop"], "environment": environment(tokenizer, embedder)})
        return cls(folder, root, tokenizer, embedder, out)

    # ---- limit, deadline, order
    def _plan(self) -> dict:
        return read_json(self.root / CONFIG)["runs"][self.kind]

    def _siblings(self) -> list[Path]:
        return all_runs(self.folder.parent.parent, self.kind)

    def limit(self) -> float:
        raised = [r["max_usd"] for f in self._siblings() for r in read_jsonl(f / "attempts.jsonl") if r["event"] == "limit"]
        return raised[-1] if raised else self.spec["max_usd"]

    def raise_limit(self) -> float:
        """Once, to the amount in the plan, and only before the run is closed."""
        with run_lock(self.folder):
            self._open()
            mend_tail(self.attempts)
            to = self._plan()["raise_to"]
            if to is None:
                raise RunError(f"the plan allows no higher limit for the {self.kind}")
            if self.limit() != self.spec["max_usd"]:
                raise RunError("the limit was already raised once")
            append_line(self.attempts, json.dumps({"event": "limit", "t": _now(), "max_usd": to}))
            return to

    def _ledger(self) -> DatedLedger:
        others = [f for f in self._siblings() if f != self.folder]
        starts = [r["t"] for f in self._siblings() for r in read_jsonl(f / "ledger.jsonl") if r["event"] == "start"]
        return DatedLedger(self.folder / "ledger.jsonl", self.limit(), sum(Ledger(f / "ledger.jsonl", 0).total for f in others),
                           datetime.fromisoformat(min(starts, key=datetime.fromisoformat)) if starts else None,
                           self._plan()["days"])

    def _order(self) -> list[tuple[int, str]]:
        return balanced_order(self.spec["seeds"], self.spec["conditions"])

    def _open(self) -> None:
        for name, word in (("void.json", "void"), ("closed.json", "closed")):
            if (self.folder / name).exists():
                raise RunError(f"{self.folder.name} is {word}; nothing more is sent")

    # ---- work
    def check(self) -> None:
        self._open()
        super().check()
        if self.kind == "test" and not is_pushed(self.root, self.spec["code_commit"]):
            raise RunError("the run's commit is not on GitHub")
        check_frozen_streams(read_json(self.root / CONFIG), self.kind)
        ledger = self._ledger()
        if ledger.late():
            raise DeadlinePassed(f"the {ledger.days:g} days of this phase are over; close the run")
        if ledger.overpriced:
            raise RunError("a call cost more than the price cap allows; close the run")
        lost = self._lost()
        if lost:
            self.out(f"WARNING: finished files are missing and are not paid again; restore them before closing: {', '.join(lost)}")

    def _lost(self) -> list[str]:
        return [r["unit"] for r in read_jsonl(self.attempts) if r["event"] == "end" and r["result"] == "complete"
                and not (self.folder / "units" / f"{r['unit']}.json").exists()]

    def given_up(self, name: str) -> bool:
        return name in self._lost() or super().given_up(name)

    def work(self, key: str, max_usd: float | None = None, backend_kw: dict | None = None) -> dict:
        if max_usd is not None:
            raise RunError("the limit is fixed by the plan; it can be raised once with `raise`")
        return super().work(key, None, backend_kw)

    def _progress(self, i: int, order: list, ledger: Ledger, given_up: bool) -> None:
        if i + 1 == len(order) or order[i + 1][0] != order[i][0]:
            self.out(f"stream {len({s for s, _ in order[:i + 1]})} of {len(self.spec['seeds'])} finished. Counted so far: "
                     f"${ledger.total:.4f} of ${ledger.max_usd:.2f}")

    def status(self, ledger: DatedLedger | None = None) -> dict:
        """Only what is known after whole streams: no unit names, and no cost of a stream that is still going."""
        ledger = ledger or self._ledger()
        s = super().status(ledger)
        going = {u.split("-")[0] for u in s["to_do"]}
        unit = {r["id"]: r["unit"] for r in read_jsonl(ledger.path) if r["event"] == "start"}
        hidden = sum(c for i, c in ledger.charged.items() if unit[i].split("-")[0] in going)
        try:
            reason = self.close_reason(ledger=ledger)
        except RunError:
            reason = None
        return {"run_id": s["run_id"], "close_reason": reason, "kind": self.kind, "streams": len(self.spec["seeds"]),
                "streams_finished": len(self.spec["seeds"]) - len(going), "units_given_up": len(s["given_up"]),
                "units_to_do": len(s["to_do"]), "counted_usd": ledger.total - (hidden if s["to_do"] else 0),
                "max_usd": ledger.max_usd, "calls_of_unknown_cost": s["calls_of_unknown_cost"],
                "state": "void" if (self.folder / "void.json").exists() else
                         "closed" if (self.folder / "closed.json").exists() else "open"}

    # ---- the end
    def _last_end(self) -> dict:
        """How the last attempt ended; a raised limit after it opens the run again."""
        last = {"result": None}
        for r in read_jsonl(self.attempts):
            if r["event"] == "end" or r["event"] == "limit" and last["result"] == "budget":
                last = r if r["event"] == "end" else {"result": None}
        return last

    def close_reason(self, provider_gone: str | None = None, ledger: DatedLedger | None = None) -> str:
        """One of the plan's four reasons to close, checked against the run's own files."""
        ledger, last = ledger or self._ledger(), self._last_end()
        if not Run.status(self, ledger)["to_do"]:
            return "all units are finished or given up"
        if ledger.late():
            return f"{ledger.days:g} days have passed"
        if ledger.overpriced:
            return "a call cost more than the price cap allows"
        if last["result"] == "budget":
            return "the spend limit was reached"
        # an answer that is about the model or its server: not our connection, credit, key or request rate
        error, code = str(last.get("error")), last.get("code")
        refused = error.startswith("WrongServer") or (type(code) is int and (code in (400, 403, 404) or 500 <= code < 600)
                                                      and "key limit" not in error.lower())
        if provider_gone and provider_gone.strip() and refused:
            return f"the provider stopped serving the model or changed it: {provider_gone}"
        raise RunError("the plan does not allow closing this run now: units are left, and neither the limit, the deadline "
                       "nor the provider ended it")

    def close(self, provider_gone: str | None = None) -> Path:
        """Fixes the files by their sha256. The list must be committed and pushed before the analysis."""
        with run_lock(self.folder):
            self._open()
            for seed, cond in self._order():
                self._adopt(seed, cond)                    # finished and paid, but not yet renamed when the program stopped
            reason = self.close_reason(provider_gone)
            record = {"run_id": self.spec["run_id"], "kind": self.kind, "code_commit": self.spec["code_commit"],
                      "closed": _now(), "reason": reason, "files": file_hashes(self.folder)}
            listed = self.root / EVIDENCE / f"{self.folder.name}_files.json"
            write_json(listed, record)
            write_json(self.folder / "closed.json", record)
            return listed

    def void(self, reason: str) -> None:
        """For a code error that can change results, found before the analysis."""
        with run_lock(self.folder):
            if (self.folder / "analysis").exists():
                raise RunError("the scores of this run were already analysed, so it can no longer be made void")
            if (self.folder / "void.json").exists():
                raise RunError("the run is already void")
            if not reason.strip():
                raise RunError("give the reason")
            write_json(self.folder / "void.json", {"voided": _now(), "reason": reason})


def all_runs(runs_dir: Path, kind: str) -> list[Path]:
    return sorted(p.parent for p in (Path(runs_dir) / kind).glob("*/run.json"))
