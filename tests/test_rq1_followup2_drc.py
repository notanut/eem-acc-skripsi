"""RQ1 follow-up 2 arm DRC (docs/rq1_followup2_design.md): C0 plus a forced, charged documentation lookup after the
first non-transient error on an operation in a task (one step, one API call, no LLM call)."""
import dataclasses
import json
from pathlib import Path

import pytest

from eem_acc.stage3.agent import prompts as P
from eem_acc.stage3.agent.backend import BagOfWordsEmbedder, StubTokenizer
from eem_acc.stage3.agent.loop import (LOOKUP_CONDITIONS, LOOKUP_THOUGHT, LOOKUP_THOUGHT_SHA256, REFRESH_CONDITIONS,
                                       lookup_envelope, run_rq1_unit)
from eem_acc.stage3.agent.memory import CONDITIONS, make_memory
from eem_acc.stage3.agent.scripted import ScriptedBackend
from eem_acc.stage3.apisuite import ApiSuite, World, sample_stream

from test_rq1_followup_dr import ListBackend, _drifted, env_json

TOK = StubTokenizer()
FIN = env_json("finish", {"summary": "x"})


def _unit(cond, replies, seed=1000, n_tasks=1):
    spec = sample_stream(seed, "dev")
    b = ListBackend(replies)
    return spec, run_rq1_unit(spec, cond, b, BagOfWordsEmbedder(), TOK, n_tasks=n_tasks), b


def _agent(pair_ids, style, replies, inst=None):
    """One task of a DRC agent on a suite with the given drift pairs; returns (result, suite, inst, backend)."""
    from test_s31_suite import _world
    from eem_acc.env.vtime import run_virtual
    from eem_acc.stage3.agent.loop import Agent, DirectDispatcher, LoopConfig
    from eem_acc.stage3.apisuite.docs import documented_all
    from eem_acc.stage3.apisuite.ops import OP_NAMES
    inst = inst or sample_stream(1000, "dev")["tasks"][0]
    spec = {"styles": {op: style for op in OP_NAMES}, "drift_schedule": [[0, list(pair_ids)]], "tasks": [inst]}
    s = ApiSuite(_world(), spec)
    b = ListBackend(replies)
    a = Agent(0, b, TOK, make_memory("DRC", BagOfWordsEmbedder(), TOK), DirectDispatcher(s),
              dataclasses.replace(LoopConfig(), condition="DRC"), lambda ti: documented_all())
    res = run_virtual(a.run_task(inst))
    res["_vocab"] = set(a.vocab)
    return res, s, inst, b


def test_drc_is_a_condition_with_no_memory_and_no_refresh():
    assert "DRC" in CONDITIONS and "DRC" in LOOKUP_CONDITIONS and "DRC" not in REFRESH_CONDITIONS
    m = make_memory("DRC", BagOfWordsEmbedder(), TOK)
    assert type(m) is type(make_memory("C0", BagOfWordsEmbedder(), TOK)) and m.reflection_mode is None


def test_envelope_is_the_agents_own_reply_format():
    env = lookup_envelope("pay_order")
    assert env == json.dumps({"thought": LOOKUP_THOUGHT, "action": "get_api_docs", "args": {"operation": "pay_order"}})
    assert env.startswith('{"thought": "[automatic] ') and ', "action": "get_api_docs", "args": {"operation": ' in env
    from eem_acc.stage3.feasibility import parse_action
    assert parse_action(env)["action"] == "get_api_docs"


def test_forced_lookup_after_an_error_costs_a_step_and_an_api_call_but_no_llm_call():
    spec = sample_stream(1000, "dev")
    op = _drifted(spec)
    _, u, b = _unit("DRC", [env_json(op, {"x": 1}), FIN])
    s0, s1, s2 = u["steps"][:3]
    assert s0["truth"]["kind"] != "ok" and not s0["transient"] and s0["lookup_due"] is True
    assert s1["forced_lookup"] == s0["canonical_op"] and s1["action"] == "get_api_docs" and s1["llm"] == []
    assert s1["status"] == 200 and s1["k"] == s0["k"] + 1 and s1["step"] == 1 and s2["step"] == 2
    assert len(b.calls) == 2                                            # only two LLM calls: the action and finish
    t = u["tasks"][0]
    assert t["api_calls"] == 2 and t["steps"] == 3
    traj = u["trajectories"][0]
    suite = ApiSuite(World.build(spec), spec)
    docs = suite.docs(s0["canonical_op"], "current", spec["tasks"][0]["index"])
    assert traj[1] == (lookup_envelope(s0["canonical_op"]), "Observation: 200\n" + docs)
    assert "Current documentation of this operation" not in traj[0][1]     # nothing appended to the error (not DR)
    msgs = b.calls[1][1]
    assert msgs[-2] == {"role": "assistant", "content": P.neutral(traj[1][0])}
    assert msgs[-1]["content"] == P.neutral(traj[1][1])
    assert u["stamp"]["lookup_thought_sha256"] == LOOKUP_THOUGHT_SHA256 and "refresh_sha256" not in u["stamp"]


def test_once_per_operation_per_task_and_again_in_the_next_task():
    spec = sample_stream(1000, "dev")
    op = _drifted(spec)
    _, u, b = _unit("DRC", [env_json(op, {"x": 1}), env_json(op, {"x": 2}), FIN,
                            env_json(op, {"x": 1}), FIN], n_tasks=2)
    t0 = [s for s in u["steps"] if s["task"] == spec["tasks"][0]["index"]]
    t1 = [s for s in u["steps"] if s["task"] == spec["tasks"][1]["index"]]
    assert [s.get("forced_lookup") for s in t0] == [None, t0[0]["canonical_op"], None, None]
    assert t0[2]["canonical_op"] == t0[0]["canonical_op"] and t0[2]["truth"]["kind"] != "ok"   # failed again
    assert sum("forced_lookup" in s for s in t0) == 1 and sum(bool(s.get("lookup_due")) for s in t0) == 1
    assert sum("forced_lookup" in s for s in t1) == 1                  # the set resets per task


def test_an_agent_made_lookup_does_not_prevent_the_forced_one():
    spec = sample_stream(1000, "dev")
    op = _drifted(spec)
    _, u, _ = _unit("DRC", [env_json("get_api_docs", {"operation": op}), env_json(op, {"x": 1}), FIN])
    assert u["steps"][0]["action"] == "get_api_docs" and "forced_lookup" not in u["steps"][0]
    assert "forced_lookup" in u["steps"][2]


def test_no_lookup_for_unknown_operations_docs_errors_or_successes():
    _, u, _ = _unit("DRC", [env_json("no_such_op", {"x": 1}), env_json("get_api_docs", {"operation": "nope"}),
                            env_json("get_api_docs", {"operation": "pay_order"}), FIN])
    assert not any("forced_lookup" in s or "lookup_due" in s for s in u["steps"])


def test_trigger_on_the_last_step_gives_no_lookup_and_a_lookup_can_use_the_last_step():
    from eem_acc.stage3.apisuite import min_calls
    from eem_acc.stage3.apisuite.oracle import MAX_STEPS_EXTRA
    spec = sample_stream(1000, "dev")
    op = _drifted(spec)
    n = min_calls(spec["tasks"][0]) + MAX_STEPS_EXTRA
    # n-1 failing calls on other (unknown) routes, then the drifted op on the last step: due, but no lookup
    replies = [env_json("no_such_op", {"i": i}) for i in range(n - 1)] + [env_json(op, {"x": 1})]
    _, u, _ = _unit("DRC", replies)
    st = u["steps"]
    assert len(st) == n and st[-1]["lookup_due"] and not any("forced_lookup" in s for s in st)
    assert u["tasks"][0]["reason"] == "max_steps"
    # the drifted op on the second-to-last step: the forced lookup takes the last step and the task ends
    replies = [env_json("no_such_op", {"i": i}) for i in range(n - 2)] + [env_json(op, {"x": 1})]
    _, u, b = _unit("DRC", replies)
    st = u["steps"]
    assert len(st) == n and st[-1]["forced_lookup"] and u["tasks"][0]["reason"] == "max_steps"
    assert len(b.calls) == n - 1


def test_c0_is_unchanged_until_the_first_lookup_and_has_no_lookup_stamp():
    spec = sample_stream(1000, "dev")
    op = _drifted(spec)
    replies = [env_json(op, {"x": 1}), FIN]
    _, c0, b0 = _unit("C0", list(replies))
    _, drc, b1 = _unit("DRC", list(replies))
    assert "lookup_thought_sha256" not in c0["stamp"] and not any("lookup_due" in s for s in c0["steps"])
    assert b0.calls[0][1] == b1.calls[0][1]
    assert c0["trajectories"][0][0] == drc["trajectories"][0][0]       # C0's error observation, unchanged
    assert c0["stamp"]["prompt_sha256"] == drc["stamp"]["prompt_sha256"] == P.prompt_hash()


def test_drc_without_errors_equals_c0():
    spec = sample_stream(1000, "dev")
    replies = [env_json("get_api_docs", {"operation": "pay_order"}), FIN]
    _, c0, _ = _unit("C0", list(replies))
    _, drc, _ = _unit("DRC", list(replies))
    strip = lambda u: json.dumps({k: v for k, v in u.items() if k != "stamp"}, sort_keys=True, default=str)
    assert strip(c0).replace('"DRC"', '"C0"') == strip(drc).replace('"DRC"', '"C0"')


def test_moved_operation_called_by_its_old_name_triggers_a_lookup_of_the_new_docs():
    from test_s31_suite import DOC_ARGS
    for style in ("informative", "terse"):
        res, s, inst, _ = _agent(["create_ticket:moved"], style,
                                 [env_json("create_ticket", DOC_ARGS["create_ticket"]), FIN])
        st0, st1 = res["steps"][:2]
        assert st0["truth"]["kind"] == "drift" and st1["forced_lookup"] == "create_ticket"
        assert res["traj"][1][1] == "Observation: 200\n" + s.docs("create_ticket", "current", inst["index"])
        assert "open_ticket" in res["traj"][1][1]


def test_unknown_route_with_the_same_terse_404_gives_no_lookup():
    from test_s31_suite import DOC_ARGS
    res, _, _, _ = _agent(["create_ticket:moved"], "terse",
                          [env_json("make_ticket_now", DOC_ARGS["create_ticket"]), FIN])
    assert res["steps"][0]["status"] == 404 and not any("forced_lookup" in s for s in res["steps"])


def test_http_200_error_body_triggers_a_lookup():
    from test_s31_suite import DOC_ARGS
    from eem_acc.stage3.apisuite.drift import SILENT
    pid = next(p for p in sorted(SILENT) if p.startswith("pay_order:"))
    res, _, _, _ = _agent([pid], "informative", [env_json("pay_order", DOC_ARGS["pay_order"]), FIN])
    st0, st1 = res["steps"][:2]
    assert st0["status"] == 200 and st0["truth"]["kind"] == "silent_drift" and st1["forced_lookup"] == "pay_order"


def test_forced_lookup_updates_the_scrub_vocabulary():
    from eem_acc.stage3.agent.scrub import docs_vocabulary
    from test_s31_suite import DOC_ARGS
    res, s, inst, _ = _agent(["create_ticket:moved"], "informative",
                             [env_json("create_ticket", DOC_ARGS["create_ticket"]), FIN])
    assert res["steps"][1]["forced_lookup"]
    voc = docs_vocabulary(s.docs("create_ticket", "current", inst["index"]))
    assert voc and voc <= res["_vocab"]


def test_drc_scripted_stream_runs_and_is_deterministic():
    spec = sample_stream(1000, "dev")
    for mode in ("docs", "memory"):
        a = run_rq1_unit(spec, "DRC", ScriptedBackend(TOK, mode), BagOfWordsEmbedder(), TOK, n_tasks=4)
        b = run_rq1_unit(spec, "DRC", ScriptedBackend(TOK, mode), BagOfWordsEmbedder(), TOK, n_tasks=4)
        strip = lambda u: json.dumps({k: v for k, v in u.items() if k != "stamp"}, sort_keys=True, default=str)
        assert strip(a) == strip(b)
        assert any("forced_lookup" in st for st in a["steps"])


def test_old_arms_equal_the_code_the_dr_units_ran_at(tmp_path):
    """Scripted C0-C3, R and DR units (both scripted modes, two seeds) give the same payloads (code_commit removed)
    with the code of commit 2134dcd (the DR units' commit, unpacked with git archive) as with this checkout."""
    import subprocess
    import sys
    repo = Path(__file__).resolve().parents[1]
    if subprocess.run(["git", "cat-file", "-e", "2134dcd^{commit}"], cwd=repo).returncode:
        pytest.skip("commit 2134dcd is not in this checkout")
    old = tmp_path / "old"
    old.mkdir()
    arc = subprocess.run(["git", "archive", "2134dcd", "src"], cwd=repo, capture_output=True, check=True).stdout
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
    for mode in ("memory", "docs"):
        for c in ("C0", "C1", "C2", "C3", "R", "DR"):
            u = run_rq1_unit(spec, c, ScriptedBackend(TOK, mode), BagOfWordsEmbedder(), TOK, n_tasks=6)
            u["stamp"].pop("code_commit", None)
            out[f"{seed}-{mode}-{c}"] = hashlib.sha256(json.dumps(u, sort_keys=True, default=str).encode()).hexdigest()
print(json.dumps(out))
"""

    def run(src):
        r = subprocess.run([sys.executable, "-I", "-c", f"import sys; sys.path.insert(0, {str(src)!r}); {script}"],
                           capture_output=True, text=True, check=True, cwd=tmp_path)
        return json.loads(r.stdout.strip().splitlines()[-1])
    assert run(old / "src") == run(repo / "src")
