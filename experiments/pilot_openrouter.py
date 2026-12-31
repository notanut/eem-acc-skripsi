"""Cost pilot: run N tasks of a DEV stream with an API model and report what they really cost.

    python experiments/pilot_openrouter.py              # 1 task, without memory (C0) and with EEM (C2)
    python experiments/pilot_openrouter.py --tasks 20   # one full dev stream: a much better estimate
    python experiments/pilot_openrouter.py --tasks 20 --seeds 1002 1003 1004 1005 1006    # several dev streams

Not an experiment result: it uses the dev split only, a word-count tokenizer for the context limit and a
bag-of-words embedder for note retrieval (the study uses MiniLM).

Documentation arms of the follow-ups (no memory): --conditions DR DRC
    DR  = the current documentation is appended to the reply of a failed call, for free
    DRC = after a failed call the agent is made to read the documentation, which costs a step and an API call
"""
from __future__ import annotations

import argparse
import json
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


def summarise(calls: list[dict], tasks: list[dict]) -> dict:
    n = len(tasks)
    costs = [c["cost"] for c in calls]
    cost = None if any(c is None for c in costs) else sum(costs)
    return {"tasks": n, "successes": sum(t["success"] for t in tasks), "llm_calls": len(calls),
            "steps": sum(t.get("steps", 0) for t in tasks), "api_calls": sum(t.get("api_calls", 0) for t in tasks),
            "tokens_in": sum(c["n_in"] for c in calls), "tokens_out": sum(c["n_out"] for c in calls),
            "reasoning_tokens": sum(c["reasoning_tokens"] for c in calls),
            "cached_tokens": sum(c.get("cached_tokens", 0) for c in calls),
            "format_errors": sum(t["format_errors"] for t in tasks), "fallbacks": sum(t["fallbacks"] for t in tasks),
            "empty_replies": sum(c["empty"] for c in calls), "seconds": round(sum(c["seconds"] for c in calls), 1),
            "providers": sorted({str(c["provider"]) for c in calls}), "cost_usd": cost,
            "cost_per_task_usd": None if cost is None else cost / n,
            "estimate_per_arm_usd": None if cost is None else cost / n * TASKS_PER_ARM}


def run(backend_factory, n_tasks: int, out_dir: Path, model: str, seed: int = DEV_SEED,
        spent_before: float = 0.0, conditions: tuple = CONDITIONS) -> dict:
    spec = sample_stream(seed, "dev")                        # refuses any seed outside the dev range
    cfg = LoopConfig(k=5, k_s=3, theta_link=0.65)            # the frozen values of the main study
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    path = out_dir / f"pilot-{stamp}-s{seed}.json"
    report = {"model": model, "dev_seed": seed, "n_tasks": n_tasks, "code_commit": commit(),
              "embedder": "bag-of-words (pilot only)", "tokenizer": "word count (pilot only)", "conditions": {}}
    spent = spent_before
    for cond in conditions:
        backend = backend_factory(spent)
        try:
            res = run_rq1_unit(spec, cond, backend, BagOfWordsEmbedder(), StubTokenizer(), cfg, n_tasks=n_tasks)
        except BaseException as e:                          # keep what was already paid for
            report["stopped"] = {"condition": cond, "error": f"{type(e).__name__}: {e}"[:400],
                                 "calls": backend.calls, "failed_attempts": backend.failures,
                                 "total_spent_usd": spent + backend.spent}      # includes earlier streams
            path.write_text(json.dumps(report, indent=1), encoding="utf-8")
            print(f"Stopped in {cond} after spending ${spent + backend.spent:.4f}. Saved: {path}")
            raise
        spent += backend.spent
        report["conditions"][cond] = {"summary": summarise(backend.calls, res["tasks"]), "calls": backend.calls,
                                      "tasks": res["tasks"], "trajectories": res["trajectories"],
                                      "failed_attempts": backend.failures, "spent_usd": backend.spent,
                                      "steps": res.get("steps", []), "stamp": res.get("stamp")}
        report["total_spent_usd"] = spent                        # includes earlier streams
        path.write_text(json.dumps(report, indent=1), encoding="utf-8")
        if backend.unknown_cost:                                 # the next backend would not know about it
            raise BudgetExceeded(f"a reply came without a cost; stopped. Saved: {path}")
    report["path"] = str(path)
    return report


def combine(reports: list[dict]) -> dict:
    """Totals per condition over several streams."""
    out = {}
    for cond in reports[0]["conditions"]:
        rows = [r["conditions"][cond]["summary"] for r in reports]
        n = sum(r["tasks"] for r in rows)
        total = {k: sum(r[k] for r in rows) for k in
                 ("successes", "llm_calls", "steps", "api_calls", "tokens_in", "tokens_out", "format_errors", "fallbacks", "empty_replies")}
        costs = [r["cost_usd"] for r in rows]
        cost = None if any(c is None for c in costs) else sum(costs)
        out[cond] = {"tasks": n, **total, "successes_per_stream": [r["successes"] for r in rows],
                     "calls_per_stream": [r["llm_calls"] for r in rows], "cost_usd": cost,
                     "estimate_per_arm_usd": None if cost is None else cost / n * TASKS_PER_ARM}
    return out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tasks", type=int, default=1, choices=range(1, 21), metavar="1..20")
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--max-usd", type=float, default=0.5, help="stop when this much has been spent")
    ap.add_argument("--seeds", type=int, nargs="+", default=[DEV_SEED], help="dev streams, 1000-1999")
    ap.add_argument("--conditions", nargs="+", default=list(CONDITIONS), choices=list(LABELS), help="arms to run")
    a = ap.parse_args(argv)
    if len(set(a.conditions)) != len(a.conditions):
        ap.error("--conditions takes each arm once")
    if len(set(a.seeds)) != len(a.seeds) or any(s not in SEED_RANGES[("rq1", "dev")] for s in a.seeds):
        ap.error("--seeds takes different development seeds from 1000 to 1999")
    key = load_key(ROOT / ".env")

    def factory(spent):
        return OpenRouterBackend(a.model, key, max_usd=a.max_usd - spent)

    reports, spent = [], 0.0
    for seed in a.seeds:
        print(f"Running development stream {seed} ...", flush=True)
        try:
            report = run(factory, a.tasks, ROOT / "results" / "pilot_api", a.model, seed, spent, tuple(a.conditions))
        except BaseException:
            left = " ".join(str(s) for s in a.seeds[len(reports):])
            print(f"Finished streams are saved. To continue without paying for them again: --seeds {left} "
                  f"--conditions {' '.join(a.conditions)} --tasks {a.tasks} --model {a.model} "
                  f"--max-usd {max(a.max_usd - spent, 0):.2f}")
            raise
        spent = report["total_spent_usd"]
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
