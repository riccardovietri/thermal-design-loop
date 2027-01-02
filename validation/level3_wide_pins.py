"""Wide diamond pins in 3D (OpenFOAM) against the published measurements of the same plates, at three measured flows (issue #46).

    uv run python validation/level3_wide_pins.py                      # judge the saved results (seconds, no solver)
    uv run python validation/level3_wide_pins.py --run                # solve the copper plates that are not saved yet (Docker, about 1 h on an M3 Pro)
    uv run python validation/level3_wide_pins.py --run --metal copper-tungsten

Plates: Pinkus et al. (2026), pins 2 mm across and 4 mm along the flow, slots of 0.5 and 1.0 mm. The rules are those of the slim pins
(validation/level3_diamond_pins.py) and were written down in issue #46 before the first solve: within 10% of the measured resistance at the lowest and the
highest flow, plate by plate, the same solver gates, and no verdict if the steady solver does not settle. Nothing is fitted.
"""
import argparse
import json
import math
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from level3 import pins as lp  # noqa: E402
from level3.pins_study import RUNS, prepare, run  # noqa: E402
from tools.types import Requirements  # noqa: E402
from validation.level3_diamond_pins import BASE_M, HEAT_W, INLET_C, INTERFACE, KEEP, LIMITS, MESHES, N_ITER, SIDE_M, gates, settled, water  # noqa: E402

OUT = Path(__file__).with_suffix(".json")
DATA = json.loads(Path(__file__).with_name("measured_plates_data.json").read_text())
# L/min: the lowest one above 0.95, one near the middle, the highest
FLOWS = {"wide pins, copper": (1.105, 2.401, 3.769), "wide pins, wide slots, copper": (0.962, 2.434, 3.802),
         "wide pins, copper-tungsten": (1.098, 2.344, 3.674), "wide pins, wide slots, copper-tungsten": (0.966, 2.433, 3.799)}
# Missed the residual gate at the usual count (1.1e-8 against 1e-8), so it gets more iterations. The gate stays.
LONGER = {("wide pins, copper", 1.105, 1): (2500, 2500)}
PLATES = {p["id"]: p for p in DATA["plates"] if p["id"] in FLOWS}


def measured(plate: str) -> dict[float, float]:
    """L/min: K/kW, center of the heater to inlet, interface included."""
    points = dict(map(tuple, PLATES[plate]["measured_lpm_mk_per_w"]))
    return {q: points[q] for q in FLOWS[plate]}


def pins(plate: str) -> dict:
    g = PLATES[plate]["geometry_mm"]
    return {"x": g["x"], "y": g["y"], "gap": g["gap"], "h_fin": g["height"]}


def cell(plate: str, flow_lpm: float) -> lp.PinCell:
    req = Requirements(HEAT_W, SIDE_M, SIDE_M, BASE_M, PLATES[plate]["k_w_mk"], INLET_C, 1e6, "water")
    return lp.pin_cell(pins(plate), req, water(flow_lpm), flow_lpm)


def iterations(plate: str, flow_lpm: float, mesh: float) -> tuple[int, int]:
    return LONGER.get((plate, flow_lpm, mesh), N_ITER[mesh])


def solved_with(plate: str, flow_lpm: float, mesh: float) -> dict:
    """What one saved solve depends on. Water is rounded so that a new version of its property tables does not count as a change."""
    f = water(flow_lpm)
    return {"pins_mm": pins(plate), "side_m": SIDE_M, "base_m": BASE_M, "metal_w_mk": PLATES[plate]["k_w_mk"], "heat_w": HEAT_W, "inlet_c": INLET_C,
            "flow_lpm": flow_lpm, "water": {k: float(f"{getattr(f, k):.4g}") for k in ("rho", "cp", "mu", "k")}, "mesh": mesh, "iterations": list(iterations(plate, flow_lpm, mesh))}


def current(saved: dict, plate: str, mesh: float, flow: float) -> dict | None:
    """The saved solve, if there is one and it was made with the inputs above."""
    row = saved.get(plate, {}).get(f"{mesh:g}", {}).get(f"{flow:g}")
    return row if row and row.get("solved_with") == solved_with(plate, flow, mesh) else None


def judge(saved: dict, plate: str) -> dict:
    """The rules on the saved numbers of one plate. The interface is added here; the solver knows only the plate."""
    m = measured(plate)
    rows = {mesh: [current(saved, plate, mesh, q) for q in m] for mesh in MESHES}
    if not all(all(r) for r in rows.values()):
        return {"verdict": "not solved"}
    r, coarse = ([x["r_th_k_per_w"] + INTERFACE for x in rows[mesh]] for mesh in (1, 0.5))
    err = [a / (1e-3 * b) - 1 for a, b in zip(r, m.values())]
    g = {**gates(rows[1] + rows[0.5]), "mesh": abs(coarse[-1] / r[-1] - 1)}
    ok = settled(g) and all(map(math.isfinite, r + coarse))
    ends = all(abs(e) <= LIMITS["error"] for e in (err[0], err[-1]))
    return {"r_k_per_w": r, "error": err, "gates": g, "verdict": ("pass" if ends else "fail") if ok else "no verdict"}


def solve(plates: list[str], meshes: list[float], jobs: int, n_flows: int = 3) -> bool:
    """Solve what is not saved yet and save each one as it finishes, so that a stopped run can be continued. True if nothing broke."""
    broken = 0
    saved = json.loads(OUT.read_text()) if OUT.exists() else {}
    for mesh in sorted(meshes):
        todo = [(p, q) for p in plates for q in FLOWS[p][:n_flows] if not current(saved, p, mesh, q)]
        cases = {}
        for p, q in todo:  # gmsh works in the main thread only
            name = f"{p.replace(', ', '_').replace(' ', '-')}_q{q:g}_mesh{mesh:g}"
            n, finish = iterations(p, q, mesh)
            cases[prepare(pins(p), "conjugate", mesh, n, case=RUNS / "wide" / name, cell=cell(p, q), finish=finish)] = (p, q)
        with ThreadPoolExecutor(jobs) as pool:
            futures = {pool.submit(run, c): pq for c, pq in cases.items()}
            for done in as_completed(futures):
                p, q = futures[done]
                try:
                    row = done.result()
                except Exception as e:  # one broken solve must not lose the others
                    print(f"{p}, {q:g} L/min, mesh {mesh:g}: {e!r}", flush=True)
                    broken += 1
                    continue
                saved.setdefault(p, {}).setdefault(f"{mesh:g}", {})[f"{q:g}"] = {**{k: row[k] for k in KEEP}, "solved_with": solved_with(p, q, mesh)}
                OUT.write_text(json.dumps(saved, indent=1, sort_keys=True) + "\n")
    return not broken


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", action="store_true", help="solve what is not saved yet (Docker)")
    ap.add_argument("--metal", choices=("copper", "copper-tungsten"), default="copper", help="with --run")
    ap.add_argument("--mesh", type=float, nargs="+", default=list(MESHES), help="with --run: which meshes")
    ap.add_argument("--jobs", type=int, default=6, help="with --run: solves at once, one core each")
    ap.add_argument("--flows", type=int, choices=(1, 2, 3), default=3, help="with --run: how many of the three flows, from the lowest up")
    a = ap.parse_args()
    fine = not a.run or solve([p for p in FLOWS if p.endswith(f", {a.metal}")], a.mesh, a.jobs, a.flows)
    saved = json.loads(OUT.read_text())
    for plate in FLOWS:
        for mesh in MESHES:
            for q, m in measured(plate).items():
                if row := current(saved, plate, mesh, q):
                    r = row["r_th_k_per_w"] + INTERFACE
                    g = gates([row])
                    print(f"{plate}, {q:g} L/min, mesh {mesh:g}: measured {m:.2f}, 3D {1e3 * r:.2f} K/kW ({1e5 * r / m - 100:+.1f}%), "
                          f"{'settled' if settled(g) else 'NOT settled'} ({', '.join(f'{k} {x:.1e}' for k, x in g.items())})")
        v = judge(saved, plate)
        print(f"{plate}: {v['verdict']}" + (f" (mesh {100 * v['gates']['mesh']:.1f}%)" if "gates" in v else ""))
    return 0 if fine else 1


if __name__ == "__main__":
    sys.exit(main())
