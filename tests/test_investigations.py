"""The register of open questions (investigations/) and the night runner that works down its queue. No solver, no Docker here."""
from datetime import datetime, timedelta

import pytest

from investigations import board, night

HEAD = {"title": "T", "question": "Q?", "could_change": "C", "status": "queued", "rule": "R", "rule_set": "2026-12-30",
        "runs": [{"cmd": "uv run python x.py", "cores": 4, "hours": 2}], "plan": {k: "P" for k in ("decides", "hand", "flow", "mesh", "known")}}


def item(**changes):
    return {**HEAD, "id": "001", "file": "001-t.md", **changes}


def test_every_file_in_the_register_is_complete():
    items = board.load()
    assert items and [e for i in items for e in board.errors(i)] == []
    assert len({i["id"] for i in items}) == len(items)


def test_board_is_up_to_date():
    assert board.BOARD.read_text() == board.render(board.load()), "run: uv run python -m investigations.board"


@pytest.mark.parametrize("changes, word", [
    ({"status": "started"}, "status"), ({"rule": ""}, "rule"), ({"runs": []}, "runs"), ({"question": None}, "question"),
    ({"status": "answered"}, "answer"), ({"status": "answered", "answer": "A", "answered": "2026-12-30"}, "decision"),
    ({"status": "waiting"}, "needs"), ({"status": "blocked"}, "needs"),
    ({"runs": [{"cmd": "x", "cores": 3, "hours": 1}]}, "cores"), ({"runs": [{"cmd": "x", "cores": 1, "hours": 0}]}, "hours"),
    ({"runs": [{"cmd": "x", "cores": 1, "hours": 8}]}, "night"), ({"runs": [{"cmd": "x", "cores": 1, "hours": 1}] * 2}, "twice"), ({"rule_set": None}, "rule_set"),
    ({"plan": None}, "plan"), ({"plan": {"decides": "P", "hand": "P", "flow": "", "mesh": "P", "known": "P"}}, "flow"),
])
def test_an_incomplete_entry_is_refused(changes, word):
    assert any(word in e for e in board.errors(item(**changes)))


def test_every_answer_is_in_the_decision_log():
    assert board.unlogged(board.load(), board.DECISIONS.read_text()) == []
    done = item(status="answered", answered="2026-12-31")
    assert board.unlogged([done], "see (002)") and not board.unlogged([done], "see (001)")
    assert not board.unlogged([{**done, "answered": "2026-12-30"}], "")


def test_a_cited_result_has_to_be_saved_and_a_result_branch_listed(tmp_path):
    assert board.not_saved() == []
    (tmp_path / "investigations").mkdir()
    (tmp_path / "investigations" / "001-t.md").write_text("see validation/lost.json")
    assert "lost.json" in board.not_saved(tmp_path / "investigations")[0]
    job = {"job": "J", "where": "W", "branch": "results/j", "state": "in"}
    assert board.unlisted([item(elsewhere=[job])], ["results/j", "results/k"]) == ["results/k holds results and no investigation lists it"]


def test_a_job_elsewhere_is_on_the_board_until_its_result_is_in():
    job = {"job": "J", "where": "Claude cloud", "branch": "results/j", "state": "running"}
    assert board.errors(item(elsewhere=[job])) == []
    assert "results/j" in board.render([item(elsewhere=[job])]) and "results/j" not in board.render([item(elsewhere=[{**job, "state": "in"}])])
    assert any("state" in e for e in board.errors(item(elsewhere=[{**job, "state": "lost"}])))
    assert any("branch" in e for e in board.errors(item(elsewhere=[{**job, "branch": ""}])))


def test_an_idea_needs_no_rule_yet_and_a_long_run_must_restart():
    assert board.errors(item(status="idea", rule=None, rule_set=None, runs=[])) == []
    assert board.errors(item(runs=[{"cmd": "x", "cores": 4, "hours": 14, "restarts": True}])) == []


def test_window_crosses_midnight():
    day = datetime(2026, 12, 30)
    at = lambda h, m=0: day + timedelta(hours=h, minutes=m)  # noqa: E731
    assert night.hours_left(at(22, 59)) == 0 and night.hours_left(at(23)) == 8
    assert night.hours_left(at(25, 30)) == 5.5 and night.hours_left(at(31)) == 0 and night.hours_left(at(12)) == 0


def queue(*runs):
    return night.runs([item(runs=list(runs))])


def test_the_night_leaves_out_what_the_board_refuses():
    good, bad, idea = item(id="001"), item(id="002", file="002-t.md", plan=None), item(id="003", status="idea", plan=None, runs=[])
    kept, problems = night.admitted([good, bad, idea])
    assert [i["id"] for i in kept] == ["001", "003"]
    assert len(problems) == 5 and all("002-t.md" in p and "plan" in p for p in problems)


def names(picked):
    return [r["cmd"] for r in picked]


def test_one_four_core_solve_and_two_single_core_ones():
    q = queue(*[{"cmd": f"big{i}", "cores": 4, "hours": 1} for i in range(2)], *[{"cmd": f"small{i}", "cores": 1, "hours": 1} for i in range(3)])
    first = night.pick(q, {}, [], 8)
    assert names(first) == ["big0", "small0", "small1"]
    assert night.pick(q, {}, first, 8) == []
    assert names(night.pick(q, {}, first[1:], 8)) == ["big1"] or names(night.pick(q, {}, first[1:], 8)) == ["big0"]


def test_a_solve_that_cannot_restart_must_fit_the_rest_of_the_night():
    q = queue({"cmd": "long", "cores": 4, "hours": 3}, {"cmd": "restarts", "cores": 4, "hours": 14, "restarts": True})
    assert names(night.pick(q, {}, [], 2)) == ["restarts"]
    assert names(night.pick(q, {}, [], 3)) == ["long"]


def test_done_failed_and_waiting_runs_are_left_alone():
    q = queue({"cmd": "a", "cores": 4, "hours": 1}, {"cmd": "b", "cores": 4, "hours": 1}, {"cmd": "c", "cores": 4, "hours": 1})
    state = {q[0]["key"]: {"status": "ok"}, q[1]["key"]: {"status": "failed", "fails": 2}}
    assert names(night.pick(q, state, [], 8)) == ["c"]
    state[q[1]["key"]]["fails"] = 1
    assert names(night.pick(q, state, [], 8)) == ["b"]
    assert night.runs([item(status=s) for s in ("idea", "waiting", "blocked", "answered")]) == []
    assert night.runs([item(runs=[{"cmd": "a", "cores": 4, "hours": 1, "done": "2026-12-30"}])]) == []


def test_order_within_one_investigation_holds():
    """`after: true` waits for everything above it, so a finer mesh does not start before the coarse one."""
    q = queue({"cmd": "coarse", "cores": 1, "hours": 1}, {"cmd": "fine", "cores": 4, "hours": 1, "after": True})
    assert names(night.pick(q, {}, [], 8)) == ["coarse"]
    assert night.pick(q, {}, [q[0]], 8) == []
    assert names(night.pick(q, {q[0]["key"]: {"status": "ok"}}, [], 8)) == ["fine"]


def test_report_says_what_ran_and_what_waits(tmp_path):
    log = tmp_path / "a.log"
    log.write_text("noise\n" * 30 + "plate: pass\n")
    events = [{"id": "001", "title": "T", "cmd": "a", "status": "ok", "hours": 1.25, "log": str(log)}]
    text = night.report("2026-12-30", events, [item(id="002", title="Pick a rule", status="waiting", needs="Choose A or B")], "7 AM")
    assert "plate: pass" in text and "Choose A or B" in text and "1.2 h" in text and text.count("noise") < 10


def test_the_same_command_in_two_investigations_runs_once():
    run = {"cmd": "a", "cores": 1, "hours": 1}
    assert len(night.runs([item(runs=[run]), item(id="002", runs=[run])])) == 1


def test_a_container_that_outlives_its_driver_goes_before_the_retry(mac, monkeypatch):
    """The driver dies at once, twice, and leaves a container each time. It has to be gone before the next start."""
    order = []

    def out(*cmd, **k):
        if cmd[:2] == ("docker", "stop"):
            order.append("stop")
            mac["ours"].clear()
        return ""

    def popen(cmd, real=night.subprocess.Popen, **kw):
        if "exit 7" in cmd[-1]:
            assert not mac["ours"], "started beside a live container"
            order.append("start")
            mac["ours"]["c" * 64] = kw["env"]["THERMAL_NIGHT_RUN"]
        return real(cmd, **kw)
    monkeypatch.setattr(night, "_out", out)
    monkeypatch.setattr(night.subprocess, "Popen", popen)
    monkeypatch.setattr(night.stop, "wait", lambda s: night.time.sleep(0.5))
    mac["runs"] = [{"cmd": "exit 7", "cores": 4, "hours": 1}]
    night.work(datetime.now() + timedelta(hours=2))
    assert order == ["start", "stop", "start", "stop"] and states() == {"exit 7": "failed"} and not mac["ours"]


def test_the_clock_is_read_after_the_slow_power_check(mac, monkeypatch):
    mac["runs"] = [{"cmd": "echo hi", "cores": 1, "hours": 0.0002}]
    monkeypatch.setattr(night, "plugged_in", lambda: night.time.sleep(1.5) or True)
    night.work(datetime.now() + timedelta(seconds=1.2))
    assert states() == {}


def test_one_report_for_a_night_with_two_starts(mac):
    mac["runs"] = [{"cmd": "echo first", "cores": 1, "hours": 0.0002}]
    night.work(datetime.now() + timedelta(seconds=4))
    mac["runs"] = [{"cmd": "echo second", "cores": 1, "hours": 0.0002}]
    night.work(datetime.now() + timedelta(seconds=4))
    text = (night.HOME / "latest.md").read_text()
    assert "echo first" in text and "echo second" in text


def test_drivers_of_a_killed_runner_are_stopped_first(tmp_path):
    stray = night.subprocess.Popen(["bash", "-c", "sleep 62.5 & wait"], start_new_session=True)
    other = night.subprocess.Popen(["sleep", "62.75"], start_new_session=True)
    path = tmp_path / "drivers.json"
    night.save_state(path, {"drivers": [{"pid": stray.pid, "born": night._born(stray.pid)}, {"pid": other.pid, "born": "another day"}]})
    night.threading.Thread(target=stray.wait).start()
    assert night.end_strays(path) and stray.poll() is not None
    assert other.poll() is None, "a number used again by someone else must be left alone"
    other.kill()
    other.wait()
    assert night.end_strays(tmp_path / "none.json")


def test_two_folders_own_different_containers(monkeypatch, tmp_path):
    import importlib
    monkeypatch.setenv("THERMAL_NIGHT", str(tmp_path))
    first = night.OWNER
    try:
        assert importlib.reload(night).OWNER != first
    finally:
        monkeypatch.undo()
        importlib.reload(night)


def test_a_fix_gives_a_finished_or_failed_run_another_try():
    q = [{**r, "commit": "new"} for r in queue({"cmd": "a", "cores": 1, "hours": 1}, {"cmd": "b", "cores": 1, "hours": 1})]
    state = {q[0]["key"]: {"status": "ok", "commit": "old"}, q[1]["key"]: {"status": "failed", "fails": 2, "commit": "old"}}
    assert names(night.pick(q, state, [], 8)) == ["a", "b"]
    for past in state.values():
        past["commit"] = "new"
    assert night.pick(q, state, [], 8) == []


def test_the_same_run_never_starts_twice():
    q = queue({"cmd": "a", "cores": 1, "hours": 1}, {"cmd": "a", "cores": 1, "hours": 1})
    assert len(q) == 1 and names(night.pick(q * 2, {}, [], 8)) == ["a"]


def test_a_broken_state_file_falls_back_to_the_one_before(tmp_path):
    path = tmp_path / "state.json"
    assert night.load_state(path) == {}
    night.save_state(path, {"a": 1})
    night.save_state(path, {"a": 2})
    assert night.load_state(path) == {"a": 2}
    path.write_text('{"a": ')
    assert night.load_state(path) == {"a": 1} and list(tmp_path.glob("*.broken.*"))


@pytest.fixture
def mac(tmp_path, monkeypatch):
    """The runner in an empty folder, with Docker and git played by hand. `world` holds our containers and what the clock says."""
    world = {"ours": {}, "others": [], "plugged": True, "runs": [], "branches": {}}
    (tmp_path / "logs").mkdir()
    monkeypatch.setattr(night, "HOME", tmp_path)
    monkeypatch.setattr(night, "SHUTDOWN_S", 6)
    monkeypatch.setattr(night, "stop", night.threading.Event())
    monkeypatch.setattr(night, "plugged_in", lambda: world["plugged"])
    monkeypatch.setattr(night, "docker_ready", lambda: True)
    monkeypatch.setattr(night, "shim", lambda: tmp_path)
    monkeypatch.setattr(night, "ours", lambda timeout=20: dict(world["ours"]))
    monkeypatch.setattr(night, "others", lambda: world["others"])
    monkeypatch.setattr(night, "_out", lambda *cmd, **k: world["ours"].clear() if cmd[:2] == ("docker", "stop") else "")
    monkeypatch.setattr(night, "checkout", lambda b: (tmp_path, "abc"))
    monkeypatch.setattr(night.board, "load", lambda: [item(runs=world["runs"])])
    monkeypatch.setattr(night.shutil, "disk_usage", lambda p: type("D", (), {"free": 1e12}))
    monkeypatch.setattr(night.subprocess, "Popen", _popen(night.subprocess.Popen))
    return world


def _popen(real):
    return lambda cmd, **kw: real(["sleep", "60"] if cmd[0] == "caffeinate" else cmd, **kw)


def states():
    return {s["cmd"]: s["status"] for s in night.load_state(night.HOME / "state.json").values()}


def test_the_end_of_the_night_stops_children_too(mac):
    mac["runs"] = [{"cmd": "sleep 61.25 & wait", "cores": 4, "hours": 9, "restarts": True}, {"cmd": "echo hi", "cores": 1, "hours": 0.0002}]
    night.work(datetime.now() + timedelta(seconds=3))
    assert states() == {"sleep 61.25 & wait": "stopped", "echo hi": "ok"}
    assert night.subprocess.run(["pgrep", "-f", "sleep 61.25"], capture_output=True).returncode == 1
    assert "Ended: 7 AM" in (night.HOME / "latest.md").read_text()


def test_nothing_starts_after_seven_or_on_battery(mac, monkeypatch):
    mac["runs"] = [{"cmd": "echo hi", "cores": 1, "hours": 0.1}]
    monkeypatch.setattr(night, "checkout", lambda b: (night.time.sleep(1.2), (night.HOME, "abc"))[1])  # slow git across the hour
    night.work(datetime.now() + timedelta(seconds=1))
    mac["plugged"] = False
    night.work(datetime.now() + timedelta(hours=1))
    assert states() == {}


def test_a_solve_by_hand_takes_a_place(mac):
    mac["runs"] = [{"cmd": "echo big", "cores": 4, "hours": 0.0002}, {"cmd": "echo small", "cores": 1, "hours": 0.0002}]
    mac["others"] = [{"key": "x", "cores": 4}]
    night.work(datetime.now() + timedelta(seconds=4))
    assert states() == {"echo small": "ok"}


def test_told_to_stop_ends_at_once(mac):
    mac["runs"] = [{"cmd": "sleep 61.5", "cores": 4, "hours": 9, "restarts": True}]
    night.threading.Timer(1.5, night.stop.set).start()
    t0 = night.time.monotonic()
    night.work(datetime.now() + timedelta(hours=1))
    assert night.time.monotonic() - t0 < 8 and states() == {"sleep 61.5": "stopped"}


def test_a_container_that_will_not_stop_blocks_the_next_start(mac, monkeypatch):
    mac["runs"], mac["ours"] = [{"cmd": "echo hi", "cores": 1, "hours": 0.1}], {"f" * 64: "001-old"}
    monkeypatch.setattr(night, "_out", lambda *a, **k: "")  # docker stop answers, the container stays
    night.work(datetime.now() + timedelta(hours=1))
    assert states() == {} and "without its driver" in (night.HOME / "latest.md").read_text()


def test_a_silent_docker_is_not_an_empty_one(monkeypatch):
    monkeypatch.setattr(night.subprocess, "run", lambda *a, **k: (_ for _ in ()).throw(night.subprocess.TimeoutExpired("docker", 20)))
    with pytest.raises(night.Unsure):
        night.ours()


def test_a_branch_that_cannot_be_updated_waits_for_a_person(mac, monkeypatch):
    mac["runs"] = [{"cmd": "echo old", "cores": 1, "hours": 0.1, "branch": "feat/gone"}, {"cmd": "echo hi", "cores": 1, "hours": 0.0002}]

    def checkout(branch):
        if branch != "main":
            raise night.Unsure("feat/gone could not be updated")
        return night.HOME, "abc"
    monkeypatch.setattr(night, "checkout", checkout)
    night.work(datetime.now() + timedelta(seconds=4))
    assert states() == {"echo hi": "ok"} and "feat/gone could not be updated" in (night.HOME / "latest.md").read_text()


def test_clones_follow_their_branch_and_keep_results(tmp_path, monkeypatch):
    def git(path, *args):
        return night.subprocess.run(["git", "-C", str(path), "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True, capture_output=True, text=True).stdout.strip()

    def commit(text):
        (origin / "results.json").write_text(text)
        git(origin, "add", "-A")
        git(origin, "commit", "-qm", text)
        return git(origin, "rev-parse", "HEAD")
    origin = tmp_path / "origin"
    origin.mkdir()
    git(origin, "init", "-qb", "main")
    commit("0")
    git(origin, "checkout", "-qb", "feat/a")
    monkeypatch.setattr(night, "HOME", tmp_path / "home")
    monkeypatch.setattr(night, "REPO", str(origin))
    path, first = night.checkout("feat/a")
    second = commit("1")
    assert night.checkout("feat/a") == (path, second) and first != second
    (path / "results.json").write_text("solved tonight")
    commit("2")
    with pytest.raises(night.Unsure, match="in the way"):
        night.checkout("feat/a")
    assert (path / "results.json").read_text() == "solved tonight"
    git(origin, "checkout", "-q", "main")
    git(origin, "branch", "-qD", "feat/a")
    with pytest.raises(night.Unsure, match="gone"):
        night.checkout("feat/a")
    origin.rename(tmp_path / "offline")
    monkeypatch.setattr(night, "online", lambda: True)
    with pytest.raises(night.Unsure, match="could not be fetched"):
        night.checkout("feat/a")
    monkeypatch.setattr(night, "online", lambda: False)
    assert night.checkout("feat/a") == (path, second)


def test_a_ready_job_is_on_the_board_and_says_what_to_do():
    job = {"job": "a job", "where": "cloud", "branch": "results/j", "state": "ready", "inputs": []}
    steps = item(elsewhere=[job], notes="\n## Cloud job\n1. Do it.\n")
    assert board.errors(steps) == [] and "Ready for a cloud session" in board.render([steps]) and "Running elsewhere" not in board.render([steps])
    assert any("Cloud job" in e for e in board.errors({**steps, "notes": "nothing"}))


def test_a_ready_job_needs_its_inputs_in_the_repository():
    """A cloud session sees the repository and not the Mac. Job 020 stopped on 1 January 2027 because its thesis was only on the Mac."""
    job = {"job": "a job", "where": "cloud", "branch": "results/j", "state": "ready", "cmd": "x", "results": ["r.json"], "hours": 1}
    assert any("must list its inputs" in e for e in board.errors(item(elsewhere=[job])))
    assert any("not in the repository" in e for e in board.errors(item(elsewhere=[{**job, "inputs": ["papers/thesis.pdf"]}])))
    assert board.errors(item(elsewhere=[{**job, "inputs": ["validation/square_pins_data.json"]}])) == []
    assert any("no results" in e for e in board.errors(item(elsewhere=[{**job, "inputs": [], "results": []}])))


def test_what_a_job_will_write_is_not_a_missing_result(tmp_path):
    (tmp_path / "investigations").mkdir()
    (tmp_path / "investigations" / "001-t.md").write_text("  - {job: J, results: [validation/later.json], hours: 1}\n")
    assert board.not_saved(tmp_path / "investigations") == []
    (tmp_path / "investigations" / "001-t.md").write_text("results: [validation/later.json]\nThe number is in validation/later.json.\n")
    assert len(board.not_saved(tmp_path / "investigations")) == 1
