"""The fins picked for the representative plate in 3D: an OpenFOAM periodic cell against the Level 1 cross-section CFD that chose them.

    uv run python validation/level3_plate.py          # check the saved result (seconds, no solver)
    uv run python validation/level3_plate.py --run    # solve again at three mesh levels (Docker, about 10 min)

Same model and same gates (G1 to G4) as validation/level3_straight.py, on the 50 x 50 mm plate of examples/plate_1kw.yaml. Exits non-zero if a
gate fails or if the saved result is for other fins than the study now picks. Two models agreeing is not a comparison with a measurement.
"""
import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import run_plate as rp  # noqa: E402
from level3.geometry import MESH_LEVELS, unit_cell  # noqa: E402
from level3.straight import RUNS, gates, run_case  # noqa: E402
from tools.fluids import fluid_props  # noqa: E402
from tools.plate import one_stream  # noqa: E402

STUDY = Path("examples/output/plate_1kw/results.json")
OUT = Path(__file__).with_suffix(".json")
KEEP = ("r_th_k_per_w", "dp_pa", "energy_balance_error", "final_residuals", "flat_last_10pct", "iterations")


def cell_and_reference():
    """The 3D cell of the picked fins, and the same fins' Level 1 resistance (even heat, plate only) and pressure drop."""
    cfg, pick = rp.load(Path("examples/plate_1kw.yaml")), json.loads(STUDY.read_text())["plates"]["side"]["fins"]
    fluid = fluid_props(cfg.problem.coolant, cfg.problem.inlet_temp_c)
    req, flow = one_stream(cfg.problem, "side")
    design = rp._design(pick, flow)
    area = pick["n_channels"] * (design.w_ch_m + design.t_fin_m) * req.flow_length_m  # heated area, as in run_plate._h_eff
    r_th = req.base_thickness_m / (req.solid_k * area) + 1 / (pick["h_eff_w_m2k"] * area) + 1 / (2 * rp.capacity(cfg.problem, fluid))
    return unit_cell(design, req, fluid), {"r_th_k_per_w": r_th, "dp_pa": pick["dp_pa"]}


def stale(data: dict, cell, ref: dict) -> bool:
    """The saved 3D result is for other fins than the study now picks, or its Level 1 values changed."""
    return data["design_id"] != cell.design_id or any(abs(data["level1"][k] / ref[k] - 1) > 1e-6 for k in ref)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", action="store_true", help="solve again (Docker)")
    args = ap.parse_args()
    cell, ref = cell_and_reference()
    if args.run:
        with ThreadPoolExecutor(len(MESH_LEVELS)) as pool:
            levels = list(pool.map(lambda lv: run_case(cell, lv, RUNS), MESH_LEVELS))
        OUT.write_text(json.dumps({"design_id": cell.design_id, "level1": ref, "levels": {
            str(r["level"]): {k: r[k] for k in KEEP} for r in levels}}, indent=2) + "\n")
    data = json.loads(OUT.read_text())
    if stale(data, cell, ref):
        print(f"STALE: the saved 3D result is for {data['design_id']}, the study picks {cell.design_id} (or its Level 1 values changed)")
        return 1
    result = gates({int(k): v for k, v in data["levels"].items()}, ref)
    for name, g in result.items():
        print(f"{'pass' if g['pass'] else 'FAIL'}  {name}: {g['value']} (limit {g['limit']})")
    return 0 if all(g["pass"] for g in result.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
