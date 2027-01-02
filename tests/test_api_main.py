"""The main DeepSeek experiment: runner rules and analysis, with a fake server, a throw-away repository and made-up scores.
No network, no key, no model. The run tests use development streams in place of the test streams."""
import copy
import importlib.util
import json
import subprocess
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from eem_acc.stage3.agent import loop
from eem_acc.stage3.agent.backend import BagOfWordsEmbedder, StubTokenizer
from eem_acc.stage3.apisuite import min_calls
from eem_acc.stage3.apisuite.streams import sample_stream
from eem_acc.stage3.llm import api_main as M
from eem_acc.stage3.llm import api_runner as R
from test_api_runner import KEY, SETTINGS, Server, git, reply

ROOT = Path(__file__).resolve().parents[1]


def _script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "experiments" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


A, cli = _script("analyze_api_main"), _script("run_api_main")
CONFIG = json.loads((ROOT / M.CONFIG).read_text(encoding="utf-8"))
FIVE = ["C0", "C1", "C2", "DR", "DRC"]


# --------------------------------------------------------------------------------------------------------- the real plan
def test_config_is_the_approved_plan():
    runs = CONFIG["runs"]
    assert set(runs) == set(M.KINDS) and isinstance(CONFIG["test_approved"], bool)
    t = runs["test"]
    assert t["seeds"] == list(range(2014, 2034)) and t["split"] == "test" and t["conditions"] == FIVE
    assert (t["max_usd"], t["raise_to"], t["days"], t["steps_extra"], t["n_tasks"]) == (3.0, 6.0, 7, 6, 20)
    r, x = runs["rehearsal"], runs["longer"]
    assert (r["seeds"], r["split"], r["conditions"], r["max_usd"], r["steps_extra"]) == ([1021, 1022], "dev", FIVE, 0.3, 6)
    assert (x["seeds"], x["split"], x["conditions"], x["max_usd"], x["steps_extra"]) == (list(range(1023, 1028)), "dev", ["C0", "C2"], 0.5, 12)
    assert SETTINGS["loop"] == {"k": 5, "k_s": 3, "theta_link": 0.65}


def test_streams_are_the_frozen_ones():
    assert cli.check_streams(CONFIG) == []
    wrong = {"runs": {"rehearsal": CONFIG["runs"]["rehearsal"]}, "stream_sha256": {"1021": "0" * 64}}
    assert [p[:4] for p in cli.check_streams(wrong)] == ["1021", "1022"]


def test_order_is_balanced():
    order = M.balanced_order(CONFIG["runs"]["test"]["seeds"], FIVE)
    assert len(order) == len(set(order)) == 100 and [s for s, _ in order[::5]] == list(range(2014, 2034))
    rows = [[c for _, c in order[i:i + 5]] for i in range(0, 100, 5)]
    assert all(sorted(r) == FIVE for r in rows)
    assert set(Counter((i, c) for r in rows for i, c in enumerate(r)).values()) == {4}           # each position 4 times
    follows = Counter(p for r in rows for p in zip(r, r[1:]))
    assert len(follows) == 20 and set(follows.values()) == {4}                                   # each neighbour 4 times
    assert order == M.balanced_order(list(range(2014, 2034)), FIVE[::-1])
    two = M.balanced_order([1, 2, 3, 4], ["C0", "C2"])
    assert Counter(c for _, c in two[::2]) == {"C0": 2, "C2": 2}


def test_step_limit_changes_only_inside():
    before = loop.MAX_STEPS_EXTRA
    with pytest.raises(ZeroDivisionError), R.step_limit(12):
        assert loop.MAX_STEPS_EXTRA == 13
        1 / 0
    assert loop.MAX_STEPS_EXTRA == before == 7


# --------------------------------------------------------------------------------------------------------------- running
@pytest.fixture
def repo(tmp_path):
    """A repository with a GitHub stand-in, a two-stream 'test' of two arms, and short tasks lists."""
    root = tmp_path / "repo"
    for d in ("src", "experiments", "configs", "docs"):
        (root / d).mkdir(parents=True)
        (root / d / "a.txt").write_text("1")
    config = copy.deepcopy(CONFIG)
    config["test_approved"] = True
    small = {"split": "dev", "seeds": [1002, 1003], "conditions": ["C0", "C2"], "n_tasks": 2, "max_usd": 1.0}
    config["runs"]["test"].update(small, raise_to=2.0)
    config["runs"]["rehearsal"].update(small, conditions=["C0", "C1", "C2"])
    config["runs"]["longer"].update(small, seeds=[1002])
    config["stream_sha256"] = {str(s): sample_stream(s, "dev")["sha256"] for s in (1002, 1003)}
    save(root, config)
    (root / "configs" / "api_run.json").write_text(json.dumps(SETTINGS))
    subprocess.run(["git", "init", "-q", "--bare", "github"], cwd=tmp_path, check=True)
    git(root, "init", "-q", "-b", "main")
    git(root, "remote", "add", "origin", str(tmp_path / "github"))
    commit(root)
    return root


def save(root, config):
    (root / M.CONFIG).write_text(json.dumps(config))


def commit(root, push=True):
    git(root, "add", ".")
    git(root, "commit", "-qm", "x", "--allow-empty")
    if push:
        git(root, "push", "-q", "origin", "main")


def start(repo, kind="test", out=None):
    return M.MainRun.start(kind, repo.parent / "runs", repo, StubTokenizer(), BagOfWordsEmbedder(), SETTINGS,
                           out=(out if out is not None else []).append)


def work(run, server=None, **kw):
    return run.work(KEY, backend_kw={"post": server or Server(), "sleep": lambda s: None}, **kw)


def change(repo, **kw):
    config = json.loads((repo / M.CONFIG).read_text())
    config.update(kw)
    save(repo, config)


def test_the_test_needs_approval_and_a_pushed_commit(repo):
    change(repo, test_approved=False)
    commit(repo)
    with pytest.raises(R.RunError, match="not approved"):
        start(repo)
    change(repo, test_approved="yes")                      # only a real `true` counts
    commit(repo)
    with pytest.raises(R.RunError, match="not approved"):
        start(repo)
    change(repo, test_approved=True)
    commit(repo, push=False)
    with pytest.raises(R.RunError, match="push this commit"):
        start(repo)
    assert not (repo.parent / "runs").exists()
    git(repo, "push", "-q", "origin", "main")
    run = start(repo)
    with pytest.raises(R.RunError, match="already a test run"):
        start(repo)
    with pytest.raises(R.RunError, match="fixed by the plan"):
        work(run, max_usd=5)


def test_progress_shows_streams_not_arms_or_scores(repo):
    out, server = [], Server()
    run = start(repo, "rehearsal", out)
    s = work(run, server)
    assert len(out) == 2 and out[0].startswith("stream 1 of 2 finished. Counted") and out[1].startswith("stream 2 of 2")
    assert not any(w in " ".join(out) for w in ("C0", "C1", "C2", "solved", "success"))
    assert (s["streams_finished"], s["units_to_do"], s["units_given_up"], s["state"]) == (2, 0, 0, "open")
    assert s["counted_usd"] == pytest.approx(0.0001 * len(server.bodies))
    u = R.read_json(run.unit_path(1002, "C1"))
    assert u["steps_extra"] == 6 and u["calls_located"]


def test_status_hides_the_cost_of_a_stream_that_is_still_going(repo, capsys):
    run = start(repo)
    with pytest.raises(KeyboardInterrupt):
        work(run, Server(bad={7: KeyboardInterrupt()}))    # stream 1: 4 calls; stream 2: one arm done, one going
    s = run.status()
    assert (s["streams_finished"], s["units_to_do"]) == (1, 1) and s["counted_usd"] == pytest.approx(0.0004)
    cli.show(s)
    text = capsys.readouterr().out
    assert "C0" not in text and "C2" not in text and "1 of 2 streams" in text and "continue test" in text


def test_limit_is_raised_once_and_covers_all_runs(repo):
    run = start(repo)
    with pytest.raises(R.PriceChanged):
        work(run, Server(answer=reply(cost=0.9)))          # $0.90 spent, then void
    run.void("wrong price")
    second = start(repo)
    with pytest.raises(R.BudgetExceeded):
        second._ledger().start(0.2)                        # 0.9 + 0.2 > 1.0
    assert second._ledger().total == pytest.approx(0.9)
    assert second.raise_limit() == 2.0 and second.limit() == 2.0
    with pytest.raises(R.RunError, match="already raised"):
        second.raise_limit()
    assert work(second)["units_to_do"] == 0
    with pytest.raises(R.RunError, match="no higher limit"):
        start(repo, "rehearsal").raise_limit()


def test_two_voided_tests_end_it(repo):
    for _ in range(2):
        run = start(repo)
        run.void("wrong code")
        with pytest.raises(R.RunError, match="void"):
            work(run)
    with pytest.raises(R.RunError, match="voided twice"):
        start(repo)


def test_deadline_counts_from_the_first_call_of_any_run(repo):
    first = start(repo)
    with pytest.raises(KeyboardInterrupt):
        work(first, Server(bad={2: KeyboardInterrupt()}))
    log = first.folder / "ledger.jsonl"
    rows = [json.loads(x) for x in log.read_text().splitlines()]
    rows[0]["t"] = (datetime.now().astimezone() - timedelta(days=7, minutes=1)).isoformat()
    log.write_text("".join(json.dumps(r) + "\n" for r in rows))
    first.void("wrong code")
    second, server = start(repo), Server()
    with pytest.raises(M.DeadlinePassed):
        work(second, server)
    assert not server.bodies and second.close_reason() == second.status()["close_reason"] == "7 days have passed"
    assert R.read_jsonl(second.attempts) == []             # a late `continue` must not make a stream count as started


def test_closing_needs_one_of_the_planned_reasons(repo):
    run = start(repo)
    with pytest.raises(R.RunError, match="does not allow closing"):
        run.close()
    with pytest.raises(KeyboardInterrupt):
        work(run, Server(bad={3: KeyboardInterrupt()}))
    for why in (None, "I want to stop"):
        with pytest.raises(R.RunError, match="does not allow closing"):
            run.close(why)
    with pytest.raises(R.WrongServer):
        work(run, Server(answer=reply(model="deepseek/other")))
    with pytest.raises(R.RunError, match="does not allow closing"):
        run.close()
    assert "other model" in run.close_reason("other model")
    work(run)
    listed = run.close()
    record = json.loads(listed.read_text())
    assert record["reason"] == "all units are finished or given up" and len(record["files"]) == 3 + 4
    assert record == R.read_json(run.folder / "closed.json")
    with pytest.raises(R.RunError, match="closed"):
        work(run)
    with pytest.raises(R.RunError, match="closed"):
        run.close()


def test_closing_at_the_spend_limit(repo):
    run = start(repo)
    with pytest.raises(R.BudgetExceeded):
        work(run, _spend(run))
    assert run.close_reason() == "the spend limit was reached"
    run.raise_limit()
    with pytest.raises(R.RunError, match="does not allow closing"):                  # raised, so the run goes on
        run.close()


def _spend(run):
    """Fills the ledger to just under the limit, as many real calls would."""
    led = run._ledger()
    led.end(led.start(0.9999, unit="1002-C0", attempt=0), 0.9999)
    return Server()


def test_a_run_on_test_streams_is_refused_by_the_ordinary_runner(repo):
    run = start(repo)
    spec = R.read_json(run.folder / "run.json")
    R.write_json(run.folder / "run.json", {**spec, "split": "test"})
    with pytest.raises(R.RunError, match="not a run on dev streams"):
        R.Run(run.folder, repo, StubTokenizer(), BagOfWordsEmbedder())


def test_follow_up_needs_a_closed_test_and_gives_more_steps(repo):
    with pytest.raises(R.RunError, match="only after the test is closed"):
        start(repo, "longer")
    test = start(repo)
    work(test)
    test.close()
    longer = start(repo, "longer")
    work(longer)
    stream = sample_stream(1002, "dev")
    for run, extra in ((test, 6), (longer, 12)):
        u = R.read_json(run.unit_path(1002, "C0"))
        assert u["steps_extra"] == extra
        assert [t["max_steps"] for t in u["tasks"]] == [min_calls(t) + 1 + extra for t in stream["tasks"][:2]]
    (repo / "src" / "a.txt").write_text("2")
    longer.void("x")
    commit(repo)
    with pytest.raises(R.RunError, match="differs"):       # the follow-up must use the test's code
        start(repo, "longer")


# ------------------------------------------------------------------------------------------------------ files to analysis
def publish(repo):
    commit(repo)


def test_analysis_needs_the_published_list_and_untouched_files(repo):
    run = start(repo)
    work(run)
    with pytest.raises(R.RunError, match="closed and not void"):
        A.load(run.folder, repo, True)
    run.close()
    with pytest.raises(R.RunError, match="not on GitHub"):
        A.load(run.folder, repo, True)
    publish(repo)
    data = A.load(run.folder, repo, True)
    assert set(data["units"]) == {(s, c) for s in (1002, 1003) for c in ("C0", "C2")} and data["started"] == [1002, 1003]
    text = A.report(A.analyse(data))
    assert "| C0 | 2 | 0/4 |" in text
    path = run.unit_path(1002, "C2")
    good = path.read_bytes()
    path.write_bytes(good.replace(b'"success": false', b'"success": true', 1))
    with pytest.raises(R.RunError, match="listed when the run was closed"):
        A.load(run.folder, repo, True)
    path.write_bytes(good)
    (run.folder / "units" / "1003-C0.json").rename(run.folder / "1003-C0.json")       # a file that went missing
    with pytest.raises(R.RunError, match="listed when the run was closed"):
        A.load(run.folder, repo, True)


def test_started_means_a_request_was_sent(repo):
    """A stream that lost both units counts as started; one whose first request was never sent does not."""
    run = start(repo, "rehearsal")
    with pytest.raises(KeyboardInterrupt):
        work(run, Server(bad={1: KeyboardInterrupt()}))
    data = A.load(run.folder, repo, False)
    assert data["units"] == {} and data["started"] == [1002]
    with open(run.attempts, "a") as fh:
        fh.write(json.dumps({"event": "start", "unit": "1003-C0", "attempt": 1}) + "\n")
    assert A.load(run.folder, repo, False)["started"] == [1002]


def test_cost_comes_from_the_ledger(repo):
    """Billed failures and unknown costs belong to the unit; earlier attempts are shown apart."""
    run = start(repo, "rehearsal")
    with pytest.raises(KeyboardInterrupt):
        work(run, Server(bad={2: KeyboardInterrupt()}))    # first unit: one paid call and one of unknown cost, lost
    work(run, Server(bad={1: OSError("reset")}))
    data = A.load(run.folder, repo, False)
    first = data["units"][run._order()[0]]
    bounds = [x["bound"] for x in R.read_jsonl(run.folder / "ledger.jsonl") if x["event"] == "start"]
    assert first["cost_of_lost_attempts"] == pytest.approx(0.0001 + bounds[1]) and first["calls_of_unknown_cost"] == 2
    assert first["cost"] == pytest.approx(0.0002 + bounds[2])
    arms = A.analyse(data)["arms"].values()
    assert sum(a["cost"] + a["cost_of_lost_attempts"] for a in arms) == pytest.approx(data["counted_usd"])


def test_only_the_analysis_script_may_change_after_the_run(repo):
    run = start(repo, "rehearsal")
    work(run)
    (repo / M.ANALYSIS).write_text("corrected")
    commit(repo)
    data = A.load(run.folder, repo, False)
    assert data["analysis_changed"] and "changed after the freeze" in A.report(A.analyse(data))
    (repo / "src" / "a.txt").write_text("2")
    commit(repo)
    with pytest.raises(R.RunError, match="src/a.txt"):
        A.load(run.folder, repo, False)


def test_list_on_github_must_be_the_runs_list(repo):
    run = start(repo)
    work(run)
    listed = run.close()
    listed.write_text(json.dumps({**json.loads(listed.read_text()), "reason": "other"}))
    commit(repo)
    with pytest.raises(R.RunError, match="equals the run's own list"):
        A.load(run.folder, repo, True)


def test_continue_needs_the_commit_on_github(repo):
    run, server = start(repo), Server()
    git(repo, "update-ref", "-d", "refs/remotes/origin/main")
    with pytest.raises(R.RunError, match="not on GitHub"):
        work(run, server)
    assert not server.bodies


def test_wrong_stream_fingerprints_stop_before_paying(repo):
    change(repo, stream_sha256={"1002": "0" * 64})
    commit(repo)
    with pytest.raises(R.RunError, match="not the ones"):
        start(repo)
    assert not (repo.parent / "runs").exists()


def test_the_test_phase_uses_test_streams(repo):
    """Streams the Qwen study already used, and the fake server."""
    config = json.loads((repo / M.CONFIG).read_text())
    config["runs"]["test"].update(split="test", seeds=[2012, 2013])
    config["stream_sha256"] = {str(s): sample_stream(s, "test")["sha256"] for s in (2012, 2013)}
    save(repo, config)
    commit(repo)
    run = start(repo)
    work(run)
    run.close()
    commit(repo)
    assert len(A.load(run.folder, repo, True)["units"]) == 4


def test_price_above_the_cap_closes_the_run(repo):
    run = start(repo)
    with pytest.raises(R.PriceChanged):
        work(run, Server(answer=reply(cost=0.9)))
    with pytest.raises(R.RunError, match="close the run"):
        work(run)
    assert run.close_reason() == run.status()["close_reason"] == "a call cost more than the price cap allows"


@pytest.mark.parametrize("bad, allowed", [
    ((400, b'{"error": {"code": 400, "message": "not a valid model ID"}}'), True),
    ((404, b'{"error": {"code": 404, "message": "no endpoints"}}'), True),
    ((200, b'{"error": {"code": 502, "message": "provider error"}}'), True),
    ((403, b'{"error": {"code": 403, "message": "Key limit exceeded"}}'), False),
    ((402, b'{"error": {"code": 402, "message": "no credit"}}'), False), (OSError("offline"), False)])
def test_provider_gone_is_an_answer_about_the_model(repo, bad, allowed):
    run = start(repo)
    with pytest.raises(R.ApiError):
        work(run, Server(bad={i: bad for i in range(1, 30)}))
    if allowed:
        assert "gone" in run.close_reason("gone")
    with pytest.raises(R.RunError, match="does not allow closing"):
        run.close_reason("gone" if not allowed else " ")


def test_raise_survives_a_torn_line(repo):
    run = start(repo)
    run.attempts.write_text('{"event": "sta')
    assert run.raise_limit() == run.limit() == 2.0


def test_a_lost_file_is_not_paid_again(repo):
    run, server = start(repo), Server()
    work(run, server)
    run.unit_path(1002, "C0").unlink()
    out = []
    run.out = out.append
    s = work(run, server)
    assert len(server.bodies) == 8 and "1002-C0" in out[0] and (s["units_to_do"], s["units_given_up"]) == (0, 1)


def test_a_damaged_file_does_not_block_the_other_units(repo):
    run = start(repo)
    with pytest.raises(KeyboardInterrupt):
        work(run, Server(bad={5: KeyboardInterrupt()}))    # the first stream is finished
    path = run.unit_path(1002, "C2")
    path.write_text("")
    with pytest.raises(R.RunError, match="not paid again"):
        work(M.MainRun(run.folder, repo, run.tok, run.emb, lambda s: None))
    path.unlink()
    s = work(M.MainRun(run.folder, repo, run.tok, run.emb, lambda s: None))
    assert (s["streams_finished"], s["units_given_up"], s["units_to_do"]) == (2, 1, 0)
    run.close()
    commit(repo)
    data = A.load(run.folder, repo, True)
    assert len(data["units"]) == 3 and data["started"] == [1002, 1003]               # the worst case covers it


def test_a_corrected_analysis_does_not_block_continue(repo):
    run = start(repo)
    with pytest.raises(KeyboardInterrupt):
        work(run, Server(bad={2: KeyboardInterrupt()}))
    (repo / M.ANALYSIS).write_text("corrected")
    commit(repo)
    assert work(run)["units_to_do"] == 0
    (repo / "src" / "a.txt").write_text("2")
    commit(repo)
    with pytest.raises(R.RunError, match="src/a.txt"):
        work(run)


def test_close_keeps_a_unit_that_was_written_but_not_renamed(repo):
    run = start(repo)
    work(run)
    path = run.unit_path(1003, "C2")
    path.rename(path.with_name(f".{path.name}.abc.tmp"))
    run.close()
    assert path.exists() and "units/1003-C2.json" in R.read_json(run.folder / "closed.json")["files"]


def test_stop_messages_show_no_amount(repo):
    run = start(repo)
    with pytest.raises(R.BudgetExceeded) as e:
        work(run, _spend(run))
    assert "$" not in str(e.value) and "0." not in str(e.value)


@pytest.mark.parametrize("edit, match", [
    (lambda u: u["calls"][0].update(provider="Other"), "provider and model"),
    (lambda u: u["calls"][0].update(model="other"), "provider and model"),
    (lambda u: u["stamp"].update(spec_sha256="0"), "code and stream"),
    (lambda u: u["stamp"].update(code_commit="0"), "code and stream"),
    (lambda u: u["stamp"]["params"].update(k=4), "parameters"),
    (lambda u: u["stamp"].update(embedder="bow"), "embedder"),
    (lambda u: u["tasks"][0].update(max_steps=99), "step limits"),
    (lambda u: u["tasks"].reverse(), "tasks"),
    (lambda u: u.update(condition="C2"), "identity"),
    (lambda u: u.update(run_id="other"), "identity")])
def test_wrong_units_stop_the_analysis(repo, edit, match):
    run = start(repo, "rehearsal")
    work(run)
    A.load(run.folder, repo, False)
    path = run.unit_path(1002, "C0")
    u = R.read_json(path)
    edit(u)
    R.write_json(path, u)
    with pytest.raises(R.RunError, match=match):
        A.load(run.folder, repo, False)


def test_the_plan_in_the_run_must_be_the_plan_in_the_config(repo):
    run = start(repo, "rehearsal")
    work(run)
    spec = R.read_json(run.folder / "run.json")
    R.write_json(run.folder / "run.json", {**spec, "seeds": [1002]})
    with pytest.raises(R.RunError, match="seeds is as in the plan"):
        A.load(run.folder, repo, False)


def test_no_void_after_the_analysis(repo):
    run = start(repo)
    (run.folder / "analysis").mkdir()
    with pytest.raises(R.RunError, match="already analysed"):
        run.void("the result is bad")


def test_check_of_the_rehearsal_shows_no_scores(repo, monkeypatch, capsys):
    (repo / "results" / "api_main").mkdir(parents=True)
    run = M.MainRun.start("rehearsal", repo / "results" / "api_main", repo, StubTokenizer(), BagOfWordsEmbedder(), SETTINGS,
                          out=lambda s: None)
    work(run)
    monkeypatch.setattr(A, "ROOT", repo)
    assert A.main(["check", "rehearsal"]) == 0
    text = capsys.readouterr().out
    assert "All checks passed for 6 units" in text and "LOOK AT THIS" in text        # an agent that only finishes has no notes
    assert "Solved" not in text and "0/" not in text and not (run.folder / "analysis").exists()
    assert A.main(["run", "rehearsal"]) == 1 and A.main(["check", "test"]) == 1


# ----------------------------------------------------------------------------------------------- tests with known answers
STREAMS = list(range(2014, 2034))


def scores(**arms):
    """Per arm a list of 20 scores; None: the unit is missing."""
    return {(s, c): v for c, vs in arms.items() for s, v in zip(STREAMS, vs) if v is not None}


def test_known_p_values():
    t = A.tests(scores(C0=[16] * 20, C1=[18] * 20, C2=[20] * 20, DRC=[20] * 20), STREAMS, 20)
    assert t["H1"]["p"] == 2 ** -20 and t["H1"]["supported"] and t["H1"]["p_complete"] == t["H1"]["p_worst_case"]
    assert t["S1"]["p"] == 2 ** -20 and t["S1"]["p_holm"] == 2 ** -19 and t["S1"]["supported"]
    assert t["S2"]["p"] == 1 and t["S2"]["untied"] == 0 and not t["S2"]["supported"]
    five = A.one_test(scores(C2=[11] * 5 + [10] * 15, C0=[10] * 20), STREAMS, "C2", "C0", 20)
    assert five["p"] == 2 ** -5 and five["untied"] == 5                 # 1/32 = 0.031: not enough
    assert A.one_test(scores(C2=[11] * 6 + [10] * 14, C0=[10] * 20), STREAMS, "C2", "C0", 20)["p"] == 2 ** -6


def test_level_is_0025():
    t = A.tests(scores(C0=[10] * 20, C1=[10] * 20, C2=[11] * 5 + [10] * 15, DRC=[10] * 20), STREAMS, 20)
    assert t["H1"]["p"] == 1 / 32 and not t["H1"]["supported"]


def test_a_comparison_without_a_test_is_not_supported_and_costs_the_other_one_its_share():
    c1 = [19] * 6 + [20] * 14                              # p = 1/64
    t = A.tests(scores(C0=[10] * 20, C1=c1, C2=[20] * 20, DRC=[10] * 9 + [None] * 11), STREAMS, 20)
    assert t["S2"]["p"] is None and not t["S2"]["supported"]
    assert t["S1"]["p_holm"] == 1 / 32 and not t["S1"]["supported"]


def test_h1_must_pass_in_both_ways_and_opens_the_others():
    """Complete streams: +1 in all 18, p = 2^-18. Worst case: two streams of -20, and H1 falls."""
    c2 = [20] * 18 + [None, None]
    t = A.tests(scores(C0=[19] * 20, C1=[10] * 20, C2=c2, DRC=[10] * 20), STREAMS, 20)
    h = t["H1"]
    assert h["p_complete"] == 2 ** -18 and h["p_worst_case"] > 0.5 and h["p"] == h["p_worst_case"] and not h["supported"]
    assert h["streams"] == 18 and h["started"] == 20
    assert all(t[k]["p"] is None and not t[k]["supported"] for k in ("S1", "S2"))
    t = A.tests(scores(C0=[19] * 20, C1=[10] * 20, C2=c2, DRC=[10] * 20), STREAMS[:18], 20)      # never started: no worst case
    assert t["H1"]["supported"] and t["S1"]["supported"] and t["S2"]["supported"]


def test_worst_case_for_each_missing_arm():
    full = dict(C0=[10] * 20, C1=[10] * 20, C2=[15] * 20, DRC=[10] * 20)
    for arm_, name in (("C0", "H1"), ("C1", "S1"), ("DRC", "S2")):
        t = A.tests(scores(**{**full, arm_: [None] + full[arm_][1:]}), STREAMS, 20)
        want = A.sign_flip_one_sided([15 - 20] + [5] * 19)
        assert t[name]["p_worst_case"] == want > t[name]["p_complete"] and t[name]["p"] == want
    t = A.tests(scores(**{**full, "C0": [None] + [10] * 19, "C2": [None] + [15] * 19}), STREAMS, 20)
    assert t["H1"]["p_worst_case"] == A.sign_flip_one_sided([-20] + [5] * 19)                    # both missing
    t = A.tests(scores(**full), STREAMS, 20)                                                     # a missing DR unit: no effect
    assert t["H1"]["p"] == t["H1"]["p_complete"] == 2 ** -20


def test_fewer_than_ten_streams_no_test():
    c2 = [20] * 9 + [None] * 11
    t = A.tests(scores(C0=[1] * 20, C1=[1] * 20, C2=c2, DRC=[1] * 20), STREAMS[:9], 20)
    assert t["H1"]["p"] is None and not any(v["supported"] for v in t.values())
    assert A.one_test(scores(C2=[20] * 10 + [None] * 10, C0=[1] * 20), STREAMS[:10], "C2", "C0", 20)["p"] == 2 ** -10


def test_holm_uses_the_used_p_values():
    c1 = [19] * 6 + [20] * 14                              # p = 1/64: 0.0156 * 2 = 0.031 > 0.025
    t = A.tests(scores(C0=[10] * 20, C1=c1, C2=[20] * 20, DRC=c1), STREAMS, 20)
    assert t["S1"]["p"] == 1 / 64 and t["S1"]["p_holm"] == 1 / 32 and not t["S1"]["supported"]
    t = A.tests(scores(C0=[10] * 20, C1=c1, C2=[20] * 20, DRC=[10] * 20), STREAMS, 20)
    assert t["S2"]["supported"] and t["S1"]["p_holm"] == 1 / 64 and t["S1"]["supported"]         # second step: 0.025


def _unit(tasks, **kw):
    call = {"cost": 0.001, "n_in": 100, "n_out": 10, "cached_tokens": 50}
    return {"seed": 1002, "condition": "C2", "tasks": tasks, "calls": [call] * 3, "steps": [
        {"action": "get_api_docs", "retrieved": [1]}, {"action": "x", "retrieved": []}], "attempt": 1,
        "note_events": [{"event": "create"}, {"event": "merge"}], **kw}


def test_measures_of_one_unit():
    stream = sample_stream(1002, "dev")
    at = [sorted(A_ops) for A_ops in (_drifted(stream, i) for i in range(4))]
    op = next(o for o in at[0] if all(o in x for x in at))
    lim = [min_calls(t) + 1 for t in stream["tasks"]]
    t = [{"task": i, "success": i != 2, "steps": lim[i] + i, "reason": "success" if i != 2 else "max_steps", "api_calls": 2,
          "exposures_planned": [op], "first_call": {op: k} if k else {}} for i, k in enumerate(["drift", "drift", None, "ok"])]
    m = A.measure(_unit(t), stream)
    assert (m["solved"], m["repeat_failed"], m["repeat_n"], m["planned_not_called"]) == (3, 1, 2, 1)
    assert m["planned_n"] == 4
    assert [r["group"] for r in m["rows"]] == ["new", "repeated", "repeated", "repeated"] and [r["extra"] for r in m["rows"]] == [0, 1, 2, 3]
    m.update(cost=0.003, cost_of_lost_attempts=0.001, calls_of_unknown_cost=1)
    assert (m["lookups"], m["notes_made"], m["steps_with_memory_shown"], m["cached"]) == (1, 1, 1, 150)
    assert A.by_limit({(1002, "C2"): m}, ["C2"], 3) == {"C2": {0: 1, 1: 2, 2: 2, 3: 3}}
    a = A.arm({(1002, "C2"): m}, "C2")
    assert a["solved_by_exposure"] == {"new": [1, 1], "repeated": [2, 3]} and a["reasons"] == {"max_steps": 1, "success": 3}
    assert a["solved_by_position"] == {"01-05": [3, 4]} and a["cost_per_solved_task"] == pytest.approx(0.001)
    other = copy.deepcopy(m)
    other["rows"][0]["steps"] += 2
    other["steps"] += 2
    other["solved"], other["repeat_failed"] = 2, 2
    p = A.pair({(1002, "C2"): m, (1002, "C0"): other, (1003, "C2"): m}, [1002, 1003], "C2", "C0")
    assert p["solved"] == {"streams": 1, "mean": 1.0, "ci95": None} and p["repeated_mistake_share"]["mean"] == -0.5
    assert p["steps_per_task_solved_by_both"]["mean"] == pytest.approx(-2 / 3)
    assert p["steps_per_task"]["mean"] == pytest.approx(-2 / 4)                       # C2 needs fewer: negative
    assert A.exposure_group({"exposures_planned": ["a", "b"]}, {"a"}) == "mixed" and A.exposure_group({"exposures_planned": []}, {"a"}) == "none"


def _drifted(stream, i):
    from eem_acc.stage3.analysis.mechanism import op_pairs
    return set(op_pairs(stream, i))


def _made_up(kind, conds, seeds, solved):
    """A loaded run in which an arm solves the first `solved[arm]` tasks of each stream."""
    def unit(n):
        rows = [{"ok": i < n, "steps": 5, "extra": 3 if i < n else 6, "group": "new", "changed": 2,
                 "reason": "success" if i < n else "max_steps"} for i in range(20)]
        return {k: 1 for k in ("steps", "api_calls", "llm_calls", "tok_in", "tok_out", "cached", "lookups", "repeat_failed", "repeat_n",
                               "planned_n", "planned_not_called", "context_limit", "calls_of_unknown_cost")} | {
            "solved": n, "rows": rows, "cost": 0.01, "cost_of_lost_attempts": 0.0}
    return {"spec": {"run_id": "x", "kind": kind, "conditions": conds, "seeds": seeds, "steps_extra": 6, "n_tasks": 20},
            "units": {(s, c): unit(solved[c]) for s in seeds for c in conds}, "started": seeds, "calls_not_located": [],
            "analysis_commit": "c" * 40, "analysis_changed": False, "counted_usd": 1.0}


def test_report_holds_everything_the_plan_promises():
    r = A.analyse(_made_up("test", FIVE, STREAMS, {"C0": 15, "C1": 19, "C2": 20, "DR": 20, "DRC": 17}))
    text = A.report(r)
    assert r["too_easy"] == ["C2"] and r["tests"]["H1"]["supported"] and "gap_at_most_one" not in r
    for part in ("| C0 | 20 | 300/400 |", "| H1 | C2 > C0 | 20 | 20 |", "C2 - DR per stream: +0, +0", "C2's worst stream: 20",
                 "Smallest detectable", "max_steps 100", "Solved by exposure: new 300/400", "Solved by changed operations: 2 300/400",
                 "Solved by position: 01-05 100/100", "| Arm | +0 | +1 | +2 | +3 |", "| C0 | 0 | 0 | 0 | 300 | 300 | 300 | 300 |",
                 "At 98% or more: C2.", "All requests of the run: $1.0000"):
        assert part in text, part
    assert "changed after the freeze" not in text


@pytest.mark.parametrize("c0, close", [(18, True), (19, True), (17, False)])
def test_reading_of_the_follow_up(c0, close):
    r = A.analyse(_made_up("longer", ["C0", "C2"], [1, 2], {"C0": c0, "C2": 19}))
    assert r["gap_at_most_one"] is close and ("needs fewer steps" in A.report(r)) is close and "tests" not in r


def test_memory_signs():
    good = {"notes_made": 3, "steps_with_memory_shown": 9, "context_limit": 0, "reflections_skipped": 0}
    units = {(1, "C1"): good, (1, "C2"): good, (2, "C1"): good, (2, "C2"): {**good, "steps_with_memory_shown": 0}}
    one, two = A.memory_signs({"units": units})
    assert one.startswith("C1: 6 notes made, shown in 18 steps") and one.endswith("good") and two.endswith("LOOK AT THIS")
