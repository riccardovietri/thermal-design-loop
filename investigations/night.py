"""Work down the queue in investigations/ at night, on the Mac, while it is plugged in. Nothing is pushed or published.

    uv run python -m investigations.night --install     # start it every night (launchd). --uninstall removes it
    uv run python -m investigations.night --status      # what is done, what is next
    uv run python -m investigations.night               # what launchd calls: exits at once outside 23:00 to 07:00 or on battery
    uv run python -m investigations.night --now         # do not wait for the night. Stops at the next 07:00

A solve started by hand is left alone and counted, so the queue takes what is free.

Everything it writes is in ~/.thermal-night: `latest.md` (last night in words), `state.json`, `logs/`, and one checkout per branch in `work/`.
Solves share the memory bandwidth, and one that runs on four cores waits for its slowest. Measured on the M3 Pro on 2026-12-30: two
four-core solves at once ran at 53% and 46% of their own speed, one beside two single-core ones at 74% and 84%. Hence SLOTS.
"""
import argparse
import fcntl
import hashlib
import json
import os
import plistlib
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

from investigations import board

HOME = Path(os.environ.get("THERMAL_NIGHT", "~/.thermal-night")).expanduser()
REPO = "https://github.com/riccardovietri/thermal-design-loop.git"
START, STOP = 23, 7  # hours of the day
SLOTS = {4: 1, 1: 2}  # cores: how many such solves at once
TRIES, MIN_DISK_GB = 2, 15
SHUTDOWN_S = 90  # for everything together. launchd kills the runner after 120
OWNER = f"thermal-night-{hashlib.sha256(str(HOME.resolve()).encode()).hexdigest()[:12]}"  # the label on every container started from this folder
stop = threading.Event()  # set by SIGTERM: logout, --uninstall, Ctrl-C
LABEL = "com.riccardovietri.thermal-night"
PLIST = Path("~/Library/LaunchAgents").expanduser() / f"{LABEL}.plist"


def hours_left(now: datetime) -> float:
    """Hours until STOP, 0 outside the window."""
    if STOP <= now.hour < START:
        return 0.0
    return (_next_stop(now) - now).total_seconds() / 3600


def _next_stop(now: datetime) -> datetime:
    stop = now.replace(hour=STOP, minute=0, second=0, microsecond=0)
    return stop if stop > now else stop + timedelta(days=1)


def admitted(items: list[dict]) -> tuple[list[dict], list[str]]:
    """The register without the queued entries that the board refuses, for example for a missing plan, and what is wrong with those."""
    refused = {i["id"]: board.errors(i) for i in items if i.get("status") in board.RUNS_AT_NIGHT}
    return [i for i in items if not refused.get(i["id"])], [f"not started, {e}" for errors in refused.values() for e in errors]


def runs(items: list[dict]) -> list[dict]:
    """Every run still to do, active investigations first, in the order of the files. The key changes with the command. Doubles are dropped."""
    out, seen = [], set()
    for item in sorted((i for i in items if i["status"] in board.RUNS_AT_NIGHT), key=lambda i: (board.RUNS_AT_NIGHT.index(i["status"]), i["id"])):
        for run in item["runs"]:
            if not run.get("done"):
                branch = run.get("branch", "main")
                same = hashlib.sha256((branch + run["cmd"]).encode()).hexdigest()[:10]
                if same in seen:
                    continue
                seen.add(same)
                key = f"{item['id']}-{same}"
                out.append({**run, "branch": branch, "id": item["id"], "title": item["title"], "key": key})
    return out


def pick(queue: list[dict], state: dict, running: list[dict], hours: float) -> list[dict]:
    """What to start now, given what is running and the hours left tonight. What happened to a run counts only for the commit it ran on:
    a fix makes it worth another try."""
    free = {c: n - sum(r["cores"] == c for r in running) for c, n in SLOTS.items()}
    busy = {r["key"] for r in running}
    open_above, out = set(), []
    for run in queue:
        past = state.get(run["key"], {})
        past = past if past.get("commit") == run.get("commit") else {}
        if past.get("status") == "ok":
            continue
        ready = not (run.get("after") and run["id"] in open_above)
        open_above.add(run["id"])
        if (ready and run["key"] not in busy and past.get("fails", 0) < TRIES and free[run["cores"]] > 0
                and (run.get("restarts") or run["hours"] <= hours)):
            free[run["cores"]] -= 1
            busy.add(run["key"])
            out.append(run)
    return out


def report(night: str, events: list[dict], items: list[dict], ended: str, problems: list[str] = ()) -> str:
    word = {"ok": "Finished", "stopped": "Stopped, continues next night", "failed": "FAILED"}
    out = [f"# Night of {night}\n", f"Ended: {ended}\n"]
    if problems:
        out += ["## Needs a hand\n", *(f"- {p}" for p in problems), ""]
    for e in events:
        tail = Path(e["log"]).read_text(errors="replace").splitlines()[-8:] if Path(e["log"]).exists() else []
        out += [f"## {word[e['status']]}: {e['id']}. {e['title']}\n", f"`{e['cmd']}`, {e['hours']:.1f} h. Log: {e['log']}\n",
                "```", *(line[:300] for line in tail), "```\n"]
    waiting = [i for i in items if i["status"] == "waiting"]
    if waiting:
        out += ["## Waiting on Riccardo\n", *(f"- {i['id']}. {i['title']}: {i['needs']}" for i in waiting)]
    return "\n".join(out) + "\n"


def load_state(path: Path) -> dict:
    """The last good state. A broken file is set aside, never a reason to lose the night."""
    for p in (path, path.with_suffix(".bak")):
        try:
            return json.loads(p.read_text())
        except FileNotFoundError:
            continue
        except ValueError:
            p.replace(p.with_name(f"{p.name}.broken.{time.time_ns()}"))
    return {}


def save_state(path: Path, state: dict) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=1))
    if path.exists():
        shutil.copyfile(path, path.with_suffix(".bak"))
    tmp.replace(path)


# From here on: the Mac, git and Docker. Every helper has a time limit, and a Docker answer that does not come is an error, not "nothing runs".

class Orphan(Exception):
    """A container of ours that has no driver and does not stop."""


class Unsure(Exception):
    """Docker or git did not answer, so nothing may be started on the strength of it."""


def _out(*cmd: str, timeout: float = 20) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=True).stdout
    except (subprocess.SubprocessError, OSError) as e:
        raise Unsure(f"{' '.join(cmd[:3])}: {e}") from e


def _git(path: Path, *args: str, timeout: float = 120) -> str:
    return _out("git", "-C", str(path), *args, timeout=timeout).strip()


def plugged_in() -> bool:
    return "AC Power" in _out("pmset", "-g", "batt")


def docker_ready() -> bool:
    def up():
        try:
            return bool(_out("docker", "info", timeout=30))
        except Unsure:
            return False
    if up():
        return True
    subprocess.run(["open", "-ga", "Docker"], timeout=30)
    for _ in range(18):
        if stop.wait(10):
            return False
        if up():
            return True
    return False


def shim() -> Path:
    """A `docker` for the drivers that labels each container with its run. The label, not the folder, says that a container is ours."""
    real = shutil.which("docker")
    if not real or Path(real).is_relative_to(HOME):
        raise Unsure("no docker command")
    path = HOME / "bin" / "docker"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"""#!/bin/bash
if [ "$1" = run ]; then shift; exec "{real}" run --label "{OWNER}=${{THERMAL_NIGHT_RUN:?}}" "$@"; fi
exec "{real}" "$@"
""")
    path.chmod(0o755)
    return path.parent


def ours(timeout: float = 20) -> dict[str, str]:
    """Our containers and the run each belongs to."""
    lines = _out("docker", "ps", "--no-trunc", "--filter", f"label={OWNER}", "--format", f'{{{{.ID}}}} {{{{.Label "{OWNER}"}}}}', timeout=timeout)
    return dict(line.split(maxsplit=1) for line in lines.splitlines() if line.strip())


def others() -> list[dict]:
    """OpenFOAM solves that somebody else started, as takers of our places. They are never touched."""
    from level3.foam import IMAGE
    mine = set(ours())
    found = [c for c in _out("docker", "ps", "-q", "--no-trunc", "--filter", f"ancestor={IMAGE}").split() if c not in mine]
    if not found:
        return []
    cpus = _out("docker", "inspect", "--format", "{{.HostConfig.NanoCpus}}", *found).split()
    return [{"key": c, "cores": 1 if 0 < int(n) <= 1e9 else 4} for c, n in zip(found, cpus)]  # no limit counts as a large one


def online() -> bool:
    try:
        socket.create_connection(("github.com", 443), 10).close()
        return True
    except OSError:
        return False


def checkout(branch: str) -> tuple[Path, str]:
    """One clone per branch, and its commit. It only ever moves forward, and results of earlier nights stay in it. Offline it is used as it is. If it
    cannot follow its branch, the run waits for a person, because old code would answer the wrong question."""
    path = HOME / "work" / f"{branch.replace('/', '-')}-{hashlib.sha256(branch.encode()).hexdigest()[:6]}"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        new = path.with_name(path.name + ".new")
        if new.exists():
            new.replace(new.with_name(f"{new.name}.{time.time_ns()}"))
        _out("git", "clone", "-q", "--branch", branch, REPO, str(new), timeout=600)
        new.replace(path)
        return path, _git(path, "rev-parse", "HEAD")
    try:
        _git(path, "fetch", "-q", "--prune", "origin")
    except Unsure as e:
        if online():
            raise Unsure(f"{branch} could not be fetched in {path}: {e}") from None
        return path, _git(path, "rev-parse", "HEAD")
    try:
        _git(path, "merge", "-q", "--ff-only", f"origin/{branch}")
    except Unsure:
        gone = "the branch is gone" if not _git(path, "branch", "-r", "--list", f"origin/{branch}") else "saved results or commits here are in the way"
        raise Unsure(f"{branch} could not be updated in {path}: {gone}") from None
    return path, _git(path, "rev-parse", "HEAD")


def update_queue() -> bool:
    """Move the register to main, or to its own branch until it is merged. True if anything changed, so that the new runner takes over."""
    root = board.HERE.parent
    if not root.is_relative_to(HOME):
        return False
    before = _git(root, "rev-parse", "HEAD")
    try:
        _git(root, "fetch", "-q", "--prune", "origin")
    except Unsure:
        if online():
            raise
        return False
    ref = "origin/main" if _git(root, "ls-tree", "origin/main", "investigations/night.py") else "origin/feat/investigations"
    _git(root, "checkout", "-q", "--detach", ref)
    return _git(root, "rev-parse", "HEAD") != before


def _alive(group: int) -> bool:
    try:
        os.killpg(group, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def end_groups(procs: list[subprocess.Popen], end: float) -> bool:
    """Stop drivers and everything they started. True if all of it is gone."""
    for sig, wait in ((signal.SIGTERM, 25), (signal.SIGKILL, 5)):
        for p in procs:
            if _alive(p.pid):
                try:
                    os.killpg(p.pid, sig)
                except ProcessLookupError:
                    pass
        until = min(end, time.monotonic() + wait)
        while True:
            for p in procs:
                p.poll()  # collect the ended ones, or their group never empties
            if not any(_alive(p.pid) for p in procs):
                return True
            if time.monotonic() >= until:
                break
            time.sleep(0.2)
    return False


def end_containers(keep: set[str], end: float) -> str | None:
    """Stop our containers, except those of the runs in `keep`. None once Docker confirms that they are gone, else what is left."""
    left = "no answer from Docker"
    while (rest := end - time.monotonic()) > 1:
        try:
            mine = [c for c, key in ours(min(20, rest)).items() if key not in keep]
            if not mine:
                return None
            left = f"containers {' '.join(c[:12] for c in mine)}"
            if (rest := end - time.monotonic()) > 1:
                _out("docker", "stop", "-t", "10", *mine, timeout=min(25, rest))
        except Unsure as e:
            left = str(e)
            time.sleep(1)
    return left


def _born(pid: int) -> str:
    """When a process started, so that a number used again is not taken for ours."""
    return subprocess.run(["ps", "-o", "lstart=", "-p", str(pid)], capture_output=True, text=True, timeout=20).stdout.strip()


def end_strays(path: Path) -> bool:
    """Drivers of a runner that was killed. They would go on starting solves that nobody counts."""
    pids = [d["pid"] for d in load_state(path).get("drivers", []) if d["born"] and _born(d["pid"]) == d["born"]]
    for sig in (signal.SIGTERM, signal.SIGKILL):
        for pid in filter(_alive, pids):
            try:
                os.killpg(pid, sig)
            except ProcessLookupError:
                pass
        for _ in range(50):
            if not any(map(_alive, pids)):
                return True
            time.sleep(0.2)
    return False


def why_not() -> str | None:
    try:
        if not plugged_in():
            return "on battery"
    except Unsure as e:
        return str(e)
    if shutil.disk_usage(HOME).free < MIN_DISK_GB * 1e9:
        return f"less than {MIN_DISK_GB} GB of disk left"
    return "told to stop" if stop.is_set() else None


def work(end: datetime) -> None:
    state_file = HOME / "state.json"
    state = load_state(state_file)
    items, problems = admitted(board.load())
    queue, running, events, ended, started = runs(items), [], [], "queue empty", False
    night = (end - timedelta(hours=12)).strftime("%Y-%m-%d")
    if not queue and not problems:
        return
    earlier = HOME / "reports" / f"{night}.json"  # a night can have several starts, and one report
    events += load_state(earlier).get("events", [])
    seen = len(events)
    awake = subprocess.Popen(["caffeinate", "-ims", "-w", str(os.getpid())])

    def write():
        text = report(night, events, items, "still running" if running else ended, problems)
        earlier.parent.mkdir(exist_ok=True)
        save_state(earlier, {"events": events})
        for path in (HOME / "reports" / f"{night}.md", HOME / "latest.md"):
            path.parent.mkdir(exist_ok=True)
            path.write_text(text)

    def record(r, status):
        hours = (time.time() - r["t0"]) / 3600
        past = state.get(r["key"], {})
        fails = past.get("fails", 0) if past.get("commit") == r["commit"] else 0
        state[r["key"]] = {"status": status, "commit": r["commit"], "fails": fails + (status == "failed"), "hours": round(past.get("hours", 0) + hours, 2),
                           "cmd": r["cmd"], "branch": r["branch"], "when": datetime.now().isoformat(timespec="minutes"), "log": r["log"]}
        save_state(state_file, state)
        events.append({**{k: r[k] for k in ("id", "title", "cmd", "log")}, "status": status, "hours": hours})
        write()

    def over():
        reason = why_not()  # may take a while, so the clock comes last
        return "7 AM" if datetime.now() >= end else reason

    try:
        # Everything slow comes before the first solve: from here on the loop only watches the clock.
        places = {}
        for branch in dict.fromkeys(r["branch"] for r in queue):
            try:
                places[branch] = checkout(branch)
            except Unsure as e:
                problems.append(str(e))
        queue = [{**r, "cwd": places[r["branch"]][0], "commit": places[r["branch"]][1]} for r in queue if r["branch"] in places]
        if not pick(queue, state, [], 1e9):
            return
        if not docker_ready():
            problems.append("Docker did not start")
            return
        env = {**os.environ, "PATH": f"{shim()}:{os.environ['PATH']}", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"}
        env.pop("VIRTUAL_ENV", None)  # each checkout has its own
        drivers = HOME / "drivers.json"
        if not end_strays(drivers):
            raise Unsure("programs of an earlier start do not stop")
        while True:
            for r in [r for r in running if r["proc"].poll() is not None]:
                running.remove(r)
                if not end_groups([r["proc"]], time.monotonic() + SHUTDOWN_S / 3):
                    raise Unsure(f"{r['cmd']} ended but left processes that do not stop")
                record(r, "ok" if r["proc"].returncode == 0 else "failed")
            if reason := over():
                ended = reason
                break
            try:
                # A driver can die, or an earlier night end badly, while its container solves on. Two must never share a case, so it goes first.
                if left := end_containers({r["key"] for r in running}, time.monotonic() + SHUTDOWN_S / 2):
                    raise Orphan(left)
                by_hand = others()
            except Orphan as e:
                problems.append(f"a container without its driver could not be stopped, so nothing new was started: {e}")
                break
            except Unsure as e:  # one may have ended in between: look again in half a minute
                by_hand = None
                print(e, flush=True)
            if by_hand is not None:
                for r in pick(queue, state, running + by_hand, (end - datetime.now()).total_seconds() / 3600):
                    if over():
                        break
                    r["log"], r["t0"] = str(HOME / "logs" / f"{night}-{r['key']}.log"), time.time()
                    with open(r["log"], "a") as log:
                        r["proc"] = subprocess.Popen(["bash", "-c", r["cmd"]], cwd=r["cwd"], env={**env, "THERMAL_NIGHT_RUN": r["key"]},
                                                     stdout=log, stderr=log, start_new_session=True)
                    running.append(r)
                    started = True
                    save_state(drivers, {"drivers": [{"pid": x["proc"].pid, "born": _born(x["proc"].pid)} for x in running]})
                    print(f"{datetime.now():%H:%M} started {r['id']}: {r['cmd']}", flush=True)
                if not running and not by_hand:
                    break
            stop.wait(max(0.0, min(30.0, (end - datetime.now()).total_seconds())))
    except Unsure as e:
        problems.append(str(e))
    finally:
        left_over, running[:] = list(running), []
        until = time.monotonic() + SHUTDOWN_S
        if not end_groups([r["proc"] for r in left_over], until):
            problems.append("some processes could not be stopped")
        if started and (left := end_containers(set(), until)):
            problems.append(f"could not be stopped: {left}")
        for r in left_over:
            record(r, "stopped")
        if len(events) > seen or problems:
            write()
        awake.terminate()


def install() -> None:
    root = HOME / "queue"
    if not root.exists():
        HOME.mkdir(exist_ok=True)
        _out("git", "clone", "-q", REPO, str(root), timeout=600)
    _git(root, "fetch", "-q", "--prune", "origin")
    branch = "main" if _git(root, "ls-tree", "origin/main", "investigations/night.py") else "feat/investigations"
    _git(root, "checkout", "-q", "--detach", f"origin/{branch}")
    (HOME / "logs").mkdir(exist_ok=True)
    half_hours = [{"Hour": (START + k // 2) % 24, "Minute": 30 * (k % 2)} for k in range(2 * ((STOP - START) % 24))]
    path = ":".join(["/usr/local/bin", "/opt/homebrew/bin", str(Path("~/.local/bin").expanduser()), "/usr/bin", "/bin", "/usr/sbin", "/sbin"])
    PLIST.write_bytes(plistlib.dumps({
        "Label": LABEL, "WorkingDirectory": str(root), "EnvironmentVariables": {"PATH": path},
        "ProgramArguments": [shutil.which("uv"), "run", "python", "-m", "investigations.night"],
        "StartCalendarInterval": half_hours, "ExitTimeOut": 120,
        "StandardOutPath": str(HOME / "logs/runner.log"), "StandardErrorPath": str(HOME / "logs/runner.log")}))
    uninstall(keep=True)
    subprocess.run(["launchctl", "bootstrap", f"gui/{os.getuid()}", str(PLIST)], check=True)
    print(f"installed: every night from {START}:00 to 0{STOP}:00, from {root}. Remove it with --uninstall")


def uninstall(keep: bool = False) -> None:
    subprocess.run(["launchctl", "bootout", f"gui/{os.getuid()}/{LABEL}"], capture_output=True)
    if not keep:
        PLIST.unlink(missing_ok=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for flag in ("install", "uninstall", "status", "now"):
        ap.add_argument(f"--{flag}", action="store_true")
    a = ap.parse_args()
    if a.install or a.uninstall:
        (install if a.install else uninstall)()
        return 0
    if a.status:
        state = load_state(HOME / "state.json")
        items, problems = admitted(board.load())
        print("\n".join(problems), end="\n" if problems else "")
        for r in runs(items):
            print(f"{r['id']}  {state.get(r['key'], {}).get('status', 'to do'):8} {r['cores']} cores  {r['hours']:g} h  {r['cmd']}  ({r['branch']})")
        return 0
    now = datetime.now()
    if not (a.now or hours_left(now)):
        return 0
    (HOME / "logs").mkdir(parents=True, exist_ok=True)
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(sig, lambda *_: stop.set())  # only a flag: the loop ends by itself, with every child on its list
    with open(HOME / "lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 0  # already at work
        if reason := why_not():
            print(f"{now:%Y-%m-%d %H:%M} not starting: {reason}", flush=True)
            return 0
        try:
            changed = not os.environ.get("THERMAL_NIGHT_UPDATED") and update_queue()
        except Unsure as e:
            print(f"{now:%Y-%m-%d %H:%M} not starting: {e}", flush=True)
            return 1
        if changed:  # let the new runner read the new queue. The lock closes with this process
            os.environ["THERMAL_NIGHT_UPDATED"] = "1"
            os.chdir(board.HERE.parent)
            os.execvp("uv", ["uv", "run", "python", "-m", "investigations.night", *sys.argv[1:]])
        work(_next_stop(now))
    return 0


if __name__ == "__main__":
    sys.exit(main())
