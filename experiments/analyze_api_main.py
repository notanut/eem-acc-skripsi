"""Analysis of the main DeepSeek experiment, as fixed in docs/api_main_experiment_plan.md, section 5.

    .venv\\Scripts\\python experiments/analyze_api_main.py check rehearsal     # every step, but no score is shown or saved
    .venv\\Scripts\\python experiments/analyze_api_main.py run test            # also: longer

`run` needs a closed run whose list of file hashes is on GitHub, and writes results/api_main/<phase>/<run id>/analysis/001/;
a later analysis gets the next number and never replaces an earlier one.
Unit of analysis: the stream. Nothing here can be chosen on the command line.
"""
from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import sys
from itertools import combinations
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "experiments")]

from analyze_rq1_followup import holm, repeat_failures                                    # noqa: E402
from eem_acc.stage3.agent.loop import LoopConfig                                          # noqa: E402
from eem_acc.stage3.analysis.data import UnitData                                         # noqa: E402
from eem_acc.stage3.analysis.stats import mdd, sign_flip_one_sided, t_ci, untied          # noqa: E402
from eem_acc.stage3.apisuite import min_calls                                             # noqa: E402
from eem_acc.stage3.apisuite.streams import sample_stream                                 # noqa: E402
from eem_acc.stage3.llm.api_main import (ANALYSIS, CONFIG, EVIDENCE, KINDS, all_runs, check_no_record_deleted, check_runs_present, fetch, file_hashes,   # noqa: E402
                                         on_github, record_names, recorded_hashes)
from eem_acc.stage3.llm.api_runner import (Ledger, RunError, _git, check_same_code, read_json, read_jsonl,   # noqa: E402
                                           write_json)

ALPHA, MIN_STREAMS = 0.025, 10
H1, SECONDARY = ("C2", "C0"), {"S1": ("C2", "C1"), "S2": ("C2", "DRC")}
RUN_KEYS = ("split", "seeds", "conditions", "n_tasks", "steps_extra", "max_usd")


# ------------------------------------------------------------------------------------------------------ files and checks
def need(ok: bool, what: str) -> None:
    if not ok:
        raise RunError("check failed: " + what)


def check_published(folder: Path, root: Path) -> None:
    closed = folder / "closed.json"
    need(closed.exists() and not (folder / "void.json").exists(), "the run is closed and not void")
    record = read_json(closed)
    need(record["files"] == file_hashes(folder), "the files are the ones listed when the run was closed")
    fetch(root)
    check_no_record_deleted(root)
    name = f"{record['kind']}_{folder.name}"
    listed, start = on_github(root, f"{name}_files.json"), on_github(root, f"{name}_start.json")
    need(listed is not None, f"the list of file hashes, {EVIDENCE}/{name}_files.json, is on GitHub; commit and push it first")
    need(listed == record, "the list on GitHub equals the run's own list")
    need(start is not None and start["run_sha256"] == record["files"]["run.json"], "the start of this run is on GitHub")


def voided(root: Path, runs_dir: Path, kind: str) -> list[dict]:
    """Earlier runs that do not count. The public record must be the one that was written when the run was made void."""
    out = []
    for run_id in record_names(root, kind, "void"):
        v = on_github(root, f"{kind}_{run_id}_void.json")
        need(v is not None, f"the record of the voided run {run_id} is on GitHub; commit and push it first")
        own = Path(runs_dir) / kind / run_id / "void.json"
        need(own.exists() and v == read_json(own), f"the record of the voided run {run_id} on GitHub equals the run's own")
        out.append({k: v[k] for k in ("run_id", "voided", "reason", "code_commit", "was_closed", "counted_usd", "units_complete")})
    return out


def check_follow_up(folder: Path, root: Path, runs_dir: Path, why_not: str | None) -> str:
    """The test is analysed only after the decision on the follow-up and, if the answer was yes, after its end: nothing about
    the follow-up can depend on the scores of the test."""
    decision = read_json(folder / "closed.json").get("follow_up")
    need(isinstance(decision, bool), "the decision on the follow-up was recorded when the test was closed")
    if not decision:
        return "decided against before the analysis"
    check_runs_present(runs_dir, root, "longer")           # else one that was run could be reported as not run
    own = [f for f in all_runs(runs_dir, "longer") if read_json(f / "run.json")["test_run"] == folder.name]   # not of a voided test
    earlier = ""
    for f in [f for f in own if (f / "void.json").exists()]:
        v = read_json(f / "void.json")
        need(on_github(root, f"longer_{f.name}_void.json") == v,
             f"the record of the voided follow-up {f.name} is on GitHub; commit and push it first")
        earlier += f"; voided before: {f.name} ({v['units_complete']} units, {v['reason']})"
    begun = [f for f in own if not (f / "void.json").exists() and read_jsonl(f / "ledger.jsonl")]
    if begun and (begun[-1] / "closed.json").exists():
        check_published(begun[-1], root)
        return f"run {begun[-1].name}{earlier}"
    if not (why_not and why_not.strip()):
        raise RunError("the decision was to run the follow-up, and nothing can change it after this analysis. Run and close it "
                       "first, or give the reason with --without-follow-up; the report then shows it")
    return (f"begun, but not finished (run {begun[-1].name}): " if begun else "planned, but not run: ") + why_not + earlier


def started_streams(ledger: Path) -> set[int]:
    """A request was sent, not only planned."""
    return {int(r["unit"].split("-")[0]) for r in read_jsonl(ledger) if r["event"] == "start"}


def missing_units(spec: dict, have: set, started: set, attempts: list[dict], logged: dict) -> list[str]:
    """Every planned unit without a result, and why."""
    out = []
    for seed in spec["seeds"]:
        if seed not in started:
            out.append(f"stream {seed}: never started")
            continue
        for cond in spec["conditions"]:
            name = f"{seed}-{cond}"
            if (seed, cond) in have:
                continue
            tries = [r for r in attempts if r["event"] == "start" and r["unit"] == name]
            ends = [r for r in attempts if r["event"] == "end" and r["unit"] == name]
            last = f"{ends[-1]['result']}: {str(ends[-1]['error'])[:120]}" if ends else "the program stopped"
            out.append(f"{name}: " + ("finished, but its file is missing" if name in logged else "never attempted" if not tries else
                                      f"not finished after {len(tries)} attempt{'s' * (len(tries) > 1)}; the last one ended with {last}"))
    return out


def load(folder: Path, root: Path, published: bool) -> dict:
    """The run's complete units after every check of the plan, section 6.2. Raises at the first failure."""
    if published:
        check_published(folder, root)
    spec, config, settings = read_json(folder / "run.json"), read_json(root / CONFIG), read_json(root / "configs/api_run.json")
    plan = config["runs"][spec["kind"]]
    changed = check_same_code(root, spec["code_commit"], (ANALYSIS,))
    for k in RUN_KEYS:
        need(spec[k] == plan[k], f"{k} is as in the plan")
    for k in ("model", "provider", "prices", "loop"):
        need(spec[k] == settings[k], f"{k} is as in the settings")
    need(spec["max_reruns"] == config["rules"]["max_reruns"], "the number of restarts is as in the plan")
    params, logged = dataclasses.asdict(LoopConfig(**spec["loop"])), recorded_hashes(folder / "attempts.jsonl")
    units, unlocated = {}, []
    ledger = Ledger(folder / "ledger.jsonl", 0)
    sent = [r for r in read_jsonl(folder / "ledger.jsonl") if r["event"] == "start"]
    for seed in spec["seeds"]:
        stream = sample_stream(seed, spec["split"])
        need(stream["sha256"] == config["stream_sha256"][str(seed)], f"stream {seed} is the frozen one")
        limits = [min_calls(t) + 1 + spec["steps_extra"] for t in stream["tasks"]]
        for cond in spec["conditions"]:
            path = folder / "units" / f"{seed}-{cond}.json"
            if not path.exists():
                continue
            u, name = read_json(path), path.stem
            need(logged.get(name) == hashlib.sha256(path.read_bytes()).hexdigest(), f"{name}: the file is as it was when the unit finished")
            st = u["stamp"]
            need((u["run_id"], u["seed"], u["condition"], st["condition"]) == (spec["run_id"], seed, cond, cond), f"{name}: identity")
            need(st["code_commit"] == spec["code_commit"] and st["spec_sha256"] == stream["sha256"], f"{name}: code and stream")
            need(all(params[k] == v for k, v in st["params"].items()) and spec["loop"].keys() <= st["params"].keys(), f"{name}: parameters")
            need(st["backend"] == f"openrouter:{spec['model']}@{spec['provider']['tag']}"
                 and (st["tokenizer"], st["embedder"]) == (spec["environment"]["tokenizer"], spec["environment"]["embedder"]),
                 f"{name}: backend, tokenizer, embedder")
            need([t["task"] for t in u["tasks"]] == list(range(spec["n_tasks"]))
                 and [t["max_steps"] for t in u["tasks"]] == limits[:spec["n_tasks"]], f"{name}: tasks and step limits")
            need(bool(u["calls"]) and all((c["provider"], c["model"]) == (spec["provider"]["name"], spec["model"])
                                          for c in u["calls"]), f"{name}: provider and model of every call")
            if not u["calls_located"]:
                unlocated.append(name)
            own = [r["id"] for r in sent if r["unit"] == name]
            last = {r["id"] for r in sent if r["unit"] == name and r["attempt"] == u["attempt"]}
            units[seed, cond] = {**measure(u, stream), "cost": sum(ledger.charged[i] for i in last),
                                 "cost_of_lost_attempts": sum(ledger.charged[i] for i in own if i not in last),
                                 "calls_of_unknown_cost": sum(i in ledger.unknown for i in own)}
    started = started_streams(folder / "ledger.jsonl")
    need({s for s, _ in units} <= started, "every finished unit has requests in the ledger")
    return {"spec": spec, "units": units, "started": sorted(started), "analysis_commit": _git(root, "rev-parse", "HEAD"),
            "analysis_changed": bool(changed),
            "missing": missing_units(spec, set(units), started, read_jsonl(folder / "attempts.jsonl"), logged), "counted_usd": ledger.total, "calls_not_located": unlocated}


# ------------------------------------------------------------------------------------------------------------- measures
def exposure_group(task: dict, before: set) -> str:
    """From the plan of the stream, not from what the agent did, so that it is the same in every arm."""
    ops = set(task["exposures_planned"])
    return "none" if not ops else "repeated" if ops <= before else "new" if not ops & before else "mixed"


def measure(u: dict, stream: dict) -> dict:
    tasks = [{**t, "pos": t["task"]} for t in u["tasks"]]
    data = UnitData("rq1", "rq1", u["seed"], u["condition"], None, "", tasks, n_tasks=len(tasks), spec=stream)
    failed, repeats = repeat_failures(data)
    planned, rows = set(), []
    for t in tasks:
        rows.append({"ok": bool(t["success"]), "steps": t["steps"], "extra": t["steps"] - min_calls(stream["tasks"][t["pos"]]) - 1,
                     "group": exposure_group(t, planned), "changed": len(t["exposures_planned"]), "reason": t["reason"]})
        planned |= set(t["exposures_planned"])
    return {"solved": sum(r["ok"] for r in rows), "rows": rows, "repeat_failed": failed, "repeat_n": repeats,
            "planned_n": sum(len(t["exposures_planned"]) for t in tasks),
            "planned_not_called": sum(op not in t["first_call"] for t in tasks for op in t["exposures_planned"]), "steps": sum(r["steps"] for r in rows), "api_calls": sum(t["api_calls"] for t in tasks),
            "llm_calls": len(u["calls"]), "tok_in": sum(c["n_in"] for c in u["calls"]), "tok_out": sum(c["n_out"] for c in u["calls"]),
            "cached": sum(c["cached_tokens"] or 0 for c in u["calls"]),
            "lookups": sum(s.get("action") == "get_api_docs" for s in u["steps"]), "attempt": u["attempt"],
            "notes_made": sum(e["event"] == "create" for e in u["note_events"]),
            "steps_with_memory_shown": sum(bool(s.get("retrieved")) for s in u["steps"]),
            "context_limit": sum(r["reason"] == "context_overflow" for r in rows),
            "reflections_skipped": sum(bool(s.get("reflection_skipped")) for s in u["steps"])}


# ---------------------------------------------------------------------------------------------------------------- tests
def one_test(solved: dict, started: list[int], a: str, b: str, n_tasks: int) -> dict:
    """H1 form: a solves more tasks than b. p is the larger of the complete streams' p and the worst case's p."""
    both = [s for s in started if (s, a) in solved and (s, b) in solved]
    d = [solved[s, a] - solved[s, b] for s in both]
    worst = [solved.get((s, a), 0) - solved.get((s, b), n_tasks) for s in started]
    out = {"claim": f"{a} > {b}", "streams": len(both), "started": len(started), "untied": untied(d), "differences": d}
    if len(both) < MIN_STREAMS:
        return {**out, "p_complete": None, "p_worst_case": None, "p": None}
    p, pw = sign_flip_one_sided(d), sign_flip_one_sided(worst)
    return {**out, "p_complete": p, "p_worst_case": pw, "p": max(p, pw), "smallest_detectable": mdd(d, ALPHA)}


def tests(solved: dict, started: list[int], n_tasks: int) -> dict:
    h1 = one_test(solved, started, *H1, n_tasks)
    h1["supported"] = h1["p"] is not None and h1["p"] <= ALPHA
    sec = {k: one_test(solved, started, *v, n_tasks) for k, v in SECONDARY.items()}
    adjusted = holm({k: 1.0 if v["p"] is None else v["p"] for k, v in sec.items()})
    for k, v in sec.items():
        v["p_holm"] = adjusted[k] if h1["supported"] and v["p"] is not None else None
        v["supported"] = v["p_holm"] is not None and v["p_holm"] <= ALPHA
        if not h1["supported"]:                            # the plan shows intervals only
            v.update(p=None, p_complete=None, p_worst_case=None)
    return {"H1": h1, **sec}


# ------------------------------------------------------------------------------------------------------------ described
def interval(d: list) -> dict:
    d = [x for x in d if x is not None]
    return {"streams": len(d), "mean": float(np.mean(d)) if d else None, "ci95": list(t_ci(d)) if len(d) > 1 else None}


def _share(u: dict) -> float | None:
    return u["repeat_failed"] / u["repeat_n"] if u["repeat_n"] else None


def _minus(x, y):
    return None if x is None or y is None else x - y


def pair(units: dict, started: list[int], a: str, b: str) -> dict:
    """a - b per stream, for streams in which both arms are complete."""
    both = [(units[s, a], units[s, b]) for s in started if (s, a) in units and (s, b) in units]

    def jointly(x, y):
        d = [p["steps"] - q["steps"] for p, q in zip(x["rows"], y["rows"]) if p["ok"] and q["ok"]]
        return float(np.mean(d)) if d else None
    return {"solved": interval([x["solved"] - y["solved"] for x, y in both]),
            "steps_per_task": interval([(x["steps"] - y["steps"]) / len(x["rows"]) for x, y in both]),
            "steps_per_task_solved_by_both": interval([jointly(x, y) for x, y in both]),
            "repeated_mistake_share": interval([_minus(_share(x), _share(y)) for x, y in both]),
            "cost_per_stream": interval([x["cost"] - y["cost"] for x, y in both]),
            "solved_per_stream": [[x["solved"], y["solved"]] for x, y in both]}


def _groups(rows: list[dict], key) -> dict:
    out: dict = {}
    for r in rows:
        g = out.setdefault(str(key(r)), [0, 0])
        g[0] += r["ok"]
        g[1] += 1
    return dict(sorted(out.items()))


def arm(units: dict, cond: str) -> dict:
    us = [u for (_, c), u in sorted(units.items()) if c == cond]
    rows = [r for u in us for r in u["rows"]]
    total = {k: sum(u[k] for u in us) for k in ("solved", "steps", "api_calls", "llm_calls", "tok_in", "tok_out", "cached", "lookups",
                                                "repeat_failed", "repeat_n", "planned_n", "planned_not_called", "context_limit",
                                                "cost", "cost_of_lost_attempts", "calls_of_unknown_cost")}
    numbered = [{**r, "pos": i} for u in us for i, r in enumerate(u["rows"])]
    return {**total, "streams": len(us), "tasks": len(rows), "solved_per_stream": [u["solved"] for u in us],
            "steps_per_task": total["steps"] / len(rows) if rows else None, "cost_per_stream": total["cost"] / len(us) if us else None,
            "cost_per_solved_task": total["cost"] / total["solved"] if total["solved"] else None,
            "reasons": {k: v[1] for k, v in _groups(rows, lambda r: r["reason"]).items()},
            "solved_by_exposure": _groups(rows, lambda r: r["group"]), "solved_by_changed_operations": _groups(rows, lambda r: r["changed"]),
            "solved_by_position": _groups(numbered, lambda r: f"{r['pos'] // 5 * 5 + 1:02d}-{r['pos'] // 5 * 5 + 5:02d}")}


def by_limit(units: dict, conds: list[str], top: int) -> dict:
    """Tasks solved within each smaller number of extra steps (logs cut short; approximate for arms with a memory)."""
    return {c: {e: sum(r["ok"] and r["extra"] <= e for (_, k), u in units.items() if k == c for r in u["rows"])
                for e in range(top + 1)} for c in conds}


def analyse(run: dict) -> dict:
    spec, units, started = run["spec"], run["units"], run["started"]
    conds = spec["conditions"]
    out = {"run_id": spec["run_id"], "kind": spec["kind"], "steps_extra": spec["steps_extra"], "streams_planned": len(spec["seeds"]),
           "streams_started": len(started), "units_complete": len(units), "missing": run["missing"],
           "voided_runs": run.get("voided_runs", []), "follow_up": run.get("follow_up"), "counted_usd": run["counted_usd"],
           "analysis_commit": run["analysis_commit"], "analysis_changed": run["analysis_changed"], "calls_not_located": run["calls_not_located"],
           "arms": {c: arm(units, c) for c in conds},
           "pairs": {f"{a} - {b}": pair(units, started, a, b) for b, a in combinations(sorted(conds, key=lambda c: (c == "C2", c)), 2)},          # C2 always first
           "by_step_limit": by_limit(units, conds, spec["steps_extra"])}
    if set(H1) | {c for v in SECONDARY.values() for c in v} <= set(conds):
        out["tests"] = tests({k: u["solved"] for k, u in units.items()}, started, spec["n_tasks"])
        out["too_easy"] = [c for c in ("C1", "C2") if out["arms"][c]["tasks"] and out["arms"][c]["solved"] >= 0.98 * out["arms"][c]["tasks"]]
    if spec["kind"] == "longer":
        gap = out["pairs"]["C2 - C0"]["solved"]["mean"]
        out["gap_at_most_one"] = None if gap is None else gap <= 1
    return out


# --------------------------------------------------------------------------------------------------------------- output
def _ci(x: dict, digits: int = 2) -> str:
    if x["mean"] is None:
        return "-"
    return f"{x['mean']:+.{digits}f}" + (f" [{x['ci95'][0]:+.{digits}f}, {x['ci95'][1]:+.{digits}f}]" if x["ci95"] else "")


def _p(x) -> str:
    return "-" if x is None else "<0.00001" if x < 0.00001 else f"{x:.5f}"


def report(r: dict) -> str:
    def num(x, f):
        return "-" if x is None else format(x, f)
    lines = [f"# {r['kind']} run {r['run_id']}", "", f"Streams: {r['streams_planned']} planned, {r['streams_started']} started; "
             f"{r['units_complete']} units complete. Extra steps: {r['steps_extra']}. "
             f"All requests of the run: ${r['counted_usd']:.4f}.", "",
             "| Arm | Streams | Solved | Steps/task | Repeated mistakes | Planned, never called | Lookups | Cost/stream | Cost/solved task |",
             "|---|---|---|---|---|---|---|---|---|"]
    if r["analysis_changed"]:
        lines.insert(2, "**The analysis script was changed after the freeze** (commit " + r["analysis_commit"][:7] + ").\n")
    notes = [f"- Missing: {m}" for m in r["missing"]]
    notes += [f"- Voided earlier run {v['run_id']} ({v['units_complete']} units, ${v['counted_usd']:.4f}, "
              f"{'closed' if v['was_closed'] else 'not closed'}, code {v['code_commit'][:7]}): {v['reason']}" for v in r["voided_runs"]]
    notes += [f"- Follow-up with a larger step limit: {r['follow_up']}"] if r["follow_up"] else []
    lines[-2:-2] = [*(notes or ["- No unit is missing and no run was voided."]), ""]
    for c, a in r["arms"].items():
        lines.append(f"| {c} | {a['streams']} | {a['solved']}/{a['tasks']} | {num(a['steps_per_task'], '.2f')} | "
                     f"{a['repeat_failed']}/{a['repeat_n']} | {a['planned_not_called']}/{a['planned_n']} | {a['lookups']} | "
                     f"{num(a['cost_per_stream'], '.5f')} | {num(a['cost_per_solved_task'], '.6f')} |")
    if "tests" in r:
        lines += ["", "| Test | Claim | Streams | Untied | p complete | p worst case | p used | p Holm | Supported | Smallest detectable |",
                  "|---|---|---|---|---|---|---|---|---|---|"]
        for k, t in r["tests"].items():
            lines.append(f"| {k} | {t['claim']} | {t['streams']} | {t['untied']} | {_p(t['p_complete'])} | {_p(t['p_worst_case'])} | "
                         f"{_p(t['p'])} | {_p(t.get('p_holm'))} | {'yes' if t['supported'] else 'no'} | {num(t.get('smallest_detectable'), '.2f')} |")
        lines += ["", "Not supported means inconclusive, not equal. C2 against DR was not tested."]
        if r["too_easy"]:
            lines += [f"At 98% or more: {', '.join(r['too_easy'])}. The tasks are too easy to separate the better arms."]
    if r.get("gap_at_most_one"):
        lines += ["", "C2 - C0 averages at most one task per stream here. If H1 is supported, the paper says that EEM's "
                  "advantage is mainly that it needs fewer steps."]
    lines += ["", "| Difference per stream, 95% t interval | Streams | Solved | Steps/task | Steps, solved by both | Repeated-mistake share | Cost |",
              "|---|---|---|---|---|---|---|"]
    for k, p in r["pairs"].items():
        lines.append(f"| {k} | {p['solved']['streams']} | {_ci(p['solved'])} | {_ci(p['steps_per_task'])} | {_ci(p['steps_per_task_solved_by_both'])} | "
                     f"{_ci(p['repeated_mistake_share'])} | {_ci(p['cost_per_stream'], 5)} |")
    if "C2 - DR" in r["pairs"]:
        both = r["pairs"]["C2 - DR"]["solved_per_stream"]
        if both:
            lines += ["", f"C2 and DR, not tested, {len(both)} streams. C2 - DR per stream: {', '.join(f'{x - y:+d}' for x, y in both)}. "
                          f"C2's worst stream: {min(x for x, _ in both)}."]
    table = {"Reasons (tasks)": "reasons", "Solved by exposure": "solved_by_exposure",
             "Solved by changed operations": "solved_by_changed_operations", "Solved by position": "solved_by_position"}
    for c, a in r["arms"].items():
        lines += ["", f"**{c}**: solved per stream {a['solved_per_stream']}; LLM calls {a['llm_calls']}, tokens in {a['tok_in']} "
                      f"({num(a['cached'] / a['tok_in'] if a['tok_in'] else None, '.0%')} cached), out {a['tok_out']}; "
                      f"restarted attempts ${a['cost_of_lost_attempts']:.4f}; {a['calls_of_unknown_cost']} requests counted at their "
                      "highest possible cost"]
        lines += [f"- {k}: " + ", ".join(f"{g} {v if isinstance(v, int) else f'{v[0]}/{v[1]}'}" for g, v in a[key].items())
                  for k, key in table.items()]
    steps = list(next(iter(r["by_step_limit"].values())))
    lines += ["", "Tasks solved within each number of extra steps (logs cut short; approximate for C1 and C2):", "",
              "| Arm | " + " | ".join(f"+{e}" for e in steps) + " |", "|---" * (len(steps) + 1) + "|"]
    lines += [f"| {c} | " + " | ".join(str(v) for v in row.values()) + " |" for c, row in r["by_step_limit"].items()]
    return "\n".join(lines) + "\n"


def memory_signs(run: dict) -> list[str]:
    """No scores: does the memory work at all (plan, section 4, rehearsal)?"""
    lines = []
    for c in ("C1", "C2"):
        us = [u for (_, k), u in run["units"].items() if k == c]
        if us:
            made, shown, cut = (sum(u[k] for u in us) for k in ("notes_made", "steps_with_memory_shown", "context_limit"))
            skipped = sum(u["reflections_skipped"] for u in us)
            ok = all(u["notes_made"] and u["steps_with_memory_shown"] for u in us) and not cut and not skipped
            lines.append(f"{c}: {made} notes made, shown in {shown} steps, {cut} tasks at the context limit, {skipped} reflections "
                         f"skipped: {'good' if ok else 'LOOK AT THIS'}")
    return lines


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=("check", "run"))
    ap.add_argument("kind", choices=KINDS)
    ap.add_argument("--without-follow-up", metavar="REASON", help="the follow-up was planned but not run or not finished")
    a = ap.parse_args(argv)
    try:
        if (a.what == "check") != (a.kind == "rehearsal"):
            raise RunError("use `check` for the rehearsal and `run` for the test and the follow-up")
        runs_dir = ROOT / "results" / "api_main"
        runs = [f for f in all_runs(runs_dir, a.kind) if not (f / "void.json").exists()]
        if not runs:
            raise RunError(f"there is no {a.kind} run")
        run = load(runs[-1], ROOT, published=a.what == "run")
        if a.what == "run":
            check_runs_present(runs_dir, ROOT, a.kind)
            run["voided_runs"] = voided(ROOT, runs_dir, a.kind)
            if a.kind == "test":
                run["follow_up"] = check_follow_up(runs[-1], ROOT, runs_dir, a.without_follow_up)
        result = analyse(run)
        text = report(result)
        if a.what == "check":
            print(f"All checks passed for {len(run['units'])} units, and the analysis runs. Scores are not shown.")
            print("\n".join(memory_signs(run)))
            if run["calls_not_located"]:
                print("Calls not matched to steps:", ", ".join(run["calls_not_located"]))
            return 0
        earlier = [n.rsplit("_", 1)[1] for n in record_names(ROOT, a.kind, "analysed") if n.startswith(runs[-1].name)]
        earlier += [p.name for p in (runs[-1] / "analysis").glob("*")]
        number = f"{1 + max(map(int, earlier), default=0):03d}"
        out = runs[-1] / "analysis" / number
        write_json(ROOT / EVIDENCE / f"{a.kind}_{runs[-1].name}_{number}_analysed.json", {
            "run_id": runs[-1].name, "analysis": number, "analysis_commit": run["analysis_commit"],
            "report_sha256": hashlib.sha256(text.encode()).hexdigest()})         # before the scores are shown
        write_json(out / "analysis.json", result)
        (out / "report.md").write_bytes(text.encode())
        print(text)
        print(f"Saved in {out.relative_to(ROOT).as_posix()}. Commit and push the new record in {EVIDENCE}/.")
        return 0
    except (RunError, OSError) as e:
        print(f"Stopped: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
