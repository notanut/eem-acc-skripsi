"""The API backend and cost pilot, with a fake HTTP transport (no network, no key)."""
import http.client
import importlib.util
import json
from pathlib import Path

import pytest

from eem_acc.stage3.llm.openrouter_backend import (ApiError, BudgetExceeded, OpenRouterBackend, load_key)

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("pilot_openrouter", ROOT / "experiments" / "pilot_openrouter.py")
pilot = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pilot)

KEY = "sk-test-SECRET"
FINISH = json.dumps({"thought": "done", "action": "finish", "args": {"summary": "x"}})


def reply(content=FINISH, cost=0.001, finish="stop", **usage):
    return 200, json.dumps({"provider": "P", "model": "m", "choices": [{"message": {"content": content},
                            "finish_reason": finish}],
                            "usage": {"prompt_tokens": 100, "completion_tokens": 10, "cost": cost, **usage}}).encode()


def backend(responses, **kw):
    seen, waits = [], []

    def post(url, headers, body, timeout):
        seen.append((url, headers, json.loads(body)))
        r = responses.pop(0) if len(responses) > 1 else responses[0]
        if isinstance(r, Exception):
            raise r
        return r
    b = OpenRouterBackend("vendor/model", KEY, post=post, sleep=waits.append, **kw)
    return b, seen, waits


def test_request_and_result():
    b, seen, _ = backend([reply("hi", finish="length")])
    g = b.generate([{"role": "user", "content": "q"}], "action", None, 320)
    assert (g.text, g.n_in, g.n_out, g.finish_reason, g.grammar) == ("hi", 100, 10, "length", None)
    body = seen[0][2]
    assert body["reasoning"] == {"enabled": False} and body["temperature"] == 0 and body["max_tokens"] == 320
    assert "response_format" not in body and seen[0][1]["Authorization"] == f"Bearer {KEY}"
    b.generate([], "action", "envelope_cap300", 320)
    assert seen[1][2]["response_format"] == {"type": "json_object"}
    assert b.spent == pytest.approx(0.002) and b.calls[0]["provider"] == "P"


def test_null_content_is_an_empty_reply():
    b, _, _ = backend([reply(None)])
    assert b.generate([], "action", None, 10).text == "" and b.calls[0]["empty"]


@pytest.mark.parametrize("first", [(429, b"{}"), (503, b"<html>"), TimeoutError(), OSError("reset"),
                                   (200, b'{"error": {"code": 429}}'), (200, b"not json"),
                                   http.client.IncompleteRead(b""), reply(finish="error", cost=0.0)])
def test_retryable_failures_are_retried(first):
    b, seen, waits = backend([first, reply()])
    b.generate([], "action", None, 10)
    assert len(seen) == 2 and waits == [1.0] and b.calls[0]["attempts"] == 2


def test_client_errors_are_not_retried_and_hide_the_key():
    b, seen, _ = backend([(401, json.dumps({"error": {"code": 401, "message": "bad " + KEY}}).encode())])
    with pytest.raises(ApiError) as e:
        b.generate([], "action", None, 10)
    assert len(seen) == 1 and KEY not in str(e.value)


def test_retries_are_bounded():
    b, seen, waits = backend([(503, b"{}")], retries=3)
    with pytest.raises(ApiError):
        b.generate([], "action", None, 10)
    assert len(seen) == 4 and waits == [1.0, 2.0, 4.0]


def test_missing_usage_is_an_error():
    b, _, _ = backend([(200, json.dumps({"choices": [{"message": {"content": "x"}}]}).encode())])
    with pytest.raises(ApiError, match="usage"):
        b.generate([], "action", None, 10)


def test_budget_stops_further_calls():
    b, seen, _ = backend([reply(cost=0.3)], max_usd=0.5)
    b.generate([], "action", None, 10)
    b.generate([], "action", None, 10)
    with pytest.raises(BudgetExceeded):
        b.generate([], "action", None, 10)
    assert len(seen) == 2


def test_load_key(tmp_path):
    env = tmp_path / ".env"
    env.write_text('\ufeffOPENROUTER_API_KEY="abc"\r\n', encoding="utf-8")
    assert load_key(env, environ={}) == "abc"
    assert load_key(env, environ={"OPENROUTER_API_KEY": "from-env"}) == "from-env"
    with pytest.raises(SystemExit):
        load_key(tmp_path / "none", environ={})


def test_pilot_end_to_end(tmp_path):
    made = []

    def factory(spent):
        b, _, _ = backend([reply()], max_usd=0.5 - spent)
        made.append(b)
        return b
    report = pilot.run(factory, 2, tmp_path, "vendor/model")
    assert set(report["conditions"]) == {"C0", "C2"}
    s = report["conditions"]["C2"]["summary"]
    assert s["tasks"] == 2 and s["llm_calls"] == 2 and s["cost_usd"] == pytest.approx(0.002)
    assert s["estimate_per_arm_usd"] == pytest.approx(0.001 * 280)
    saved = Path(report["path"]).read_text(encoding="utf-8")
    assert json.loads(saved)["dev_seed"] == 1000 and KEY not in saved


def test_pilot_saves_paid_calls_when_stopped(tmp_path):
    def factory(spent):
        b, _, _ = backend([reply(), (401, b"{}")])
        return b
    with pytest.raises(ApiError):
        pilot.run(factory, 2, tmp_path, "vendor/model")
    saved = json.loads(next(tmp_path.glob("pilot-*.json")).read_text(encoding="utf-8"))
    assert saved["stopped"]["condition"] == "C0" and len(saved["stopped"]["calls"]) == 1


def test_unknown_cost_is_not_reported_as_zero():
    call = {"cost": None, "n_in": 1, "n_out": 1, "reasoning_tokens": 0, "empty": False, "seconds": 0, "provider": "P"}
    s = pilot.summarise([call], [{"success": False, "format_errors": 0, "fallbacks": 0}], 0.0)
    assert s["cost_usd"] is None and s["estimate_per_arm_usd"] is None


def test_missing_cost_stops_the_next_call():
    b, seen, _ = backend([reply(cost=None)])
    b.generate([], "action", None, 10)
    with pytest.raises(BudgetExceeded, match="without a cost"):
        b.generate([], "action", None, 10)
    assert len(seen) == 1


def test_ambiguous_failures_are_retried_only_once():
    b, seen, _ = backend([TimeoutError()])
    with pytest.raises(ApiError):
        b.generate([], "action", None, 10)
    assert len(seen) == 2 and [f["ambiguous"] for f in b.failures] == [True, True]


def test_cost_of_a_failed_reply_is_counted():
    b, _, _ = backend([reply(finish="error", cost=0.2), reply(cost=0.1)])
    b.generate([], "action", None, 10)
    assert b.spent == pytest.approx(0.3)


def test_key_cut_by_truncation_does_not_leak():
    b, _, _ = backend([(401, ("x" * 290 + KEY).encode())])
    with pytest.raises(ApiError) as e:
        b.generate([], "action", None, 10)
    assert KEY[:6] not in str(e.value)


def test_load_key_utf16(tmp_path):
    env = tmp_path / ".env"
    env.write_bytes("OPENROUTER_API_KEY=abc\r\n".encode("utf-16"))
    assert load_key(env, environ={}) == "abc"


def _factory(spent):
    b, _, _ = backend([reply()], max_usd=0.5 - spent)
    return b


def test_several_streams_are_combined(tmp_path):
    a = pilot.run(_factory, 2, tmp_path, "m", seed=1002)
    b = pilot.run(_factory, 2, tmp_path, "m", seed=1003, spent_before=a["total_spent_usd"])
    assert a["path"] != b["path"] and (a["dev_seed"], b["dev_seed"]) == (1002, 1003)
    assert b["total_spent_usd"] == pytest.approx(a["total_spent_usd"] * 2)
    s = pilot.combine([a, b])["C2"]
    assert s["tasks"] == 4 and s["llm_calls"] == 4 and s["cost_usd"] == pytest.approx(0.004)
    assert len(s["calls_per_stream"]) == 2 and s["estimate_per_arm_usd"] == pytest.approx(0.001 * 280)


@pytest.mark.parametrize("argv", [["--seeds", "2000"], ["--seeds", "1002", "1002"]])
def test_test_streams_and_duplicates_are_refused(argv, monkeypatch):
    monkeypatch.setattr(pilot, "load_key", lambda *a: pytest.fail("must refuse before reading the key"))
    with pytest.raises(SystemExit):
        pilot.main(argv)


def test_budget_is_shared_across_streams(tmp_path):
    with pytest.raises(BudgetExceeded):
        pilot.run(_factory, 1, tmp_path, "m", seed=1002, spent_before=0.5)


def test_main_runs_several_streams(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(pilot, "ROOT", tmp_path)
    monkeypatch.setattr(pilot, "load_key", lambda *a: KEY)

    def make(model, key, max_usd):
        b, _, _ = backend([reply()], max_usd=max_usd)
        return b
    monkeypatch.setattr(pilot, "OpenRouterBackend", make)
    pilot.main(["--tasks", "1", "--seeds", "1002", "1003"])
    out = capsys.readouterr().out
    assert "Total spent: $0.0040" in out and KEY not in out
    assert len(list((tmp_path / "results" / "pilot_api").glob("pilot-*.json"))) == 2


def test_reply_without_cost_stops_all_later_streams(tmp_path):
    def factory(spent):
        b, _, _ = backend([reply(cost=None)])
        return b
    with pytest.raises(BudgetExceeded, match="without a cost"):
        pilot.run(factory, 1, tmp_path, "m", seed=1002)
    assert len(list(tmp_path.glob("pilot-*.json"))) == 1


def _fake(cost=0.001):
    return lambda spent: backend([reply(cost=cost)])[0]


def test_documentation_arms_run_and_are_combined(tmp_path):
    reports = [pilot.run(_fake(), 2, tmp_path, "vendor/model", s, conditions=("DR", "DRC")) for s in (1002, 1003)]
    assert list(reports[0]["conditions"]) == ["DR", "DRC"]
    total = pilot.combine(reports)
    assert list(total) == ["DR", "DRC"] and total["DR"]["tasks"] == 4
    for cond in total:
        tasks = [t for r in reports for t in r["conditions"][cond]["tasks"]]
        assert total[cond]["steps"] == sum(t["steps"] for t in tasks) > 0
        assert total[cond]["api_calls"] == sum(t["api_calls"] for t in tasks)


def test_main_runs_only_the_chosen_arms(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(pilot, "ROOT", tmp_path)
    monkeypatch.setattr(pilot, "load_key", lambda path: KEY)
    monkeypatch.setattr(pilot, "OpenRouterBackend", lambda model, key, max_usd: backend([reply()], max_usd=max_usd)[0])
    pilot.main(["--conditions", "DR", "DRC"])
    out = capsys.readouterr().out
    assert "free documentation refresh (DR)" in out and "charged documentation lookup (DRC)" in out
    assert "(C0)" not in out and "(C2)" not in out


@pytest.mark.parametrize("argv", [["--conditions", "DR", "DR"], ["--conditions", "R"]])
def test_bad_arm_choices_are_refused(argv, monkeypatch):
    monkeypatch.setattr(pilot, "load_key", lambda path: pytest.fail("must stop before reading the key"))
    with pytest.raises(SystemExit):
        pilot.main(argv)


def test_step_records_and_stamp_are_saved(tmp_path):
    report = pilot.run(_fake(), 1, tmp_path, "vendor/model", 1002, conditions=("DR",))
    saved = json.loads(Path(report["path"]).read_text())["conditions"]["DR"]
    assert saved["steps"] and "refresh_sha256" in saved["stamp"]


def test_resume_hint_keeps_model_and_remaining_limit(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(pilot, "ROOT", tmp_path)
    monkeypatch.setattr(pilot, "load_key", lambda path: KEY)
    monkeypatch.setattr(pilot, "OpenRouterBackend",
                        lambda model, key, max_usd: backend([(401, b"{}")], max_usd=max_usd)[0])
    with pytest.raises(ApiError):
        pilot.main(["--model", "vendor/x", "--max-usd", "0.3", "--conditions", "DR"])
    out = capsys.readouterr().out
    assert "--model vendor/x" in out and "--max-usd 0.3000" in out


def _main_with_costs(tmp_path, monkeypatch, capsys, argv, cost, error=BudgetExceeded):
    monkeypatch.setattr(pilot, "ROOT", tmp_path)
    monkeypatch.setattr(pilot, "load_key", lambda path: KEY)
    monkeypatch.setattr(pilot, "OpenRouterBackend",
                        lambda model, key, max_usd: backend([reply(cost=cost)], max_usd=max_usd)[0])
    if error is None:
        pilot.main(argv)
    else:
        with pytest.raises(error):
            pilot.main(argv)
    return capsys.readouterr().out


def _hint_args(out):
    line = next(x for x in out.splitlines() if x.startswith("  py experiments/"))
    return line.split()[2:]


def test_resume_after_a_stop_inside_a_stream(tmp_path, monkeypatch, capsys):
    """One task is one call of $0.10. Limit 0.25: 1002 DR, DRC and 1003 DR are paid ($0.30), 1003 DRC is refused."""
    argv = ["--seeds", "1002", "1003", "1004", "--conditions", "DR", "DRC", "--max-usd", "0.25"]
    out = _main_with_costs(tmp_path, monkeypatch, capsys, argv, 0.1)
    assert "Spent so far: $0.3000" in out and "limit is used up" in out
    args = _hint_args(out)
    assert args[args.index("--seeds") + 1:args.index("--conditions")] == ["1003", "1004"]
    assert args[args.index("--first-conditions") + 1:args.index("--max-usd")] == ["DRC"]
    # following the hint runs every remaining arm exactly once
    args[-1] = "1"
    _main_with_costs(tmp_path, monkeypatch, capsys, args, 0.1, error=None)
    done = sorted((r["dev_seed"], c) for f in tmp_path.rglob("pilot-*.json")
                  for r in [json.loads(f.read_text())] for c in r["conditions"])
    assert done == [(s, c) for s in (1002, 1003, 1004) for c in ("DR", "DRC")]


def test_resume_limit_counts_the_interrupted_arm(tmp_path, monkeypatch, capsys):
    """Two tasks per arm; the second arm pays one call and then fails: that call must count."""
    made = []

    def make(model, key, max_usd):
        made.append(1)
        replies = [reply(cost=0.1)] if len(made) == 1 else [reply(cost=0.1), (401, b"{}")]
        return backend(replies, max_usd=max_usd)[0]
    monkeypatch.setattr(pilot, "ROOT", tmp_path)
    monkeypatch.setattr(pilot, "load_key", lambda path: KEY)
    monkeypatch.setattr(pilot, "OpenRouterBackend", make)
    with pytest.raises(ApiError):
        pilot.main(["--tasks", "2", "--conditions", "DR", "DRC", "--max-usd", "0.45555"])
    out = capsys.readouterr().out
    args = _hint_args(out)
    assert "Spent so far: $0.3000" in out and args[-2:] == ["--max-usd", "0.1555"]      # rounded down
    assert args[args.index("--first-conditions") + 1] == "DRC"


def test_resume_hint_after_a_finished_stream_without_cost(tmp_path, monkeypatch, capsys):
    out = _main_with_costs(tmp_path, monkeypatch, capsys, ["--seeds", "1002", "1003", "--conditions", "DR"], None)
    assert "check the Activity page" in out and "--first-conditions" not in out
    assert _hint_args(out)[2:5] == ["--seeds", "1003", "--conditions"]
    out = _main_with_costs(tmp_path, monkeypatch, capsys, ["--seeds", "1002", "--conditions", "DR"], None)
    assert "nothing to continue" in out and "check the Activity page" in out


def test_billed_failures_are_in_the_cost_and_have_a_position(tmp_path):
    def factory(spent):
        return backend([reply(finish="error", cost=0.05), reply(cost=0.001)])[0]
    d = pilot.run(factory, 2, tmp_path, "m", 1002, conditions=("C0",))["conditions"]["C0"]
    assert d["summary"]["cost_usd"] == pytest.approx(0.052) == d["spent_usd"]
    assert d["summary"]["estimate_per_arm_usd"] == pytest.approx(0.026 * 280)
    assert d["calls_located"] and [(c["task"], c["step"]) for c in d["calls"]] == [(0, 0), (1, 0)]
    assert [(f["task"], f["step"]) for f in d["failed_attempts"]] == [(0, 0)]


def test_calls_are_located_with_reflections(tmp_path):
    """A failing first action per task makes C2 write a note: its reflection call belongs to the same step."""
    bad = json.dumps({"thought": "x", "action": "get_order", "args": {"wrong": "O-1"}})

    def factory(spent):
        return backend([reply(bad), reply("note text"), reply()])[0]
    d = pilot.run(factory, 1, tmp_path, "m", 1002, conditions=("C2",))["conditions"]["C2"]
    got = [(c["kind"], c["step"]) for c in d["calls"]]
    assert d["calls_located"] and got == [("action", 0), ("reflection", 0), ("action", 1)]


def test_calls_that_do_not_line_up_are_left_alone():
    calls = [{"kind": "action", "n_in": 5}]
    assert pilot.locate_calls(calls, [], []) is False and "task" not in calls[0]


def test_stamp_has_the_commit_of_the_report(tmp_path):
    report = pilot.run(_fake(), 1, tmp_path, "m", 1002, conditions=("C0",))
    assert report["conditions"]["C0"]["stamp"]["code_commit"] == report["code_commit"]
    assert report["local_changes"] in (True, False, None)


def _fail_replace(monkeypatch, when):
    """os.replace fails on the calls whose number is in `when`."""
    real, n = pilot.os.replace, []

    def replace(a, b):
        n.append(1)
        if len(n) in when:
            raise OSError("disk full")
        return real(a, b)
    monkeypatch.setattr(pilot.os, "replace", replace)


@pytest.mark.parametrize("when", [{2}, {2, 3}])
def test_failed_save_keeps_earlier_arms_and_counts_the_money(tmp_path, monkeypatch, capsys, when):
    """C0 is saved; saving DR fails (and, in the second case, saving its raw data fails too)."""
    _fail_replace(monkeypatch, when)
    out = _main_with_costs(tmp_path, monkeypatch, capsys,
                           ["--seeds", "1002", "--conditions", "C0", "DR", "DRC"], 0.1, error=OSError)
    saved = json.loads(next(tmp_path.rglob("pilot-*.json")).read_text())
    assert list(saved["conditions"]) == ["C0"]
    args = _hint_args(out)
    assert "Spent so far: $0.2000" in out and args[-2:] == ["--max-usd", "0.3000"]
    assert args[args.index("--first-conditions") + 1:args.index("--max-usd")] == ["DR", "DRC"]
    if when == {2}:
        assert saved["stopped"]["condition"] == "DR" and saved["stopped"]["raw_result"]["tasks"]
    else:
        assert "could not be saved" in out and out.count("Keep and send this file too") == 2 and ".tmp" in out


def test_save_waits_for_a_file_that_is_open(tmp_path, monkeypatch):
    real, n = pilot.os.replace, []

    def replace(a, b):
        n.append(1)
        if len(n) == 1:
            raise PermissionError
        return real(a, b)
    monkeypatch.setattr(pilot.os, "replace", replace)
    monkeypatch.setattr(pilot.time, "sleep", lambda s: None)
    pilot.save(tmp_path / "x.json", {"a": 1})
    assert json.loads((tmp_path / "x.json").read_text()) == {"a": 1} and len(n) == 2


def test_error_while_summarising_keeps_the_paid_calls(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(pilot, "summarise", lambda *a: 1 / 0)
    out = _main_with_costs(tmp_path, monkeypatch, capsys, ["--conditions", "DR"], 0.1, error=ZeroDivisionError)
    saved = json.loads(next(tmp_path.rglob("pilot-*.json")).read_text())
    assert len(saved["stopped"]["calls"]) == 1 and "Spent so far: $0.1000" in out


def test_failures_of_unknown_cost_are_reported(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(pilot, "ROOT", tmp_path)
    monkeypatch.setattr(pilot, "load_key", lambda path: KEY)
    monkeypatch.setattr(pilot, "OpenRouterBackend",
                        lambda model, key, max_usd: backend([TimeoutError(), reply()], max_usd=max_usd)[0])
    pilot.main(["--seeds", "1002", "1003", "--conditions", "DR"])
    assert "failed_attempts_of_unknown_cost: 2" in capsys.readouterr().out
    monkeypatch.setattr(pilot, "OpenRouterBackend",
                        lambda model, key, max_usd: backend([TimeoutError()], max_usd=max_usd)[0])
    with pytest.raises(ApiError):
        pilot.main(["--conditions", "DR"])
    assert "real spending may be higher" in capsys.readouterr().out


@pytest.mark.parametrize("value", ["nan", "inf", "0", "-1"])
def test_bad_spend_limits_are_refused(value, monkeypatch):
    monkeypatch.setattr(pilot, "load_key", lambda path: pytest.fail("must stop before reading the key"))
    with pytest.raises(SystemExit):
        pilot.main([f"--max-usd={value}"])


def test_interrupt_right_after_the_save_does_not_repay_the_arm(tmp_path, monkeypatch, capsys):
    real = pilot.os.replace

    def replace(a, b):
        real(a, b)
        raise KeyboardInterrupt
    monkeypatch.setattr(pilot.os, "replace", replace)
    out = _main_with_costs(tmp_path, monkeypatch, capsys, ["--conditions", "DR", "DRC"], 0.1, error=KeyboardInterrupt)
    saved = json.loads(next(tmp_path.rglob("pilot-*.json")).read_text())
    args = _hint_args(out)
    assert list(saved["conditions"]) == ["DR"] and "stopped" not in saved
    assert args[args.index("--first-conditions") + 1:args.index("--max-usd")] == ["DRC"]
