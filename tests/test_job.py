"""The runner for cloud jobs (investigations/job.py), with a small command in place of a solver. No Docker."""
import json
import os
import signal
import subprocess
import sys
import time

import pytest

from investigations import job as runner

NAME = "results/j"


@pytest.fixture
def place(tmp_path, monkeypatch):
    """A repository with a remote, and a worker that is this module's `work` in a process of its own."""
    def git(*a, cwd):
        subprocess.run(["git", "-c", "init.defaultBranch=main", *a], cwd=cwd, check=True, capture_output=True)
    root, remote = tmp_path / "repo", tmp_path / "remote.git"
    root.mkdir()
    git("init", "--bare", str(remote), cwd=tmp_path)
    git("init", cwd=root)
    git("config", "user.email", "t@example.com", cwd=root)
    git("config", "user.name", "T", cwd=root)
    (root / ".gitignore").write_text("runs/\n")
    git("add", ".", cwd=root)
    git("commit", "-m", "start", cwd=root)
    git("remote", "add", "origin", str(remote), cwd=root)
    runner.on_branch(NAME, root)
    folder = root / "runs/jobs/results_j"
    popen = subprocess.Popen

    def make(code, **more):
        job = {"branch": NAME, "cmd": f"{sys.executable} -c '{code}'", "results": ["out.json"], "hours": 1, **more}
        call = f"import json; from pathlib import Path; from investigations import job; job.work(Path({str(root)!r}), Path({str(folder)!r}), json.loads({json.dumps(job)!r}))"

        def fake(cmd, **kw):
            if "--worker" in cmd:
                cmd, kw = [sys.executable, "-c", call], {**kw, "cwd": runner.ROOT}
            return popen(cmd, **kw)
        monkeypatch.setattr(runner.subprocess, "Popen", fake)
        return root, folder, job
    return make


def pushed(root, path):
    return subprocess.run(["git", "show", f"origin/{NAME}:{path}"], cwd=root, capture_output=True, text=True).stdout


def test_a_finished_job_is_recorded_and_pushed(place, capsys):
    """The start-up line of OpenFOAM holds the words of a crash. Only the exit code counts."""
    root, folder, job = place('open("out.json", "w").write("7"); print("Floating point exception trapping enabled")')
    runner.start(root, folder, job)
    assert runner.follow(root, folder, job, 1, every=0.1) == runner.FINISHED
    assert pushed(root, "out.json") == "7" and json.loads(pushed(root, "records/j/job.json"))["state"] == "finished"
    assert "FINISHED, exit code 0" in capsys.readouterr().out


def test_a_failed_job_is_recorded_and_not_started_again(place):
    root, folder, job = place('import pathlib; p = pathlib.Path("runs/case"); p.mkdir(); (p / "log.solver").write_text("Time = 3\\nhot"); open("tries", "a").write("x"); raise SystemExit(5)')
    runner.start(root, folder, job)
    assert runner.follow(root, folder, job, 1, every=0.1) == runner.FAILED
    assert runner.follow(root, folder, job, 1, every=0.1) == runner.FAILED
    assert (root / "tries").read_text() == "x"
    assert json.loads(pushed(root, "records/j/job.json"))["code"] == 5 and "hot" in pushed(root, "records/j/solver_end.txt")


def test_a_running_job_says_so_and_a_stopped_worker_goes_on(place, capsys):
    root, folder, job = place('import os, time; open("tries", "a").write("x"); time.sleep(0 if os.path.getsize("tries") > 1 else 60)')
    runner.start(root, folder, job)
    assert runner.follow(root, folder, job, 0.02, every=0.1) == runner.RUNNING
    began = runner.read(folder)["began"]
    while not (root / "tries").exists():
        time.sleep(0.05)
    os.killpg(int((folder / "worker.pid").read_text()), signal.SIGKILL)
    assert runner.follow(root, folder, job, 1, every=0.1) == runner.FINISHED
    assert (root / "tries").read_text() == "xx" and runner.read(folder)["began"] == began
    assert "stopped from outside" in capsys.readouterr().out


@pytest.mark.parametrize("needs_docker", [True, False])
def test_docker_is_started_again_before_a_lost_solve_goes_on(place, monkeypatch, needs_docker):
    """A cloud machine that restarts comes back without Docker. The steady solve of size 2 was lost that way on 1 January 2027."""
    root, folder, job = place("pass")
    folder.mkdir(parents=True)
    runner.write(folder, state="running", cmd=job["cmd"], hours=1, began=time.time(), started="", commit="", pushed=False)
    calls = []
    monkeypatch.setattr(runner, "docker_on", lambda: calls.append("docker"))

    def start(*args, again=False):
        calls.append("start")
        runner.write(folder, state="finished", code=0, ended="", pushed=True)
    monkeypatch.setattr(runner, "start", start)
    assert runner.follow(root, folder, {**job, "docker": needs_docker}, 1, every=0.1) == runner.FINISHED
    assert calls == (["docker", "start"] if needs_docker else ["start"])


def test_a_push_that_failed_is_tried_again(place, capsys):
    root, folder, job = place('open("out.json", "w").write("7")')
    url = subprocess.run(["git", "remote", "get-url", "origin"], cwd=root, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "remote", "set-url", "origin", "/nowhere"], cwd=root, check=True)
    runner.start(root, folder, job)
    assert runner.follow(root, folder, job, 1, every=0.1) == runner.FAILED
    assert "NOT PUSHED" in capsys.readouterr().out
    subprocess.run(["git", "remote", "set-url", "origin", url], cwd=root, check=True)
    assert runner.follow(root, folder, job, 1, every=0.1) == runner.FINISHED


def test_the_message_for_a_session_names_the_command_or_the_inputs():
    item = {"file": "001-t.md"}
    run = runner.prompt(item, {"branch": NAME, "cmd": "x", "hours": 3}, "main")
    assert f"investigations.job {NAME}" in run and "Write no scripts" in run
    assert "data.json" in runner.prompt(item, {"branch": NAME, "inputs": ["data.json"]}, "main")
