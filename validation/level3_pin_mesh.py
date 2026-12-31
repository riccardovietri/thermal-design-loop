"""Step 1 of investigation 024: which direction of the slim-pin mesh keeps moving the answer, the plan or the height?

    uv run python validation/level3_pin_mesh.py          # what the saved solves say (seconds, no solver)
    uv run python validation/level3_pin_mesh.py --run    # solve the two missing meshes (Docker, about 1.3 h on 4 cores)

Four meshes, every combination of the plan at 1 and 2 with the height at 1 and 2. Both at 1 and both at 2 are solved already (level3_diamond_pins, investigation 003).
Height means the layers in the slots and in the base. Highest flow, laminar, steady. The measurement is not used here.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from level3 import pins as lp  # noqa: E402
from level3.pins_study import RUNS, prepare, run  # noqa: E402
from validation import level3_diamond_pins as p  # noqa: E402

OUT = Path(__file__).with_suffix(".json")
FLOW = max(p.MEASURED)
MESHES = {"height": (1, 2), "plan": (2, 1)}  # what is refined: (plan, height)
SHARE = 0.5  # of the step between the two solved meshes. More than this and the direction is one to fix


def inputs(plan: float, height: float) -> dict:
    return {**p.solved_with(FLOW, 1), "mesh": {"plan": plan, "height": height}, "iterations": list(p.FINER_ITER)}


def solve(name: str) -> dict:
    plan, height = MESHES[name]
    case = prepare(p.PINS, "conjugate", plan, p.FINER_ITER[0], n_procs=p.FINER_CORES, case=RUNS / lp.design_id(p.PINS) / f"q{FLOW:g}_{name}",
                   cell=p.cell(FLOW), finish=p.FINER_ITER[1], z_factor=height)
    r = run(case, p.FINER_CORES)
    return {**{k: r[k] for k in (*p.KEEP, "mesh_quality")}, "solved_with": inputs(plan, height)}


def judge(rows: dict, both_1: float, both_2: float) -> dict:
    """The share of the step that each direction takes alone. The rule of 024: more than half, and it is fixed. If neither does, both are."""
    share = {k: (r["r_th_k_per_w"] - both_1) / (both_2 - both_1) for k, r in rows.items()}
    if not p.settled({k: v for k, v in p.gates(list(rows.values())).items()}):
        return {"share": share, "fix": None}
    return {"share": share, "fix": [k for k, s in share.items() if s > SHARE] or list(MESHES)}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", action="store_true", help="solve what is missing (Docker)")
    a = ap.parse_args()
    first, finer = json.loads(p.OUT.read_text()), json.loads(p.FINER_OUT.read_text())
    if p.changed(first) or finer.get("solved_with") != p.finer_inputs():
        print("The two meshes to compare with were solved with other inputs. Solve them first (level3_diamond_pins.py).")
        return 1
    saved = json.loads(OUT.read_text()) if OUT.exists() else {}
    rows = {k: r for k, r in saved.items() if r.get("solved_with") == inputs(*MESHES[k])}
    for name in MESHES if a.run else ():
        if name not in rows:
            rows[name] = solve(name)
            OUT.write_text(json.dumps(rows, indent=1) + "\n")
    if set(rows) != set(MESHES):
        print(f"not solved: {', '.join(set(MESHES) - set(rows))}")
        return 1
    one = first["1"][f"{FLOW:g}"]
    v = judge(rows, one["r_th_k_per_w"], finer["r_th_k_per_w"])
    for name, r in (("neither", one), *rows.items(), ("both", finer)):
        print(f"{name:8s} refined: {1e3 * r['r_th_k_per_w']:.3f} K/kW, {r['dpdx_pa_per_m']:.0f} Pa/m, {r['n_cells']} cells" + (f", {v['share'][name]:.0%} of the step" if name in v["share"] else ""))
    print("; ".join(f"{k} {x:.2g} (limit {p.LIMITS[k]:g})" for k, x in p.gates(list(rows.values())).items()))
    print("A solver check is missed, so no answer" if v["fix"] is None else f"To fix: {' and '.join(v['fix'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
