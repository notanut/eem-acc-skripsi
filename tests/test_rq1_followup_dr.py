"""RQ1 follow-up arm DR (docs/rq1_followup_design.md): C0 plus the current documentation after a non-transient error."""
import json
from pathlib import Path

import pytest

from eem_acc.stage3.agent import prompts as P
from eem_acc.stage3.agent.backend import BagOfWordsEmbedder, Gen, StubTokenizer
from eem_acc.stage3.agent.loop import run_rq1_unit
from eem_acc.stage3.agent.memory import CONDITIONS, make_memory
from eem_acc.stage3.agent.loop import REFRESH_HEADER, REFRESH_SHA256, refresh_block
from eem_acc.stage3.agent.scripted import ScriptedBackend
from eem_acc.stage3.apisuite import ApiSuite, World, sample_stream

TOK = StubTokenizer()


class ListBackend:
    id = "list"

    def __init__(self, replies):
        self.replies, self.calls = list(replies), []

    def generate(self, messages, kind, grammar, max_tokens):
        self.calls.append((kind, messages))
        text = "Fix it." if kind == "reflection" else self.replies.pop(0)
        return Gen(text, TOK.count_messages(messages), TOK.count(text), "stop", grammar)


def env_json(action, args):
    return json.dumps({"thought": "t", "action": action, "args": args})


def _drifted(spec):
    return spec["drift_schedule"][0][1][0].split(":")[0]


def _unit(cond, replies, seed=1000, n_tasks=1):
    spec = sample_stream(seed, "dev")
    b = ListBackend(replies)
    u = run_rq1_unit(spec, cond, b, BagOfWordsEmbedder(), TOK, n_tasks=n_tasks)
    return spec, u, b


def test_dr_is_a_condition_with_no_memory():
    assert "DR" in CONDITIONS
    m = make_memory("DR", BagOfWordsEmbedder(), TOK)
    assert type(m) is type(make_memory("C0", BagOfWordsEmbedder(), TOK)) and m.reflection_mode is None


def test_dr_appends_current_docs_after_an_error_on_a_known_operation():
    spec = sample_stream(1000, "dev")
    op = _drifted(spec)
    _, u, b = _unit("DR", [env_json(op, {"x": 1}), env_json("finish", {"summary": "x"})])
    step = u["steps"][0]
    assert step["truth"]["kind"] != "ok" and not step["transient"]          # a non-transient error
    assert step["docs_refresh"] == step["canonical_op"]
    suite = ApiSuite(World.build(spec), spec)
    expected = refresh_block(suite.docs(step["canonical_op"], "current", spec["tasks"][0]["index"]))
    obs = u["trajectories"][0][0][1]
    assert obs.endswith(expected) and obs.startswith("Observation: ")
    assert any(expected in m["content"] for m in b.calls[1][1])  # the next prompt shows it to the model
    assert u["stamp"]["refresh_sha256"] == REFRESH_SHA256


def test_dr_adds_nothing_for_unknown_operations_docs_calls_or_successes():
    _, u, _ = _unit("DR", [env_json("no_such_op", {"x": 1}), env_json("get_api_docs", {"operation": "nope"}),
                           env_json("get_api_docs", {"operation": "pay_order"}), env_json("finish", {"summary": "x"})])
    assert not any("docs_refresh" in s for s in u["steps"])
    assert not any(REFRESH_HEADER in o for _, o in u["trajectories"][0])


def test_c0_is_unchanged_and_has_no_refresh_stamp():
    spec = sample_stream(1000, "dev")
    op = _drifted(spec)
    replies = [env_json(op, {"x": 1}), env_json("finish", {"summary": "x"})]
    _, c0, b0 = _unit("C0", list(replies))
    _, dr, b1 = _unit("DR", list(replies))
    assert "refresh_sha256" not in c0["stamp"] and not any("docs_refresh" in s for s in c0["steps"])
    assert b0.calls[0][1] == b1.calls[0][1]                     # same first prompt (no memory, same rules)
    o0, o1 = c0["trajectories"][0][0][1], dr["trajectories"][0][0][1]
    assert o1.startswith(o0) and o1 != o0                       # DR = C0's observation + the block
    assert c0["stamp"]["prompt_sha256"] == dr["stamp"]["prompt_sha256"] == P.prompt_hash()


def test_dr_scripted_stream_runs_and_is_deterministic():
    spec = sample_stream(1000, "dev")
    a = run_rq1_unit(spec, "DR", ScriptedBackend(TOK, "docs"), BagOfWordsEmbedder(), TOK, n_tasks=4)
    b = run_rq1_unit(spec, "DR", ScriptedBackend(TOK, "docs"), BagOfWordsEmbedder(), TOK, n_tasks=4)
    strip = lambda u: json.dumps({k: v for k, v in u.items() if k != "stamp"}, sort_keys=True, default=str)
    assert strip(a) == strip(b)


# ------------------------------------------------------------------ error kinds (review of the DR arm, 2026-12-10)
def _agent_run(pair_ids, style, action, args):
    """One task of a DR agent on a suite with the given drift pairs; returns (step record, observation, suite)."""
    from test_s31_suite import DOC_ARGS, _world  # noqa: F401  (fixed world matching DOC_ARGS)
    from eem_acc.env.vtime import run_virtual
    from eem_acc.stage3.agent.loop import Agent, DirectDispatcher, LoopConfig
    from eem_acc.stage3.apisuite.docs import documented_all
    from eem_acc.stage3.apisuite.ops import OP_NAMES
    inst = sample_stream(1000, "dev")["tasks"][0]
    spec = {"styles": {op: style for op in OP_NAMES}, "drift_schedule": [[0, list(pair_ids)]], "tasks": [inst]}
    s = ApiSuite(_world(), spec)
    b = ListBackend([env_json(action, args), env_json("finish", {"summary": "x"})])
    a = Agent(0, b, TOK, make_memory("DR", BagOfWordsEmbedder(), TOK), DirectDispatcher(s),
              __import__("dataclasses").replace(LoopConfig(), condition="DR"), lambda ti: documented_all(),
              refresh=lambda op, ti: s.docs(op, "current", ti))
    res = run_virtual(a.run_task(inst))
    return res["steps"][0], res["traj"][0][1], s, inst


def test_moved_operation_called_by_its_old_name_gets_the_block_in_both_styles():
    from test_s31_suite import DOC_ARGS
    for style in ("informative", "terse"):
        st, obs, s, inst = _agent_run(["create_ticket:moved"], style, "create_ticket", DOC_ARGS["create_ticket"])
        assert st["truth"]["kind"] == "drift" and st["docs_refresh"] == "create_ticket"
        assert obs.endswith(refresh_block(s.docs("create_ticket", "current", inst["index"])))
        assert "open_ticket" in obs.split(REFRESH_HEADER)[1]                     # the docs name the new route


def test_unknown_route_with_the_same_terse_404_gets_no_block():
    from test_s31_suite import DOC_ARGS
    st, obs, _, _ = _agent_run(["create_ticket:moved"], "terse", "make_ticket_now", DOC_ARGS["create_ticket"])
    assert st["status"] == 404 and "docs_refresh" not in st and REFRESH_HEADER not in obs


def test_http_200_error_body_gets_the_block():
    from test_s31_suite import DOC_ARGS
    from eem_acc.stage3.apisuite.drift import SILENT
    pid = next(p for p in sorted(SILENT) if p.startswith("pay_order:"))
    st, obs, s, inst = _agent_run([pid], "informative", "pay_order", DOC_ARGS["pay_order"])
    assert st["status"] == 200 and st["truth"]["kind"] == "silent_drift"
    assert st["docs_refresh"] == "pay_order" and REFRESH_HEADER in obs


def test_c0_to_c3_payloads_equal_the_code_before_the_follow_ups(tmp_path):
    """Scripted C0-C3 and R units give the same payloads (code_commit removed) with the code before the follow-ups
    (commit 653f343, unpacked with git archive) as with this checkout."""
    import subprocess
    import sys
    repo = Path(__file__).resolve().parents[1]
    if subprocess.run(["git", "cat-file", "-e", "653f343^{commit}"], cwd=repo).returncode:
        pytest.skip("commit 653f343 is not in this checkout")
    old = tmp_path / "old"
    old.mkdir()
    arc = subprocess.run(["git", "archive", "653f343", "src"], cwd=repo, capture_output=True, check=True).stdout
    subprocess.run(["tar", "-x", "-C", str(old)], input=arc, check=True)
    script = """
import hashlib, json, sys
from eem_acc.stage3.agent.backend import BagOfWordsEmbedder, StubTokenizer
from eem_acc.stage3.agent.loop import run_rq1_unit
from eem_acc.stage3.agent.scripted import ScriptedBackend
from eem_acc.stage3.apisuite import sample_stream
TOK = StubTokenizer()
out = {}
for seed in (1000, 1003):
    spec = sample_stream(seed, "dev")
    for c in ("C0", "C1", "C2", "C3", "R"):
        u = run_rq1_unit(spec, c, ScriptedBackend(TOK, "memory"), BagOfWordsEmbedder(), TOK, n_tasks=6)
        u["stamp"].pop("code_commit", None)
        out[f"{seed}-{c}"] = hashlib.sha256(json.dumps(u, sort_keys=True, default=str).encode()).hexdigest()
print(json.dumps(out))
"""
    def run(src):
        r = subprocess.run([sys.executable, "-I", "-c", f"import sys; sys.path.insert(0, {str(src)!r}); {script}"],
                           capture_output=True, text=True, check=True, cwd=tmp_path)
        return json.loads(r.stdout.strip().splitlines()[-1])
    assert run(old / "src") == run(repo / "src")
