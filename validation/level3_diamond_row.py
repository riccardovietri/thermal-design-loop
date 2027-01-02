"""The slim copper diamond pins once more, as a whole row from inlet to outlet with k-omega SST (investigation 021).

    uv run python validation/level3_diamond_row.py                      # judge the saved results (seconds, no solver)
    uv run python validation/level3_diamond_row.py --run                # solve three flows on two meshes (Docker, 4 cores, about 45 min and 9 h)
    uv run python validation/level3_diamond_row.py --run --model laminar --mesh 0.5     # the control without a turbulence model

Same plate, water, interface and measured points as level3_diamond_pins.py. That one repeats a single pin and so leaves out the flow that is still developing at the
sensor. The rule is in investigations/021 and was set before the first solve.
"""
import argparse
import json
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from level3 import pin_row as row  # noqa: E402
from level3 import pins as lp  # noqa: E402
from validation import level3_diamond_pins as plate  # noqa: E402

OUT = Path(__file__).with_suffix(".json")
RUNS = Path(__file__).resolve().parents[1] / "runs/level3/rows"
MODELS, MESHES = {"sst": "kOmegaSST", "laminar": None}, (0.5, 1)
N_ITER = {0.5: (4000, 1000), 1: (6000, 1500)}
LIMITS = {"error": 0.10, "residual": 1e-6, "flat": 1e-3, "energy": 0.01, "mesh": 0.03, "y_plus": 1.0}
CORES = 4


def key(model: str, mesh: float, flow: float, intensity: float = row.INTENSITY, water: str = "constant") -> str:
    return f"{model}_mesh{mesh:g}_q{flow:g}" + ("" if intensity == row.INTENSITY else f"_tu{intensity:g}") + ("" if water == "constant" else "_water")


def solved_with(model: str, mesh: float, flow: float, intensity: float, water: str = "constant") -> dict:
    return {**plate.solved_with(flow, 1), "mesh": mesh, "iterations": list(N_ITER[mesh]), "turbulence": MODELS[model], "intensity": intensity if MODELS[model] else None,
            "upstream_mm": row.UPSTREAM_MM, "downstream_mm": row.DOWNSTREAM_MM, **({} if water == "constant" else {"water_varies": "viscosity and conductivity"})}


def solve(model: str, mesh: float, flow: float, intensity: float, water: str = "constant") -> dict:
    case = row.prepare(RUNS / key(model, mesh, flow, intensity, water), plate.PINS, plate.cell(flow), mesh, N_ITER[mesh], CORES, MODELS[model], intensity,
                       None if water == "constant" else plate.INLET_C)
    start = time.perf_counter()
    lp.run_docker(case, CORES)
    return {**row.analyse(case), "seconds": round(time.perf_counter() - start), "solved_with": solved_with(model, mesh, flow, intensity, water)}


def gates(rows: list[dict]) -> dict:
    """Velocity, pressure and temperature have to settle. k and omega are left out: where the turbulence dies out they are noise around zero."""
    used = [v for r in rows for k, v in r["residuals"].items() if not k.startswith(("k_", "omega_", "Uz_"))]
    worst = lambda v: max(map(abs, v)) if all(map(math.isfinite, v)) else math.inf
    return {"residual": worst(used), "flat": worst([v for r in rows for v in r["flat_last_10pct"].values()]), "energy": worst([r["energy_balance_error"] for r in rows])}


def judge(saved: dict, model: str = "sst", meshes: tuple = MESHES) -> dict:
    flows = list(plate.MEASURED)
    coarse, fine = ([saved[key(model, m, f)] for f in flows] for m in meshes)
    r = [x["r_th_k_per_w"] + plate.INTERFACE for x in fine]
    err = [a / (1e-3 * m) - 1 for a, m in zip(r, plate.MEASURED.values())]
    g = {**gates(coarse + fine), "mesh": max(abs(a["r_th_k_per_w"] / b["r_th_k_per_w"] - 1) for a, b in zip(coarse, fine))}
    if MODELS[model]:
        g["y_plus"] = max(x["y_plus"]["average"] for x in fine)
    same = all(x["solved_with"] == solved_with(model, m, f, row.INTENSITY) for m, xs in zip(meshes, (coarse, fine)) for f, x in zip(flows, xs))
    ok = same and all(v < LIMITS[k] for k, v in g.items()) and all(map(math.isfinite, r))
    return {"error": err, "gates": g, "verdict": ("pass" if max(abs(err[0]), abs(err[-1])) <= LIMITS["error"] else "fail") if ok else "no verdict"}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", action="store_true", help="solve what is not saved yet (Docker)")
    ap.add_argument("--model", choices=MODELS, default="sst")
    ap.add_argument("--mesh", type=float, nargs="+", default=MESHES)
    ap.add_argument("--flow", type=float, nargs="+", default=list(plate.MEASURED))
    ap.add_argument("--intensity", type=float, default=row.INTENSITY, help="turbulence at the inlet, share of the velocity")
    ap.add_argument("--water", choices=("constant", "varies"), default="constant", help="varies: viscosity and conductivity follow the local temperature (investigation 023)")
    a = ap.parse_args()
    saved = json.loads(OUT.read_text()) if OUT.exists() else {}
    for mesh in sorted(a.mesh) if a.run else ():
        mesh = int(mesh) if mesh == int(mesh) else mesh
        for flow in a.flow:
            k = key(a.model, mesh, flow, a.intensity, a.water)
            if saved.get(k, {}).get("solved_with") != solved_with(a.model, mesh, flow, a.intensity, a.water):
                row_solved = solve(a.model, mesh, flow, a.intensity, a.water)
                saved = json.loads(OUT.read_text()) if OUT.exists() else {}  # another case may have finished meanwhile
                saved[k] = row_solved
                OUT.write_text(json.dumps(saved, indent=1) + "\n")
    for k, x in saved.items():
        flow = x["solved_with"]["flow_lpm"]
        r = x["r_th_k_per_w"] + plate.INTERFACE
        print(f"{k:26s} {1e3 * r:6.2f} K/kW, measured {plate.MEASURED[flow]:5.2f} ({100 * (1e3 * r / plate.MEASURED[flow] - 1):+5.1f}%), {x['dp_pa'] / 1e3:.2f} kPa, "
              + ", ".join(f"{n} {v:.1e}" for n, v in gates([x]).items()) + (f", y+ {x['y_plus']['average']:.2f}" if "y_plus" in x else ""))
    for model in MODELS:
        if all(key(model, m, f) in saved for m in MESHES for f in plate.MEASURED):
            v = judge(saved, model)
            print(f"{model}: " + "; ".join(f"{k} {x:.2g} (limit {LIMITS[k]:g})" for k, x in v["gates"].items()) + f". Verdict: {v['verdict']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
