"""One command for a solve in a cloud session: checks the machine, runs, waits, records and pushes. Nobody has to write a script around it.

    uv run python -m investigations.job results/some-branch            # start it, or look how it is going
    uv run python -m investigations.job results/some-branch --prompt   # the message that starts a session
    uv run python -m investigations.job results/some-branch --retry    # only after a failure that a person has looked at

The job is the entry with that branch under `elsewhere` in investigations/, with `cmd`, `results` and `hours`.
Exit code 0: finished and pushed. 1: failed, the record is pushed if it could be. 3: still running, give the same command again.
Whether a solve failed is decided by the exit code of `cmd`, never by searching a log. "Finished" does not mean settled: the rule in the investigation decides that.
"""
import argparse
import json
import os
import shlex
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from investigations import board

ROOT = Path(__file__).resolve().parents[1]
FINISHED, FAILED, RUNNING = 0, 1, 3
QUIET_MIN = 30  # no solver log has grown for this long: said, not acted on
TAIL = 200


def find(items: list[dict], branch: str) -> tuple[dict, dict]:
    found = [(i, j) for i in items for j in i.get("elsewhere") or [] if j.get("branch") == branch]
    if len(found) != 1:
        raise SystemExit(f"{len(found)} jobs have the branch {branch}, expected one")
    return found[0]


def prompt(item: dict, job: dict, base: str) -> str:
    start = f"In riccardovietri/thermal-design-loop: git fetch origin {base} && git checkout --detach origin/{base}\n"
    if job.get("cmd"):
        return start + (f"Then run: uv run python -m investigations.job {job['branch']}\n"
                        f"It checks the machine, solves, records and pushes. About {job['hours']:g} h. Exit code 3 means still running: run the same command again until it is 0 or 1.\n"
                        "It waits 9 minutes each time. If you can run it in the background, add --minutes 110.\n"
                        "Write no scripts, watchers or log filters, and change no code, settings or limits. On exit code 1, stop and report what it printed. Do not retry.\n"
                        f"At the end, report its last lines and compare them with the rule in investigations/{item['file']}.")
    have = ", ".join(job.get("inputs") or []) or "none"
    return start + (f"Then follow \"Cloud job\" in investigations/{item['file']}. Push to {job['branch']}.\nInputs, all in the repository: {have}.\n"
                    "If something you need is missing, say exactly what in one line and go on with the steps that do not need it.")


def sh(*cmd: str, cwd: Path = ROOT) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def must(*cmd: str, cwd: Path = ROOT) -> str:
    done = sh(*cmd, cwd=cwd)
    if done.returncode:
        raise SystemExit(f"{shlex.join(cmd)} failed:\n{(done.stdout + done.stderr)[-2000:]}")
    return done.stdout.strip()


def containers() -> list[str]:
    return must("docker", "ps", "-q").split()


def docker_on() -> None:
    """Start Docker where nobody else does, which is a cloud machine, also after it has restarted in the middle of a job."""
    if sh("docker", "info").returncode:
        if sys.platform != "linux":
            raise SystemExit("Docker does not answer")
        subprocess.Popen(["dockerd"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        for _ in range(60):
            time.sleep(1)
            if not sh("docker", "info").returncode:
                break
        else:
            raise SystemExit("Docker did not start within a minute")


def ready_docker() -> None:
    """Docker, the pinned OpenFOAM, and a check that it repeats the saved 3D numbers."""
    from level3.foam import IMAGE
    docker_on()
    if containers():
        raise SystemExit("a container is already running here. One solve at a time")
    must("docker", "pull", IMAGE)
    print("OpenFOAM is here, checking it against the saved numbers (about a minute)", flush=True)
    must(sys.executable, "validation/level3_smoke.py")


def on_branch(branch: str, root: Path) -> None:
    if must("git", "branch", "--show-current", cwd=root) == branch:
        return
    if must("git", "status", "--porcelain", cwd=root):
        raise SystemExit("there are uncommitted changes here, commit or remove them first")
    if sh("git", "switch", branch, cwd=root).returncode:  # also finds it on origin
        must("git", "switch", "-c", branch, cwd=root)


def read(folder: Path) -> dict:
    path = folder / "state.json"
    return json.loads(path.read_text()) if path.exists() else {}


def write(folder: Path, **changes) -> dict:
    state = {**read(folder), **changes}
    tmp = folder / "state.tmp"
    tmp.write_text(json.dumps(state, indent=2) + "\n")
    tmp.replace(folder / "state.json")
    return state


def alive(folder: Path) -> bool:
    """Is the worker still there? Its number has a file of its own, so that writing it cannot undo what the worker writes."""
    path = folder / "worker.pid"
    if not path.exists():
        return False
    pid = int(path.read_text())
    try:
        os.waitpid(pid, os.WNOHANG)  # a worker that ended stays listed until its parent has asked
    except ChildProcessError:
        pass
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    return True


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def tail(path: Path, n: int = TAIL) -> str:
    return "\n".join(path.read_text(errors="replace").splitlines()[-n:]) if path.exists() else ""


def solver_log(root: Path, since: float) -> Path | None:
    """The solver log that grew last, of those written since the job began."""
    logs = [p for p in (root / "runs").rglob("log.*") if p.is_file() and p.stat().st_mtime >= since]
    return max(logs, key=lambda p: p.stat().st_mtime, default=None)


def progress(root: Path, state: dict) -> str:
    hours = (time.time() - state["began"]) / 3600
    line = f"{now()}: {hours:.1f} h of about {state['hours']:g} h"
    log = solver_log(root, state["began"])
    if log:
        with log.open("rb") as f:
            f.seek(max(0, log.stat().st_size - 200_000))
            times = [x for x in f.read().decode(errors="replace").splitlines() if x.startswith("Time = ")]
        quiet = (time.time() - log.stat().st_mtime) / 60
        line += f", {log.name}" + (f" at {times[-1][7:]}" if times else "") + (f", NOTHING WRITTEN for {quiet:.0f} min" if quiet > QUIET_MIN else "")
    return line


def publish(root: Path, folder: Path, job: dict) -> dict:
    """Record, commit and push. Safe to repeat, so a push that failed is tried again by the next call."""
    state = read(folder)
    record = root / "records" / job["branch"].split("/", 1)[-1]
    record.mkdir(parents=True, exist_ok=True)
    (record / "job.json").write_text(json.dumps({k: state[k] for k in ("state", "cmd", "code", "commit", "started", "ended", "cores")}, indent=2) + "\n")
    (record / "output.txt").write_text(tail(folder / "output.txt") + "\n")
    if state["state"] == "failed" and (log := solver_log(root, state["began"])):
        (record / "solver_end.txt").write_text(f"{log.relative_to(root)}\n\n{tail(log)}\n")
    files = [str(record.relative_to(root)), *(r for r in job["results"] if (root / r).exists())]
    must("git", "add", "--", *files, cwd=root)
    if sh("git", "diff", "--cached", "--quiet", cwd=root).returncode:
        must("git", "commit", "-q", "-m", f"docs: {job['branch']} {state['state']}", "--", *files, cwd=root)
    pushed = sh("git", "push", "-q", "-u", "origin", job["branch"], cwd=root)
    return write(folder, pushed=not pushed.returncode, push_error=pushed.stderr[-1000:])


def work(root: Path, folder: Path, job: dict) -> None:
    """The part that outlives the command that started it."""
    while job.get("docker") and containers():  # left by a worker that was stopped. Its solve goes on, and `cmd` picks it up afterwards
        time.sleep(30)
    with (folder / "output.txt").open("a") as out:
        code = subprocess.run(shlex.split(job["cmd"]), cwd=root, stdout=out, stderr=subprocess.STDOUT).returncode
    write(folder, state="failed" if code else "finished", code=code, ended=now())
    publish(root, folder, job)


def start(root: Path, folder: Path, job: dict, again: bool = False) -> None:
    """`again`: the same job goes on after its worker was stopped, so its start time and commit stay."""
    folder.mkdir(parents=True, exist_ok=True)
    fresh = {} if again else {"commit": must("git", "rev-parse", "HEAD", cwd=root), "began": time.time(), "started": now()}
    write(folder, state="running", cmd=job["cmd"], hours=job["hours"], cores=os.cpu_count(), pushed=False, **fresh)
    with (folder / "worker.txt").open("a") as out:
        worker = subprocess.Popen([sys.executable, "-m", "investigations.job", job["branch"], "--worker"], cwd=root, stdout=out, stderr=out, start_new_session=True)
    (folder / "worker.pid").write_text(str(worker.pid))


def follow(root: Path, folder: Path, job: dict, minutes: float, every: float = 600) -> int:
    end, said, restarted = time.time() + 60 * minutes, 0.0, False
    while True:
        there = alive(folder)  # before the state, so that a worker that ends in between is not taken for a lost one
        state = read(folder)
        if state["state"] != "running" and (state["pushed"] or not there):
            break
        if not there:
            if restarted:
                print(f"THE RUNNER ITSELF FAILED, twice. Report this:\n{tail(folder / 'worker.txt', 40)}")
                return FAILED
            print("the worker was stopped from outside, giving the same command again. It goes on from its last checkpoint", flush=True)
            if job.get("docker"):
                docker_on()
            start(root, folder, job, again=True)
            restarted = True
        if time.time() - said >= every:
            print(progress(root, state), flush=True)
            said = time.time()
        if time.time() >= end:
            print("STILL RUNNING. Give the same command again.")
            return RUNNING
        time.sleep(min(5, every))
    if not state["pushed"]:
        state = publish(root, folder, job)
    print(tail(folder / "output.txt", 60))
    print(f"{state['state'].upper()}, exit code {state['code']}, {state['started']} to {state['ended']}. "
          + (f"Pushed to {job['branch']}." if state["pushed"] else f"NOT PUSHED: {state['push_error']}"))
    return FINISHED if state["state"] == "finished" and state["pushed"] else FAILED


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("branch")
    ap.add_argument("--prompt", action="store_true")
    ap.add_argument("--retry", action="store_true")
    ap.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--base", default="feat/pin-mesh-sst", help="branch that the session starts from")
    ap.add_argument("--minutes", type=float, default=9, help="how long this command waits before it returns 3")
    a = ap.parse_args()
    item, job = find(board.load(), a.branch)
    if a.prompt:
        print(prompt(item, job, a.base))
        return 0
    if not job.get("cmd"):
        raise SystemExit(f"this job has no command, it needs thinking. Follow \"Cloud job\" in investigations/{item['file']}")
    folder = ROOT / "runs" / "jobs" / a.branch.replace("/", "_")
    if a.worker:
        work(ROOT, folder, job)
        return 0
    state = read(folder)
    if not state or (a.retry and state["state"] == "failed"):
        if bad := board.errors({**item, "elsewhere": [{**job, "state": "ready"}]}):
            raise SystemExit("\n".join(bad))
        on_branch(a.branch, ROOT)
        if job.get("docker"):
            ready_docker()
        start(ROOT, folder, job)
    return follow(ROOT, folder, job, a.minutes)


if __name__ == "__main__":
    sys.exit(main())
