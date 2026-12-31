"""Slim copper diamond pins in 3D (OpenFOAM) against the published measurement of the same plate, at three measured flows.

    uv run python validation/level3_diamond_pins.py          # judge the saved result (seconds, no solver)
    uv run python validation/level3_diamond_pins.py --run    # solve again on two meshes (Docker, about 45 min on 4 cores)

Plate: Pinkus et al. (2026), Int. J. Heat Mass Transfer 256, 128080, sample 9. The rules were fixed before the run: within 10% of the measured resistance at the
lowest and the highest flow, solver gates as below, no verdict if the steady solver does not settle. Nothing is fitted.
It passed on the first two meshes and fails on the finer one (investigation 003).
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
from tools.fluids import fluid_props  # noqa: E402
from tools.types import Fluid, Requirements  # noqa: E402

OUT = Path(__file__).with_suffix(".json")
PINS = {"x": 1.0, "y": 4.0, "gap": 0.5, "h_fin": 4.0}
MEASURED = {0.962: 16.06, 2.446: 9.51, 3.847: 7.60}  # L/min: K/kW, centre of the heater to inlet, read off figure 12A
SIDE_M, BASE_M, HEAT_W, INLET_C, COPPER, INTERFACE = 0.075, 0.002, 1000.0, 26.0, 380.0, 1.2e-3
LIMITS = {"error": 0.10, "residual": 1e-8, "flat": 1e-3, "energy": 0.01, "mesh": 0.03}
MESHES, N_ITER = (0.5, 1), {0.5: (2000, 1000), 1: (2500, 1000)}  # iterations to settle, then with the full correction (level3.pins.allrun)
# Investigation 003: the highest flow once more on a mesh twice as fine. Its own file, because the first verdict was declared on the two meshes above.
FINER, FINER_ITER, FINER_CORES, FINER_OUT = 2, (5000, 1500), 4, OUT.with_name("level3_diamond_pins_finer.json")
KEEP = ("r_th_k_per_w", "dpdx_pa_per_m", "n_cells", "iterations", "seconds", "max_final_residual_used", "flat_last_10pct", "energy_balance_error", "re_d_max")


def water(flow_lpm: float) -> Fluid:
    """At the mean of inlet and outlet."""
    f = fluid_props("water", INLET_C)
    for _ in range(4):
        f = fluid_props("water", INLET_C + HEAT_W / (2 * f.rho * f.cp * flow_lpm / 60e3))
    return f


def cell(flow_lpm: float) -> lp.PinCell:
    req = Requirements(HEAT_W, SIDE_M, SIDE_M, BASE_M, COPPER, INLET_C, 1e6, "water")
    return lp.pin_cell(PINS, req, water(flow_lpm), flow_lpm)


def write(flow_lpm: float, mesh: float) -> Path:
    case = RUNS / lp.design_id(PINS) / f"q{flow_lpm:g}_mesh{mesh:g}"
    return prepare(PINS, "conjugate", mesh, N_ITER[mesh][0], case=case, cell=cell(flow_lpm), finish=N_ITER[mesh][1])


def solved_with(flow_lpm: float, mesh: float) -> dict:
    """What one saved solve depends on. Water is rounded so that a new version of its property tables does not count as a change."""
    f = water(flow_lpm)
    return {"pins_mm": PINS, "side_m": SIDE_M, "base_m": BASE_M, "copper_w_mk": COPPER, "heat_w": HEAT_W, "inlet_c": INLET_C, "flow_lpm": flow_lpm,
            "water": {k: float(f"{getattr(f, k):.4g}") for k in ("rho", "cp", "mu", "k")}, "mesh": mesh, "iterations": list(N_ITER[mesh])}


def changed(saved: dict) -> list[str]:
    """The saved meshes that were solved with other inputs than the ones above, or without a record of them."""
    return [f"{m:g}" for m in MESHES if f"{m:g}" in saved
            and any(saved[f"{m:g}"].get(f"{f:g}", {}).get("solved_with") != solved_with(f, m) for f in MEASURED)]


def gates(rows: list[dict]) -> dict:
    """How far from settled the worst of these solves is. A number that is not finite counts as infinitely far, because max() would drop it."""
    def worst(values):
        values = [abs(v) for v in values]
        return max(values) if all(map(math.isfinite, values)) else math.inf
    return {"residual": worst(r["max_final_residual_used"] for r in rows), "flat": worst(v for r in rows for v in r["flat_last_10pct"].values()),
            "energy": worst(r["energy_balance_error"] for r in rows)}


def settled(g: dict) -> bool:
    return all(x < LIMITS[k] for k, x in g.items())


def judge(saved: dict) -> dict:
    """The declared tests on the saved numbers. The interface is added here; the solver knows only the plate.
    The rule judges the lowest and the highest flow. Flows outside the limit anywhere, and the fall in resistance with flow, are reported beside it.
    Results solved with other inputs get no verdict."""
    q = [f"{f:g}" for f in MEASURED]
    r, coarse = ({f: saved[mesh][f]["r_th_k_per_w"] + INTERFACE for f in q} for mesh in ("1", "0.5"))
    err = {f: r[f] / (1e-3 * m) - 1 for f, m in zip(q, MEASURED.values())}
    g = {**gates([saved[mesh][f] for mesh in ("1", "0.5") for f in q]), "mesh": abs(coarse[q[-1]] / r[q[-1]] - 1)}
    ok = not changed(saved) and settled(g) and all(math.isfinite(x) for x in (*r.values(), *coarse.values()))
    ends = all(abs(err[f]) <= LIMITS["error"] for f in (q[0], q[-1]))
    m = list(MEASURED.values())
    return {"r_k_per_w": r, "error": err, "gates": g, "outside": [f for f in q if not abs(err[f]) <= LIMITS["error"]],
            "fall": {"measured": 1 - m[-1] / m[0], "solved": 1 - r[q[-1]] / r[q[0]]}, "verdict": ("pass" if ends else "fail") if ok else "no verdict"}


def finer_inputs() -> dict:
    return {**solved_with(max(MEASURED), 1), "mesh": FINER, "iterations": list(FINER_ITER)}


def latest(saved: dict) -> dict:
    """The verdict that counts: the one of `judge`, with the highest flow taken from the finer mesh once that is solved (investigation 003).
    A finer solve that misses a solver check leaves no verdict, whatever the first one was, and its number is not shown."""
    v, flow = judge(saved), f"{max(MEASURED):g}"
    row = json.loads(FINER_OUT.read_text()) if FINER_OUT.exists() else {}
    if v["verdict"] == "no verdict" or row.get("solved_with") != finer_inputs():
        return v
    f = judge_finer(row, v["r_k_per_w"][flow], max(MEASURED.items())[1])
    if f["verdict"] == "no verdict":
        return {**v, "verdict": "no verdict"}
    r, err = {**v["r_k_per_w"], flow: f["r_k_per_w"]}, {**v["error"], flow: f["error"]}
    return {**v, "r_k_per_w": r, "error": err, "outside": [q for q in err if not abs(err[q]) <= LIMITS["error"]],
            "fall": {**v["fall"], "solved": 1 - r[flow] / r[f"{min(MEASURED):g}"]},
            "verdict": "pass" if all(abs(err[f"{q:g}"]) <= LIMITS["error"] for q in (min(MEASURED), max(MEASURED))) else "fail"}


def finer(solve: bool) -> int:
    """Within 3% of the full mesh, interface left out, and within 10% of the measurement, with the usual gates, and the first verdict stands."""
    flow, inputs = max(MEASURED), finer_inputs()
    base = json.loads(OUT.read_text())
    if "1" not in base or "1" in changed(base):
        print("The full mesh was solved with other inputs than the ones above. Solve it first with --run.")
        return 1
    row = json.loads(FINER_OUT.read_text()) if FINER_OUT.exists() else {}
    if solve and row.get("solved_with") != inputs:
        case = prepare(PINS, "conjugate", FINER, FINER_ITER[0], n_procs=FINER_CORES, case=RUNS / lp.design_id(PINS) / f"q{flow:g}_mesh{FINER}",
                       cell=cell(flow), finish=FINER_ITER[1])
        r = run(case, FINER_CORES)
        row = {**{k: r[k] for k in KEEP}, "solved_with": inputs}
        FINER_OUT.write_text(json.dumps(row, indent=1) + "\n")
    if row.get("solved_with") != inputs:
        print("the finer mesh is not solved")
        return 1
    full = base["1"][f"{flow:g}"]["r_th_k_per_w"] + INTERFACE
    v = judge_finer(row, full, MEASURED[flow])
    print(f"{flow:g} L/min: measured {MEASURED[flow]:.2f}, full mesh {1e3 * full:.2f}, twice as fine {1e3 * v['r_k_per_w']:.2f} K/kW ({100 * v['error']:+.1f}%)")
    print("; ".join(f"{k} {x:.2g} (limit {LIMITS[k]:g})" for k, x in v["gates"].items()))
    print(f"On the finer mesh: {v['verdict']}")
    return 0


def judge_finer(row: dict, full: float, measured: float) -> dict:
    r = row["r_th_k_per_w"] + INTERFACE
    g, error = {**gates([row]), "mesh": abs((full - INTERFACE) / row["r_th_k_per_w"] - 1)}, r / (1e-3 * measured) - 1
    ok = settled(g) and math.isfinite(r)
    return {"r_k_per_w": r, "error": error, "gates": g, "verdict": ("pass" if abs(error) <= LIMITS["error"] else "fail") if ok else "no verdict"}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", action="store_true", help="solve again (Docker)")
    ap.add_argument("--mesh", type=float, nargs="+", default=MESHES, help="with --run: which meshes")
    ap.add_argument("--finer", action="store_true", help="the highest flow on a mesh twice as fine (with --run about 5 h on 4 cores)")
    a = ap.parse_args()
    if a.finer:
        return finer(a.run)
    if a.run:
        saved = json.loads(OUT.read_text()) if OUT.exists() else {}
        for mesh in changed(saved):
            del saved[mesh]
        for mesh in sorted(a.mesh):
            cases = [write(f, mesh) for f in MEASURED]  # gmsh works in the main thread only
            with ThreadPoolExecutor(len(MEASURED)) as pool:
                rows = list(pool.map(run, cases))
            saved[f"{mesh:g}"] = {f"{f:g}": {**{k: r[k] for k in KEEP}, "solved_with": solved_with(f, mesh)} for f, r in zip(MEASURED, rows)}
            OUT.write_text(json.dumps(saved, indent=1) + "\n")
    saved = json.loads(OUT.read_text())
    if set(saved) != {f"{m:g}" for m in MESHES}:
        print(f"meshes solved so far: {', '.join(sorted(saved))}")
        return 1
    if stale := changed(saved):
        print(f"The plate, water or solver settings changed after mesh {', '.join(stale)} was solved. Use --run.")
        return 1
    first, v = judge(saved), latest(saved)
    if v != first:
        print(f"On the first two meshes: {first['verdict']}. " + ("The mesh twice as fine misses a solver check (--finer shows them)." if v["verdict"] == "no verdict" else
              "Below, the highest flow is on the mesh twice as fine (--finer shows its checks)."))
    for (f, m), r, e in zip(MEASURED.items(), v["r_k_per_w"].values(), v["error"].values()):
        print(f"{f:g} L/min: measured {m:.2f}, 3D {1e3 * r:.2f} K/kW ({100 * e:+.1f}%)")
    print("; ".join(f"{k} {x:.2g} (limit {LIMITS[k]:g})" for k, x in v["gates"].items()))
    print("From the lowest to the highest flow the resistance falls {measured:.0%} measured, {solved:.0%} in 3D".format(**v["fall"]))
    print(f"Verdict on the lowest and the highest flow: {v['verdict']}. Flows outside the limit: {', '.join(v['outside']) or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
