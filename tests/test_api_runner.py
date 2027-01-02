"""Resumable API runs, with a fake HTTP transport and a throw-away Git repository (no network, no key, no model files)."""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

from eem_acc.stage3.agent.backend import BagOfWordsEmbedder, StubTokenizer
from eem_acc.stage3.llm import api_runner as R
from eem_acc.stage3.llm import api_text as T
from eem_acc.stage3.llm.openrouter_backend import ApiError, BudgetExceeded

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("run_api", ROOT / "experiments" / "run_api.py")
cli = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cli)

KEY = "sk-test-SECRET"
SETTINGS = json.loads((ROOT / "configs" / "api_run.json").read_text(encoding="utf-8"))
FINISH = json.dumps({"thought": "done", "action": "finish", "args": {"summary": "x"}})


def reply(cost=0.0001, provider="Parasail", model=SETTINGS["model"], **extra):
    return 200, json.dumps({"id": "gen-1", "provider": provider, "model": model, "choices": [
        {"message": {"content": FINISH}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 100, "completion_tokens": 10, "cost": cost}, **extra}).encode()


class Server:
    """Answers every request; `bad` maps the number of a request (from 1) to another answer or an exception."""

    def __init__(self, bad=None, answer=None):
        self.bad, self.answer, self.bodies = bad or {}, answer or reply(), []

    def __call__(self, url, headers, body, timeout):
        self.bodies.append(json.loads(body))
        r = self.bad.get(len(self.bodies), self.answer)
        if isinstance(r, BaseException):
            raise r
        return r


def git(root, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=root, check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    for d in ("src", "experiments", "configs", "docs"):
        (root / d).mkdir(parents=True)
        (root / d / "a.txt").write_text("1")
    git(root, "init", "-q")
    git(root, "add", ".")
    git(root, "commit", "-qm", "1")
    return root


def new(repo, out=None, **kw):
    args = dict(seeds=[1002], conditions=["C0", "C2"], n_tasks=2, max_usd=1.0, settings=SETTINGS) | kw
    return R.Run.create(repo.parent / "runs", repo, StubTokenizer(), BagOfWordsEmbedder(),
                        out=(out if out is not None else []).append, **args)


def again(run, repo):
    return R.Run(run.folder, repo, StubTokenizer(), BagOfWordsEmbedder(), out=lambda s: None)


def work(run, server, **kw):
    return run.work(KEY, backend_kw={"post": server, "sleep": lambda s: None}, **kw)


def ledger(run):
    return [json.loads(x) for x in (run.folder / "ledger.jsonl").read_text().splitlines()]


def test_complete_run_files_and_pinned_provider(repo):
    out, server = [], Server()
    run = new(repo, out, command="new --seeds 1002")
    s = work(run, server)
    assert s["complete"] == s["units"] == 2 and not s["to_do"] and s["calls_of_unknown_cost"] == 0
    assert all(b["provider"] == {"order": ["parasail/fp8"], "allow_fallbacks": False,
                                 "max_price": {"prompt": 0.15, "completion": 0.6}} for b in server.bodies)
    assert all(b["model"] == "deepseek/deepseek-v4.1-flash-1214" for b in server.bodies)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True).stdout.strip()
    assert run.spec["code_commit"] == head and run.spec["command"] == "new --seeds 1002"
    for c in ("C0", "C2"):
        u = R.read_json(run.unit_path(1002, c))
        assert u["run_id"] == run.spec["run_id"] and u["stamp"]["code_commit"] == head and u["calls_located"]
        assert u["stamp"]["params"]["theta_link"] == 0.65 and u["stamp"]["params"]["k"] == 5 and u["stamp"]["params"]["k_s"] == 3 and len(u["tasks"]) == 2
    log = ledger(run)
    assert [r["event"] for r in log] == ["start", "end"] * len(server.bodies)
    assert all(r["provider"] == "Parasail" for r in log if r["event"] == "end")
    assert s["counted_usd"] == pytest.approx(0.0001 * len(server.bodies))
    assert KEY not in "".join(p.read_text() for p in run.folder.rglob("*") if p.is_file())


def test_no_scores_are_printed(repo):
    out = []
    work(new(repo, out), Server())
    order = R.unit_order([1002], ["C0", "C2"])
    assert [x.split(" Counted")[0] for x in out] == [f"[{i}/2] 1002-{c}: finished." for i, (_, c) in enumerate(order, 1)]


def test_finished_units_are_not_paid_twice(repo):
    run, server = new(repo), Server()
    work(run, server)
    n = len(server.bodies)
    before = {p: p.read_bytes() for p in (run.folder / "units").iterdir()}
    work(again(run, repo), server)
    assert len(server.bodies) == n and before == {p: p.read_bytes() for p in (run.folder / "units").iterdir()}


@pytest.mark.parametrize("stop", [KeyboardInterrupt(), (400, b'{"error": {"code": 400}}')])
def test_an_interrupted_unit_starts_again_and_its_money_counts(repo, stop):
    run = new(repo)
    with pytest.raises((KeyboardInterrupt, ApiError)):
        work(run, Server(bad={4: stop}))                   # 2 calls per unit: the second call of the second unit
    s = run.status()
    assert s["complete"] == 1 and len(s["to_do"]) == 1
    server = Server()
    s = work(again(run, repo), server)
    assert s["complete"] == 2 and len(server.bodies) == 2
    unit = R.read_json(run.unit_path(1002, R.unit_order([1002], ["C0", "C2"])[1][1]))
    assert unit["attempt"] == 2 and len(unit["calls"]) == 2
    unknown = isinstance(stop, KeyboardInterrupt)          # an interrupted call may have been billed, a refused one not
    assert s["calls_of_unknown_cost"] == unknown
    bound = [r["bound"] for r in ledger(run) if r["event"] == "start"][3]
    assert s["counted_usd"] == pytest.approx(0.0005 + (bound if unknown else 0))


def test_broken_connection_is_charged_at_the_upper_bound(repo):
    run = new(repo, conditions=["C0"])
    s = work(run, Server(bad={1: OSError("reset")}))
    assert s["complete"] == 1 and s["calls_of_unknown_cost"] == 1 and s["counted_usd"] > 0.0002


@pytest.mark.parametrize("cost", [None, "0.1", -1, True, float("nan")])
def test_reply_without_a_usable_cost_is_charged_at_the_upper_bound(repo, cost):
    run = new(repo, conditions=["C0"])
    s = work(run, Server(answer=reply(cost=cost)))
    assert s["complete"] == 1 and s["calls_of_unknown_cost"] == 2
    assert s["counted_usd"] == pytest.approx(sum(r["bound"] for r in ledger(run) if r["event"] == "start"))


def test_limit_is_never_passed_and_can_be_raised(repo):
    run = new(repo, max_usd=0.0015)
    server = Server(answer=reply(cost=0.0005))
    with pytest.raises(BudgetExceeded):
        work(run, server)
    s = run.status()
    assert 0 < s["counted_usd"] <= 0.0015 and len(server.bodies) >= 1 and s["to_do"]
    for _ in range(4):                                     # stops at the limit do not use up the reruns
        with pytest.raises(BudgetExceeded):
            work(again(run, repo), server)
    s = work(again(run, repo), server, max_usd=0.05)
    assert s["complete"] == 2 and s["max_usd"] == 0.05 and again(run, repo).limit() == 0.05


def test_latest_limit_counts(repo):
    run = new(repo)
    for x in (0.0001, 0.00011):                            # too little for one call
        with pytest.raises(BudgetExceeded):
            work(run, Server(), max_usd=x)
    assert run.limit() == 0.00011


def test_upper_bound_of_a_call(repo):
    run, raw = new(repo, conditions=["C0"], n_tasks=1), []
    run.work(KEY, backend_kw={"post": lambda u, h, body, t: raw.append(body) or reply()})
    want = (len(raw[0]) * 0.15 + 320 * 0.6) / 1e6
    assert ledger(run)[0]["bound"] == pytest.approx(want) and len(raw) == 1


@pytest.mark.parametrize("bad", [reply(cost=0.5), (200, json.dumps({"error": {"code": 400}, "usage": {"cost": 0.5}}).encode())])
def test_dearer_call_than_expected_closes_the_run(repo, bad):
    run, server = new(repo), Server(answer=bad)
    with pytest.raises(R.PriceChanged, match="out of date"):
        work(run, server)
    assert run.status()["counted_usd"] == 0.5 and run.status()["closed"]
    with pytest.raises(R.RunError, match="start a new run"):
        work(again(run, repo), server, max_usd=5)
    assert len(server.bodies) == 1


@pytest.mark.parametrize("status,free", [(400, 1), (401, 1), (402, 1), (404, 1), (422, 1), (429, 1), (503, 1),
                                         (408, 0), (500, 0), (502, 0), (504, 0)])
def test_which_refused_requests_count_as_free(repo, status, free):
    run = new(repo, conditions=["C0"])
    with pytest.raises(ApiError):
        work(run, Server(answer=(status, b"{}")))
    s = run.status()
    assert (s["counted_usd"] == 0) == (s["calls_of_unknown_cost"] == 0) == bool(free)


@pytest.mark.parametrize("bad", [OSError("offline"), (402, b"{}"), (404, b"{}"), (429, b"{}"), (503, b"{}"), (500, b"{}"),
                                 (200, b'{"error": {"code": 502}}')])
def test_outages_do_not_use_up_the_reruns(repo, bad):
    run = new(repo, conditions=["C0"])
    for _ in range(5):
        with pytest.raises(ApiError):
            work(run, Server(answer=bad))
    assert not run.status()["given_up"] and work(run, Server())["complete"] == 1


def test_outages_are_bounded_too(repo):
    run, server = new(repo, conditions=["C0"]), Server(answer=(500, b"{}"))
    for _ in range(R.MAX_OUTAGES):
        with pytest.raises(ApiError):
            work(run, server)
    s = work(run, server)
    assert s["given_up"] == ["1002-C0"] and len(server.bodies) == R.MAX_OUTAGES * R.MAX_CHARGED_TRIES


def test_charged_tries_are_counted_per_call(repo):
    bad = {i: (500, b"{}") for i in (1, 2, 4, 5)}          # two failures before each of the two calls
    assert work(new(repo, conditions=["C0"]), Server(bad=bad))["complete"] == 1


def test_a_bad_key_is_not_logged(repo):
    run = new(repo, conditions=["C0"])
    with pytest.raises(ApiError) as e:
        work(run, Server(answer=ValueError(f"Invalid header value b'Bearer {KEY}'")))
    assert KEY not in str(e.value) + "".join(p.read_text() for p in run.folder.rglob("*") if p.is_file())


def test_status_waits_for_a_file_that_is_being_renamed(repo, monkeypatch):
    run = new(repo, conditions=["C0"])
    work(run, Server())
    real, tries = Path.read_text, []

    def busy(self, *a, **kw):
        if self.name == "1002-C0.json" and len(tries) < 3:
            tries.append(1)
            raise PermissionError
        return real(self, *a, **kw)
    monkeypatch.setattr(Path, "read_text", busy)
    assert again(run, repo).status()["complete"] == 1 and len(tries) == 3


def test_a_busy_server_is_waited_for(repo):
    waits, server = [], Server(bad={i: (429, b"{}") for i in range(2, 11)})
    s = new(repo, conditions=["C0"]).work(KEY, backend_kw={"post": server, "sleep": waits.append})
    assert s["complete"] == 1 and sum(waits) > 100


@pytest.mark.parametrize("bad", [dict(usage=["x"]), dict(choices=["x"]), dict(usage={"prompt_tokens": None, "completion_tokens": 1}),
                                 dict(choices=[{"message": {"content": ["x"]}, "finish_reason": "stop"}]),
                                 dict(choices=[{"message": None, "finish_reason": "stop"}])])
def test_malformed_replies_stop_cleanly_and_are_charged(repo, bad):
    run = new(repo, conditions=["C0"])
    with pytest.raises(ApiError, match="malformed"):
        work(run, Server(answer=reply(**bad)))
    assert run.status()["counted_usd"] > 0


@pytest.mark.parametrize("content", ["", "{}", '{"run_id": "other", "seed": 1002, "condition": "C0", "tasks": [1, 2]}',
                                     '{"run_id": "RUN", "seed": 1002, "condition": "C0", "tasks": [1]}'])
def test_a_damaged_unit_file_stops_the_run(repo, content):
    run, server = new(repo), Server()
    path = run.unit_path(1002, "C0")
    path.parent.mkdir()
    content = content.replace("RUN", run.spec["run_id"])   # the last one has too few tasks
    path.write_text(content)
    with pytest.raises(R.RunError, match="damaged"):
        work(run, server)
    assert not server.bodies and path.read_text() == content


def test_a_unit_finished_but_not_renamed_is_not_paid_again(repo, monkeypatch):
    run, server, real = new(repo, conditions=["C0"]), Server(), R.os.replace

    def stop(a, b):
        raise KeyboardInterrupt
    monkeypatch.setattr(R.os, "replace", stop)
    with pytest.raises(KeyboardInterrupt):
        work(run, server)
    monkeypatch.setattr(R.os, "replace", real)
    assert run.status()["complete"] == 0                   # only the renamed file counts
    n = len(server.bodies)
    assert work(again(run, repo), server)["complete"] == 1 and len(server.bodies) == n
    assert not list((run.folder / "units").glob(".*"))


def test_saving_waits_for_an_open_file(tmp_path, monkeypatch):
    real, tries = R.os.replace, []

    def busy(a, b):
        tries.append(1)
        if len(tries) < 3:
            raise PermissionError
        real(a, b)
    monkeypatch.setattr(R.os, "replace", busy)
    R.write_json(tmp_path / "x.json", {"a": 1}, sleep=lambda s: None)
    assert R.read_json(tmp_path / "x.json") == {"a": 1} and len(tries) == 3


@pytest.mark.parametrize("other", [dict(provider="Other"), dict(model="deepseek/other")])
def test_another_provider_or_model_stops_the_run_but_is_counted(repo, other):
    run, server = new(repo), Server(answer=reply(**other))
    with pytest.raises(ApiError, match="(?i)other"):
        work(run, server)
    assert len(server.bodies) == 1 and run.status()["counted_usd"] == pytest.approx(0.0001)


def test_reruns_are_bounded(repo):
    run, server = new(repo, conditions=["C0"]), Server(answer=(400, b"{}"))
    for _ in range(3):
        with pytest.raises(ApiError):
            work(run, server)
    s = work(run, server)
    assert s["given_up"] == ["1002-C0"] and not s["to_do"] and len(server.bodies) == 3


def test_other_code_or_environment_is_refused(repo):
    run, server = new(repo), Server()
    (repo / "docs" / "a.txt").write_text("2")
    git(repo, "commit", "-qam", "docs only")
    run.check()                                            # documentation may change during a run
    (repo / "src" / "b.py").write_text("x")
    with pytest.raises(R.RunError, match="commit or remove"):
        work(run, server)
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "code")
    with pytest.raises(R.RunError, match="cannot be continued"):
        work(run, server)
    git(repo, "reset", "-q", "--hard", "HEAD~1")
    other = R.Run(run.folder, repo, StubTokenizer(), BagOfWordsEmbedder(dim=8), out=lambda s: None)
    with pytest.raises(R.RunError, match="environment differs"):
        work(other, server)
    assert set(run.spec["environment"]) == {"python", "numpy", "system", "tokenizer", "embedder"}
    for k in run.spec["environment"]:                      # every single part counts
        changed = again(run, repo)
        changed.spec["environment"] = {**run.spec["environment"], k: "x"}
        with pytest.raises(R.RunError, match="environment differs"):
            work(changed, server)
    assert not server.bodies


def test_code_that_git_ignores_is_refused(repo):
    (repo / ".gitignore").write_text("data/\n")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "ignore")
    (repo / "src" / "data").mkdir()
    (repo / "src" / "data" / "x.txt").write_text("x")
    R.clean_commit(repo)
    (repo / "src" / "data" / "é.py").write_text("x")
    with pytest.raises(R.RunError, match="é.py"):
        R.clean_commit(repo)


def test_changed_experiment_code_is_refused(repo):
    run = new(repo)
    (repo / "experiments" / "a.txt").write_text("2")
    git(repo, "commit", "-qam", "x")
    with pytest.raises(R.RunError, match="experiments/a.txt"):
        run.check()


def test_new_run_needs_committed_code(repo):
    (repo / "configs" / "a.txt").write_text("2")
    with pytest.raises(R.RunError, match="commit or remove"):
        new(repo)
    assert not (repo.parent / "runs").exists()


@pytest.mark.parametrize("bad", [dict(seeds=[2000]), dict(seeds=[1002, 1002]), dict(seeds=[]), dict(conditions=["R"]),
                                 dict(conditions=["C0", "C0"]), dict(n_tasks=21), dict(n_tasks=0), dict(max_usd=0),
                                 dict(max_usd=float("nan")), dict(max_usd=float("inf"))])
def test_bad_requests_are_refused(repo, bad):
    with pytest.raises(R.RunError):
        new(repo, **bad)


def test_only_one_process_works_on_a_run(repo):
    run = new(repo)
    code = ("import sys; from pathlib import Path; from eem_acc.stage3.llm.api_runner import run_lock\n"
            "with run_lock(Path(sys.argv[1])):\n    print('locked', flush=True); sys.stdin.read()")
    p = subprocess.Popen([sys.executable, "-c", code, str(run.folder)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         text=True, env={**__import__("os").environ, "PYTHONPATH": str(ROOT / "src")})
    try:
        assert p.stdout.readline().strip() == "locked"
        with pytest.raises(R.RunError, match="another process"):
            work(run, Server())
    finally:
        p.kill()                                           # a killed process leaves no lock behind
        p.wait()
    assert work(run, Server())["complete"] == 2


def test_torn_last_lines_after_a_crash(repo):
    run = new(repo, conditions=["C0"])
    with pytest.raises(KeyboardInterrupt):
        work(run, Server(bad={2: KeyboardInterrupt()}))
    path = run.folder / "ledger.jsonl"
    with open(path, "a") as fh:
        fh.write('{"event": "end", "id": "ab')
    size = path.stat().st_size
    assert run.status()["calls_of_unknown_cost"] == 1 and path.stat().st_size == size      # status only reads
    s = work(run, Server())
    assert s["complete"] == 1 and s["calls_of_unknown_cost"] == 1
    assert sum(1 for x in path.read_text().splitlines() if x.startswith('{"event": "start"')) == 4


def test_unit_order_is_fixed_by_the_stream():
    a = R.unit_order([1002, 1003], ["C0", "C2", "DR"])
    firsts = {R.unit_order([s], ["C0", "C2", "DR"])[0][1] for s in range(1000, 1030)}
    assert firsts == {"C0", "C2", "DR"}                    # no condition always goes first
    assert a == R.unit_order([1002, 1003], ["DR", "C2", "C0"]) and [s for s, _ in a] == [1002] * 3 + [1003] * 3


# ---------------------------------------------------------------------------------------------------- text and command
def test_files_are_verified(tmp_path):
    import hashlib
    spec = {"repo": "a/b", "revision": "r" * 40, "files": {"x/y.json": hashlib.sha256(b"good").hexdigest()}}
    urls = []

    def download(content):
        def f(url, dst):
            urls.append(url)
            dst.write_bytes(content)
        return f
    with pytest.raises(T.SetupError, match="missing"):
        T.ensure_files(spec, tmp_path, download(b"good"), allow_download=False)
    with pytest.raises(T.SetupError, match="sha256"):
        T.ensure_files(spec, tmp_path, download(b"bad"))
    assert not [p for p in tmp_path.rglob("*") if p.is_file()]
    folder = T.ensure_files(spec, tmp_path, download(b"good"))
    assert (folder / "x" / "y.json").read_bytes() == b"good" and urls[-1].endswith(f"/a/b/resolve/{'r' * 40}/x/y.json")
    T.ensure_files(spec, tmp_path, download(b"bad"), allow_download=False)
    assert len(urls) == 2


def _real_files(part):
    try:
        return T.ensure_files(SETTINGS[part], cli.MODELS, allow_download=False)
    except T.SetupError:
        pytest.skip("model files are not on this computer (experiments/run_api.py setup)")


def test_real_tokenizer():
    pytest.importorskip("tokenizers")
    t = T.DeepSeekTokenizer(_real_files("tokenizer"), SETTINGS["tokenizer"]["revision"])
    assert t.count("") == 0 and t.count("Hello, World!") == 4
    assert t.count_messages([{"role": "system", "content": "Hello, World!"}, {"role": "user", "content": ""}]) == 9
    text = "Use `total_amount`, not `amount`, when you call pay_order; é 漢字 🙂 " * 5
    for n in (0, 1, 7, 30, 60):
        out = t.truncate(text, n)
        assert t.count(out) <= n and text.startswith(out)
    assert t.truncate("short", 60) == "short"


def test_real_embedder():
    pytest.importorskip("sentence_transformers")
    folder = _real_files("embedder")
    code = ("import sys; from eem_acc.stage3.llm.api_text import load_embedder; from eem_acc.stage3.agent.backend import "
            "cosine\ne = load_embedder(sys.argv[1], sys.argv[2])\na, b, c = (e.embed(x) for x in ('pay an order', "
            "'pay for the order', 'the weather in spring'))\nassert len(a) == 384 and cosine(a, b) > cosine(a, c) and "
            "e.embed('pay an order') == a\nprint(e.id)")
    r = subprocess.run([sys.executable, "-c", code, str(folder), SETTINGS["embedder"]["revision"]], capture_output=True,
                       text=True, env={**__import__("os").environ, "PYTHONPATH": str(ROOT / "src")})
    assert r.returncode == 0 and "isa-compat-avx2" in r.stdout, r.stderr[-800:]


def test_command_line(repo, tmp_path, monkeypatch, capsys):
    (repo / "configs" / "api_run.json").write_text(json.dumps(SETTINGS))
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "settings")
    monkeypatch.setattr(cli, "ROOT", repo)
    monkeypatch.setattr(cli, "RUNS", tmp_path / "r")
    monkeypatch.setattr(cli, "load_key", lambda path: KEY)
    monkeypatch.setattr(cli, "load_text", lambda settings, allow_download: (StubTokenizer(), BagOfWordsEmbedder()))
    server = Server(bad={3: KeyboardInterrupt()})
    real = R.MeteredBackend
    monkeypatch.setattr(R, "MeteredBackend", lambda *a, **kw: real(*a, post=server, sleep=lambda s: None))
    assert cli.main(["new", "--seeds", "1002", "--conditions", "C0", "C2", "--tasks", "2", "--max-usd", "1"]) == 1
    run_id = next((tmp_path / "r").iterdir()).name
    assert f"continue {run_id}" in capsys.readouterr().out
    assert cli.main(["continue", run_id]) == 0 and "2 of 2 units complete" in capsys.readouterr().out
    assert cli.main(["status"]) == 0 and run_id in capsys.readouterr().out
    damaged = tmp_path / "r" / "20000101-damaged"
    (damaged / "units").mkdir(parents=True)
    (damaged / "run.json").write_text((tmp_path / "r" / run_id / "run.json").read_text())
    (damaged / "units" / "1002-C0.json").write_text("")
    assert cli.main(["status"]) == 0
    text = capsys.readouterr().out
    assert "is damaged" in text and "2 of 2 units complete" in text
    assert cli.main(["continue", "nope"]) == 1 and "there is no run" in capsys.readouterr().err
    assert cli.main(["new", "--seeds", "2000", "--conditions", "C0", "--max-usd", "1"]) == 1
    assert "1000-1999" in capsys.readouterr().err
