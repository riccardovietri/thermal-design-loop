"""Can this machine help with the queue? The same two solves everywhere, so that machines can be compared.

    uv run python -m investigations.bench --name claude-cloud     # about 5 min on the Mac, writes investigations/bench/claude-cloud.json

1. Right answer: the slim pins of 011 on the half-size mesh, 26 thousand cells. The resistance must be within 0.1% of the saved one.
2. Speed: 60 iterations of 003 on 1.58 million cells. Large meshes wait for memory more than for the processor, so only this one says how long a real solve takes.

With Docker it uses the image of the project. Without Docker it needs OpenFOAM v2406 (openfoam.com) at /usr/lib/openfoam/openfoam2406.
"""
import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from level3 import foam, pins as lp
from level3.pins_study import prepare, run
from validation import level3_diamond_pins as slim

NATIVE = Path("/usr/lib/openfoam/openfoam2406/etc/bashrc")
OUT = Path(__file__).parent / "bench"
CORES, ITERATIONS = 4, (40, 20)


def docker_works() -> bool:
    return bool(shutil.which("docker")) and subprocess.run(["docker", "info"], capture_output=True).returncode == 0


def native(case: Path, cpus: int = 1) -> None:
    """The script of the case expects it at /case. OpenFOAM does not compile as root, so a root machine runs it as an ordinary user."""
    link = Path("/case")
    if link.is_symlink():
        link.unlink()
    link.symlink_to(Path(case).resolve())
    user, group = foam.container_user(case).split(":")
    who = {"user": int(user), "group": int(group), "extra_groups": []} if os.getuid() == 0 else {}
    env = {"PATH": os.environ["PATH"], "HOME": "/tmp"}
    subprocess.run(["bash", "-c", f"source {NATIVE}; bash /case/Allrun"], check=True, env=env, **who)


def machine() -> dict:
    info = {"system": f"{platform.system()} {platform.machine()}", "cores": os.cpu_count()}
    if hasattr(os, "sched_getaffinity"):
        info["cores_allowed"] = len(os.sched_getaffinity(0))
    for name, path, pattern in (("model", "/proc/cpuinfo", r"model name\s*: (.*)"), ("memory", "/proc/meminfo", r"MemTotal:\s*(.*)"), ("cpu_limit", "/sys/fs/cgroup/cpu.max", r"(.*)")):
        if Path(path).exists() and (m := re.search(pattern, Path(path).read_text())):
            info[name] = m[1]
    return info


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", required=True, help="which machine this is, for example claude-cloud")
    a = ap.parse_args()
    if not re.fullmatch(r"[a-z0-9-]+", a.name):
        ap.error("--name takes small letters, digits and dashes")
    how = "docker" if docker_works() else "native"
    if how == "native":
        if not NATIVE.exists():
            print(f"No working Docker and no OpenFOAM at {NATIVE}. This machine cannot solve yet.")
            return 1
        lp.run_docker = native
    flow = max(slim.MEASURED)
    out = {"name": a.name, "when": time.strftime("%Y-%m-%d"), "solver": how, "machine": machine()}
    print(json.dumps(out), flush=True)
    with tempfile.TemporaryDirectory(prefix="bench-", ignore_cleanup_errors=True) as tmp:
        os.chmod(tmp, 0o755)
        case = prepare(slim.PINS, "conjugate", 0.5, 2000, n_procs=CORES, case=Path(tmp) / "answer", cell=slim.cell(flow), finish=1000)
        r = run(case, CORES)
        saved = json.loads(slim.OUT.read_text())["0.5"][f"{flow:g}"]["r_th_k_per_w"]
        off = r["r_th_k_per_w"] / saved - 1
        out["answer"] = {"r_th_k_per_w": r["r_th_k_per_w"], "saved_k_per_w": saved, "off": off, "same": abs(off) < 1e-3, "seconds": round(r["seconds"], 1)}
        case = prepare(slim.PINS, "conjugate", 2, ITERATIONS[0], n_procs=CORES, case=Path(tmp) / "speed", cell=slim.cell(flow), finish=ITERATIONS[1])
        r = run(case, CORES)
        steps = len(re.findall("^Time = ", (case / "log.solver").read_text(), re.M))
        out["speed"] = {"cells": r["n_cells"], "iterations": steps, "seconds": round(r["seconds"], 1), "complete": steps == sum(ITERATIONS)}
    OUT.mkdir(exist_ok=True)
    (OUT / f"{a.name}.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))
    return 0 if out["answer"]["same"] and out["speed"]["complete"] else 1


if __name__ == "__main__":
    sys.exit(main())
