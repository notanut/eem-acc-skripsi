"""Cost pilot: run N tasks of a DEV stream with an API model and report what they really cost.

    python experiments/pilot_openrouter.py              # 1 task, without memory (C0) and with EEM (C2)
    python experiments/pilot_openrouter.py --tasks 20   # one full dev stream: a much better estimate

Not an experiment result: it uses the dev split only, a word-count tokenizer for the context limit and a
bag-of-words embedder for note retrieval (the study uses MiniLM).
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
from eem_acc.stage3.apisuite.streams import sample_stream                       # noqa: E402
from eem_acc.stage3.llm.openrouter_backend import OpenRouterBackend, load_key   # noqa: E402

MODEL = "deepseek/deepseek-v4.1-flash-1214"
DEV_SEED = 1000
CONDITIONS = ("C0", "C2")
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
            "tokens_in": sum(c["n_in"] for c in calls), "tokens_out": sum(c["n_out"] for c in calls),
            "reasoning_tokens": sum(c["reasoning_tokens"] for c in calls),
            "cached_tokens": sum(c.get("cached_tokens", 0) for c in calls),
            "format_errors": sum(t["format_errors"] for t in tasks), "fallbacks": sum(t["fallbacks"] for t in tasks),
            "empty_replies": sum(c["empty"] for c in calls), "seconds": round(sum(c["seconds"] for c in calls), 1),
            "providers": sorted({str(c["provider"]) for c in calls}), "cost_usd": cost,
            "cost_per_task_usd": None if cost is None else cost / n,
            "estimate_per_arm_usd": None if cost is None else cost / n * TASKS_PER_ARM}


def run(backend_factory, n_tasks: int, out_dir: Path, model: str) -> dict:
    spec = sample_stream(DEV_SEED, "dev")
    cfg = LoopConfig(k=5, k_s=3, theta_link=0.65)            # the frozen values of the main study
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    path = out_dir / f"pilot-{stamp}.json"
    report = {"model": model, "dev_seed": DEV_SEED, "n_tasks": n_tasks, "code_commit": commit(),
              "embedder": "bag-of-words (pilot only)", "tokenizer": "word count (pilot only)", "conditions": {}}
    spent = 0.0
    for cond in CONDITIONS:
        backend = backend_factory(spent)
        try:
            res = run_rq1_unit(spec, cond, backend, BagOfWordsEmbedder(), StubTokenizer(), cfg, n_tasks=n_tasks)
        except BaseException as e:                          # keep what was already paid for
            report["stopped"] = {"condition": cond, "error": f"{type(e).__name__}: {e}"[:400],
                                 "calls": backend.calls, "failed_attempts": backend.failures,
                                 "total_spent_usd": spent + backend.spent}
            path.write_text(json.dumps(report, indent=1), encoding="utf-8")
            print(f"Stopped in {cond} after spending ${spent + backend.spent:.4f}. Saved: {path}")
            raise
        spent += backend.spent
        report["conditions"][cond] = {"summary": summarise(backend.calls, res["tasks"]), "calls": backend.calls,
                                      "tasks": res["tasks"], "trajectories": res["trajectories"],
                                      "failed_attempts": backend.failures, "spent_usd": backend.spent}
        path.write_text(json.dumps(report, indent=1), encoding="utf-8")
    report["path"] = str(path)
    return report


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tasks", type=int, default=1, choices=range(1, 21), metavar="1..20")
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--max-usd", type=float, default=0.5, help="stop when this much has been spent")
    a = ap.parse_args(argv)
    key = load_key(ROOT / ".env")

    def factory(spent):
        return OpenRouterBackend(a.model, key, max_usd=a.max_usd - spent)

    report = run(factory, a.tasks, ROOT / "results" / "pilot_api", a.model)
    for cond, data in report["conditions"].items():
        print(f"\n{'without memory (C0)' if cond == 'C0' else 'with EEM (C2)'}")
        for k, v in data["summary"].items():
            print(f"  {k}: {v}")
    failed = sum(len(d["failed_attempts"]) for d in report["conditions"].values())
    print(f"\nFailed attempts: {failed}. Compare the total with the Activity page on openrouter.ai.")
    if a.tasks < 20:
        print("The per-arm estimate from fewer than 20 tasks is very rough (the memory is still almost empty).")
    print(f"Saved: {report['path']}\nSend me that file.")


if __name__ == "__main__":
    main()
