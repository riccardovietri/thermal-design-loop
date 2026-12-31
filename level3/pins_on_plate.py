"""The slim diamond pins of validation/level3_diamond_pins.py on the representative plate, beside straight fins at the same pressure drop.

    uv run python -m level3.pins_on_plate          # print the saved comparison
    uv run python -m level3.pins_on_plate --run    # solve again (Docker for the pins, about 2 min; Level 1 CFD for the fins, about 2 min)

Side to side, 1.5 L/min of PG25 at 40 C. The pins are solved in 3D on the half-size mesh, which the validation script compares with the full one. Straight
fins are the best ones at or below the pins' pressure drop: any fins the study allows, and only fins with gaps and thicknesses of at least the pins' slot.

The saved comparison is from when the pins had passed against their measurement. They fail on the finer mesh of investigation 003, so --run now refuses.
"""
import argparse
import json
import math
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from pathlib import Path

import run_plate as rp
from level3 import pins as lp
from level3.pins_study import RUNS, prepare, run
from tools.fluids import fluid_props
from tools.plate import effective_h, one_stream
from validation.level3_diamond_pins import KEEP, N_ITER, PINS, gates, latest, settled
from validation.level3_diamond_pins import OUT as MEASURED_PLATE

OUT = Path("examples/output/level3_pins_on_plate/results.json")
CONFIG = Path("examples/plate_1kw.yaml")
MESH = 0.5


def problem():
    cfg = rp.load(CONFIG)
    return cfg, fluid_props(cfg.problem.coolant, cfg.problem.inlet_temp_c)


def pin_row(solved: dict, cfg, fluid) -> dict:
    """The solved cell as a row of the plate study: conductance from fin root to local coolant, and pressure drop over the finned length."""
    p = cfg.problem
    return {"design_id": lp.design_id(PINS), "dp_pa": solved["dpdx_pa_per_m"] * p.length_m,
            "h_eff_w_m2k": effective_h(solved["r_th_k_per_w"], p.width_m * p.length_m, p.base_m, p.solid_k, rp.capacity(p, fluid))}


def compare(solved: dict, cfg, fluid, solve) -> dict:
    row = pin_row(solved, cfg, fluid)
    slot = PINS["gap"] / 1e3
    straight = {"any": rp.search(rp.fins(cfg.problem, cfg.limits, fluid), row["dp_pa"], solve),
                "same_slot": rp.search(rp.fins(cfg.problem, {**cfg.limits, "min_feature_m": slot}, fluid), row["dp_pa"], solve)}
    return {"pins": rp.on_plate(cfg, fluid, row, "side"), **{k: rp.on_plate(cfg, fluid, s, "side") for k, s in straight.items()}}


def check(row: dict) -> None:
    """The same gates as against the measurement: residual, flat history, heat balance."""
    if not (settled(gates([row])) and math.isfinite(row["r_th_k_per_w"]) and math.isfinite(row["dpdx_pa_per_m"])):
        raise RuntimeError(f"the pin solve did not settle: {gates([row])}")


def solve_pins(cfg, fluid) -> dict:
    req, flow = one_stream(cfg.problem, "side")
    case = RUNS / lp.design_id(PINS) / f"plate_1kw_mesh{MESH:g}"
    row = run(prepare(PINS, "conjugate", MESH, N_ITER[MESH][0], case=case, cell=lp.pin_cell(PINS, req, fluid, flow), finish=N_ITER[MESH][1]))
    check(row)
    return {k: row[k] for k in KEEP}


def solve() -> dict:
    """Pins may enter only after they passed against the measured plate (piece 10 in docs/notes/history/work-plan.md)."""
    verdict = latest(json.loads(MEASURED_PLATE.read_text()))["verdict"]
    if verdict != "pass":
        raise SystemExit(f"The pins against the measured plate: {verdict}. They are not put on the 1 kW plate.")
    cfg, fluid = problem()
    solved = solve_pins(cfg, fluid)
    with tempfile.TemporaryDirectory() as tmp, ProcessPoolExecutor(4) as pool:
        fins = lambda rows: list(pool.map(rp._solve, [(r, cfg.problem, fluid, Path(tmp) / r["design_id"]) for r in rows]))
        plates = compare(solved, cfg, fluid, fins)
    return {"problem": asdict(cfg.problem), "pins_mm": PINS, "mesh": MESH, "solved": solved, "plates": plates}


def show(data: dict) -> None:
    for name, label in (("pins", "pins in 3D"), ("any", "best straight fins"), ("same_slot", "straight, 0.5 mm or more")):
        d = data["plates"][name]
        size = "" if name == "pins" else " {:.2f}/{:.2f}/{:.2f} mm".format(*(1e3 * d["fins"][k] for k in ("gap_m", "fin_m", "height_m")))
        print(f"{label}{size}: {d['fin_dp_pa'] / 1e3:.2f} kPa, " + ", ".join(
            f"{k} {1e3 * c['centre']:.1f} centre / {1e3 * c['hottest']:.1f} hottest" for k, c in d["cases"].items()))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", action="store_true", help="solve again (Docker)")
    if ap.parse_args().run:
        data = solve()
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(data, indent=1) + "\n")
    show(json.loads(OUT.read_text()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
