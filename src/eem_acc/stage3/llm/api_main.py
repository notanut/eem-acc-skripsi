"""The main DeepSeek experiment (docs/api_main_experiment_plan.md): rehearsal, test and the follow-up with a larger step
limit. What may run is written in configs/api_main_test.json; nothing can be chosen on the command line.

    results/api_main/<kind>/<run id>/   as in api_runner.py, plus
        closed.json   why the run was closed, and the sha256 of each of its files
        void.json     why the run does not count

Starts, voids and closings of the test and the follow-up are also written to docs/evidence/api_main/, to be pushed to GitHub.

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
from .api_runner import (CODE_PATHS, Ledger, Run, RunError, _git, _now, append_line, check_same_code, clean_commit, environment, mend_tail,
                         read_json, read_jsonl, run_lock, write_json)
from .openrouter_backend import BudgetExceeded

CONFIG = "configs/api_main_test.json"
EVIDENCE = "docs/evidence/api_main"
KINDS = ("rehearsal", "test", "longer")
PUBLIC = ("test", "longer")                                # their start, void and closing go to GitHub
GONE_ATTEMPTS, GONE_HOURS = 3, 24                          # before the provider counts as gone
GRACE_HOURS = 24                                           # for a stream that is unfinished at the deadline
ANALYSIS = "experiments/analyze_api_main.py"           # may be corrected after the freeze; the report then says so
MAX_STOPS = 20                                             # per unit: Ctrl+C, power cut; not counted as errors
MAX_RUNS = 2                                               # of the test and of its follow-up: one repeat after a void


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


def fetch(root: Path) -> None:
    try:
        _git(root, "fetch", "-q", "origin")
    except RunError as e:
        raise RunError(f"GitHub could not be asked for its current state: {e}") from None


def on_github(root: Path, name: str) -> dict | None:
    """A record as it is on GitHub's main branch, or None."""
    try:
        return json.loads(_git(root, "show", f"origin/main:{EVIDENCE}/{name}"))
    except (RunError, ValueError):
        return None


def records_ever(root: Path) -> list[str]:
    """Paths of every record that was ever on GitHub's main branch, also if a later commit deleted it."""
    try:
        return sorted(set(_git(root, "log", "--full-history", "-m", "--no-renames", "--diff-filter=A", "--name-only", "--format=",
                               "origin/main", "--", f"{EVIDENCE}/").split()))
    except RunError:
        return []


def check_no_record_deleted(root: Path) -> None:
    if _git(root, "rev-parse", "--is-shallow-repository").strip() != "false":
        raise RunError("this copy of the repository lacks the full history; run `git fetch --unshallow` first")
    gone = set(records_ever(root)) - set(_git(root, "ls-tree", "--name-only", "origin/main", f"{EVIDENCE}/").split())
    gone = {n for n in gone if n.endswith(".json")}         # not a temporary file that a crash left there
    if gone:
        raise RunError(f"records were deleted from GitHub; restore them first: {', '.join(sorted(gone))}")


def record_names(root: Path, kind: str, what: str) -> list[str]:
    """Run ids with such a record, now or earlier on GitHub, or on this computer."""
    names = records_ever(root)
    names += [p.as_posix() for p in (Path(root) / EVIDENCE).glob("*.json")]
    found = {n.rsplit("/", 1)[-1] for n in names}
    return sorted({n[len(kind) + 1:-len(what) - 6] for n in found if n.startswith(f"{kind}_") and n.endswith(f"_{what}.json")})


def check_runs_present(runs_dir: Path, root: Path, kind: str) -> None:
    """The files of every run that was ever started are here. Also writes a void record again that a crash prevented."""
    here = all_runs(runs_dir, kind)
    for old in record_names(root, kind, "start"):
        if old not in [f.name for f in here]:
            raise RunError(f"the files of the earlier {kind} run {old} are missing; restore them first")
    for f in here:
        path = Path(root) / EVIDENCE / f"{kind}_{f.name}_void.json"
        if (f / "void.json").exists() and not path.exists():
            write_json(path, read_json(f / "void.json"))


def was_analysed(folder: Path, root: Path, kind: str) -> bool:
    return (folder / "analysis").exists() or any(n.rsplit("_", 1)[0] == folder.name for n in record_names(root, kind, "analysed"))


def recorded_hashes(attempts: Path) -> dict[str, str]:
    """The sha256 of each unit file, logged when the unit was finished."""
    return {r["unit"]: r["sha256"] for r in read_jsonl(attempts) if r.get("sha256")}


def file_hashes(folder: Path) -> dict[str, str]:
    files = [folder / n for n in ("run.json", "ledger.jsonl", "attempts.jsonl")] + sorted((folder / "units").glob("*.json"))
    return {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in files if p.is_file()}


class DatedLedger(Ledger):
    """The limit and the deadline of all runs of this kind together."""

    def __init__(self, path: Path, max_usd: float, earlier: float, first: datetime | None, days: float | None):
        super().__init__(path, max_usd)
        self.earlier, self.first, self.days = earlier, first, days
        self.started = {r["unit"].split("-")[0] for r in read_jsonl(path) if r["event"] == "start"}

    @property
    def total(self) -> float:
        return self.earlier + sum(self.charged.values())

    def late(self, hours: float = 0) -> bool:
        """Is the deadline less than `hours` away?"""
        return bool(self.first and self.days) and datetime.now().astimezone() > self.first + timedelta(days=self.days, hours=-hours)

    def start(self, bound: float, **info) -> str:
        try:
            cid = super().start(bound, **info)
        except BudgetExceeded:                             # without the amount, which would show the cost inside a stream
            raise BudgetExceeded("the next call could pass the spend limit") from None
        self.first = self.first or datetime.now().astimezone()
        self.started.add(info["unit"].split("-")[0])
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
        if kind in PUBLIC:
            fetch(root)
            check_no_record_deleted(root)
            check_runs_present(runs_dir, root, kind)
        runs, test = all_runs(runs_dir, kind), None
        if kind == "longer":
            tests = [f for f in all_runs(runs_dir, "test") if (f / "closed.json").exists() and not (f / "void.json").exists()]
            if not tests:
                raise RunError("the follow-up runs only after the test is closed")
            test = tests[0]                                # a follow-up of a voided test does not count for this one
            runs = [f for f in runs if read_json(f / "run.json")["test_run"] == test.name]
        if any(not (f / "void.json").exists() for f in runs):
            raise RunError(f"there is already a {kind} run; continue it, or void it if its code was wrong")
        if kind in PUBLIC and len(runs) >= MAX_RUNS:
            raise RunError(f"the {kind} run was voided twice, so the plan ends it here")
        if kind == "test":
            if config["test_approved"] is not True:
                raise RunError(f"the test is not approved yet (test_approved in {CONFIG})")
            if not is_pushed(root, commit):
                raise RunError("push this commit to GitHub first: the plan freezes it before the first test call")
        if kind == "longer":
            if read_json(test / "closed.json")["follow_up"] is not True:
                raise RunError("when the test was closed, the decision was not to run the follow-up")
            if was_analysed(test, root, "test"):
                raise RunError("the test was already analysed, so the follow-up can no longer start")
            check_same_code(root, read_json(test / "run.json")["code_commit"], (ANALYSIS,))
        if kind in PUBLIC:
            for f in runs:
                if on_github(root, f"{kind}_{f.name}_void.json") != read_json(f / "void.json"):
                    raise RunError(f"commit and push {EVIDENCE}/{kind}_{f.name}_void.json first")
                if kind == "test" and not set(_git(root, "diff", "--name-only", read_json(f / "run.json")["code_commit"], "--",
                                                   *CODE_PATHS).splitlines()) - {ANALYSIS}:
                    raise RunError("the code is the same as in the voided run, so there is no reason to repeat it")
        check_frozen_streams(config, kind)
        run_id = datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
        folder = Path(runs_dir) / kind / run_id
        folder.mkdir(parents=True)
        write_json(folder / "run.json", {
            "run_id": run_id, "created": _now(), "kind": kind, "code_commit": commit,
            **({"test_run": test.name} if test else {}),
            **{k: plan[k] for k in ("split", "seeds", "conditions", "n_tasks", "steps_extra", "max_usd")},
            "max_reruns": config["rules"]["max_reruns"], "model": settings["model"], "provider": settings["provider"],
            "prices": settings["prices"], "loop": settings["loop"], "environment": environment(tokenizer, embedder)})
        run = cls(folder, root, tokenizer, embedder, out)
        if kind in PUBLIC:
            run._public("start", run._start_record())
        return run

    # ---- public record
    def _public(self, what: str, record: dict) -> Path:
        path = self.root / EVIDENCE / f"{self.kind}_{self.folder.name}_{what}.json"
        write_json(path, record)
        return path

    def _start_record(self) -> dict:
        return {"run_id": self.spec["run_id"], "kind": self.kind, "created": self.spec["created"],
                "code_commit": self.spec["code_commit"],
                "run_sha256": hashlib.sha256((self.folder / "run.json").read_bytes()).hexdigest()}

    def _need_public_start(self) -> None:
        name = f"{self.kind}_{self.folder.name}_start.json"
        if on_github(self.root, name) != self._start_record():
            self._public("start", self._start_record())
            raise RunError(f"nothing was sent. Commit and push {EVIDENCE}/{name}, then use `continue {self.kind}`")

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
        self._before_test_analysis()

    def _test_analysed(self) -> bool:
        return self.kind == "longer" and was_analysed(self.folder.parent.parent / "test" / self.spec["test_run"], self.root, "test")

    def _before_test_analysis(self) -> None:
        """A follow-up is fixed once the scores of its test can be known: not begun, continued, closed or made void."""
        if self._test_analysed():
            raise RunError("the test was already analysed, so its follow-up can no longer be changed")

    # ---- work
    def check(self) -> None:
        self._open()
        super().check()
        if self.kind == "test" and not is_pushed(self.root, self.spec["code_commit"]):
            raise RunError("the run's commit is not on GitHub")
        check_frozen_streams(read_json(self.root / CONFIG), self.kind)
        ledger = self._ledger()
        if self.kind in PUBLIC:
            self._need_public_start()
        if ledger.overpriced:
            raise RunError("a call cost more than the price cap allows; close the run")
        lost = self._lost()
        if lost:
            self.out(f"WARNING: finished files are missing and are not paid again; restore them before closing: {', '.join(lost)}")

    def _lost(self) -> list[str]:
        return [u for u in recorded_hashes(self.attempts) if not (self.folder / "units" / f"{u}.json").exists()]

    def _adopt(self, seed: int, cond: str) -> None:
        """Also compares a finished file with its logged sha256, and logs it if the program stopped just before doing so."""
        super()._adopt(seed, cond)
        path, name = self.unit_path(seed, cond), f"{seed}-{cond}"
        if not path.exists():
            return
        sha, logged = hashlib.sha256(path.read_bytes()).hexdigest(), recorded_hashes(self.attempts).get(name)
        if logged is None and self._valid(path, seed, cond):
            last = [r for r in read_jsonl(self.attempts) if r.get("unit") == name][-1:]
            if not last or last[0]["attempt"] != read_json(path)["attempt"]:         # also after a file lock, logged as an error
                raise RunError(f"{path} was not made by this run: {self.damaged}")
            append_line(self.attempts, json.dumps({"event": "found", "t": _now(), "unit": name, "sha256": sha}))
        elif logged is not None and sha != logged:
            raise RunError(f"{path} was changed after the unit was finished: {self.damaged}")

    def _before_unit(self, seed: int, ledger: DatedLedger) -> None:
        """No new stream that might not be finished: a missing C2 unit costs the tests most of their power."""
        if str(seed) in ledger.started:
            return
        rules, error = read_json(self.root / CONFIG)["rules"], None
        if ledger.max_usd - ledger.total < rules["new_stream_min_usd"]:
            error, result = BudgetExceeded(f"less than ${rules['new_stream_min_usd']:.2f} is left, so no new stream is started"), "budget"
        elif ledger.late(rules["new_stream_min_hours"]):
            error, result = DeadlinePassed(f"less than {rules['new_stream_min_hours']} hours are left, so no new stream is started"), "deadline"
        if error:
            append_line(self.attempts, json.dumps({"event": "stop", "t": _now(), "result": result}))
            raise error

    def _stops(self) -> dict[str, int]:
        """Attempts per unit that Ctrl+C, a power cut or a closed window ended: no error of the unit."""
        n: dict[str, int] = {}
        for r in read_jsonl(self.attempts):
            if r["event"] == "start":
                n[r["unit"]] = n.get(r["unit"], 0) + 1
            elif r["event"] == "end" and r["result"] != "interrupted":
                n[r["unit"]] -= 1
        return n

    def tries(self) -> dict[str, int]:
        stops = self._stops()
        return {u: n - stops.get(u, 0) for u, n in super().tries().items()}

    def given_up(self, name: str) -> bool:
        return name in self._lost() or self._stops().get(name, 0) > MAX_STOPS or super().given_up(name)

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
                         "closed" if (self.folder / "closed.json").exists() else
                         "unfinished; the test was analysed, so nothing more is sent" if self._test_analysed() else "open"}

    # ---- the end
    def _last_end(self) -> dict:
        """How the last attempt ended; a raised limit after it opens the run again."""
        last = {"result": None}
        for r in read_jsonl(self.attempts):
            if r["event"] in ("end", "stop"):
                last = r
            elif r["event"] == "limit" and last["result"] == "budget":
                last = {"result": None}
        return last

    def _provider_gone(self) -> bool:
        """The same kind of refusal in the last attempts, often and long enough. Only answers about the model or its server:
        not our connection, credit, key or request rate, and not a request that is refused for its content (400, 403)."""
        def refusal(r):
            error, code = str(r.get("error")), r.get("code")
            if error.startswith("WrongServer"):
                return "other server"
            if type(code) is not int:
                return None
            return "server error" if 500 <= code < 600 else code if code == 404 else None
        ends = [r for r in read_jsonl(self.attempts) if r["event"] == "end"][::-1]
        same = []
        for r in ends:
            if refusal(r) is None or refusal(r) != refusal(ends[0]):
                break
            same.append(datetime.fromisoformat(r["t"]))
        return len(same) >= GONE_ATTEMPTS and same[0] - same[-1] >= timedelta(hours=GONE_HOURS)

    def close_reason(self, provider_gone: str | None = None, ledger: DatedLedger | None = None) -> str:
        """One of the plan's four reasons to close, checked against the run's own files."""
        ledger, last = ledger or self._ledger(), self._last_end()
        to_do = Run.status(self, ledger)["to_do"]
        if not to_do:
            return "all units are finished or given up"
        if ledger.overpriced:
            return "a call cost more than the price cap allows"
        if last["result"] == "budget":
            return "the spend limit was reached"
        if ledger.late() or last["result"] == "deadline":
            if any(u.split("-")[0] in ledger.started for u in to_do) and not ledger.late(-GRACE_HOURS):
                raise RunError(f"a started stream is unfinished and may still finish: continue. Closing without it is possible "
                               f"{GRACE_HOURS} hours after the deadline")
            return f"the {ledger.days:g} days are over"
        if provider_gone and provider_gone.strip() and self._provider_gone():
            return f"the provider stopped serving the model or changed it: {provider_gone}"
        raise RunError("the plan does not allow closing this run now: units are left, and neither the limit, the deadline "
                       "nor the provider ended it")

    def close(self, provider_gone: str | None = None, follow_up: bool | None = None) -> Path:
        """Fixes the files by their sha256. The list must be committed and pushed before the analysis."""
        if (self.kind == "test") != isinstance(follow_up, bool):
            raise RunError("closing the test needs the decision on the follow-up, yes or no; other phases have none")
        with run_lock(self.folder):
            self._open()
            mend_tail(self.attempts)
            for seed, cond in self._order():
                self._adopt(seed, cond)                    # finished and paid, but not yet renamed when the program stopped
            reason = self.close_reason(provider_gone)
            record = {"run_id": self.spec["run_id"], "kind": self.kind, "code_commit": self.spec["code_commit"],
                      "closed": _now(), "reason": reason, "follow_up": follow_up,
                      "files": file_hashes(self.folder)}
            listed = self._public("files", record)
            write_json(self.folder / "closed.json", record)
            return listed

    def void(self, reason: str) -> Path | None:
        """For a code error that can change results, found before the analysis."""
        with run_lock(self.folder):
            self._before_test_analysis()
            if was_analysed(self.folder, self.root, self.kind):
                raise RunError("the scores of this run were already analysed, so it can no longer be made void")
            if (self.folder / "void.json").exists():
                raise RunError("the run is already void")
            if not reason.strip():
                raise RunError("give the reason")
            own = Ledger(self.folder / "ledger.jsonl", 0)
            record = {"run_id": self.spec["run_id"], "kind": self.kind, "code_commit": self.spec["code_commit"], "voided": _now(),
                      "reason": reason, "was_closed": (self.folder / "closed.json").exists(), "counted_usd": own.total,
                      "units_complete": len(list((self.folder / "units").glob("*.json"))), "files": file_hashes(self.folder)}
            write_json(self.folder / "void.json", record)
            return self._public("void", record) if self.kind in PUBLIC else None


def all_runs(runs_dir: Path, kind: str) -> list[Path]:
    return sorted(p.parent for p in (Path(runs_dir) / kind).glob("*/run.json"))
