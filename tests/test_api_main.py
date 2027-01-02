"""The main DeepSeek experiment: runner rules and analysis, with a fake server, a throw-away repository and made-up scores.
No network, no key, no model. The run tests use development streams in place of the test streams."""
import copy
import hashlib
import importlib.util
import json
import shutil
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
    assert CONFIG["rules"] == {"max_reruns": 5, "new_stream_min_usd": 0.15, "new_stream_min_hours": 2}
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


def start(repo, kind="test", out=None, push=True):
    """`push`: the public record of the start goes to the GitHub stand-in, as the user does by hand."""
    run = M.MainRun.start(kind, repo.parent / "runs", repo, StubTokenizer(), BagOfWordsEmbedder(), SETTINGS,
                          out=(out if out is not None else []).append)
    if push and kind in M.PUBLIC:
        commit(repo)
    return run


def void(run, repo, text="2"):
    """Void, repair the code, push."""
    run.void("wrong code")
    (repo / "src" / "a.txt").write_text(text)
    commit(repo)


def relog(run, path):
    """The logged sha256 follows an edited file, so that the other checks are reached."""
    rows = R.read_jsonl(run.attempts)
    for x in rows:
        if x.get("unit") == path.stem and x.get("sha256"):
            x["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    run.attempts.write_text("".join(json.dumps(x) + "\n" for x in rows))


def ends(run, *rows):
    """Adds ends of attempts: (hours ago, result, error, code)."""
    now = datetime.now().astimezone()
    with open(run.attempts, "a") as fh:
        for h, result, error, code in rows:
            fh.write(json.dumps({"event": "start", "t": "", "unit": "1002-C0", "attempt": 1}) + "\n")
            fh.write(json.dumps({"event": "end", "t": (now - timedelta(hours=h)).isoformat(), "unit": "1002-C0", "attempt": 1,
                                 "result": result, "error": error, "code": code}) + "\n")


def first_call(run, **ago):
    """Moves the first request of the ledger into the past."""
    log = run.folder / "ledger.jsonl"
    rows = R.read_jsonl(log)
    rows[0]["t"] = (datetime.now().astimezone() - timedelta(**ago)).isoformat()
    log.write_text("".join(json.dumps(x) + "\n" for x in rows))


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
    void(run, repo)
    second, server = start(repo), Server()
    assert second._ledger().total == pytest.approx(0.9)
    with pytest.raises(R.BudgetExceeded, match="less than .0.15 is left"):           # 0.10 left: no new stream
        work(second, server)
    assert not server.bodies and second.close_reason() == "the spend limit was reached"
    with pytest.raises(R.BudgetExceeded):
        second._ledger().start(0.2, unit="1002-C0")        # 0.9 + 0.2 > 1.0
    assert second.raise_limit() == 2.0 and second.limit() == 2.0
    with pytest.raises(R.RunError, match="already raised"):
        second.raise_limit()
    assert work(second)["units_to_do"] == 0
    with pytest.raises(R.RunError, match="no higher limit"):
        start(repo, "rehearsal").raise_limit()


def test_two_voided_tests_end_it(repo):
    for text in ("2", "3"):
        run = start(repo)
        void(run, repo, text)
        with pytest.raises(R.RunError, match="void"):
            work(run)
    with pytest.raises(R.RunError, match="voided twice"):
        start(repo)


def test_a_repeat_needs_a_public_void_and_changed_code(repo):
    run = start(repo)
    work(run)
    run.close(follow_up=True)
    listed = run.void("I do not like it")
    record = json.loads(listed.read_text())
    assert record["was_closed"] and record["units_complete"] == 4 and len(record["files"]) == 7 and record["counted_usd"] > 0
    with pytest.raises(R.RunError, match="push .*_void.json first"):
        start(repo)
    commit(repo)
    with pytest.raises(R.RunError, match="code is the same"):
        start(repo)
    (repo / M.ANALYSIS).write_text("other")                # a new analysis is no reason to pay again
    commit(repo)
    with pytest.raises(R.RunError, match="code is the same"):
        start(repo)
    (repo / "src" / "a.txt").write_text("2")
    commit(repo)
    second = start(repo)
    work(second)
    second.close(follow_up=False)
    commit(repo)
    data = A.load(second.folder, repo, True)
    data["voided_runs"] = A.voided(repo, repo.parent / "runs", "test")
    text = A.report(A.analyse(data))
    assert f"Voided earlier run {run.folder.name} (4 units" in text and "I do not like it" in text


def test_a_deleted_run_folder_is_noticed(repo):
    """Otherwise the money and the days would start from zero again."""
    run = start(repo)
    work(run)
    shutil.rmtree(run.folder)
    with pytest.raises(R.RunError, match="are missing; restore them"):
        start(repo)
    for f in (repo / M.EVIDENCE).iterdir():                # also if only GitHub still knows it
        f.unlink()
    with pytest.raises(R.RunError, match="are missing; restore them"):
        start(repo)


def test_nothing_is_sent_before_the_start_is_public(repo):
    run, server = start(repo, push=False), Server()
    with pytest.raises(R.RunError, match="nothing was sent. Commit and push"):
        work(run, server)
    commit(repo, push=False)
    with pytest.raises(R.RunError, match="nothing was sent"):
        work(run, server)
    assert not server.bodies
    git(repo, "push", "-q", "origin", "main")
    assert work(run, server)["units_to_do"] == 0 and server.bodies


def test_deadline_counts_from_the_first_call_of_any_run(repo):
    first = start(repo)
    with pytest.raises(KeyboardInterrupt):
        work(first, Server(bad={2: KeyboardInterrupt()}))
    first_call(first, days=7, minutes=1)
    void(first, repo)
    second, server = start(repo), Server()
    with pytest.raises(M.DeadlinePassed):
        work(second, server)
    assert not server.bodies and second.close_reason() == second.status()["close_reason"] == "the 7 days are over"
    assert [x["event"] for x in R.read_jsonl(second.attempts)] == ["stop"]           # no stream counts as started


@pytest.mark.parametrize("hours, runs", [(7 * 24 - 2.1, True), (7 * 24 - 1.9, False)])
def test_a_new_stream_needs_two_hours(repo, hours, runs):
    run = start(repo)
    with pytest.raises(KeyboardInterrupt):
        work(run, Server(bad={5: KeyboardInterrupt()}))    # stream 1 is finished, stream 2 has started
    log = [x for x in R.read_jsonl(run.folder / "ledger.jsonl") if not x.get("unit", "").startswith("1003")]
    (run.folder / "ledger.jsonl").write_text("".join(json.dumps(x) + "\n" for x in log))      # as if it had not
    first_call(run, hours=hours)
    server = Server()
    if runs:
        assert work(run, server)["units_to_do"] == 0
    else:
        with pytest.raises(M.DeadlinePassed, match="less than 2 hours"):
            work(run, server)
        assert not server.bodies and run.close_reason() == "the 7 days are over"


def test_a_started_stream_may_finish_after_the_deadline(repo):
    run = start(repo)
    with pytest.raises(KeyboardInterrupt):
        work(run, Server(bad={2: KeyboardInterrupt()}))
    first_call(run, days=7, hours=1)
    with pytest.raises(R.RunError, match="may still finish"):
        run.close(follow_up=False)
    first_call(run, days=8, hours=1)                       # not for ever: 24 hours
    assert run.close_reason() == "the 7 days are over"
    with pytest.raises(M.DeadlinePassed):
        work(run)
    s = run.status()
    assert (s["streams_finished"], s["units_to_do"]) == (1, 2)


@pytest.mark.parametrize("left, runs", [(0.16, True), (0.14, False)])
def test_a_new_stream_needs_fifteen_cents(repo, left, runs):
    run = start(repo)
    led = run._ledger()
    led.end(led.start(1 - left, unit="1002-C0", attempt=0), 1 - left)
    server = Server()
    if runs:
        assert work(run, server)["units_to_do"] == 0
    else:
        with pytest.raises(R.BudgetExceeded, match="no new stream"):
            work(run, server)
        assert len(server.bodies) == 4                     # the started stream was finished first
        assert A.started_streams(run.folder / "ledger.jsonl") == {1002}


def test_five_restarts(repo):
    run = start(repo)
    bad = (400, b'{"error": {"code": 400}}')
    for _ in range(6):
        assert not run.given_up(run_first(run))
        with pytest.raises(R.ApiError):
            work(run, Server(bad={1: bad}))
    assert run.given_up(run_first(run))


def test_ctrl_c_and_power_cuts_use_no_restart(repo):
    run = start(repo)
    name = run_first(run)
    for i in range(M.MAX_STOPS):
        assert not run.given_up(name) and run.tries().get(name, 0) == 0
        if i % 2:
            with pytest.raises(KeyboardInterrupt):
                work(run, Server(bad={1: KeyboardInterrupt()}))
        else:                                              # a start without an end
            R.append_line(run.attempts, json.dumps({"event": "start", "t": R._now(), "unit": name, "attempt": i + 1}))
    with pytest.raises(R.ApiError):
        work(run, Server(bad={1: (400, b'{"error": {"code": 400}}')}))
    assert run.tries()[name] == 1 and run._stops()[name] == M.MAX_STOPS == 20 and not run.given_up(name)
    with pytest.raises(KeyboardInterrupt):
        work(run, Server(bad={1: KeyboardInterrupt()}))
    assert run.given_up(name)                              # not without end


def test_a_stream_that_began_in_this_session_is_finished(repo):
    """The limit is passed inside stream 2, which began only after the program was started."""
    cost = json.loads(reply()[1])["usage"]["cost"]
    run = start(repo)
    led = run._ledger()
    led.end(led.start(0.85 - 5.5 * cost, unit="1002-C0", attempt=0), 0.85 - 5.5 * cost)
    server = Server()
    assert work(run, server)["units_to_do"] == 0 and len(server.bodies) == 8
    assert 1 - run._ledger().total < 0.15


def test_closing_can_be_repeated_after_a_stop_between_its_two_files(repo, monkeypatch):
    run = start(repo)
    work(run)
    real, calls = M.write_json, []

    def cut(path, obj):
        calls.append(path)
        if len(calls) == 2:
            raise KeyboardInterrupt
        return real(path, obj)
    monkeypatch.setattr(M, "write_json", cut)
    with pytest.raises(KeyboardInterrupt):
        run.close(follow_up=False)
    monkeypatch.setattr(M, "write_json", real)
    listed = run.close(follow_up=False)
    assert R.read_json(listed) == R.read_json(run.folder / "closed.json")
    commit(repo)
    assert len(A.load(run.folder, repo, True)["units"]) == 4


@pytest.mark.parametrize("merged", [False, True])
def test_a_record_deleted_from_github_is_noticed(repo, merged):
    """Otherwise the money and the days of an earlier run would be forgotten."""
    if merged:                                             # the record reached main through a merge
        git(repo, "checkout", "-qb", "side")
    run = start(repo, push=False)
    commit(repo, push=not merged)
    if merged:
        git(repo, "checkout", "-q", "main")
        git(repo, "merge", "-q", "--no-ff", "-m", "m", "side")
        git(repo, "push", "-q", "origin", "main")
    work(run)
    record = repo / M.EVIDENCE / f"test_{run.folder.name}_start.json"
    text = record.read_bytes()
    run.close(follow_up=False)
    record.unlink()
    commit(repo)
    with pytest.raises(R.RunError, match="records were deleted from GitHub.*_start.json"):
        A.load(run.folder, repo, True)
    shutil.rmtree(run.folder)
    with pytest.raises(R.RunError, match="records were deleted from GitHub.*_start.json"):
        start(repo)
    record.write_bytes(text)                               # restored: the lost folder is noticed
    commit(repo)
    with pytest.raises(R.RunError, match="are missing; restore them"):
        start(repo)


def run_first(run):
    return "{}-{}".format(*run._order()[0])


def test_closing_needs_one_of_the_planned_reasons(repo):
    run = start(repo)
    with pytest.raises(R.RunError, match="does not allow closing"):
        run.close(follow_up=True)
    with pytest.raises(KeyboardInterrupt):
        work(run, Server(bad={3: KeyboardInterrupt()}))
    for why in (None, "I want to stop"):
        with pytest.raises(R.RunError, match="does not allow closing"):
            run.close(why, follow_up=True)
    with pytest.raises(R.WrongServer):
        work(run, Server(answer=reply(model="deepseek/other")))
    with pytest.raises(R.RunError, match="does not allow closing"):                  # once is not enough
        run.close("other model", follow_up=True)
    work(run)
    with pytest.raises(R.RunError, match="needs the decision"):
        run.close()
    listed = run.close(follow_up=True)
    record = json.loads(listed.read_text())
    assert record["reason"] == "all units are finished or given up" and len(record["files"]) == 3 + 4 and record["follow_up"] is True
    assert record == R.read_json(run.folder / "closed.json")
    with pytest.raises(R.RunError, match="closed"):
        work(run)
    with pytest.raises(R.RunError, match="closed"):
        run.close(follow_up=True)


def test_closing_at_the_spend_limit(repo):
    run = start(repo)
    with pytest.raises(R.BudgetExceeded):
        work(run, _spend(run))
    assert run.close_reason() == "the spend limit was reached"
    run.raise_limit()
    with pytest.raises(R.RunError, match="does not allow closing"):                  # raised, so the run goes on
        run.close(follow_up=True)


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
    test.close(follow_up=True)
    (repo / "src" / "a.txt").write_text("2")
    commit(repo)
    with pytest.raises(R.RunError, match="differs"):       # the follow-up must use the test's code
        start(repo, "longer")
    (repo / "src" / "a.txt").write_text("1")
    commit(repo)
    longer = start(repo, "longer")
    work(longer)
    stream = sample_stream(1002, "dev")
    for run, extra in ((test, 6), (longer, 12)):
        u = R.read_json(run.unit_path(1002, "C0"))
        assert u["steps_extra"] == extra
        assert [t["max_steps"] for t in u["tasks"]] == [min_calls(t) + 1 + extra for t in stream["tasks"][:2]]


@pytest.mark.parametrize("how", ["no", "folder", "github"])
def test_follow_up_cannot_be_chosen_after_the_result(repo, how):
    test = start(repo)
    work(test)
    test.close(follow_up=how != "no")
    if how == "folder":
        (test.folder / "analysis").mkdir()
    if how == "github":
        test._public("001_analysed", {})
    commit(repo)
    with pytest.raises(R.RunError, match="decision was not to run" if how == "no" else "already analysed"):
        start(repo, "longer")


def test_whole_analysis_of_test_and_follow_up(repo, monkeypatch, capsys):
    """Through the command: decision, numbered results, records."""
    runs_dir = repo / "results" / "api_main"
    monkeypatch.setattr(A, "ROOT", repo)
    monkeypatch.setattr(A, "RUNS", runs_dir, raising=False)
    (repo / ".gitignore").write_text("results/\n")
    commit(repo)
    make = lambda kind: M.MainRun.start(kind, runs_dir, repo, StubTokenizer(), BagOfWordsEmbedder(), SETTINGS, out=lambda s: None)
    test = make("test")
    commit(repo)
    work(test)
    test.close(follow_up=True)
    commit(repo)
    assert A.main(["run", "test"]) == 1 and "Run and close it first" in capsys.readouterr().err
    assert not (test.folder / "analysis").exists()
    longer = make("longer")
    commit(repo)
    work(longer)
    assert A.main(["run", "test"]) == 1 and "Run and close it first" in capsys.readouterr().err       # finished, but still open
    longer.close()
    assert A.main(["run", "test"]) == 1 and "is on GitHub" in capsys.readouterr().err                 # closed, but not public
    commit(repo)
    assert A.main(["run", "test"]) == 0
    text = capsys.readouterr().out
    assert f"Follow-up with a larger step limit: run {longer.folder.name}" in text and "No unit is missing" not in text
    first = (test.folder / "analysis" / "001" / "report.md").read_bytes()
    record = R.read_json(repo / M.EVIDENCE / f"test_{test.folder.name}_001_analysed.json")
    assert record["report_sha256"] == hashlib.sha256(first).hexdigest() and first.decode() in text
    assert A.main(["run", "test"]) == 0                    # a second analysis does not replace the first
    assert (test.folder / "analysis" / "001" / "report.md").read_bytes() == first and (test.folder / "analysis" / "002" / "report.md").exists()
    assert M.record_names(repo, "test", "analysed") == [f"{test.folder.name}_001", f"{test.folder.name}_002"]
    with pytest.raises(R.RunError, match="already analysed"):
        test.void("bad result")
    with pytest.raises(R.RunError, match="can no longer be changed"):
        longer.void("bad result")
    commit(repo)
    assert A.main(["run", "longer"]) == 0 and "| C0 | 1 | 0/2 |" in capsys.readouterr().out


def test_follow_up_that_was_not_run_is_explained(repo):
    runs = repo.parent / "runs"
    test = start(repo)
    work(test)
    test.close(follow_up=True)
    for why in (None, " "):
        with pytest.raises(R.RunError, match="Run and close it first"):
            A.check_follow_up(test.folder, repo, runs, why)
    assert A.check_follow_up(test.folder, repo, runs, "no money") == "planned, but not run: no money"
    closed = R.read_json(test.folder / "closed.json")
    R.write_json(test.folder / "closed.json", {**closed, "follow_up": False})
    assert A.check_follow_up(test.folder, repo, runs, None) == "decided against before the analysis"
    R.write_json(test.folder / "closed.json", {**closed, "follow_up": None})
    with pytest.raises(R.RunError, match="decision on the follow-up was recorded"):
        A.check_follow_up(test.folder, repo, runs, "x")


# ------------------------------------------------------------------------------------------------------ files to analysis
def test_analysis_needs_the_published_list_and_untouched_files(repo):
    run = start(repo)
    work(run)
    with pytest.raises(R.RunError, match="closed and not void"):
        A.load(run.folder, repo, True)
    run.close(follow_up=False)
    with pytest.raises(R.RunError, match="commit and push it first"):
        A.load(run.folder, repo, True)
    commit(repo, push=False)                               # on the laptop only: not enough
    with pytest.raises(R.RunError, match="commit and push it first"):
        A.load(run.folder, repo, True)
    git(repo, "push", "-q", "origin", "main")
    data = A.load(run.folder, repo, True)
    assert set(data["units"]) == {(s, c) for s in (1002, 1003) for c in ("C0", "C2")} and data["started"] == [1002, 1003]
    assert data["missing"] == [] and "| C0 | 2 | 0/4 |" in A.report(A.analyse(data))
    path = run.unit_path(1002, "C2")
    good = path.read_bytes()
    path.write_bytes(good.replace(b'"success": false', b'"success": true', 1))
    with pytest.raises(R.RunError, match="listed when the run was closed"):
        A.load(run.folder, repo, True)
    path.write_bytes(good)
    (run.folder / "units" / "1003-C0.json").rename(run.folder / "1003-C0.json")       # a file that went missing
    with pytest.raises(R.RunError, match="listed when the run was closed"):
        A.load(run.folder, repo, True)


def test_changed_scores_are_noticed_before_and_after_closing(repo):
    run = start(repo, "rehearsal")
    work(run)
    path = run.unit_path(1002, "C2")
    good = path.read_bytes()
    path.write_bytes(good.replace(b'"success": false', b'"success": true', 1))
    for act in (lambda: work(run), run.close):
        with pytest.raises(R.RunError, match="changed after the unit was finished"):
            act()
    with pytest.raises(R.RunError, match="as it was when the unit finished"):
        A.load(run.folder, repo, False)
    path.write_bytes(good)
    assert run.close()


def test_missing_units_are_named_with_their_reason(repo):
    run = start(repo, "rehearsal")
    order = [f"{s}-{c}" for s, c in run._order()]
    bad = (400, b'{"error": {"code": 400, "message": "strange"}}')
    for _ in range(2):
        with pytest.raises(R.ApiError):
            work(run, Server(bad={3 if _ == 0 else 1: bad}))
    run.unit_path(*order[0].split("-")).unlink()
    data = A.load(run.folder, repo, False)
    assert data["units"] == {} and len(data["missing"]) == 4
    want = [f"{order[0]}: finished, but its file is missing", f"{order[1]}: not finished after 2 attempts; the last one ended with error",
            f"{order[2]}: never attempted", "stream 1003: never started"]
    text = A.report(A.analyse(data))
    for w in want:
        assert any(m.startswith(w) for m in data["missing"]) and f"- Missing: {w}" in text, w


@pytest.mark.parametrize("where", ["replace", "start"])
def test_a_file_lock_does_not_lose_a_paid_unit(repo, monkeypatch, where):
    """Another program holds the new file while it is renamed: the attempt ends as an error, the unit is kept."""
    run, server = start(repo), Server()
    real = R.os.replace

    def locked(a, b):
        if "units" in str(b):
            raise PermissionError("locked")
        real(a, b)
    monkeypatch.setattr(R.os, "replace", locked)
    monkeypatch.setattr(R.time, "sleep", lambda s: None)
    monkeypatch.setattr(R.write_json, "__defaults__", (lambda s: None,))
    with pytest.raises(PermissionError):
        work(run, server)
    assert len(server.bodies) == 2 and R.read_jsonl(run.attempts)[-1]["result"] == "error"
    monkeypatch.setattr(R.os, "replace", real)
    if where == "start":                                   # the other program let the rename through after all
        tmp = next((run.folder / "units").glob("*.tmp"))
        tmp.rename(tmp.with_name(tmp.name[1:].split(".json")[0] + ".json"))
    assert work(run, server)["units_to_do"] == 0 and len(server.bodies) == 8          # 4 units of 2 calls: none twice
    run.close(follow_up=False)


def test_logged_hash_is_that_of_the_file(repo, tmp_path):
    sha = R.write_json(tmp_path / "x.json", {"a": "é\n", "b": [1.5]})
    assert sha == hashlib.sha256((tmp_path / "x.json").read_bytes()).hexdigest() and R.read_json(tmp_path / "x.json")["a"] == "é\n"
    assert (tmp_path / "x.json").read_bytes() == json.dumps({"a": "é\n", "b": [1.5]}, indent=1).encode()


def test_a_void_that_was_cut_off_can_be_published(repo):
    run = start(repo)
    run.void("wrong code").unlink()                        # stopped between the two files
    (repo / "src" / "a.txt").write_text("2")
    commit(repo)
    with pytest.raises(R.RunError, match="commit and push"):
        start(repo)
    commit(repo)
    start(repo)


def test_follow_up_cannot_begin_after_the_analysis(repo, capsys):
    test = start(repo)
    work(test)
    test.close(follow_up=True)
    commit(repo)
    longer, server = start(repo, "longer"), Server()
    (test.folder / "analysis").mkdir()
    with pytest.raises(R.RunError, match="can no longer be changed"):
        work(longer, server)
    assert not server.bodies
    (test.folder / "analysis").rmdir()
    with pytest.raises(KeyboardInterrupt):
        work(longer, Server(bad={2: KeyboardInterrupt()}))
    runs = repo.parent / "runs"
    with pytest.raises(R.RunError, match="Run and close it first"):                  # one request is not "run"
        A.check_follow_up(test.folder, repo, runs, None)
    assert A.check_follow_up(test.folder, repo, runs, "no money") == f"begun, but not finished (run {longer.folder.name}): no money"
    (test.folder / "analysis").mkdir()                     # from here on its end could depend on the scores
    for act in (lambda: work(longer, server), longer.close, longer.raise_limit, lambda: longer.void("x")):
        with pytest.raises(R.RunError, match="can no longer be changed"):
            act()
    assert not server.bodies and not (longer.folder / "void.json").exists()
    cli.show(longer.status())
    shown = capsys.readouterr().out
    assert "nothing more is sent" in shown and "next:" not in shown
    (test.folder / "analysis").rmdir()
    assert work(longer, server)["units_to_do"] == 0


def test_a_follow_up_without_its_files_is_not_called_not_run(repo):
    runs = repo.parent / "runs"
    test = start(repo)
    work(test)
    test.close(follow_up=True)
    commit(repo)
    longer = start(repo, "longer")
    work(longer)
    longer.close()
    commit(repo)
    away = repo.parent / "away"
    longer.folder.rename(away)
    with pytest.raises(R.RunError, match="longer run .* are missing; restore them"):
        A.check_follow_up(test.folder, repo, runs, "no time")
    away.rename(longer.folder)
    assert A.check_follow_up(test.folder, repo, runs, "no time") == f"run {longer.folder.name}"


def test_a_second_void_that_was_cut_off_does_not_block_the_analysis(repo):
    runs = repo.parent / "runs"
    test = start(repo)
    work(test)
    test.close(follow_up=True)
    commit(repo)
    start(repo, "longer").void("one")
    commit(repo)
    second = start(repo, "longer")
    second.void("two").unlink()                            # stopped between the two files
    with pytest.raises(R.RunError, match="commit and push it first"):
        A.check_follow_up(test.folder, repo, runs, "no time")
    commit(repo)                                           # the file is there again
    text = A.check_follow_up(test.folder, repo, runs, "no time")
    assert text.startswith("planned, but not run: no time; voided before: ") and "(0 units, one)" in text and "(0 units, two)" in text


def test_an_edited_void_record_is_noticed(repo):
    """The report quotes these records, so a reason that was changed on GitHub must not get into it."""
    runs = repo.parent / "runs"

    def edit(run, kind):
        path = repo / M.EVIDENCE / f"{kind}_{run.folder.name}_void.json"
        good = path.read_bytes()
        path.write_bytes(good.replace(b"wrong code", b"power cut"))
        assert path.read_bytes() != good
        commit(repo)
        return lambda: (path.write_bytes(good), commit(repo))
    first = start(repo)
    void(first, repo)
    test = start(repo)
    work(test)
    test.close(follow_up=True)
    commit(repo)
    restore = edit(first, "test")
    with pytest.raises(R.RunError, match="equals the run's own"):
        A.voided(repo, runs, "test")
    restore()
    assert [v["reason"] for v in A.voided(repo, runs, "test")] == ["wrong code"]
    longer = start(repo, "longer")
    longer.void("wrong code")
    commit(repo)
    restore = edit(longer, "longer")
    with pytest.raises(R.RunError, match="the record of the voided follow-up"):
        A.check_follow_up(test.folder, repo, runs, "no time")
    restore()
    assert "(0 units, wrong code)" in A.check_follow_up(test.folder, repo, runs, "no time")


def test_a_cut_off_void_of_the_test_is_in_the_report(repo, monkeypatch, capsys):
    runs_dir = repo / "results" / "api_main"
    monkeypatch.setattr(A, "ROOT", repo)
    (repo / ".gitignore").write_text("results/\n")
    commit(repo)
    make = lambda: M.MainRun.start("test", runs_dir, repo, StubTokenizer(), BagOfWordsEmbedder(), SETTINGS, out=lambda s: None)
    first = make()
    commit(repo)
    void(first, repo)
    second = make()
    commit(repo)
    work(second)
    second.close(follow_up=False)
    commit(repo)
    first.folder.rename(repo.parent / "away")
    assert A.main(["run", "test"]) == 1 and "are missing; restore them" in capsys.readouterr().err
    (repo.parent / "away").rename(first.folder)
    assert A.main(["run", "test"]) == 0 and f"Voided earlier run {first.folder.name}" in capsys.readouterr().out


def test_a_record_lost_in_a_merge_is_noticed(repo):
    """Git hides the side of a merge that did not count, unless it is asked for the full history."""
    git(repo, "branch", "side")
    start(repo)
    git(repo, "checkout", "-q", "side")
    git(repo, "merge", "-q", "-s", "ours", "-m", "m", "main")
    git(repo, "push", "-q", "origin", "side:main")
    with pytest.raises(R.RunError, match="records were deleted from GitHub.*_start.json"):
        M.check_no_record_deleted(repo)


def test_leftover_files_and_short_histories(repo):
    run = start(repo)
    work(run)
    run.close(follow_up=False)
    junk = repo / M.EVIDENCE / ".test_x_files.json.ab12.tmp"
    junk.write_text("x")
    commit(repo)
    junk.unlink()
    commit(repo)
    M.check_no_record_deleted(repo)                        # no record
    git(repo.parent, "clone", "-q", "--depth", "1", "--branch", "main", (repo.parent / "github").as_uri(), "short")
    with pytest.raises(R.RunError, match="full history"):
        M.check_no_record_deleted(repo.parent / "short")


def test_follow_up_belongs_to_its_test(repo):
    runs = repo.parent / "runs"
    test = start(repo)
    work(test)
    test.close(follow_up=True)
    commit(repo)
    old = start(repo, "longer")
    work(old)
    old.close()
    commit(repo)
    assert A.check_follow_up(test.folder, repo, runs, None) == f"run {old.folder.name}"
    void(test, repo)
    second = start(repo)
    work(second)
    second.close(follow_up=True)
    commit(repo)
    with pytest.raises(R.RunError, match="Run and close it first"):
        A.check_follow_up(second.folder, repo, runs, None)
    new = start(repo, "longer")
    work(new)
    new.close()
    commit(repo)
    assert A.check_follow_up(second.folder, repo, runs, None) == f"run {new.folder.name}"
    with pytest.raises(R.RunError, match="already a longer run"):
        start(repo, "longer")
    new.void("cable")
    with pytest.raises(R.RunError, match="commit and push it first"):                # a void is public, also without a repeat
        A.check_follow_up(second.folder, repo, runs, "no money")
    commit(repo)
    assert A.check_follow_up(second.folder, repo, runs, "no money") == \
        f"planned, but not run: no money; voided before: {new.folder.name} (2 units, cable)"
    again = start(repo, "longer")                          # one repeat, with the same code
    again.void("cable")
    commit(repo)
    with pytest.raises(R.RunError, match="voided twice"):
        start(repo, "longer")


def test_a_file_from_elsewhere_is_refused(repo):
    run = start(repo, "rehearsal")
    work(run)
    rows = [x for x in R.read_jsonl(run.attempts) if x["unit"] != "1003-C1"]
    run.attempts.write_text("".join(json.dumps(x) + "\n" for x in rows))
    with pytest.raises(R.RunError, match="not made by this run"):
        work(run)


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
    listed = run.close(follow_up=True)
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
    run.close(follow_up=True)
    commit(repo)
    assert len(A.load(run.folder, repo, True)["units"]) == 4


def test_price_above_the_cap_closes_the_run(repo):
    run = start(repo)
    with pytest.raises(R.PriceChanged):
        work(run, Server(answer=reply(cost=0.9)))
    with pytest.raises(R.RunError, match="close the run"):
        work(run)
    assert run.close_reason() == run.status()["close_reason"] == "a call cost more than the price cap allows"


GONE = ("error", "ApiError: HTTP 404: no endpoints", 404)


@pytest.mark.parametrize("rows, gone", [
    ([(25, *GONE), (12, *GONE), (0, *GONE)], True),
    ([(23, *GONE), (12, *GONE), (0, *GONE)], False),       # less than 24 hours
    ([(25, *GONE), (0, *GONE)], False),                    # only two attempts
    ([(25, *GONE), (12, "complete", None, None), (1, *GONE), (0, *GONE)], False),    # it worked in between
    ([(25, *GONE), (12, *GONE), (1, *GONE), (0, "outage", "ApiError: network error", None)], False),
    ([(25, *GONE), (12, "error", "ApiError: HTTP 400: bad", 400), (0, *GONE)], False),                   # not the same kind
    ([(25, *GONE), (12, "outage", "ApiError: HTTP 502", 502), (0, *GONE)], False),
    ([(25, "outage", "ApiError: HTTP 502", 502), (12, "outage", "ApiError: HTTP 503", 503), (0, "outage", "ApiError: HTTP 200", 502)], True),
    ([(h, "error", "WrongServer: answered by", 200) for h in (30, 20, 0)], True),
    ([(h, "error", "ApiError: HTTP 403: Key limit exceeded", 403) for h in (30, 20, 0)], False),
    ([(h, "error", "ApiError: HTTP 403: refused content", 403) for h in (30, 20, 0)], False),            # one prompt's own fault
    ([(h, "error", "ApiError: HTTP 400: prompt too long", 400) for h in (30, 20, 0)], False),
    ([(h, "outage", "ApiError: HTTP 402: no credit", 402) for h in (30, 20, 0)], False),
    ([(h, "outage", "ApiError: HTTP 429: busy", 429) for h in (30, 20, 0)], False)])
def test_provider_gone_needs_the_same_refusal_for_a_day(repo, rows, gone):
    run = start(repo)
    ends(run, *rows)
    if gone:
        assert "it is gone" in run.close_reason("it is gone")
    for why in (None, " ") if gone else ("it is gone",):
        with pytest.raises(R.RunError, match="does not allow closing"):
            run.close_reason(why)


def test_code_of_a_refusal_is_logged(repo):
    for body, code in ((b'{"error": {"code": 404}}', 404), (b'{"error": {"code": 502}}', 502)):
        run = start(repo, "rehearsal")
        with pytest.raises(R.ApiError):
            work(run, Server(answer=(200, body)))
        assert R.read_jsonl(run.attempts)[-1]["code"] == code
        run.void("x")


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
    run.close(follow_up=True)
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
    rows = R.read_jsonl(run.attempts)                      # the program stopped before the end of the unit was logged
    run.attempts.write_text("".join(json.dumps(x) + "\n" for x in rows if not (x["event"] == "end" and x["unit"] == "1003-C2")))
    run.close(follow_up=False)
    assert path.exists() and "units/1003-C2.json" in R.read_json(run.folder / "closed.json")["files"]
    assert M.recorded_hashes(run.attempts)["1003-C2"] == hashlib.sha256(path.read_bytes()).hexdigest()


def test_stop_messages_show_no_amount(repo):
    run = start(repo)
    with pytest.raises(R.BudgetExceeded) as e:
        work(run, _spend(run))
    assert "0.99" not in str(e.value) and str(e.value) == "the next call could pass the spend limit"


@pytest.mark.parametrize("text, clean, n", [
    ("a \ud83d b", "a \ufffd b", 1), ("\ude00", "\ufffd", 1), ("ok \U0001f600 \u00e9", "ok \U0001f600 \u00e9", 0),
    (r'{"x": "\ud83d"}', r'{"x": "\ufffd"}', 1), (r'{"x": "\ud83d\ude00"}', r'{"x": "\ud83d\ude00"}', 0),
    (r'{"x": "\ude00\ud83d z"}', r'{"x": "\ufffd\ufffd z"}', 2), (r'{"x": "\\ud83d"}', r'{"x": "\\ud83d"}', 0),
    (r'{"x": "\\\ud83d"}', r'{"x": "\\\ufffd"}', 1), ("", "", 0)])
def test_half_characters_are_replaced(text, clean, n):
    assert R.whole_characters(text) == (clean, n)
    R.whole_characters(text)[0].encode("utf-8")


def test_half_characters_lose_no_unit(repo):
    """In a reflection, and as an escape inside an action, whose value comes back in the error text."""
    class Odd(Server):
        def __call__(self, url, headers, body, timeout):
            status, raw = super().__call__(url, headers, body, timeout)
            last = self.bodies[-1]["messages"][-1]["content"]
            text = "Use it \ud83d" if self.bodies[-1]["max_tokens"] == 60 else \
                r'{"thought": "\ud83d", "action": "find_customer", "args": {"wrong\ud83d": "\ude00"}}'
            self.seen = getattr(self, "seen", set()) | {text[:3]}
            last.encode("utf-8")
            d = json.loads(raw)
            d["choices"][0]["message"]["content"] = text
            return status, json.dumps(d).encode()
    run, server = start(repo, "rehearsal"), Odd()
    assert work(run, server)["units_to_do"] == 0 and len(server.seen) == 2
    assert all("characters_replaced" in x for x in R.read_jsonl(run.folder / "ledger.jsonl") if x["event"] == "end")
    assert len(A.load(run.folder, repo, False)["units"]) == 6


def test_an_unexpected_error_is_reported_and_logged(repo, monkeypatch, capsys):
    (repo / "results" / "api_main").mkdir(parents=True)
    monkeypatch.setattr(cli, "ROOT", repo)
    monkeypatch.setattr(cli, "RUNS", repo.parent / "runs")
    monkeypatch.setattr(cli, "load_key", lambda p: KEY)
    monkeypatch.setattr(cli, "load_text", lambda s, d: (StubTokenizer(), BagOfWordsEmbedder()))
    shutil.rmtree(repo / "results")
    monkeypatch.setattr(R, "run_rq1_unit", lambda *a, **k: 1 / 0)
    assert cli.main(["start", "rehearsal"]) == 1
    got = capsys.readouterr()
    assert "Stopped: ZeroDivisionError" in got.err and "0 of 2 streams finished" in got.out
    assert cli.main(["start", "test"]) == 0 and "nothing was sent" in capsys.readouterr().out
    assert cli.main(["close", "test"]) == 1 and "needs the decision" in capsys.readouterr().err


@pytest.mark.parametrize("edit, match", [
    (lambda u: u["calls"][0].update(provider="Other"), "provider and model"),
    (lambda u: u["calls"][0].update(model="other"), "provider and model"),
    (lambda u: u["stamp"].update(spec_sha256="0"), "code and stream"),
    (lambda u: u["stamp"].update(code_commit="0"), "code and stream"),
    (lambda u: u["stamp"]["params"].update(k=4), "parameters"),
    (lambda u: u["stamp"]["params"].update(docs_wording="W2"), "parameters"),
    (lambda u: u["stamp"]["params"].update(action_max_tokens=99), "parameters"),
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
    relog(run, path)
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
    call = {"cost": 0.001, "n_in": 100, "n_out": 7, "cached_tokens": 50}
    return {"seed": 1002, "condition": "C2", "tasks": tasks, "calls": [call] * 3, "steps": [
        {"action": "get_api_docs", "retrieved": [1]}, {"action": "get_api_docs", "retrieved": []}, {"action": "x", "retrieved": []}], "attempt": 1,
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
    assert (m["lookups"], m["notes_made"], m["steps_with_memory_shown"], m["cached"]) == (2, 1, 1, 150)
    assert (m["tok_in"], m["tok_out"], m["api_calls"], m["llm_calls"]) == (300, 21, 8, 3) and m["steps"] == sum(lim[:4]) + 6
    assert A.by_limit({(1002, "C2"): m}, ["C2"], 3) == {"C2": {0: 1, 1: 2, 2: 2, 3: 3}}
    a = A.arm({(1002, "C2"): m}, "C2")
    assert a["solved_by_exposure"] == {"new": [1, 1], "repeated": [2, 3]} and a["reasons"] == {"max_steps": 1, "success": 3}
    assert a["solved_by_position"] == {"01-05": [3, 4]} and a["cost_per_solved_task"] == pytest.approx(0.001)
    other = copy.deepcopy(m)
    other["rows"][0]["steps"] += 2
    other["steps"] += 2
    other["solved"], other["repeat_failed"], other["cost"] = 2, 2, 0.002
    other["rows"][3].update(ok=False, steps=other["rows"][3]["steps"] + 9)            # solved by one arm only: left out
    p = A.pair({(1002, "C2"): m, (1002, "C0"): other, (1003, "C2"): m}, [1002, 1003], "C2", "C0")
    assert p["solved"] == {"streams": 1, "mean": 1.0, "ci95": None} and p["repeated_mistake_share"]["mean"] == -0.5
    assert p["steps_per_task_solved_by_both"]["mean"] == pytest.approx(-2 / 2)
    assert p["cost_per_stream"]["mean"] == pytest.approx(0.001)                      # C2 is dearer: positive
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
            "analysis_commit": "c" * 40, "analysis_changed": False, "counted_usd": 1.0, "missing": []}


def test_report_holds_everything_the_plan_promises():
    r = A.analyse(_made_up("test", FIVE, STREAMS, {"C0": 15, "C1": 19, "C2": 20, "DR": 20, "DRC": 17}))
    text = A.report(r)
    assert r["too_easy"] == ["C2"] and r["tests"]["H1"]["supported"] and "gap_at_most_one" not in r
    for part in ("| C0 | 20 | 300/400 |", "| H1 | C2 > C0 | 20 | 20 |", "not tested, 20 streams. C2 - DR per stream: +0, +0", "| C2 - DR | 20 | +0.00", "<0.00001",
                 "No unit is missing and no run was voided.", "C2's worst stream: 20",
                 "Smallest detectable", "max_steps 100", "Solved by exposure: new 300/400", "Solved by changed operations: 2 300/400",
                 "Solved by position: 01-05 100/100", "| Arm | +0 | +1 | +2 | +3 |", "| C0 | 0 | 0 | 0 | 300 | 300 | 300 | 300 |",
                 "At 98% or more: C2.", "All requests of the run: $1.0000"):
        assert part in text, part
    assert "changed after the freeze" not in text


@pytest.mark.parametrize("c0, close", [(18, True), (19, True), (17, False)])
def test_reading_of_the_follow_up(c0, close):
    r = A.analyse(_made_up("longer", ["C0", "C2"], [1, 2], {"C0": c0, "C2": 19}))
    assert r["gap_at_most_one"] is close and ("needs fewer steps" in A.report(r)) is close and "tests" not in r


def test_intervals_are_95_percent():
    i = A.interval([1, 2, 3, 4, 5])
    assert i["mean"] == 3 and i["ci95"] == pytest.approx([1.036757, 4.963243], abs=1e-5)         # 3 -+ 2.776445 * sd / sqrt(5)


def test_small_p_values_are_not_zero():
    assert (A._p(2 ** -20), A._p(0.0125), A._p(None)) == ("<0.00001", "0.01250", "-")


def test_prompt_settings_are_the_studys():
    assert A.dataclasses.asdict(A.LoopConfig(**SETTINGS["loop"]))["docs_wording"] == "W1"


def test_memory_signs():
    good = {"notes_made": 3, "steps_with_memory_shown": 9, "context_limit": 0, "reflections_skipped": 0}
    units = {(1, "C1"): good, (1, "C2"): good, (2, "C1"): good, (2, "C2"): {**good, "steps_with_memory_shown": 0}}
    one, two = A.memory_signs({"units": units})
    assert one.startswith("C1: 6 notes made, shown in 18 steps") and one.endswith("good") and two.endswith("LOOK AT THIS")
