"""Cost pilot: run N tasks of a DEV stream with an API model and report what they really cost.

    python experiments/pilot_openrouter.py              # 1 task, without memory (C0) and with EEM (C2)
    python experiments/pilot_openrouter.py --tasks 20   # one full dev stream: a much better estimate
    python experiments/pilot_openrouter.py --tasks 20 --seeds 1002 1003 1004 1005 1006    # several dev streams

Not an experiment result: it uses the dev split only, a word-count tokenizer for the context limit and a
bag-of-words embedder for note retrieval (the study uses MiniLM).

Documentation arms of the follow-ups (no memory): --conditions DR DRC
    DR  = the current documentation is appended to the reply of a failed call, for free
    DRC = after the first failed call of each operation in a task, the agent is made to read its documentation, which
          costs a step and an API call
Run C0 in the same command as the arms it is compared with: API replies do not repeat exactly.

If a run stops, it prints the command that continues it. Analysis rule: an arm of a stream counts once, from the file
where it is listed under "conditions" (complete); the partial arm under "stopped" is never used.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eem_acc.stage3.agent.backend import BagOfWordsEmbedder, StubTokenizer      # noqa: E402
from eem_acc.stage3.agent.loop import LoopConfig, run_rq1_unit                  # noqa: E402
from eem_acc.stage3.apisuite.streams import SEED_RANGES, sample_stream                      # noqa: E402
from eem_acc.stage3.llm.openrouter_backend import BudgetExceeded, OpenRouterBackend, load_key   # noqa: E402

MODEL = "deepseek/deepseek-v4.1-flash-1214"
DEV_SEED = 1000
CONDITIONS = ("C0", "C2")                        # run when --conditions is not given
LABELS = {"C0": "without memory (C0)", "C2": "with EEM (C2)", "DR": "free documentation refresh (DR)",
          "DRC": "charged documentation lookup (DRC)"}
TASKS_PER_ARM = 280          # 14 streams x 20 tasks, the size of one arm in the main study


def commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                              timeout=10).stdout.strip() or "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def local_changes() -> bool | None:
    """True if tracked files differ from the recorded commit (None: git could not say)."""
    try:
        r = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT, capture_output=True,
                           text=True, timeout=10)
        return bool(r.stdout.strip()) if r.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


def locate_calls(calls: list[dict], failures: list[dict], steps: list[dict]) -> bool:
    """Add task and step to every LLM call and failed attempt (both are in order). False if they do not line up."""
    where = [(r["task"], r["step"], c) for r in steps for c in r["llm"]]
    if len(where) != len(calls) or any(c["n_in"] != x["n_in"] or c["kind"] != x["kind"]
                                       for c, (_, _, x) in zip(calls, where)):
        return False                                             # never lose a paid run over this
    for c, (task, step, _) in zip(calls, where):
        c["task"], c["step"] = task, step
    for f in failures:
        f["task"], f["step"] = where[f["before_call"]][:2]
    return True


def save(path: Path, report: dict) -> None:
    """Replace the file in one step: an interrupted save keeps the previous version with the arms already paid for."""
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(report, indent=1), encoding="utf-8")
    for attempt in range(5):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:                                  # Windows: the file is open in another program
            if attempt == 4:
                raise
            time.sleep(1)


def saved_arms(path: Path) -> list[str]:
    try:
        return list(json.loads(path.read_text(encoding="utf-8"))["conditions"])
    except (OSError, ValueError, KeyError):
        return []


def unpriced(failures: list[dict]) -> int:
    """Failed attempts that the server may have billed without telling us the cost."""
    return sum(f["ambiguous"] and f["cost"] is None for f in failures)


def summarise(calls: list[dict], tasks: list[dict], spent: float, n_unpriced: int = 0) -> dict:
    """`spent` = all money billed, including failed attempts that were billed."""
    n = len(tasks)
    cost = None if any(c["cost"] is None for c in calls) else spent
    return {"tasks": n, "successes": sum(t["success"] for t in tasks), "llm_calls": len(calls),
            "steps": sum(t.get("steps", 0) for t in tasks), "api_calls": sum(t.get("api_calls", 0) for t in tasks),
            "tokens_in": sum(c["n_in"] for c in calls), "tokens_out": sum(c["n_out"] for c in calls),
            "reasoning_tokens": sum(c["reasoning_tokens"] for c in calls),
            "cached_tokens": sum(c.get("cached_tokens", 0) for c in calls),
            "format_errors": sum(t["format_errors"] for t in tasks), "fallbacks": sum(t["fallbacks"] for t in tasks),
            "empty_replies": sum(c["empty"] for c in calls), "seconds": round(sum(c["seconds"] for c in calls), 1),
            "providers": sorted({str(c["provider"]) for c in calls}), "cost_usd": cost,
            "failed_attempts_of_unknown_cost": n_unpriced,
            "cost_per_task_usd": None if cost is None else cost / n,
            "estimate_per_arm_usd": None if cost is None else cost / n * TASKS_PER_ARM}


def run(backend_factory, n_tasks: int, out_dir: Path, model: str, seed: int = DEV_SEED,
        spent_before: float = 0.0, conditions: tuple = CONDITIONS, progress: dict | None = None) -> dict:
    """`progress` is kept up to date with the money spent and the finished arms, also when this raises."""
    progress = {} if progress is None else progress
    progress.update(spent=spent_before, done=[], unknown_cost=False, unpriced=progress.get("unpriced", 0))
    spec = sample_stream(seed, "dev")                        # refuses any seed outside the dev range
    cfg = LoopConfig(k=5, k_s=3, theta_link=0.65)            # the frozen values of the main study
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    path = out_dir / f"pilot-{stamp}-s{seed}.json"
    n = 2
    while path.exists():                                     # never overwrite a paid run
        path, n = out_dir / f"pilot-{stamp}-s{seed}-{n}.json", n + 1
    report = {"model": model, "dev_seed": seed, "n_tasks": n_tasks, "code_commit": commit(),
              "local_changes": local_changes(),
              "embedder": "bag-of-words (pilot only)", "tokenizer": "word count (pilot only)", "conditions": {}}
    spent = spent_before
    for cond in conditions:
        backend = backend_factory(spent)
        res = None
        try:
            res = run_rq1_unit(spec, cond, backend, BagOfWordsEmbedder(), StubTokenizer(), cfg, n_tasks=n_tasks)
            located = locate_calls(backend.calls, backend.failures, res["steps"])
            arm = {"summary": summarise(backend.calls, res["tasks"], backend.spent, unpriced(backend.failures)),
                   "calls": backend.calls, "calls_located": located, "tasks": res["tasks"],
                   "trajectories": res["trajectories"], "failed_attempts": backend.failures,
                   "spent_usd": backend.spent, "steps": res["steps"],
                   # the loop's own git lookup does not work on Windows paths
                   "stamp": {**res["stamp"], "code_commit": report["code_commit"]}}
            finished = {**report, "conditions": {**report["conditions"], cond: arm},
                        "total_spent_usd": spent + backend.spent}                   # includes earlier streams
            save(path, finished)
        except BaseException as e:                          # keep what was already paid for
            spent += backend.spent
            progress.update(spent=spent, unknown_cost=backend.unknown_cost,
                            unpriced=progress["unpriced"] + unpriced(backend.failures))
            if cond in saved_arms(path):                    # Ctrl+C right after the save: the arm is complete
                progress["done"] = progress["done"] + [cond]
                print(f"Stopped after {cond} was finished. Saved: {path}")
                raise
            report["stopped"] = {"condition": cond, "error": f"{type(e).__name__}: {e}"[:400],
                                 "calls": backend.calls, "failed_attempts": backend.failures, "raw_result": res,
                                 "total_spent_usd": spent}                          # includes earlier streams
            print(f"Stopped in {cond} after spending ${spent:.4f}.")
            try:
                save(path, report)
                print(f"Saved: {path}")
            except Exception as e2:                         # noqa: BLE001 - report it, but keep the first error
                print(f"The results of {cond} could not be saved ({type(e2).__name__}).")
                for f in (path, path.with_suffix(".tmp")):
                    if f.exists():
                        print(f"Keep and send this file too: {f}")
            raise
        report, spent = finished, spent + backend.spent
        progress.update(spent=spent, done=progress["done"] + [cond], unknown_cost=backend.unknown_cost,
                        unpriced=progress["unpriced"] + unpriced(backend.failures))
        if backend.unknown_cost:                                 # the next backend would not know about it
            raise BudgetExceeded(f"a reply came without a cost; stopped. Saved: {path}")
    report["path"] = str(path)
    return report


def combine(reports: list[dict]) -> dict:
    """Totals per condition over several streams (after a resume the first stream may have fewer arms)."""
    out = {}
    for cond in dict.fromkeys(c for r in reports for c in r["conditions"]):
        having = [r for r in reports if cond in r["conditions"]]
        rows = [r["conditions"][cond]["summary"] for r in having]
        n = sum(r["tasks"] for r in rows)
        total = {k: sum(r[k] for r in rows) for k in
                 ("successes", "llm_calls", "steps", "api_calls", "tokens_in", "tokens_out",
                  "format_errors", "fallbacks", "empty_replies", "failed_attempts_of_unknown_cost")}
        costs = [r["cost_usd"] for r in rows]
        cost = None if any(c is None for c in costs) else sum(costs)
        out[cond] = {"tasks": n, "streams": [r["dev_seed"] for r in having], **total, "successes_per_stream": [r["successes"] for r in rows],
                     "calls_per_stream": [r["llm_calls"] for r in rows], "cost_usd": cost,
                     "estimate_per_arm_usd": None if cost is None else cost / n * TASKS_PER_ARM}
    return out


def resume_hint(a, n_finished: int, progress: dict) -> str:
    """How to continue a stopped run without paying again for finished arms or going over the spend limit."""
    seeds = a.seeds[n_finished:]
    first = a.first_conditions if n_finished == 0 and a.first_conditions else a.conditions
    todo = [c for c in first if c not in progress["done"]]
    if not todo:                                                 # every arm of this stream is complete
        seeds, todo = seeds[1:], a.conditions
    warn = ""
    if progress["unknown_cost"] or progress["unpriced"]:
        warn = ("Some replies or failed attempts came without a cost, so the real spending may be higher: check the "
                "Activity page on openrouter.ai.")
    if not seeds:
        return "\n".join(filter(None, ["Every arm is finished and saved; there is nothing to continue.", warn]))
    left = math.floor(max(a.max_usd - progress["spent"], 0) * 1e4) / 1e4        # never round the limit up
    args = ["py experiments/pilot_openrouter.py", "--tasks", a.tasks, "--seeds", *seeds, "--conditions", *a.conditions]
    if todo != a.conditions:
        args += ["--first-conditions", *todo]
    if a.model != MODEL:
        args += ["--model", a.model]
    lines = [f"Spent so far: ${progress['spent']:.4f}. Finished arms are saved."]
    if warn:
        lines.append(warn)
    if left > 0:
        lines.append("To continue without paying for them again:")
        args += ["--max-usd", f"{left:.4f}"]
    else:
        lines.append(f"The ${a.max_usd:.2f} limit is used up. To continue, choose a new limit for the rest:")
        args += ["--max-usd", "AMOUNT"]
    return "\n".join(lines + ["  " + " ".join(map(str, args)), "Keep and send the files of both runs."])


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tasks", type=int, default=1, choices=range(1, 21), metavar="1..20")
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--max-usd", type=float, default=0.5, help="stop when this much has been spent")
    ap.add_argument("--seeds", type=int, nargs="+", default=[DEV_SEED], help="dev streams, 1000-1999")
    ap.add_argument("--conditions", nargs="+", default=list(CONDITIONS), choices=list(LABELS), help="arms to run")
    ap.add_argument("--first-conditions", nargs="+", choices=list(LABELS),
                    help="arms for the first stream only (used to continue a stopped run)")
    a = ap.parse_args(argv)
    for arms in (a.conditions, a.first_conditions or []):
        if len(set(arms)) != len(arms):
            ap.error("--conditions and --first-conditions take each arm once")
    if len(set(a.seeds)) != len(a.seeds) or any(s not in SEED_RANGES[("rq1", "dev")] for s in a.seeds):
        ap.error("--seeds takes different development seeds from 1000 to 1999")
    if not (math.isfinite(a.max_usd) and a.max_usd > 0):          # nan would switch the limit off
        ap.error("--max-usd takes a positive amount")
    key = load_key(ROOT / ".env")

    def factory(spent):
        return OpenRouterBackend(a.model, key, max_usd=a.max_usd - spent)

    reports, spent, n_unpriced = [], 0.0, 0
    for i, seed in enumerate(a.seeds):
        print(f"Running development stream {seed} ...", flush=True)
        arms = a.first_conditions if i == 0 and a.first_conditions else a.conditions
        progress = {"spent": spent, "done": [], "unknown_cost": False, "unpriced": n_unpriced}
        try:
            report = run(factory, a.tasks, ROOT / "results" / "pilot_api", a.model, seed, spent, tuple(arms), progress)
        except BaseException:
            print(resume_hint(a, len(reports), progress))
            raise
        spent, n_unpriced = report["total_spent_usd"], progress["unpriced"]
        reports.append(report)
    failed = sum(len(d["failed_attempts"]) for r in reports for d in r["conditions"].values())
    for cond, summary in (combine(reports) if len(reports) > 1 else
                          {c: d["summary"] for c, d in reports[0]["conditions"].items()}).items():
        print(f"\n{LABELS[cond]}")
        for k, v in summary.items():
            print(f"  {k}: {v}")
    print(f"\nTotal spent: ${spent:.4f}. Failed attempts: {failed}. Compare with the Activity page on openrouter.ai.")
    if a.tasks * len(a.seeds) < 20:
        print("The per-arm estimate from fewer than 20 tasks is very rough (the memory is still almost empty).")
    print("Saved:", *[r["path"] for r in reports], sep="\n  ")
    print("Send me " + ("that file." if len(reports) == 1 else "those files."))

if __name__ == "__main__":
    main()
