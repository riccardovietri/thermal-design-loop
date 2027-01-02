"""Where does the false heat of the transient slim pins come from? (investigation 029, second round)

    uv run python validation/pin_heat_check.py                # what the saved tests say (seconds, no solver)
    uv run python validation/pin_heat_check.py --run start    # the crash right after the start, 2.446 L/min (Docker, 4 cores)
    uv run python validation/pin_heat_check.py --run late-1   # the slow failure in a calm flow, 0.962 L/min, and late-2 for the other half

Within a group every test starts from the same steady flow on the same core split and changes one thing. So a difference between two tests comes from that change.
Every step prints the jitter: the largest |h(n) - 2 h(n-1) + h(n-2)| / cp of water and copper, in K, and where it is. In a calm flow it falls to rounding noise if the method is stable.
If it grows by the same share on every step instead, the method is unstable, and that shows long before a crash. These are tests of the method. Nothing here is a result about cooling.
"""
import argparse
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from level3 import foam, pins as lp  # noqa: E402
from validation import level3_diamond_pins_transient as pins, level3_wide_pins_transient as wt  # noqa: E402
from validation.pin_start_check import steps  # noqa: E402

OUT = Path(__file__).with_suffix(".json")
ROOT = pins.study.RUNS / "heat_check"
WATER, COPPER, TOP = "fluid/fvSchemes", "solid/fvSchemes", "fvSolution"
# name: (file, old, new) of every edit. "bounded" takes h div(phi) out of the energy equation. That is right in a steady solve, but here the density already carries the mass error, so it is taken out twice.
CHANGES = {
    "as now": [],
    "plain": [(WATER, "bounded Gauss", "Gauss")],
    "copper capped": [(COPPER, "corrected", "limited corrected 0.5")],
    "water not capped": [(WATER, "limited corrected 0.5", "corrected")],
    "three solves": [(TOP, "nOuterCorrectors 1", "nOuterCorrectors 3")],
    "short step": [("controlDict", "maxCo           1.0", "maxCo           0.22")],  # about 21 us at 0.962 L/min, the step that holds at 3.847
}
# Changes that are more than a replaced word. Each works on the system folder of a test
MORE = {"fresh wall": pins.fresh_wall, "stable": pins.stable_heat}
# flow in L/min, start, passes, tests. A "short step" gets one pass, because its steps are five times as many
GROUPS = {"start": (2.446, {"kick": 0.0, "dt0": 1e-6}, 1, ("as now", "plain")),
          "start-push": (2.446, {"dt0": 1e-6}, 1, ("as now", "plain")),
          "late-1": (0.962, {"kick": 0.0, "dt0": 1e-7}, 4, ("as now", "plain", "three solves")),
          "late-2": (0.962, {"kick": 0.0, "dt0": 1e-7}, 4, ("as now", "copper capped", "water not capped", "short step")),
          # third round: the wall temperature worked out again after every step, alone, and then the whole setting for 028 with its own start
          "late-3": (0.962, {"kick": 0.0, "dt0": 1e-7}, 4, ("as now", "fresh wall")),
          "low": (0.962, {"dt0": 1e-7}, 4, ("stable",)),
          "mid": (2.446, {"dt0": 1e-7}, 1, ("stable",))}
GROWS = 1e-3  # share per step. The run that failed grew by about 0.3 to 0.7%

JITTER = """
    jitter_{region}
    {{
        type coded; libs (utilityFunctionObjects); name jitter_{region}; region {region}; executeControl timeStep; executeInterval 1; writeControl none;
        codeExecute
        #{{
            const volScalarField& h = mesh().lookupObject<volScalarField>("h");
            const scalarField d(mag(h.primitiveField() - 2*h.oldTime().primitiveField() + h.oldTime().oldTime().primitiveField())/{cp!r});
            const scalar top = gMax(d);
            vector where(-GREAT, -GREAT, -GREAT);
            if (d.size() && max(d) == top) where = mesh().C()[findMax(d)];
            reduce(where, maxOp<vector>());
            Info<< "JITTER {region} " << top << " " << where.x() << " " << where.y() << " " << where.z() << endl;
        #}};
    }}
"""


def base(name: str, mesh: float = 0.7, cores: int = 4, steady: int | None = None) -> tuple[Path, dict]:
    """The steady flow of a group, split over the cores and ready to go on in time."""
    flow, start, passes, _ = GROUPS[name]
    cfg = json.loads(json.dumps({**pins.settings(flow, "laminar", mesh, 1.0, passes, True), **start, "cores": cores, **({"steady_iter": steady} if steady else {})}))
    case = ROOT / name / "base"
    if (case / "ready").exists():
        return case, cfg
    shutil.rmtree(case, ignore_errors=True)
    wt.prepare(case, cfg)
    if not cfg["kick"]:
        (case / "system.transient/fluid/setFieldsDict").write_text(lp._header("setFieldsDict") + "\ndefaultFieldValues ();\nregions ();\n")
    control = case / "system.transient/controlDict"
    probes = "".join(JITTER.format(region=r, cp=cp) for r, cp in (("fluid", cfg["cell"]["cp"]), ("solid", foam.CU_CP)))
    control.write_text(re.sub(r"\nfunctions\s*\{", lambda m: m[0] + probes, control.read_text(), count=1))
    allrun = case / "Allrun"
    allrun.write_text(allrun.read_text().split("touch transient.started")[0] + "touch ready\n")
    wt.launch(case)
    return case, cfg


def edit(case: Path, change: str, cp_water: float) -> None:
    if change in MORE:
        return MORE[change](case / "system", cp_water)
    for file, old, new in CHANGES[change]:
        path = case / "system" / file
        text = path.read_text()
        if old not in text:
            raise ValueError(f"{change}: '{old}' is not in {file}")
        path.write_text(text.replace(old, new))


def growth(jitter: list[float]) -> float | None:
    """Share by which the jitter grows per step, from a straight line through its logarithm over the last half."""
    y = np.log(np.maximum(jitter[len(jitter) // 2:], 1e-300))
    return math.expm1(np.polyfit(np.arange(len(y)), y, 1)[0]) if len(y) > 20 else None


def read(log: str, end: float) -> dict:
    rows, out = steps(log), {}
    for region in ("fluid", "solid"):
        found = [tuple(map(float, m)) for m in re.findall(rf"^JITTER {region} (\S+) (\S+) (\S+) (\S+)", log, re.M)]
        jitter = [f[0] for f in found]
        out[region] = {"growth_per_step": growth(jitter), "last_k": jitter[-1] if jitter else None, "where_mm": [round(1e3 * x, 5) for x in found[-1][1:]] if found else None,
                       "every_25th": [[i, f"{jitter[i]:.3g}"] for i in range(0, len(jitter), 25)]}
    mass = [float(x) for x in re.findall(r"sum local = (\S+),", log)][1::2]
    return {"ended": bool(rows) and abs(rows[-1]["time_s"] / end - 1) < 1e-6, "steps": len(rows), "hottest_water_k": max((r["water_k"] for r in rows), default=None),
            "last": rows[-1] if rows else None, "first_steps": rows[:20], "largest_mass_error": max(mass, default=None), "last_mass_error": mass[-1] if mass else None, **out}


def solve(name: str, change: str, ready: Path, cfg: dict) -> dict:
    case, end = ROOT / name / change.replace(" ", "_"), cfg["end_time"]
    shutil.rmtree(case, ignore_errors=True)
    shutil.copytree(ready, case, symlinks=True)
    if change == "short step":
        end = cfg["pass_s"]
        control = case / "system/controlDict"
        control.write_text(re.sub(r"^endTime .*$", f"endTime         {end!r};", control.read_text(), flags=re.M))
    edit(case, change, cfg["cell"]["cp"])
    (case / "Allrun").write_text("set -e\ncd /case\n" + wt.command(cfg, "log.solver"))
    try:
        wt.launch(case)
    except subprocess.CalledProcessError:
        if not steps((case / "log.solver").read_text() if (case / "log.solver").exists() else ""):
            raise  # it never came to a first step, which is a fault of the setup and not an answer
    row = read((case / "log.solver").read_text(), end)
    for processor in case.glob("processor*"):
        shutil.rmtree(processor)
    return {**row, "flow_l_min": GROUPS[name][0], "change": change, "solved_with": cfg}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", nargs="+", choices=GROUPS, default=[])
    a = ap.parse_args()
    saved = json.loads(OUT.read_text()) if OUT.exists() else {}
    for name, (flow, _, _, changes) in GROUPS.items():
        for change in changes:
            key = f"{name}, {change}"
            if name in a.run and key not in saved:
                saved[key] = solve(name, change, *base(name))
                wt.save(OUT, saved)
            if row := saved.get(key):
                share = {r: "-" if row[r]["growth_per_step"] is None else f"{100 * row[r]['growth_per_step']:+.2f}%" for r in ("fluid", "solid")}
                print(f"{key} ({flow} L/min): {'ended' if row['ended'] else 'CRASHED'} after {row['steps']} steps, hottest water {row['hottest_water_k']:.2f} K, jitter at the end "
                      f"{row['fluid']['last_k']:.1e} K in the water ({share['fluid']} per step) and {row['solid']['last_k']:.1e} K in the copper ({share['solid']}), "
                      f"at {row['solid']['where_mm']} mm, last mass error {row['last_mass_error']:.0e}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
