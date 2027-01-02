"""Does our k-omega SST setup give the known friction in a plain channel? Same solver, schemes, wall values and layer growth as the pins, no wall functions.

    uv run python validation/level3_channel_sst.py          # judge the saved result (seconds, no solver)
    uv run python validation/level3_channel_sst.py --run    # solve again (Docker, a few minutes on one core)

Flow between two endless plates, half a channel, one cell along it. Known answers:
  Re 10000 and 2857 (mean speed times half the gap over viscosity): friction Reynolds numbers 544 and 182, direct simulation, Lee and Moser (2015), table 1, arXiv 1410.7809;
  Re 170, about that of the slots between the slim pins at the highest flow: laminar, sqrt(3 Re) = 22.6. The model has to die out and leave the laminar answer.
Rule, set before the first solve: friction within 10% at 10000 and within 1% at 170, y+ below 1, and the two finest meshes within 1%. 2857 is reported and does not decide: it is
close to where a channel stops being turbulent, and SST is not made for that.
On the first three meshes (1, 1.4 and 2) it failed: the last step at 10000 was 1.4%. The limit stayed and two finer meshes were added.
On the finest, 8000 iterations left the answer still moving by 0.2% at 10000, so it gets 24000.
"""
import argparse
import json
import math
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from level3 import pins as lp  # noqa: E402
from level3.foam import parse_solver_log  # noqa: E402
from level3.pins_study import RUNS, residual_histories  # noqa: E402

OUT = Path(__file__).with_suffix(".json")
KNOWN = {10000: 544.0, 2857: 182.0, 170: math.sqrt(3 * 170)}  # Re: friction Reynolds number
LIMIT = {10000: 0.10, 170: 0.01}
HALF_M, RHO, MU, CP, K = 0.25e-3, 996.3, 0.8347e-3, 4180.0, 0.6112  # half a slot, water as in the pins
FIRST_WALL_UNITS, GROWTH, MESHES, N_ITER = 1.0, 1.15, (1, 1.4, 2, 2.8, 4), {4: 24000}  # iterations, 8000 on the others


def cells(re: float, mesh: float, re_tau: float | None = None) -> tuple[int, float]:
    """Number of cells from wall to centre and the last over the first, for a first cell of one wall unit at mesh 1. Finer meshes keep the ratio."""
    first = FIRST_WALL_UNITS / (re_tau or KNOWN[re])
    n = math.ceil(math.log(1 + (GROWTH - 1) / first) / math.log(GROWTH))
    return max(round(n * mesh), 8), GROWTH ** (n - 1)


def cell(re: float) -> lp.PinCell:
    lx = 0.05e-3
    return lp.PinCell(f"channel_re{re}", HALF_M, 2 * HALF_M, lx / 2, 1.0, 0.0, 1.0, 1.0, 1.0, re * MU / RHO / HALF_M, RHO, CP, MU, K, 380.0)


def write_mesh(path: Path, re: float, mesh: float, re_tau: float | None = None) -> dict:
    import gmsh
    n, ratio = cells(re, mesh, re_tau)
    lx, h = 0.05, HALF_M * 1e3
    gmsh.initialize()
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        geo = gmsh.model.geo
        p = [geo.addPoint(x, y, 0) for x, y in ((0, 0), (lx, 0), (lx, h), (0, h))]
        l = [geo.addLine(p[0], p[1]), geo.addLine(p[1], p[2]), geo.addLine(p[3], p[2]), geo.addLine(p[0], p[3])]
        s = geo.addPlaneSurface([geo.addCurveLoop([l[0], l[1], -l[2], -l[3]])])
        for c, m, coef in ((l[0], 3, 1.0), (l[2], 3, 1.0), (l[1], n, ratio ** (1 / (n - 1))), (l[3], n, ratio ** (1 / (n - 1)))):
            geo.mesh.setTransfiniteCurve(c, m + 1, "Progression", coef)
        geo.mesh.setTransfiniteSurface(s)
        geo.mesh.setRecombine(2, s)
        e = geo.extrude([(2, s)], 0, 0, lp.P0_SLAB_MM, [1], [1.0], recombine=True)
        geo.synchronize()
        gmsh.model.mesh.generate(3)
        for name, tag in {"floorRaw": s, "coverRaw": e[0][1], "pinsRaw": e[2][1], "backRaw": e[3][1], "hiRaw": e[4][1], "frontRaw": e[5][1]}.items():
            gmsh.model.addPhysicalGroup(2, [tag], name=name)
        gmsh.model.addPhysicalGroup(3, [e[1][1]], name="fluid")
        gmsh.option.setNumber("Mesh.MshFileVersion", 2.2)
        path.parent.mkdir(parents=True, exist_ok=True)
        gmsh.write(str(path))
    finally:
        gmsh.finalize()
    return {"fluid_area_mm2": lx * h, "pin_perimeter_mm": lx, "n_cells": 3 * n}


def wall_for_symmetry(case: Path) -> None:
    """The heated wall takes the place of one symmetry plane of a pin cell."""
    d = case / "system/fluid/createPatchDict"
    text = d.read_text()
    at = text.index("    {\n        name symLo;")
    d.write_text(text[:at] + text[text.index("    }\n", at) + 6:])


def solve(re: float, mesh: float) -> dict:
    case = RUNS / "channel" / f"re{re}_mesh{mesh:g}"
    shutil.rmtree(case, ignore_errors=True)
    n_iter = N_ITER.get(mesh, 8000)
    c, m = cell(re), write_mesh(case / "mesh.msh", re, mesh)
    lp.write_pin_case(case, c, m, "p0", n_iter, turbulence="kOmegaSST")
    wall_for_symmetry(case)
    (case / "Allrun").write_text(lp.allrun(["fluid"], 1))
    lp.run_docker(case)
    log = parse_solver_log((case / "log.solver").read_text())
    g = log["dpdx_pa_per_m"]
    y = [r.split() for r in (case / "postProcessing/fluid/yPlus/0/yPlus.dat").read_text().splitlines() if not r.startswith("#")][-1]
    nut = [float((case / f"postProcessing/fluid/nut{k}/0/volFieldValue.dat").read_text().split()[-1]) for k in ("Mean", "Max")]
    return {"re_tau": math.sqrt(g[-1] * HALF_M / RHO) * HALF_M * RHO / MU, "flat": max(abs(v / g[-1] - 1) for v in g[-n_iter // 10:]), "n_across": m["n_cells"] // 3,
            "y_plus": float(y[3]), "eddy_ratio": [v * RHO / MU for v in nut], "residuals": {k: v[-1] for k, v in residual_histories(case, ("fluid",)).items()}}


def judge(saved: dict) -> dict:
    out, ok = {}, True
    for re, known in KNOWN.items():
        rows = [saved[f"{re}"][f"{m:g}"] for m in MESHES]
        friction = [(r["re_tau"] / known) ** 2 - 1 for r in rows]
        step, y = abs((rows[-1]["re_tau"] / rows[-2]["re_tau"]) ** 2 - 1), rows[-1]["y_plus"]
        good = abs(friction[-1]) <= LIMIT.get(re, math.inf) and step <= 0.01 and y < 1 and all(r["flat"] < 1e-3 for r in rows)
        out[re] = {"friction_error": friction, "step": step, "y_plus": y, "eddy_ratio": rows[-1]["eddy_ratio"], "pass": good}
        ok &= good or re not in LIMIT
    return {"cases": out, "verdict": "pass" if ok else "fail"}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", action="store_true", help="solve again (Docker)")
    ap.add_argument("--mesh", type=float, nargs="+", default=MESHES, help="with --run: which meshes")
    a = ap.parse_args()
    if a.run:
        saved = json.loads(OUT.read_text()) if OUT.exists() else {}
        for re in KNOWN:
            saved[f"{re}"] = {**saved.get(f"{re}", {}), **{f"{m:g}": solve(re, m) for m in a.mesh}}
        OUT.write_text(json.dumps(saved, indent=1) + "\n")
    v = judge(json.loads(OUT.read_text()))
    for re, c in v["cases"].items():
        print(f"Re {re}: friction off by {', '.join(f'{100 * e:+.1f}' for e in c['friction_error'])}% from the coarsest mesh to the finest, y+ {c['y_plus']:.2f}, eddy viscosity {c['eddy_ratio'][0]:.2g} times "
              f"the water's on average and {c['eddy_ratio'][1]:.2g} at most" + ("" if re in LIMIT else " (reported only)"))
    print(f"Verdict: {v['verdict']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
