"""Resumable runs with an API model: one folder per run, one file per finished unit, one log line around every paid call.

    <run folder>/run.json        what was asked for, the code commit and the environment (never changed afterwards)
                 ledger.jsonl    "start" before and "end" after every HTTP attempt, flushed to disk
                 attempts.jsonl  "start" and "end" of every attempt at a unit, and every change of the spend limit
                 units/<seed>-<condition>.json   written once, in one step, when the unit is complete

A unit is one condition on one stream. An unfinished unit starts again from its first task; its partial result is never
used. Money is counted from the ledger: a call whose cost is unknown (no cost in the reply, a broken connection, a crash) is
charged at an upper bound, and a call is only sent if its upper bound still fits in the limit. Task scores are never printed.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import platform
import random
import re
import subprocess
import time
import uuid
from datetime import datetime
from pathlib import Path

from ..agent import loop as agent_loop
from ..agent.loop import LoopConfig, run_rq1_unit
from ..apisuite.oracle import MAX_STEPS_EXTRA
from ..apisuite.streams import SEED_RANGES, sample_stream
from .fsio import append_line, read_jsonl
from .openrouter_backend import ApiError, BudgetExceeded, OpenRouterBackend

CODE_PATHS = ("src", "experiments", "configs")
CONDITIONS = ("C0", "C1", "C2", "C3", "DR", "DRC")
NOT_BILLED = frozenset({400, 401, 402, 403, 404, 405, 409, 413, 422, 429, 503})   # assumed free: refused before the model ran
# not the unit's fault; None: no connection; 404: OpenRouter has no endpoint for the pinned provider and price at the moment
OUTAGE = frozenset({None, 401, 402, 404, 408, 429, 500, 502, 503, 504})
MAX_OUTAGES = 10          # per unit, so that a request that always fails cannot use up the whole limit
MAX_CHARGED_TRIES = 3     # per call, for failures that may have been billed; free refusals are retried longer


class RunError(RuntimeError):
    """The run cannot start or continue as asked; nothing was sent."""


class WrongServer(ApiError):
    """Another provider or model answered."""


class PriceChanged(RuntimeError):
    """A call cost more than its upper bound, so the limit can no longer be kept; the run is closed."""


# --------------------------------------------------------------------------------------------------------------- files
def write_json(path: Path, obj, sleep=time.sleep) -> str:
    """In one step; returns the sha256. Windows refuses to replace a file that another program has open, so that is tried again."""
    data = json.dumps(obj, indent=1).encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{uuid.uuid4().hex[:8]}.tmp")
    with open(tmp, "wb") as fh:
        fh.write(data)
        fh.flush()
        os.fsync(fh.fileno())
    for i in range(10):
        try:
            os.replace(tmp, path)
            return hashlib.sha256(data).hexdigest()
        except PermissionError:
            if i == 9:
                raise
            sleep(1)


def read_json(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def mend_tail(path: Path) -> None:
    """After a crash in the middle of a line, the next line must not be glued to the torn one."""
    if path.exists() and path.stat().st_size:
        with open(path, "rb+") as fh:
            fh.seek(-1, os.SEEK_END)
            if fh.read(1) != b"\n":
                fh.write(b"\n")


def _try_lock(fh) -> bool:
    try:
        if os.name == "nt":
            import msvcrt
            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


@contextlib.contextmanager
def run_lock(folder: Path, wait: float = 2.0):
    """One process per run. The operating system releases the lock when the process ends, however it ends; Windows can
    need a moment for that after a kill, hence the short wait."""
    fh = open(folder / "run.lock", "a+b")
    try:
        end = time.monotonic() + wait
        while not _try_lock(fh):
            if time.monotonic() > end:
                raise RunError(f"another process is already working on {folder.name}")
            time.sleep(0.05)
        yield
    finally:
        fh.close()


# ---------------------------------------------------------------------------------------------------------------- code
def _git(root: Path, *args: str) -> str:
    try:
        r = subprocess.run(["git", "-c", "core.quotepath=off", *args], cwd=root, capture_output=True, text=True, encoding="utf-8",
                           timeout=30)
    except (OSError, subprocess.SubprocessError) as e:
        raise RunError(f"git could not be run ({type(e).__name__})") from None
    if r.returncode != 0:
        raise RunError(f"git {args[0]} failed: {r.stderr.strip()[:200]}")
    return r.stdout.strip()


def clean_commit(root: Path) -> str:
    """The current commit; refuses uncommitted or untracked files in the code folders."""
    dirty = _git(root, "status", "--porcelain", "--untracked-files=all", "--", *CODE_PATHS)
    ignored = _git(root, "ls-files", "--others", "--ignored", "--exclude-standard", "--", *CODE_PATHS)
    dirty += "".join(f"\nignored by Git: {f}" for f in ignored.splitlines() if f.endswith(".py"))
    if dirty:
        raise RunError("commit or remove these changes first, so that the run can be repeated:\n" + dirty)
    return _git(root, "rev-parse", "HEAD")


def check_same_code(root: Path, commit: str, allowed: tuple = ()) -> list[str]:
    """Commits that touch only documentation are allowed between the parts of a run. Returns the changed `allowed` files."""
    clean_commit(root)
    files = _git(root, "diff", "--name-only", commit, "--", *CODE_PATHS).splitlines()
    changed = "\n".join(x for x in files if x not in allowed)
    if changed:
        raise RunError(f"the code differs from commit {commit[:7]} of this run, so it cannot be continued:\n{changed}")
    return files


def environment(tokenizer, embedder) -> dict:
    import numpy
    return {"python": platform.python_version(), "numpy": numpy.__version__, "system": platform.system(),
            "tokenizer": tokenizer.id, "embedder": embedder.id}


# -------------------------------------------------------------------------------------------------------------- ledger
class Ledger:
    def __init__(self, path: Path, max_usd: float):
        self.path, self.max_usd = path, max_usd            # only reads: also used to show the state of a live run
        self.charged: dict[str, float] = {}
        self.unknown: set[str] = set()
        self.overpriced = False
        bounds = {}
        for r in read_jsonl(path):
            if r["event"] == "start":
                self.charged[r["id"]] = bounds[r["id"]] = r["bound"]
                self.unknown.add(r["id"])
            elif r["cost"] is not None:
                self.overpriced |= r["cost"] > bounds.get(r["id"], float("inf"))
                self.charged[r["id"]] = r["cost"]
                self.unknown.discard(r["id"])

    @property
    def total(self) -> float:
        return sum(self.charged.values())

    def start(self, bound: float, **info) -> str:
        if self.total + bound > self.max_usd:
            raise BudgetExceeded(f"${self.total:.4f} of ${self.max_usd:.2f} counted; the next call could pass the limit")
        cid = uuid.uuid4().hex
        append_line(self.path, json.dumps({"event": "start", "id": cid, "t": _now(), "bound": bound, **info}))
        self.charged[cid] = bound
        self.unknown.add(cid)
        return cid

    def end(self, cid: str, cost: float | None, **info) -> None:
        append_line(self.path, json.dumps({"event": "end", "id": cid, "t": _now(), "cost": cost, **info}))
        if cost is not None:
            self.charged[cid] = cost
            self.unknown.discard(cid)


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


def _valid_cost(x) -> float | None:
    return float(x) if type(x) in (int, float) and 0 <= x < float("inf") else None


_ESCAPED = re.compile(r"(?<!\\)((?:\\\\)*)\\u(?:([dD][89abAB][0-9a-fA-F]{2}\\u[dD][c-fC-F][0-9a-fA-F]{2})|[dD][89a-fA-F][0-9a-fA-F]{2})")


def whole_characters(text: str) -> tuple[str, int]:
    """Replaces half characters (one half of an emoji), which no file, tokenizer or request accepts; also where the model
    wrote them as an escape inside its JSON. Returns the text and how many were replaced."""
    n = 0

    def fix(m):
        nonlocal n
        if m[2]:                                           # two halves that belong together
            return m[0]
        n += 1
        return m[1] + "\\ufffd"
    text, raw = re.subn("[\ud800-\udfff]", "\ufffd", text)
    return _ESCAPED.sub(fix, text), raw + n


class MeteredBackend(OpenRouterBackend):
    """The pilot's backend with one pinned provider and the ledger in front of every HTTP attempt."""

    def __init__(self, model: str, key: str, ledger: Ledger, route: dict, prices: dict, unit: str, attempt: int, **kw):
        super().__init__(model, key, max_usd=float("inf"), **{"retries": 10, **kw})      # waits about 3 minutes on 429/503
        self.ledger, self.route, self.prices, self.unit, self.attempt = ledger, route, prices, unit, attempt
        self.id = f"openrouter:{model}@{route['tag']}"
        self._max_tokens = self._charged_tries = 0

    def payload(self, messages, grammar, max_tokens):
        self._max_tokens = max_tokens
        return {**super().payload(messages, grammar, max_tokens),
                "provider": {"order": [self.route["tag"]], "allow_fallbacks": False,
                             "max_price": {"prompt": self.prices["max_in_per_m"],
                                           "completion": self.prices["max_out_per_m"]}}}

    def _once(self, body: bytes) -> dict:
        # a token is at least one byte of the request, so the request's length bounds the prompt tokens
        bound = (len(body) * self.prices["max_in_per_m"] + self._max_tokens * self.prices["max_out_per_m"]) / 1e6
        cid = self.ledger.start(bound, unit=self.unit, attempt=self.attempt, call=len(self.calls),
                                request_sha256=hashlib.sha256(body).hexdigest())
        try:
            data = super()._once(body)
        except ApiError as e:
            cost = _valid_cost(e.cost)
            if cost is None and e.status in NOT_BILLED:
                cost = 0.0
            self.ledger.end(cid, cost, status=e.status, error=str(e)[:200])
            self._check_price(cost, bound)
            self._charged_tries += cost is None
            if self._charged_tries >= MAX_CHARGED_TRIES:
                e.retry = False
            raise
        replaced = 0
        with contextlib.suppress(KeyError, IndexError, TypeError):           # an odd reply is handled below
            message = data["choices"][0]["message"]
            if isinstance(message["content"], str):
                message["content"], replaced = whole_characters(message["content"])
        usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
        cost = _valid_cost(usage.get("cost"))
        self.ledger.end(cid, cost, status=200, provider=data.get("provider"), model=data.get("model"),
                        response_id=data.get("id"), n_in=usage.get("prompt_tokens"), n_out=usage.get("completion_tokens"),
                        **({"characters_replaced": replaced} if replaced else {}))
        self._check_price(cost, bound)
        got, want = (data.get("provider"), data.get("model")), (self.route["name"], self.model)
        if got != want:
            raise WrongServer(f"answered by {got}, expected {want}", False, status=200)
        if not isinstance(data["choices"][0]["message"].get("content"), (str, type(None))):
            raise ApiError("malformed reply: the content is not text", False, status=200)
        return data

    @staticmethod
    def _check_price(cost: float | None, bound: float) -> None:
        if cost is not None and cost > bound:
            raise PriceChanged(f"a call cost ${cost:.6f}, more than its upper bound ${bound:.6f}: the prices in "
                               "configs/api_run.json are out of date")

    def generate(self, messages, kind, grammar, max_tokens):
        self._charged_tries = 0
        try:
            return super().generate(messages, kind, grammar, max_tokens)
        except (AttributeError, KeyError, IndexError, TypeError, ValueError) as e:      # its cost is already in the ledger
            raise ApiError(f"malformed reply or request ({type(e).__name__})", False, status=200) from e
        finally:
            self.unknown_cost = False                      # the ledger already charged the upper bound


# ---------------------------------------------------------------------------------------------------------------- units
def unit_order(seeds: list[int], conditions: list[str]) -> list[tuple[int, str]]:
    """Stream by stream; within a stream the conditions run in an order drawn from the stream number."""
    out = []
    for s in seeds:
        conds = sorted(conditions)
        random.Random(f"{s}:api-order").shuffle(conds)
        out += [(s, c) for c in conds]
    return out


def locate_calls(calls: list[dict], failures: list[dict], steps: list[dict]) -> bool:
    """Add task and step to every LLM call and failed attempt (both are in order). False if they do not line up."""
    where = [(r["task"], r["step"], c) for r in steps for c in r["llm"]]
    if len(where) != len(calls) or any(c["n_in"] != x["n_in"] or c["kind"] != x["kind"]
                                       for c, (_, _, x) in zip(calls, where)):
        return False
    for c, (task, step, _) in zip(calls, where):
        c["task"], c["step"] = task, step
    for f in failures:
        f["task"], f["step"] = where[f["before_call"]][:2]
    return True


@contextlib.contextmanager
def step_limit(extra: int):
    """Steps a task may take beyond its shortest solution and `finish`. 6 is the study's limit and changes nothing."""
    old = agent_loop.MAX_STEPS_EXTRA
    agent_loop.MAX_STEPS_EXTRA = 1 + extra
    try:
        yield
    finally:
        agent_loop.MAX_STEPS_EXTRA = old


class Run:
    may_change: tuple = ()                                 # code files that may differ from the run's commit
    damaged = "restore it from a backup, or move it away to run this unit again (paid)"
    split = "dev"                                          # api_main.py has the only runs on test streams

    def __init__(self, folder: Path, root: Path, tokenizer, embedder, out=print):
        self.folder, self.root, self.tok, self.emb, self.out = Path(folder), Path(root), tokenizer, embedder, out
        self.spec = read_json(self.folder / "run.json")
        self.attempts = self.folder / "attempts.jsonl"
        self._checked: set[Path] = set()
        if self.spec.get("split", "dev") != self.split:
            raise RunError(f"{self.folder.name} is not a run on {self.split} streams")

    # ---- create and continue
    @classmethod
    def create(cls, runs_dir: Path, root: Path, tokenizer, embedder, *, seeds, conditions, n_tasks, max_usd, settings,
               max_reruns: int = 2, command: str = "", out=print) -> "Run":
        if not seeds or len(set(seeds)) != len(seeds) or any(s not in SEED_RANGES[("rq1", "dev")] for s in seeds):
            raise RunError("streams must be different development streams, 1000-1999")
        if not conditions or len(set(conditions)) != len(conditions) or any(c not in CONDITIONS for c in conditions):
            raise RunError(f"conditions must be different ones of {', '.join(CONDITIONS)}")
        if not 1 <= n_tasks <= 20:
            raise RunError("tasks per stream must be 1 to 20")
        if not 0 < max_usd < float("inf"):
            raise RunError("the spend limit must be a positive amount")
        commit = clean_commit(root)
        run_id = datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
        folder = Path(runs_dir) / run_id
        folder.mkdir(parents=True)
        write_json(folder / "run.json", {
            "run_id": run_id, "created": _now(), "command": command, "code_commit": commit, "seeds": list(seeds),
            "conditions": list(conditions), "n_tasks": n_tasks, "max_usd": max_usd, "max_reruns": max_reruns,
            "model": settings["model"], "provider": settings["provider"], "prices": settings["prices"],
            "loop": settings["loop"], "environment": environment(tokenizer, embedder)})
        return cls(folder, root, tokenizer, embedder, out)

    def check(self) -> None:
        check_same_code(self.root, self.spec["code_commit"], self.may_change)
        now = environment(self.tok, self.emb)
        if now != self.spec["environment"]:
            diff = {k: (self.spec["environment"].get(k), v) for k, v in now.items()
                    if self.spec["environment"].get(k) != v}
            raise RunError(f"the environment differs from the run's (then, now): {diff}")

    # ---- state
    def unit_path(self, seed: int, cond: str) -> Path:
        return self.folder / "units" / f"{seed}-{cond}.json"

    def _valid(self, path: Path, seed: int, cond: str) -> bool:
        for i in range(20):                                # Windows refuses to open a file that is just being renamed
            try:
                text = path.read_text(encoding="utf-8")
                break
            except PermissionError:
                if i == 19:
                    raise
                time.sleep(0.05)
            except ValueError:
                return False
        try:
            u = json.loads(text)
            return ((u["run_id"], u["seed"], u["condition"]) == (self.spec["run_id"], seed, cond)
                    and len(u["tasks"]) == self.spec["n_tasks"])
        except (ValueError, KeyError, TypeError):
            return False

    def complete(self, seed: int, cond: str) -> bool:
        path = self.unit_path(seed, cond)
        if not path.is_file():
            return False
        if path not in self._checked:
            if not self._valid(path, seed, cond):
                raise RunError(f"{path} is damaged or belongs to another run: {self.damaged}")
            self._checked.add(path)
        return True

    def _adopt(self, seed: int, cond: str) -> None:
        """A unit that was finished and written, but not yet renamed when the program stopped, is not paid again."""
        path = self.unit_path(seed, cond)
        for tmp in sorted(path.parent.glob(f".{path.name}.*.tmp")):
            if not path.exists() and self._valid(tmp, seed, cond):
                os.replace(tmp, path)

    def tries(self) -> dict[str, int]:
        """Attempts per unit that count against the rerun limit: not those stopped by the spend limit or an outage."""
        n: dict[str, int] = {}
        for r in read_jsonl(self.attempts):
            if r["event"] == "start":
                n[r["unit"]] = n.get(r["unit"], 0) + 1
            elif r["event"] == "end" and r["result"] in ("budget", "outage"):
                n[r["unit"]] -= 1
        return n

    def given_up(self, name: str) -> bool:
        ends = [r["result"] for r in read_jsonl(self.attempts) if r["event"] == "end" and r["unit"] == name]
        return self.tries().get(name, 0) > self.spec["max_reruns"] or ends.count("outage") >= MAX_OUTAGES

    def limit(self) -> float:
        changes = [r["max_usd"] for r in read_jsonl(self.attempts) if r["event"] == "limit"]
        return changes[-1] if changes else self.spec["max_usd"]

    # ---- what api_main.py does differently
    def _order(self) -> list[tuple[int, str]]:
        return unit_order(self.spec["seeds"], self.spec["conditions"])

    def _ledger(self) -> Ledger:
        return Ledger(self.folder / "ledger.jsonl", self.limit())

    def _progress(self, i: int, order: list, ledger: Ledger, given_up: bool) -> None:
        name = "{}-{}".format(*order[i])
        self.out(f"[{i + 1}/{len(order)}] {name}: " + ("given up after too many attempts" if given_up else
                 f"finished. Counted so far: ${ledger.total:.4f} of ${ledger.max_usd:.2f}"))

    def _before_unit(self, seed: int, ledger: Ledger) -> None:
        """May refuse to start the unit."""

    # ---- work
    def work(self, key: str, max_usd: float | None = None, backend_kw: dict | None = None) -> dict:
        """Runs every unit that is not complete. Returns counts and spending, never scores."""
        if max_usd is not None and not 0 < max_usd < float("inf"):
            raise RunError("the spend limit must be a positive amount")
        with run_lock(self.folder):
            self.check()
            for f in (self.attempts, self.folder / "ledger.jsonl"):
                mend_tail(f)
            if max_usd is not None and max_usd != self.limit():
                append_line(self.attempts, json.dumps({"event": "limit", "t": _now(), "max_usd": max_usd}))
            ledger = self._ledger()
            if ledger.overpriced:
                raise RunError("a call of this run cost more than its upper bound: correct the prices in "
                               "configs/api_run.json and start a new run")
            order = self._order()
            for seed, cond in order:                       # a damaged file stops the run before anything is paid
                self._adopt(seed, cond)
                self.complete(seed, cond)
            for i, (seed, cond) in enumerate(order):
                name = f"{seed}-{cond}"
                if self.complete(seed, cond):
                    continue
                given_up = self.given_up(name)
                if not given_up:
                    self._before_unit(seed, ledger)
                    self._unit(seed, cond, name, ledger, key, backend_kw or {})
                self._progress(i, order, ledger, given_up)
            return self.status(ledger)

    def status(self, ledger: Ledger | None = None) -> dict:
        ledger = ledger or self._ledger()
        order = self._order()
        done = [f"{s}-{c}" for s, c in order if self.complete(s, c)]
        left = [f"{s}-{c}" for s, c in order if not self.complete(s, c)]
        return {"run_id": self.spec["run_id"], "units": len(order), "complete": len(done),
                "given_up": [u for u in left if self.given_up(u)], "to_do": [u for u in left if not self.given_up(u)],
                "closed": ledger.overpriced,
                "counted_usd": ledger.total, "max_usd": ledger.max_usd, "calls_of_unknown_cost": len(ledger.unknown)}

    def _unit(self, seed: int, cond: str, name: str, ledger: Ledger, key: str, backend_kw: dict) -> None:
        number = 1 + sum(r["event"] == "start" and r["unit"] == name for r in read_jsonl(self.attempts))
        append_line(self.attempts, json.dumps({"event": "start", "t": _now(), "unit": name, "attempt": number}))
        result, error, code, sha = "interrupted", None, None, None
        try:
            s = self.spec
            backend = MeteredBackend(s["model"], key, ledger, s["provider"], s["prices"], name, number, **backend_kw)
            stream = sample_stream(seed, self.split)
            extra = s.get("steps_extra", MAX_STEPS_EXTRA - 1)
            with step_limit(extra):
                res = run_rq1_unit(stream, cond, backend, self.emb, self.tok, LoopConfig(**s["loop"]),
                                   n_tasks=s["n_tasks"])
            located = locate_calls(backend.calls, backend.failures, res["steps"])
            sha = write_json(self.unit_path(seed, cond), {
                "run_id": s["run_id"], "seed": seed, "condition": cond, "attempt": number, "finished": _now(),
                "steps_extra": extra,
                "calls": backend.calls, "calls_located": located, "failed_attempts": backend.failures, **res,
                "stamp": {**res["stamp"], "code_commit": s["code_commit"]}})      # the loop's own lookup fails on Windows
            result = "complete"
        except BudgetExceeded as e:
            result, error = "budget", str(e)
            raise
        except PriceChanged as e:
            result, error = "price", str(e)
            raise
        except Exception as e:
            outage = isinstance(e, ApiError) and (e.status in OUTAGE or e.code in OUTAGE - {None})
            code = (e.code or e.status) if isinstance(e, ApiError) else None
            result, error = "outage" if outage else "error", f"{type(e).__name__}: {e}"[:300]
            raise
        finally:
            append_line(self.attempts, json.dumps({"event": "end", "t": _now(), "unit": name, "attempt": number,
                                                   "result": result, "error": error, "code": code, "sha256": sha}))
