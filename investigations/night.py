"""Work down the queue in investigations/ at night, on the Mac, while it is plugged in. Nothing is pushed or published.

    uv run python -m investigations.night --install     # start it every night (launchd). --uninstall removes it
    uv run python -m investigations.night --status      # what is done, what is next
    uv run python -m investigations.night               # what launchd calls: exits at once outside 23:00 to 07:00 or on battery
    uv run python -m investigations.night --now         # do not wait for the night. Stops at the next 07:00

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
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

from investigations import board

HOME = Path(os.environ.get("THERMAL_NIGHT", "~/.thermal-night")).expanduser()
REPO = "https://github.com/riccardovietri/thermal-design-loop.git"
START, STOP = 23, 7  # hours of the day
SLOTS = {4: 1, 1: 2}  # cores: how many such solves at once
TRIES, MIN_DISK_GB = 2, 15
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


def runs(items: list[dict]) -> list[dict]:
    """Every run still to do, active investigations first, in the order of the files. The key changes with the command."""
    out = []
    for item in sorted((i for i in items if i["status"] in board.RUNS_AT_NIGHT), key=lambda i: (board.RUNS_AT_NIGHT.index(i["status"]), i["id"])):
        for run in item["runs"]:
            if not run.get("done"):
                branch = run.get("branch", "main")
                key = f"{item['id']}-{hashlib.sha256((branch + run['cmd']).encode()).hexdigest()[:10]}"
                out.append({**run, "branch": branch, "id": item["id"], "title": item["title"], "key": key})
    return out


def pick(queue: list[dict], state: dict, running: list[dict], hours: float) -> list[dict]:
    """What to start now, given what is running and the hours left tonight."""
    free = {c: n - sum(r["cores"] == c for r in running) for c, n in SLOTS.items()}
    busy = {r["key"] for r in running}
    open_above, out = set(), []
    for run in queue:
        past = state.get(run["key"], {})
        if past.get("status") == "ok":
            continue
        ready = not (run.get("after") and run["id"] in open_above)
        open_above.add(run["id"])
        if (ready and run["key"] not in busy and past.get("fails", 0) < TRIES and free[run["cores"]] > 0
                and (run.get("restarts") or run["hours"] <= hours)):
            free[run["cores"]] -= 1
            out.append(run)
    return out


def report(night: str, events: list[dict], items: list[dict], ended: str) -> str:
    word = {"ok": "Finished", "stopped": "Stopped, continues next night", "failed": "FAILED"}
    out = [f"# Night of {night}\n", f"Ended: {ended}\n"]
    for e in events:
        tail = Path(e["log"]).read_text(errors="replace").splitlines()[-8:] if Path(e["log"]).exists() else []
        out += [f"## {word[e['status']]}: {e['id']}. {e['title']}\n", f"`{e['cmd']}`, {e['hours']:.1f} h. Log: {e['log']}\n",
                "```", *(line[:300] for line in tail), "```\n"]
    waiting = [i for i in items if i["status"] == "waiting"]
    if waiting:
        out += ["## Waiting on Riccardo\n", *(f"- {i['id']}. {i['title']}: {i['needs']}" for i in waiting)]
    return "\n".join(out) + "\n"


# From here on: the Mac, git and Docker.

def _out(*cmd: str) -> str:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=120).stdout


def plugged_in() -> bool:
    return "AC Power" in _out("pmset", "-g", "batt")


def docker_ready() -> bool:
    def up():
        try:
            return subprocess.run(["docker", "info"], capture_output=True, timeout=30).returncode == 0
        except subprocess.TimeoutExpired:
            return False
    if up():
        return True
    subprocess.run(["open", "-ga", "Docker"])
    for _ in range(18):
        time.sleep(10)
        if up():
            return True
    return False


def solves() -> dict[str, bool]:
    """Running OpenFOAM containers: name, and whether its case is in our own folder. Other people's are never touched."""
    from level3.foam import IMAGE
    out = {}
    for name in _out("docker", "ps", "--filter", f"ancestor={IMAGE}", "--format", "{{.Names}}").split():
        mounts = _out("docker", "inspect", "--format", "{{range .Mounts}}{{.Source}}\n{{end}}", name).splitlines()
        out[name] = any(Path(m).is_relative_to(HOME) for m in mounts if m)
    return out


def checkout(branch: str) -> Path:
    """One clone per branch. It only ever moves forward, and results of earlier nights stay in it."""
    path = HOME / "work" / branch.replace("/", "-")
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "-q", "--branch", branch, REPO, str(path)], check=True)
    elif subprocess.run(["git", "-C", str(path), "pull", "-q", "--ff-only"], capture_output=True).returncode:
        print(f"{branch}: could not update, using it as it is", flush=True)
    return path


def update_queue() -> None:
    """The register comes from main as soon as it is there."""
    root = board.HERE.parent
    if root.is_relative_to(HOME) and not subprocess.run(["git", "-C", str(root), "fetch", "-q", "origin"], capture_output=True).returncode:
        on_main = _out("git", "-C", str(root), "ls-tree", "origin/main", "investigations/night.py").strip()
        ref = "origin/main" if on_main else "origin/feat/investigations"
        subprocess.run(["git", "-C", str(root), "checkout", "-q", "--detach", ref], capture_output=True)


def stop_all(running: list[dict]) -> None:
    """Drivers first, so that they start nothing new, then the containers they leave behind."""
    for r in running:
        try:
            os.killpg(r["proc"].pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    for r in running:
        try:
            r["proc"].wait(30)
        except subprocess.TimeoutExpired:
            os.killpg(r["proc"].pid, signal.SIGKILL)
            r["proc"].wait()
    for name, ours in solves().items():
        if ours:
            subprocess.run(["docker", "stop", "-t", "10", name], capture_output=True)


def why_not() -> str | None:
    if not plugged_in():
        return "on battery"
    if shutil.disk_usage(HOME).free < MIN_DISK_GB * 1e9:
        return f"less than {MIN_DISK_GB} GB of disk left"
    return None


def work(end: datetime) -> None:
    state_file = HOME / "state.json"
    state = json.loads(state_file.read_text()) if state_file.exists() else {}
    items = board.load()
    queue, running, events, ended = runs(items), [], [], "queue empty"
    night = (end - timedelta(hours=12)).strftime("%Y-%m-%d")
    if not pick(queue, state, [], 1e9):
        return
    if not docker_ready():
        print("Docker did not start", flush=True)
        return

    def record(r, status):
        hours = (time.time() - r["t0"]) / 3600
        past = state.get(r["key"], {})
        state[r["key"]] = {"status": status, "fails": past.get("fails", 0) + (status == "failed"), "hours": round(past.get("hours", 0) + hours, 2),
                           "cmd": r["cmd"], "branch": r["branch"], "when": datetime.now().isoformat(timespec="minutes"), "log": r["log"]}
        state_file.write_text(json.dumps(state, indent=1))
        events.append({**{k: r[k] for k in ("id", "title", "cmd", "log")}, "status": status, "hours": hours})
        _write_report(night, events, items, "still running" if running else ended)

    paths = {}
    awake = subprocess.Popen(["caffeinate", "-ims", "-w", str(os.getpid())])
    env = {**os.environ, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"}
    env.pop("VIRTUAL_ENV", None)  # each checkout has its own
    try:
        while True:
            for r in [r for r in running if r["proc"].poll() is not None]:
                running.remove(r)
                record(r, "ok" if r["proc"].returncode == 0 else "failed")
            left = (end - datetime.now()).total_seconds() / 3600
            if left <= 0 or (reason := why_not()):
                ended = "7 AM" if left <= 0 else reason
                break
            if not any(not ours for ours in solves().values()):  # someone is solving by hand: wait
                for r in pick(queue, state, running, left):
                    try:
                        r["cwd"] = paths[r["branch"]] = paths.get(r["branch"]) or checkout(r["branch"])
                    except subprocess.CalledProcessError:
                        print(f"{r['branch']}: no such branch", flush=True)
                        state[r["key"]] = {"status": "failed", "fails": TRIES, "cmd": r["cmd"]}
                        continue
                    r["log"] = str(HOME / "logs" / f"{night}-{r['key']}.log")
                    r["t0"] = time.time()
                    with open(r["log"], "a") as log:
                        r["proc"] = subprocess.Popen(["bash", "-c", r["cmd"]], cwd=r["cwd"], env=env, stdout=log, stderr=log, start_new_session=True)
                    running.append(r)
                    print(f"{datetime.now():%H:%M} started {r['id']}: {r['cmd']}", flush=True)
                if not running:
                    break
            time.sleep(30)
    finally:
        left_over, running[:] = list(running), []
        stop_all(left_over)
        for r in left_over:
            record(r, "stopped")
        if events:
            _write_report(night, events, items, ended)
        awake.terminate()


def _write_report(night, events, items, ended):
    text = report(night, events, items, ended)
    for path in (HOME / "reports" / f"{night}.md", HOME / "latest.md"):
        path.parent.mkdir(exist_ok=True)
        path.write_text(text)


def install() -> None:
    root = HOME / "queue"
    if not root.exists():
        HOME.mkdir(exist_ok=True)
        subprocess.run(["git", "clone", "-q", REPO, str(root)], check=True)
    branch = "main" if _out("git", "-C", str(root), "ls-tree", "origin/main", "investigations/night.py").strip() else "feat/investigations"
    subprocess.run(["git", "-C", str(root), "checkout", "-q", "--detach", f"origin/{branch}"], check=True)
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
        state = json.loads((HOME / "state.json").read_text()) if (HOME / "state.json").exists() else {}
        for r in runs(board.load()):
            print(f"{r['id']}  {state.get(r['key'], {}).get('status', 'to do'):8} {r['cores']} cores  {r['hours']:g} h  {r['cmd']}  ({r['branch']})")
        return 0
    now = datetime.now()
    if not (a.now or hours_left(now)):
        return 0
    (HOME / "logs").mkdir(parents=True, exist_ok=True)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))  # launchd and Ctrl-C end up in the same clean stop
    with open(HOME / "lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 0  # already at work
        if reason := why_not():
            print(f"{now:%Y-%m-%d %H:%M} not starting: {reason}", flush=True)
            return 0
        update_queue()
        work(_next_stop(now))
    return 0


if __name__ == "__main__":
    sys.exit(main())
