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
    s = pilot.summarise([call], [{"success": False, "format_errors": 0, "fallbacks": 0}])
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
    assert "--model vendor/x" in out and "--max-usd 0.30" in out
