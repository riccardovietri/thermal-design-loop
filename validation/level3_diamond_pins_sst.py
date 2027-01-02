"""The slim copper diamond pins of level3_diamond_pins.py once more, with a turbulence model (investigation 019).

    uv run python validation/level3_diamond_pins_sst.py                 # judge the saved result (seconds, no solver)
    uv run python validation/level3_diamond_pins_sst.py --run           # solve three flows on two meshes (Docker, single core each)

Same plate, water, mesh, interface and limits. The only change is k-omega SST, the model the authors of the measurement use for their full plates, at every flow.
The rule is in investigations/019 and was set before the first solve.
"""
import argparse
import json
import math
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from level3 import pins as lp  # noqa: E402
from level3.pins_study import RUNS, prepare, run  # noqa: E402
from validation import level3_diamond_pins as laminar  # noqa: E402

OUT = Path(__file__).with_suffix(".json")
MODEL, MESHES, YPLUS_LIMIT = "kOmegaSST", (0.5, 1), 1.0  # the limit holds for the average over the walls on the finest mesh
N_ITER = {0.5: (3000, 1000), 1: (4000, 1500), 2: (6000, 2000)}


def solved_with(flow_lpm: float, mesh: float) -> dict:
    return {**laminar.solved_with(flow_lpm, 1), "mesh": mesh, "iterations": list(N_ITER[mesh]), "turbulence": MODEL}


def solve(flow_lpm: float, mesh: float, case: Path) -> dict:
    r = run(case, json.loads((case / "setup.json").read_text())["n_procs"])
    y = [row[1] for f in sorted((case / "postProcessing/fluid/yPlus").glob("*/yPlus.dat")) for row in parse_yplus(f)]
    return {**{k: r[k] for k in laminar.KEEP}, "y_plus": y[-1], "solved_with": solved_with(flow_lpm, mesh)}


def parse_yplus(path: Path) -> list[tuple]:
    """(time, {patch: [min, max, average]}) is one line per patch in the file; keep the wall between copper and water."""
    rows = [line.split() for line in path.read_text().splitlines() if line.strip() and not line.startswith("#")]
    return [(float(r[0]), dict(zip(("min", "max", "average"), map(float, r[2:5])))) for r in rows if r[1] == "fluid_to_solid"]


def judge(saved: dict) -> dict:
    """The rule of investigation 019 on the two finest meshes that are saved."""
    q = [f"{f:g}" for f in laminar.MEASURED]
    fine, coarse = sorted(saved, key=float)[-1], sorted(saved, key=float)[-2]
    r = {f: saved[fine][f]["r_th_k_per_w"] + laminar.INTERFACE for f in q}
    err = {f: r[f] / (1e-3 * m) - 1 for f, m in zip(q, laminar.MEASURED.values())}
    g = {**laminar.gates([saved[m][f] for m in (fine, coarse) for f in q]), "mesh": max(abs(saved[coarse][f]["r_th_k_per_w"] / saved[fine][f]["r_th_k_per_w"] - 1) for f in q)}
    y = max(saved[fine][f]["y_plus"]["average"] for f in q)
    same = all(saved[m][f]["solved_with"] == solved_with(float(f), float(m)) for m in (fine, coarse) for f in q)
    ok = same and laminar.settled(g) and y < YPLUS_LIMIT and all(map(math.isfinite, r.values()))
    ends = all(abs(err[f]) <= laminar.LIMITS["error"] for f in (q[0], q[-1]))
    return {"mesh": fine, "r_k_per_w": r, "error": err, "gates": g, "y_plus": y, "verdict": ("pass" if ends else "fail") if ok else "no verdict"}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", action="store_true", help="solve what is not saved yet (Docker)")
    ap.add_argument("--mesh", type=float, nargs="+", default=MESHES, help="with --run: which meshes")
    a = ap.parse_args()
    saved = json.loads(OUT.read_text()) if OUT.exists() else {}
    if a.run:
        for mesh in sorted(a.mesh):
            mesh = int(mesh) if mesh == int(mesh) else mesh
            todo = [f for f in laminar.MEASURED if saved.get(f"{mesh:g}", {}).get(f"{f:g}", {}).get("solved_with") != solved_with(f, mesh)]
            cases = [prepare(laminar.PINS, "conjugate", mesh, N_ITER[mesh][0], n_procs=4 if mesh > 1 else 1, cell=laminar.cell(f), finish=N_ITER[mesh][1], turbulence=MODEL,
                             case=RUNS / lp.design_id(laminar.PINS) / f"sst_q{f:g}_mesh{mesh:g}") for f in todo]  # gmsh works in the main thread only
            with ThreadPoolExecutor(1 if mesh > 1 else 3) as pool:
                for f, row in zip(todo, pool.map(solve, todo, [mesh] * len(todo), cases)):
                    saved.setdefault(f"{mesh:g}", {})[f"{f:g}"] = row
                    OUT.write_text(json.dumps(saved, indent=1) + "\n")
    done = {m: rows for m, rows in saved.items() if len(rows) == len(laminar.MEASURED)}
    if len(done) < 2:
        print(f"meshes solved so far: {', '.join(sorted(done)) or 'none'}")
        return 1
    v = judge(done)
    for (f, m), r, e in zip(laminar.MEASURED.items(), v["r_k_per_w"].values(), v["error"].values()):
        print(f"{f:g} L/min: measured {m:.2f}, 3D with {MODEL} {1e3 * r:.2f} K/kW ({100 * e:+.1f}%), pressure gradient {done[v['mesh']][f'{f:g}']['dpdx_pa_per_m'] / 1e3:.1f} kPa/m")
    print("; ".join(f"{k} {x:.2g} (limit {laminar.LIMITS[k]:g})" for k, x in v["gates"].items()) + f"; y+ {v['y_plus']:.2f} (limit {YPLUS_LIMIT:g})")
    print(f"Verdict on the lowest and the highest flow: {v['verdict']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
