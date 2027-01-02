"""Does our k-omega SST setup give the known heat transfer in a plain channel? The case of level3_channel_sst.py, with its heated wall read out.

    uv run python validation/level3_channel_heat.py          # judge the saved result (seconds, no solver)
    uv run python validation/level3_channel_heat.py --run    # solve again (Docker, four solves at a time on one core each)
    uv run python validation/level3_channel_heat.py --hand   # what a hand calculation expects (no solver)

Flow between two endless plates with the same even heat flux on both, half a channel, one cell along it. Nu = h 2H / k with H half the gap and the mixed (bulk) temperature.
Every case is solved twice: with the turbulent Prandtl number OpenFOAM takes when none is given (1.0, left unstated as in the pin cases) and with 0.85.
Known answers:
  Direct simulation, Alcantara-Avila and Hoyas (2021), Int. J. Heat Mass Transfer 176, 121412, same wall condition. The Nu are in the headers of the authors' data files,
  https://personales.upv.es/serhocal/turbdata/poiseuille, heatMBC_21pi_500P7, _500P4 and _1000P7. Integrating the profiles in the same files gives the same Nu and the Re used here
  (mean speed times H over viscosity).
  Re 170, laminar: 70/17, exact. The model has to die out, and the turbulent Prandtl number must not matter.
The rule is in investigations/025 and was committed before the first solve. LIMIT, MESHES and N_ITER repeat it.
"""
import argparse
import json
import math
import re as regex
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from level3 import pins as lp  # noqa: E402
from level3.card import EDDY_ON, convergence  # noqa: E402
from level3.foam import parse_check_mesh, parse_dat, parse_solver_log  # noqa: E402
from level3.pins_study import RUNS, _wall_integral, residual_histories  # noqa: E402
from validation import level3_channel_sst as sst  # noqa: E402

OUT = Path(__file__).with_suffix(".json")
# name: Re (mean speed, half the gap), Prandtl number, friction Reynolds number, Nu on the whole gap, and the limit on its error. None: reported, does not decide
CASES = {"re9044_pr7": (9044.5, 7.0, 497.05, 132.04, 0.05), "re20395_pr7": (20395.1, 7.0, 1018.8, 265.82, 0.05), "re9045_pr4": (9045.0, 4.0, 498.13, 103.88, None),
         "laminar_pr7": (170.0, 7.0, math.sqrt(3 * 170), 70 / 17, 0.01)}
PRT = {"unset": None, "0.85": 0.85}  # unset: OpenFOAM takes 1.0
MESHES, N_ITER = (1, 1.4, 2, 2.8, 4), {2.8: 24000, 4: 24000}  # iterations, 8000 on the others. The last three meshes are judged
STEP, FLAT, BALANCE, RESIDUAL, METHODS = 0.01, 1e-3, 0.01, 1e-6, 0.01


def _cum(y, x):
    return np.concatenate([[0.0], np.cumsum((y[1:] + y[:-1]) / 2 * np.diff(x))])


def nusselt_from_profiles(y_plus, u_plus, eddy, pr: float, prt: float) -> float:
    """Nu on the whole gap from speed and eddy viscosity (over the water's own) between wall and centre, in wall units. Integrates the heat equation directly (Lyon 1951)."""
    y, u, e = (np.asarray(a, float) for a in (y_plus, u_plus, eddy))
    carried = _cum(u, y)
    theta = _cum((1 - carried / carried[-1]) / (1 / pr + e / prt), y)
    return 2 * y[-1] * pr * carried[-1] / _cum(u * theta, y)[-1]


def hand_profiles(re_tau: float, kappa: float = 0.426, a: float = 25.4, n: int = 20001):
    """Eddy viscosity and speed of a turbulent channel from Cess's formula, with the constants usual for channels. No solver."""
    s = np.linspace(0, 1, n)
    y = (np.tanh(3 * (s - 1)) + np.tanh(3)) / np.tanh(3)  # fine at the wall
    yp, e = y * re_tau, 1 - y
    eddy = 0.5 * np.sqrt(1 + (kappa * re_tau / 3 * (1 - e**2) * (1 + 2 * e**2) * (1 - np.exp(-yp / a))) ** 2) - 0.5
    return yp, _cum(e / (1 + eddy), yp), eddy


def channel(re: float, pr: float) -> lp.PinCell:
    c = sst.cell(re)
    return lp.PinCell(**{**c.__dict__, "k_fluid": sst.CP * sst.MU / pr})


def _cells(path: Path) -> np.ndarray:
    """Cell values of a field written in ASCII: one column, or three for a vector."""
    text = path.read_text()
    body = text[text.index("nonuniform"):]
    body = body[body.index("(") + 1:body.index("\n)")]
    return np.array([[float(x) for x in ln.strip("() ").split()] for ln in body.strip().splitlines()])


def solve(name: str, prt: str, mesh: float, folder: str = "channel_heat", change=None, n_iter: int | None = None) -> dict:
    """change(case, name): edits the case files before the solve, for a later round under a folder of its own. n_iter: instead of N_ITER."""
    re, pr, re_tau, _, _ = CASES[name]
    case = RUNS / folder / f"{name}_prt{prt}_mesh{mesh:g}"
    shutil.rmtree(case, ignore_errors=True)
    n_iter = n_iter or N_ITER.get(mesh, 8000)
    c, m = channel(re, pr), sst_mesh(case, re, mesh, re_tau)
    setup = lp.write_pin_case(case, c, m, "p0", n_iter, turbulence="kOmegaSST")
    if PRT[prt]:
        t = case / "constant/fluid/turbulenceProperties"
        t.write_text(t.read_text().replace("printCoeffs on;", f"printCoeffs on; kOmegaSSTCoeffs {{ Prt {PRT[prt]}; }}"))
    sst.wall_for_symmetry(case)
    if change:
        change(case, name)
    (case / "Allrun").write_text(lp.allrun(["fluid"], 1) + "postProcess -region fluid -func writeCellCentres -latestTime > log.centres 2>&1\n")
    lp.run_docker(case)
    return read(case, c, m, setup, n_iter)


def sst_mesh(case: Path, re: float, mesh: float, re_tau: float) -> dict:
    """gmsh works in one thread and one process only, so the meshes are written one after the other."""
    import multiprocessing
    with multiprocessing.get_context("spawn").Pool(1) as pool:
        return pool.apply(sst.write_mesh, (case / "mesh.msh", re, mesh, re_tau))


def read(case: Path, c: lp.PinCell, m: dict, setup: dict, n_iter: int) -> dict:
    text = (case / "log.solver").read_text()
    log, q, h = parse_solver_log(text), setup["q_wall_w_m2"], sst.HALF_M
    if not log["ended"]:
        raise RuntimeError(f"{case}: the solver did not finish")
    wall = [r[1] for r in parse_dat(case / "postProcessing/fluid/wallT/0/surfaceFieldValue.dat")]
    k = min(len(wall), len(log["bulk_t"]))
    nu = [q / (w - b) * 2 * h / c.k_fluid for w, b in zip(wall[-k:], log["bulk_t"][-k:])]
    g = log["dpdx_pa_per_m"]
    y_plus = [r.split() for r in (case / "postProcessing/fluid/yPlus/0/yPlus.dat").read_text().splitlines() if not r.startswith("#")][-1]
    flat = lambda v: max(abs(x / v[-1] - 1) for x in v[-n_iter // 10:])  # noqa: E731
    u_tau = math.sqrt(g[-1] * h / sst.RHO)
    end = case / str(n_iter) / "fluid"
    y = _cells(end / "Cy").ravel()
    order = np.argsort(y)[::3]  # three equal cells along the channel
    unit = u_tau * sst.RHO / sst.MU
    yp = np.concatenate([[0], y[order] * unit, [h * unit]])
    u, e = _cells(end / "U")[order, 0] / u_tau, _cells(end / "nut").ravel()[order] * sst.RHO / sst.MU
    used = regex.search(r"^\s*Prt\s+([\d.]+);", text, regex.M)
    prt = float(used[1]) if used else 1.0
    return {"nu": nu[-1], "re_tau": u_tau * h * sst.RHO / sst.MU, "flat": {"nu": flat(nu), "friction": flat(g)}, "n_across": m["n_cells"] // 3, "y_plus_max": float(y_plus[3]),
            "prt_in_log": float(used[1]) if used else None, "nu_second_method": nusselt_from_profiles(yp, np.concatenate([[0], u, [u[-1]]]), np.concatenate([[0], e, [e[-1]]]), c.cp * c.mu / c.k_fluid, prt),
            "heat_balance_error": abs(_wall_integral(case / "postProcessing/fluid/heatFluid/0/wallHeatFlux.dat", "pins") / setup["q_cell_w"] - 1),
            "eddy_ratio_mean": float((case / "postProcessing/fluid/nutMean/0/volFieldValue.dat").read_text().split()[-1]) * sst.RHO / sst.MU,
            "residual": max(v[-1] for f, v in residual_histories(case, ("fluid",)).items() if f.startswith(("Ux", "h_", "k_", "omega"))),
            "mesh_ok": parse_check_mesh((case / "log.checkMesh.fluid").read_text())["mesh_ok"]}


def judge_one(rows: list[dict], known: float, limit: float | None, turbulent: bool) -> dict:
    """One case at one turbulent Prandtl number, meshes from coarse to fine. The checks say whether the number counts, the error whether the setup is right."""
    last = rows[-3:]
    n = [r["n_across"] for r in last]
    finite = all(math.isfinite(r[q]) for r in last for q in ("nu", "re_tau"))
    mesh = {q: convergence([r[q] ** p if finite else 1.0 for r in last], (n[1] / n[0], n[2] / n[1])) for q, p in (("nu", 1), ("re_tau", 2))}
    checks = {"settled": all(r["residual"] < RESIDUAL and max(r["flat"].values()) < FLAT for r in last), "balance": all(r["heat_balance_error"] < BALANCE for r in last),
              "mesh order": all(c["ok"] is True for c in mesh.values()), "last mesh step": all(abs(c["steps"][1]) <= STEP for c in mesh.values()),
              "y+": all(r["y_plus_max"] < 1 for r in last), "checkMesh": all(r["mesh_ok"] for r in last),
              "second method": abs(last[-1]["nu_second_method"] / last[-1]["nu"] - 1) < METHODS, "model at work": not turbulent or last[-1]["eddy_ratio_mean"] > EDDY_ON}
    errors = [r["nu"] / known - 1 for r in rows]
    counts = all(checks.values())
    return {"errors": errors, "checks": checks, "order": mesh["nu"]["order"], "band": mesh["nu"]["band"], "friction_order": mesh["re_tau"]["order"],
            "verdict": "no verdict" if not counts else "reported only" if limit is None else "pass" if abs(errors[-1]) <= limit else "fail"}


def judge(saved: dict) -> dict:
    out = {"cases": {name: {p: judge_one([saved[name][p][f"{m:g}"] for m in MESHES], known, limit, name != "laminar_pr7") for p in PRT}
                     for name, (_, _, _, known, limit) in CASES.items()}}
    for p in PRT:
        v = [out["cases"][n][p]["verdict"] for n in CASES if CASES[n][4] is not None]
        out[p] = "no verdict" if "no verdict" in v else "fail" if "fail" in v else "pass"
    return out


def run(out: Path, cases, meshes, solve_one) -> bool:
    """Solve and save, four at a time. True if the saved file now holds every case."""
    saved = json.loads(out.read_text()) if out.exists() else {}
    jobs = [(n, p, m) for m in meshes for n in cases for p in PRT]
    with ThreadPoolExecutor(4) as pool:
        for (n, p, m), row in zip(jobs, pool.map(lambda j: solve_one(*j), jobs)):
            saved.setdefault(n, {}).setdefault(p, {})[f"{m:g}"] = row
            out.write_text(json.dumps(saved, indent=1) + "\n")
            print(n, p, m, f"Nu {row['nu']:.3f}", flush=True)
    return all(f"{m:g}" in saved.get(n, {}).get(p, {}) for n in CASES for p in PRT for m in MESHES)


def report(saved: dict) -> None:
    v = judge(saved)
    for name, by in v["cases"].items():
        for p, c in by.items():
            band = "none" if c["band"] is None else f"{100 * c['band']:.2f}%"
            print(f"{name}, turbulent Prandtl number {p}: Nu off by {', '.join(f'{100 * e:+.2f}' for e in c['errors'])}% from the coarsest mesh to the finest, order {c['order'] or 0:.2f}, band {band}, "
                  f"{c['verdict']}" + ("" if all(c["checks"].values()) else f" (missed: {', '.join(k for k, ok in c['checks'].items() if not ok)})"))
    for p in PRT:
        print(f"Turbulent Prandtl number {p}: {v[p]}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", action="store_true", help="solve again (Docker)")
    ap.add_argument("--hand", action="store_true", help="the hand calculation only")
    ap.add_argument("--mesh", type=float, nargs="+", default=MESHES, help="with --run: which meshes")
    ap.add_argument("--case", nargs="+", choices=CASES, default=list(CASES), help="with --run: which cases")
    a = ap.parse_args()
    if a.hand:
        for name, (_, pr, re_tau, known, _) in CASES.items():
            if name != "laminar_pr7":
                p = hand_profiles(re_tau)
                print(f"{name}: published {known:.1f}, by hand {nusselt_from_profiles(*p, pr, 1.0):.1f} at a turbulent Prandtl number of 1.0 and {nusselt_from_profiles(*p, pr, 0.85):.1f} at 0.85")
        return 0
    if a.run and not run(OUT, a.case, a.mesh, solve):
        return 0  # a pilot: nothing to judge yet
    report(json.loads(OUT.read_text()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
