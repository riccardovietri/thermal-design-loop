"""Which start lets a slim pin be solved in time without the water heating up by itself? (investigation 029)

    uv run python validation/pin_start_check.py          # what the saved tests say (seconds, no solver)
    uv run python validation/pin_start_check.py --run    # the tests that are missing, one pass each (Docker, 4 cores, about 10 min each)

Same mesh, equations and time step target as level3_diamond_pins_transient.py --mesh 0.7 --model laminar --aligned. Only the start differs. The averages of 022 and 028 leave out the first half of a run.
A start is calm if the pass ends and, in its second half, no water is hotter than the hottest copper. Heat enters through the copper, so hotter water is not physical.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from level3 import pins as lp  # noqa: E402
from validation import level3_diamond_pins_transient as pins, level3_wide_pins_transient as wt  # noqa: E402

OUT = Path(__file__).with_suffix(".json")
ROOT = pins.study.RUNS / "start_check"
FLOWS = (2.446, 0.962)  # L/min, both crashed in the cloud with the start "now"
STARTS = {"now": {}, "small first step": {"dt0": 1e-7}, "no push": {"kick": 0.0}}  # in the order in which a calm one is taken
MARGIN_K = 0.1


def steps(text: str) -> list[dict]:
    """Time, time step, largest side velocity and hottest water and copper of every finished step."""
    rows = []
    for block in re.split(r"^Region: fluid Courant Number mean:", text, flags=re.M)[1:]:
        stamp, hot = re.search(r"^Time = (\S+)", block, re.M), re.findall(r"Min/max T:(\S+) (\S+)", block)
        side = re.findall(r"maxUy (\S+)", block)
        if stamp and len(hot) >= 2 and side:
            rows.append({"time_s": float(stamp[1]), "dt_s": float(re.search(r"deltaT = (\S+)", block)[1]), "side_m_s": float(side[-1]), "water_k": float(hot[0][1]), "copper_k": float(hot[-1][1])})
    return rows


def judge(rows: list[dict], end: float) -> dict:
    late = [r["water_k"] - r["copper_k"] for r in rows if r["time_s"] > end / 2]
    ended = bool(rows) and abs(rows[-1]["time_s"] / end - 1) < 1e-6
    return {"steps": len(rows), "ended": ended, "calm": ended and max(late) <= MARGIN_K, "water_over_copper_late_k": max(late) if late else None,
            "hottest_water_k": max((r["water_k"] for r in rows), default=None), "side_at_end_m_s": rows[-1]["side_m_s"] if rows else None}


def solve(flow: float, start: str) -> dict:
    cfg = json.loads(json.dumps({**pins.settings(flow, "laminar", 0.7, 1.0, 1, True), **STARTS[start]}))
    case = ROOT / f"{start.replace(' ', '_')}_q{flow:g}"
    if case.exists():
        shutil.rmtree(case)  # an interrupted test. They take minutes, so start over
    wt.prepare(case, cfg)
    if not cfg["kick"]:  # a push of zero would still set the speed along the flow in that box
        (case / "system.transient/fluid/setFieldsDict").write_text(lp._header("setFieldsDict") + "\ndefaultFieldValues ();\nregions ();\n")
    try:
        wt.launch(case)
    except subprocess.CalledProcessError:
        if not (case / "log.solver").exists():
            raise  # it never came to the solve in time, which is a fault of the setup and not an answer
    rows = steps((case / "log.solver").read_text())
    return {**judge(rows, cfg["end_time"]), "flow_l_min": flow, "start": start, "first_steps": rows[:40], "solved_with": cfg}


def choice(saved: dict) -> str:
    """The rule of 029: the first start that is calm at both flows."""
    for start in STARTS:
        rows = [saved.get(f"{start}, {flow:g}") for flow in FLOWS]
        if not all(rows):
            return "not all tests are in"
        if all(r["calm"] for r in rows):
            return start
    return "none"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", action="store_true")
    a = ap.parse_args()
    saved = json.loads(OUT.read_text()) if OUT.exists() else {}
    for start in STARTS:
        for flow in FLOWS:
            name = f"{start}, {flow:g}"
            if a.run and name not in saved:
                saved[name] = solve(flow, start)
                wt.save(OUT, saved)
            if row := saved.get(name):
                print(f"{name} L/min: {'CALM' if row['calm'] else 'NOT CALM'}, {row['steps']} steps, pass ended: {row['ended']}, hottest water {row['hottest_water_k']:.1f} K, "
                      f"largest side velocity at the end {row['side_at_end_m_s']:.3f} m/s", flush=True)
    print("start to use:", choice(saved))
    return 0


if __name__ == "__main__":
    sys.exit(main())
