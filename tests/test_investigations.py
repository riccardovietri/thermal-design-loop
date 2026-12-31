"""The register of open questions (investigations/) and the night runner that works down its queue. No solver, no Docker here."""
from datetime import datetime, timedelta

import pytest

from investigations import board, night

HEAD = {"title": "T", "question": "Q?", "could_change": "C", "status": "queued", "rule": "R", "rule_set": "2026-12-30",
        "runs": [{"cmd": "uv run python x.py", "cores": 4, "hours": 2}]}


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
    ({"runs": [{"cmd": "x", "cores": 1, "hours": 9}]}, "night"), ({"rule_set": None}, "rule_set"),
])
def test_an_incomplete_entry_is_refused(changes, word):
    assert any(word in e for e in board.errors(item(**changes)))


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
