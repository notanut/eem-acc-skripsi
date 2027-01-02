"""Development runs with the API model: one pinned provider, real tokenizer and embedder, safe to stop and continue.

    .venv\\Scripts\\python experiments/run_api.py setup                       # once: download the tokenizer and MiniLM (free)
    .venv\\Scripts\\python experiments/run_api.py new --seeds 1011 --conditions C0 C2 --max-usd 0.10     # paid
    .venv\\Scripts\\python experiments/run_api.py continue RUN_ID             # paid; --max-usd changes the whole run's limit
    .venv\\Scripts\\python experiments/run_api.py status [RUN_ID]             # free

Results: results/api_runs/<run id>/. Task scores are never printed. Test streams are refused.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eem_acc.stage3.llm.api_runner import CONDITIONS, PriceChanged, Run, RunError, read_json   # noqa: E402
from eem_acc.stage3.llm.api_text import (DeepSeekTokenizer, SetupError, ensure_files, load_embedder)   # noqa: E402
from eem_acc.stage3.llm.openrouter_backend import ApiError, BudgetExceeded, load_key      # noqa: E402

RUNS, MODELS = ROOT / "results" / "api_runs", ROOT / "checkpoints" / "api_models"         # both ignored by Git


def load_text(settings: dict, allow_download: bool):
    t, e = settings["tokenizer"], settings["embedder"]
    tok_dir, emb_dir = (ensure_files(x, MODELS, allow_download=allow_download) for x in (t, e))
    try:
        return DeepSeekTokenizer(tok_dir, t["revision"]), load_embedder(emb_dir, e["revision"])
    except ImportError as err:
        raise SetupError(f"{err.name} is not installed in this Python; use .venv\\Scripts\\python "
                         "(installation: docs/api_runs.md)") from None


def find_run(run_id: str) -> Path:
    if run_id not in [p.parent.name for p in RUNS.glob("*/run.json")]:
        raise RunError(f"there is no run {run_id} in {RUNS}")
    return RUNS / run_id


def show(s: dict) -> None:
    print(f"{s['run_id']}: {s['complete']} of {s['units']} units complete; counted ${s['counted_usd']:.4f} of "
          f"${s['max_usd']:.2f}" + (f" ({s['calls_of_unknown_cost']} calls at their upper bound, because their cost is "
                                    "unknown)" if s["calls_of_unknown_cost"] else ""))
    if s["given_up"]:
        print("  given up after too many attempts:", ", ".join(s["given_up"]))
    if s["closed"]:
        print("  closed, because a call cost more than expected: correct configs/api_run.json and start a new run")
    elif s["to_do"]:
        print(f"  not finished: {len(s['to_do'])}. Continue (paid): "
              f".venv\\Scripts\\python experiments/run_api.py continue {s['run_id']}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="what", required=True)
    sub.add_parser("setup")
    n = sub.add_parser("new")
    n.add_argument("--seeds", type=int, nargs="+", required=True, help="development streams, 1000-1999")
    n.add_argument("--conditions", nargs="+", required=True, choices=CONDITIONS)
    n.add_argument("--tasks", type=int, default=20)
    n.add_argument("--max-usd", type=float, required=True)
    c = sub.add_parser("continue")
    c.add_argument("run_id")
    c.add_argument("--max-usd", type=float, help="new limit for the whole run, including what is already spent")
    s = sub.add_parser("status")
    s.add_argument("run_id", nargs="?")
    a = ap.parse_args(argv)
    settings = read_json(ROOT / "configs" / "api_run.json")
    run = None
    try:
        if a.what == "setup":
            tok, emb = load_text(settings, True)
            print("Ready:", tok.id, "and", emb.id)
            return 0
        if a.what == "status":
            for folder in ([find_run(a.run_id)] if a.run_id else sorted(p.parent for p in RUNS.glob("*/run.json"))):
                try:
                    show(Run(folder, ROOT, None, None).status())
                except (RunError, OSError) as e:           # one bad run does not hide the others
                    print(f"{folder.name}: {e}")
            return 0
        folder = find_run(a.run_id) if a.what == "continue" else None
        key = load_key(ROOT / ".env")
        tok, emb = load_text(settings, False)
        if folder is None:
            run = Run.create(RUNS, ROOT, tok, emb, seeds=a.seeds, conditions=a.conditions, n_tasks=a.tasks,
                             max_usd=a.max_usd, settings=settings, command=" ".join(argv or sys.argv[1:]))
            print("Run", run.spec["run_id"])
        else:
            run = Run(folder, ROOT, tok, emb)
        show(run.work(key, a.max_usd if folder else None))
        return 0
    except (RunError, SetupError, ApiError, BudgetExceeded, PriceChanged, OSError, KeyboardInterrupt) as e:
        print(f"Stopped: {e or type(e).__name__}", file=sys.stderr)
        if run is not None:
            try:
                show(run.status())
            except (RunError, OSError):                               # a damaged unit file, already named above
                pass
        return 1


if __name__ == "__main__":
    sys.exit(main())
