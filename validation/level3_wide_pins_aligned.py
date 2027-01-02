"""A mesh with rows along the slots for the wide copper pins (investigation 013, "Cloud job"). Meshes, thin slice and cost only: nothing here is a result about cooling.

    uv run python validation/level3_wide_pins_aligned.py           # what the saved numbers say (seconds, no solver)
    uv run python validation/level3_wide_pins_aligned.py --look    # shape of the cells, no solve (Docker, a minute)
    uv run python validation/level3_wide_pins_aligned.py --slice low  # thin slice of water against finite elements, lowest flow (Docker, 4 cores, half an hour)
    uv run python validation/level3_wide_pins_aligned.py --cost    # 200 steps in time of one whole pin on the coarsest size, for hours and memory (Docker, 4 cores)

None of the six meshes met the whole rule, so --cost has never been run. It is set up for try 2 and its output still has to be checked once.
Same slice as validation/level3_pin_aligned.py: water only, an even heat flux on the pin walls, slip floor and lid. These pins lean 27 degrees and not 14, and the water between them is faster.
"""
import argparse
import json
import math
import re
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict, replace
from multiprocessing import get_context
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from level3 import card, foam, pins as lp  # noqa: E402
from level3.pins_study import RUNS, prepare, run  # noqa: E402
from validation import level3_wide_pins as wide, level3_wide_pins_transient as wt  # noqa: E402

OUT = Path(__file__).with_suffix(".json")
ROOT = RUNS / "wide_aligned"
PLATES = ("wide pins, wide slots, copper", "wide pins, copper")
SIZES, EVEN_SIZES, OLD_SIZES, CELLS = (1, 1.4, 2), (1, 1.5, 2), (0.5, 1, 1.4, 2), (4, 6, 9, 13)
# Sizes in mm at size 1, in place of those in level3.pins.ALIGNED. 5 um at the pins, because the water in the 0.5 mm slots is 1.4 times as fast as between the slim pins.
PLAN = {"wall": 0.005, "wall_growth": 1.2}
# Tries 3 and 4 refine one direction each: more cells across the slot, or more cells along the wall. Try 5 does both. Try 6 is try 5 with
# even numbers of cells along every line on size 1, so that sizes 1, 1.5 and 2 refine every direction by exactly the same factor. Each was written down before it was solved.
PLANS = {"aligned": PLAN, "aligned_full": PLAN, "across": {**PLAN, "wall_growth": 1.12}, "along": {**PLAN, "tip_growth": 1.1}, "both": {**PLAN, "wall_growth": 1.12, "tip_growth": 1.1},
         "even": {**PLAN, "wall_growth": 1.12, "tip": 0.013, "tip_growth": 1.095}}
Z_RATIO = 37.0  # largest over smallest layer: 8 um at the floor and the lid at size 1
LAYERS = {1: {"n_fluid_z": 48, "n_base": 4}, 1.4: {"n_fluid_z": 67, "n_base": 6}, 1.5: {"n_fluid_z": 72, "n_base": 6}, 2: {"n_fluid_z": 96, "n_base": 8}}
# Try 1 is the mesh with the solver settings of every pin solve so far, try 2 the same mesh with the full diffusion correction in the water. "old" is the mesh of the earlier wide pin solves.
MESHES = {"old": OLD_SIZES, "aligned": SIZES, "aligned_full": SIZES, "across": SIZES, "along": SIZES, "both": SIZES, "even": EVEN_SIZES}
BEST = "aligned_full"
N_ITER = {2: 6000}  # others 4,000. Whether that was enough is checked for each solve
LONGER = {("gap1", "both", 2): 9000, ("gap1", "even", 1.5): 6000, ("gap1", "even", 2): 9000, ("gap0.5", "even", 2): 9000}  # tries 5 and 6 with 1.0 mm slots missed the residual limit at the usual count (1.2e-8 and 1.0e-8 against 1e-8). The limit stays
LIMIT, SETTLED = 0.02, {"residual": 1e-8, "flat": 1e-3}
STEPS, WARM, PASSES, CORES = 200, 2500, 80, 4
KEYS = ("h_w_m2k", "dpdx_pa_per_m")


def layers(size: float) -> dict:
    return {**LAYERS[size], "fluid_z": Z_RATIO, "plan": PLAN}


def flows(plate: str) -> tuple[float, float]:
    return wide.FLOWS[plate][0], wide.FLOWS[plate][-1]


def folder(plate: str) -> str:
    return f"gap{wide.pins(plate)['gap']:g}"


def full_correction(system: Path) -> None:
    """Diffusion between two cells needs a correction where the line between their centres is not square to the face. The usual setting caps it at the size of the uncorrected part.
    Beside a wall that leans against the rows the cap is reached at every size, so the error does not shrink with the cells."""
    file = system / "fluid/fvSchemes"
    text = file.read_text()
    if text.count("limited corrected 0.5") != 2:
        raise ValueError("the schemes of the water have changed")
    file.write_text(text.replace("limited corrected 0.5", "corrected"))


def finite_elements(plate: str, flow: float, cells: int) -> dict:
    from level2.planforms import pin_long_diamond
    from level2.planview import run_design
    from validation import measured_plates as mp
    g = wide.pins(plate)
    req = mp._req(wide.PLATES[plate]["k_w_mk"], wide.SIDE_M, wide.SIDE_M, wide.BASE_M, wide.INLET_C)
    r = run_design(pin_long_diamond(g["x"], g["y"], g["gap"], h_fin=g["h_fin"]), req, wide.water(flow), flow, cells=cells)
    return {**{k: getattr(r, k) for k in KEYS}, "n_unknowns": r.n_unknowns, "energy_balance_error": r.energy_balance_error}


def volumes(plate: str, flow: float, mesh: str, size: float) -> dict:
    case = ROOT / "slice" / f"{folder(plate)}_q{flow:g}_{mesh}{size:g}"
    aligned, full = mesh in PLANS, mesh in PLANS and mesh != "aligned"
    want = {"cell": asdict(wide.cell(plate, flow)), "plan": PLANS[mesh] if aligned else lp.PLAN, **({"full_correction": True} if full else {})}
    longer = LONGER.get((folder(plate), mesh, size))
    want |= {"iterations": longer} if longer else {}
    stamp = case / "asked.json"
    if not ((case / "results.json").exists() and stamp.exists() and json.loads(stamp.read_text()) == want):
        prepare(wide.pins(plate), "p0", size, longer or N_ITER.get(size, 4000), case=case, cell=wide.cell(plate, flow), **({"layers": {"plan": PLANS[mesh]}} if aligned else {}))
        if full:
            full_correction(case / "system")
        run(case)
        stamp.write_text(json.dumps(want))
    r = json.loads((case / "results.json").read_text())
    return {k: r[k] for k in (*KEYS, "n_cells", "max_final_residual_used", "flat_last_10pct", "energy_balance_error")} | {"mesh_quality": r["mesh_quality"]["fluid"]}


def one(job: tuple) -> dict:
    method, plate, flow, size = job
    try:
        return finite_elements(plate, flow, size) if method == "finite_elements" else volumes(plate, flow, method, size)
    except Exception as e:  # a solve that breaks is an answer here, and it must not lose the others
        return {"failed": repr(e)[:300]}


def slice_study(saved: dict, which: str, meshes: list[str]) -> None:
    """Solved cases in runs/ are read again, the rest is solved."""
    i = ("low", "high").index(which)
    jobs = [(m, p, flows(p)[i], s) for m, sizes in {**{m: MESHES[m] for m in meshes}, "finite_elements": CELLS}.items() for s in sizes for p in PLATES]
    jobs.sort(key=lambda j: (j[3] != 2, j[0] == "finite_elements"))  # the long ones first
    part = saved.setdefault("slice", {})
    part["plans"] = PLANS
    jobs = [j for j in jobs if j[0] != "finite_elements" or "h_w_m2k" not in part.get(j[1], {}).get(f"{j[2]:g}", {}).get(j[0], {}).get(f"{j[3]:g}", {})]
    with ProcessPoolExecutor(CORES, mp_context=get_context("spawn")) as pool:
        futures = {pool.submit(one, j): j for j in jobs}
        for done in as_completed(futures):
            m, p, q, s = futures[done]
            part.setdefault(p, {}).setdefault(f"{q:g}", {}).setdefault(m, {})[f"{s:g}"] = done.result()
            print(m, p, q, s, {k: v for k, v in done.result().items() if k in (*KEYS, "failed")}, flush=True)
            save(saved)


def solved(row: dict) -> bool:
    return ("failed" not in row and all(math.isfinite(row[k]) and row[k] > 0 for k in KEYS) and row["max_final_residual_used"] < SETTLED["residual"]
            and max(row["flat_last_10pct"].values()) < SETTLED["flat"])


def judge(case: dict, mesh: str = BEST) -> dict:
    """The rule of step 3 for one plate at one flow: the coarsest size within 2% of the finest finite elements in both numbers, order between 0.5 and 2.1 over the three sizes."""
    fe = [case["finite_elements"].get(f"{c}", {"failed": "missing"}) for c in CELLS]
    rows = [case[mesh].get(f"{s:g}", {"failed": "missing"}) for s in MESHES[mesh]]
    if sum("failed" not in r for r in fe) < 3 or "failed" in fe[-1]:
        return {"verdict": "no answer, the finite elements did not settle"}
    if not all(map(solved, rows)):
        return {"verdict": "no answer, the slice did not settle"}
    off = {k: [r[k] / fe[-1][k] - 1 for r in rows] for k in KEYS}
    n = [r["n_cells"] for r in rows]  # one cell thick, so the refinement is the square root
    steps = ((n[-2] / n[-3]) ** 0.5, (n[-1] / n[-2]) ** 0.5)
    order = {k: card.convergence([r[k] for r in rows[-3:]], steps) for k in KEYS}
    near = all(abs(off[k][0]) <= LIMIT for k in KEYS)
    ordered = all(c["order"] is not None and card.ORDER_RANGE[0] <= c["order"] <= card.ORDER_RANGE[1] for c in order.values())
    return {"off": off, "order": {k: c["order"] for k, c in order.items()}, "steps": {k: c["steps"] for k, c in order.items()}, "coarsest within 2%": near, "order in range": ordered,
            "finite elements, last step": {k: fe[-1][k] / fe[-2][k] - 1 for k in KEYS}, "verdict": "good enough" if near and ordered else "not good enough"}


def look(saved: dict) -> None:
    """checkMesh on the slice and on the whole pin, without a solve."""
    import subprocess
    out = saved["cells"] = {"plan": PLAN}
    for plate in PLATES:
        for kind, size in [("slice", s) for s in SIZES] + [("whole", 1)]:
            case = ROOT / "look" / f"{folder(plate)}_{kind}{size:g}"
            whole = kind == "whole"
            prepare(wide.pins(plate), "conjugate" if whole else "p0", size, 1, full_pitch=whole, case=case, cell=replace(wide.cell(plate, flows(plate)[-1]), full_pitch=whole), layers=layers(size))
            script = (case / "Allrun").read_text().split("rm -rf 0 ")[0].replace("> log.checkMesh.solid 2>&1", "> log.checkMesh.solid 2>&1 || true")
            (case / "Allrun").write_text(script)
            subprocess.run(lp.docker_cmd(case), check=True)
            out.setdefault(plate, {})[f"{kind} {size:g}"] = {r: foam.parse_check_mesh((case / f"log.checkMesh.{r}").read_text()) for r in (("fluid", "solid") if whole else ("fluid",))}
            print(plate, kind, size, out[plate][f"{kind} {size:g}"], flush=True)
    save(saved)


def cost_settings(plate: str, size: float = 1) -> dict:
    """As validation/level3_wide_pins_transient.py on the mesh above, with the calm start of 029."""
    cfg = wt.settings(wide.pins(plate)["gap"], 1, 1.0, PASSES)
    return json.loads(json.dumps({**cfg, "mesh": size, "aligned": layers(size), "dt0": 1e-7, "steady_iter": WARM, "full_correction": True}))


def cost(saved: dict, plate: str) -> None:
    cfg = cost_settings(plate)
    case = ROOT / f"cost_{folder(plate)}"
    if not (case / "memory.peak").exists():
        if case.exists():
            case.rename(case.with_name(f"{case.name}.previous-{wt.time.time_ns()}"))
        wt.prepare(case, cfg)
        for system in ("system", "system.transient"):
            full_correction(case / system)
        control = case / "system.transient/controlDict"
        text = control.read_text()
        for old, new in ((r"^stopAt .*", "stopAt nextWrite;"), (r"^writeControl    adjustable;", "writeControl timeStep;"), (r"^writeInterval .*", f"writeInterval {STEPS};")):
            text, n = re.subn(old, new, text, count=1, flags=re.M)
            if n != 1:
                raise ValueError(f"controlDict has no {old}")
        control.write_text(text)
        with (case / "Allrun").open("a") as f:
            f.write(f"({foam.PEAK_MEMORY}) > memory.peak\n")
        wt.launch(case)
    saved.setdefault("cost", {})[plate] = read_cost(case, cfg)
    save(saved)


def read_cost(case: Path, cfg: dict) -> dict:
    """Step length and seconds per step over the second half of the steps, when the step no longer grows."""
    log = (case / "log.solver").read_text()
    dt = [float(x) for x in re.findall(r"^deltaT = (\S+)", log, re.M)]
    clock = [float(x) for x in re.findall(r"^ExecutionTime = (\S+) s", log, re.M)]
    hot = [[float(x) for x in re.findall(rf"^Min/max T:(?:\S+) (\S+)", part, re.M)] for part in log.split("Solving for solid region")]
    steady = [float(x) for x in re.findall(r"ClockTime = (\S+) s", (case / "log.solver.steady").read_text())]
    half = len(clock) // 2
    return {"steps": len(clock), "pass_s": cfg["pass_s"], "n_cells": json.loads((case / "setup.json").read_text())["mesh"]["n_cells"], "first_step_s": dt[0] if dt else None,
            "step_s": statistics.median(dt[-half:]), "step_range_s": [min(dt[-half:]), max(dt[-half:])], "seconds_per_step": (clock[-1] - clock[half - 1]) / (len(clock) - half),
            "warm_up_h": steady[-1] / 3600, "memory_gb": int((case / "memory.peak").read_text().split()[0]) / 2**30, "hottest_k": max((x for p in hot for x in p), default=None), "solved_with": cfg}


def estimate(row: dict, n_cells: dict[float, int]) -> dict:
    """Hours for 80 passes and memory. Time per step and memory grow with the number of cells, the step shrinks with the size, and half a Courant number takes twice the steps.
    The pressure solver may need more rounds on finer meshes, so the finer sizes are on the low side."""
    out = {}
    for size, n in n_cells.items():
        more = n / row["n_cells"]
        run_h = PASSES * row["pass_s"] / (row["step_s"] / size) * row["seconds_per_step"] * more / 3600
        out[f"{size:g}"] = {"n_cells": n, "hours": run_h, "hours_half_step": 2 * run_h, "warm_up_h": row["warm_up_h"] * more, "memory_gb": row["memory_gb"] * more}
    return out


def whole_cells(plate: str) -> dict[float, int]:
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        return {s: lp.write_mesh(Path(d) / "m.msh", wide.pins(plate), s, "conjugate", True, layers=layers(s))["n_cells"] for s in SIZES}


def save(saved: dict) -> None:
    OUT.write_text(json.dumps(saved, indent=1, sort_keys=True) + "\n")


def show(saved: dict) -> None:
    for plate in PLATES:
        for flow, case in sorted(saved.get("slice", {}).get(plate, {}).items()):
            best = case["finite_elements"][f"{CELLS[-1]}"]
            print(f"{plate}, {flow} L/min, thin slice against finite elements: " + str({k: best.get(k) for k in (*KEYS, "failed") if k in best}))
            for mesh, sizes in MESHES.items():
                if mesh not in case:
                    continue
                v = judge(case, mesh)
                for i, s in enumerate(sizes):
                    row = case[mesh].get(f"{s:g}", {"failed": "missing"})
                    if "off" in v:
                        print(f"  {mesh:12s} size {s:<3g} {row['n_cells']:6d} cells: heat transfer {v['off'][KEYS[0]][i]:+.2%}, pressure gradient {v['off'][KEYS[1]][i]:+.2%}")
                    elif not solved(row):
                        print(f"  {mesh:12s} size {s:<3g} did not settle: " + (row.get("failed") or f"residual {row['max_final_residual_used']:.1e}, still moving by {max(row['flat_last_10pct'].values()):.1e}"))
                print(f"  {mesh:12s} {v['verdict']}" + (", order " + " and ".join("none" if x is None else f"{x:.2f}" for x in v["order"].values()) if "order" in v else ""))
        if row := saved.get("cost", {}).get(plate):
            print(f"{plate}: {row['steps']} steps, {1e6 * row['step_s']:.1f} us and {row['seconds_per_step']:.2f} s each, warm-up {row['warm_up_h']:.2f} h, {row['memory_gb']:.1f} GB")
            for s, e in row.get("estimate", {}).items():
                print(f"  size {s:3s} {e['n_cells']:8d} cells: {PASSES} passes {e['hours']:.0f} h, with half the step {e['hours_half_step']:.0f} h, warm-up {e['warm_up_h']:.1f} h more, {e['memory_gb']:.1f} GB")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--slice", choices=("low", "high"), help="at the lowest or the highest measured flow")
    for a in ("look", "cost"):
        ap.add_argument(f"--{a}", action="store_true")
    ap.add_argument("--meshes", nargs="+", choices=MESHES, default=list(MESHES), help="with --slice")
    ap.add_argument("--plate", choices=PLATES, default=PLATES[0], help="with --cost")
    a = ap.parse_args()
    saved = json.loads(OUT.read_text()) if OUT.exists() else {}
    if a.look:
        look(saved)
    if a.slice:
        slice_study(saved, a.slice, a.meshes)
    if a.cost:
        cost(saved, a.plate)
        row = saved["cost"][a.plate]
        row["estimate"] = estimate(row, whole_cells(a.plate))
        save(saved)
    show(saved)
    return 0


if __name__ == "__main__":
    sys.exit(main())
