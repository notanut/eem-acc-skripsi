"""The main DeepSeek experiment (docs/api_main_experiment_plan.md). Streams, arms, limits: configs/api_main_test.json.

    .venv\\Scripts\\python experiments/run_api_main.py streams                 # free: check the streams without a model
    .venv\\Scripts\\python experiments/run_api_main.py start rehearsal         # paid
    .venv\\Scripts\\python experiments/run_api_main.py start test              # free: writes a record to push; also: longer
    .venv\\Scripts\\python experiments/run_api_main.py continue test           # paid
    .venv\\Scripts\\python experiments/run_api_main.py raise test              # once, to the plan's higher limit
    .venv\\Scripts\\python experiments/run_api_main.py status                  # free
    .venv\\Scripts\\python experiments/run_api_main.py close test --follow-up yes [--provider-gone "what happened"]
    .venv\\Scripts\\python experiments/run_api_main.py void test --reason "the code error"

Results: results/api_main/<phase>/<run id>/. Scores are never printed; see experiments/analyze_api_main.py.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "experiments")]

from run_api import load_text                                                             # noqa: E402
from eem_acc.stage3.agent.backend import BagOfWordsEmbedder, Gen, StubTokenizer          # noqa: E402
from eem_acc.stage3.agent.loop import run_rq1_unit                                        # noqa: E402
from eem_acc.stage3.apisuite.streams import sample_stream                                 # noqa: E402
from eem_acc.stage3.llm.api_main import CONFIG, EVIDENCE, KINDS, PUBLIC, MainRun, all_runs   # noqa: E402
from eem_acc.stage3.llm.api_runner import PriceChanged, RunError, read_json               # noqa: E402
from eem_acc.stage3.llm.api_text import SetupError                                        # noqa: E402
from eem_acc.stage3.llm.openrouter_backend import ApiError, BudgetExceeded, load_key      # noqa: E402

RUNS = ROOT / "results" / "api_main"


class FinishAtOnce:
    """Stands in for the model: ends every task in its first step."""
    id = "finish-at-once"

    def generate(self, messages, kind, grammar, max_tokens):
        return Gen('{"thought": "", "action": "finish", "args": {"summary": ""}}', 1, 1, "stop", grammar)


def check_streams(config: dict) -> list[str]:
    """No model: each stream is the one written in the config, and every arm gets the same tasks."""
    problems = []
    for kind, plan in config["runs"].items():
        for seed in plan["seeds"]:
            stream = sample_stream(seed, plan["split"])
            want = config["stream_sha256"].get(str(seed))
            if stream["sha256"] != want:
                problems.append(f"{seed}: sha256 {stream['sha256']}, expected {want}")
            if len(stream["tasks"]) != plan["n_tasks"]:
                problems.append(f"{seed}: {len(stream['tasks'])} tasks")
            seen = set()
            for cond in plan["conditions"]:
                res = run_rq1_unit(stream, cond, FinishAtOnce(), BagOfWordsEmbedder(), StubTokenizer())
                seen.add((res["stamp"]["spec_sha256"], tuple((t["task"], t["template"], t["max_steps"],
                                                              tuple(t["exposures_planned"])) for t in res["tasks"])))
            if len(seen) != 1 or sample_stream(seed, plan["split"]) != stream:
                problems.append(f"{seed}: the arms do not see the same tasks")
    return problems


def current(kind: str) -> Path:
    runs = [f for f in all_runs(RUNS, kind) if not (f / "void.json").exists()]
    if not runs:
        raise RunError(f"there is no {kind} run")
    return runs[-1]


def show(s: dict) -> None:
    print(f"{s['kind']} {s['run_id']} ({s['state']}): {s['streams_finished']} of {s['streams']} streams finished, "
          f"{s['units_to_do']} units to do, {s['units_given_up']} given up; counted ${s['counted_usd']:.4f} of "
          f"${s['max_usd']:.2f} (finished streams and earlier runs)")
    if s["state"] == "open" and s["close_reason"]:
        print(f"  {s['close_reason']}; next: .venv\\Scripts\\python experiments/run_api_main.py close {s['kind']}"
              + ("   (or `raise` it, if the plan allows: closing inside a stream costs the tests most of their power)" if "spend limit" in s["close_reason"] else ""))
    elif s["state"] == "open":
        print(f"  next: .venv\\Scripts\\python experiments/run_api_main.py "
              f"continue {s['kind']}   (paid)")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="what", required=True)
    sub.add_parser("streams")
    sub.add_parser("status")
    for what in ("start", "continue", "raise", "close", "void"):
        p = sub.add_parser(what)
        p.add_argument("kind", choices=KINDS)
        if what == "close":
            p.add_argument("--provider-gone", metavar="WHAT_HAPPENED")
            p.add_argument("--follow-up", choices=("yes", "no"), help="only for the test, and needed there")
        if what == "void":
            p.add_argument("--reason", required=True)
    a = ap.parse_args(argv)
    run = None
    try:
        if a.what == "streams":
            problems = check_streams(read_json(ROOT / CONFIG))
            print("\n".join(problems) or "All streams are as written in the config, and every arm sees the same tasks.")
            return bool(problems)
        if a.what == "status":
            for folder in [f for k in KINDS for f in all_runs(RUNS, k)]:
                try:
                    show(MainRun(folder, ROOT, None, None).status())
                except (RunError, OSError) as e:
                    print(f"{folder.name}: {e}")
            return 0
        if a.what in ("raise", "close", "void"):
            other = MainRun(current(a.kind), ROOT, None, None)
            if a.what == "raise":
                print(f"The limit is now ${other.raise_limit():.2f}.")
            elif a.what == "close":
                listed = other.close(a.provider_gone, None if a.follow_up is None else a.follow_up == "yes")
                print(f"Closed. Commit and push {listed.relative_to(ROOT).as_posix()} before the analysis.")
            else:
                listed = other.void(a.reason)
                if listed:
                    print(f"Commit and push {listed.relative_to(ROOT).as_posix()}.")
                print("The run is void. Its files stay, and its cost still counts towards the limit.")
            return 0
        settings = read_json(ROOT / "configs" / "api_run.json")
        folder = current(a.kind) if a.what == "continue" else None
        if a.what == "start" and a.kind in PUBLIC:
            MainRun.start(a.kind, RUNS, ROOT, *load_text(settings, False), settings)
            print(f"Ready; nothing was sent. Commit and push the new file in {EVIDENCE}/, then (paid): "
                  f".venv\\Scripts\\python experiments/run_api_main.py continue {a.kind}")
            return 0
        key = load_key(ROOT / ".env")
        tok, emb = load_text(settings, False)
        run = MainRun(folder, ROOT, tok, emb) if folder else MainRun.start(a.kind, RUNS, ROOT, tok, emb, settings)
        show(run.work(key))
        return 0
    except (Exception, KeyboardInterrupt) as e:            # an unexpected error must not hide how the run stands
        known = isinstance(e, (RunError, SetupError, ApiError, BudgetExceeded, PriceChanged, OSError)) and str(e)
        print(f"Stopped: {e if known else type(e).__name__}", file=sys.stderr)
        if run is not None:
            try:
                show(run.status())
            except (RunError, OSError):
                pass
        return 1


if __name__ == "__main__":
    sys.exit(main())
