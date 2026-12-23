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
