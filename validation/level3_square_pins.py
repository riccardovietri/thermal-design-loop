"""Short square copper pins (Siu-Ho 2007) in 3D against a measurement with sensors in the copper (investigation 020).

    uv run python validation/level3_square_pins.py           # what is saved, and the verdict where there is one (seconds, no solver)
    uv run python validation/level3_square_pins.py --slice   # thin slice of water against finite elements (Docker, one core each)
    uv run python validation/level3_square_pins.py --time    # one short solve on the coarsest mesh, for the hours only. Its temperature is not an answer
    uv run python validation/level3_square_pins.py --run     # the full set (Docker, 4 cores). Riccardo decides when

Compared is the temperature at the foot of the pins minus that of the water, 16.6 mm from the inlet, at the three points of the rule. The water is taken at its temperature there.
"""
import argparse
import json
import math
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from level3 import card  # noqa: E402
from level3 import pins as lp  # noqa: E402
from level3.pins_study import RUNS, prepare, residual_histories, run  # noqa: E402
from tools.fluids import fluid_props  # noqa: E402
from tools.types import Fluid, Requirements  # noqa: E402
from validation import level3_diamond_pins as p  # noqa: E402

DATA = json.loads(Path(__file__).with_name("square_pins_data.json").read_text())
OUT = Path(__file__).with_suffix(".json")
PINS = {"side": 0.2, "s_t": 0.4, "s_l": 0.4, "h_fin": 0.67}
WIDTH_M, LENGTH_M, BASE_M, COPPER, INLET_C, MIDDLE_M = 0.010, 0.0338, 0.002, 385.0, 30.0, 0.0166  # the base is 2 mm here, because its own drop is taken off again
FLUXES = {420: 50.62, 264: 33.18, 183: 21.68}  # kg/m2s: W/cm2 of the saved point whose water is nearest to 45 C in the middle
SIZES = (1, 1.4, 2)
PLAN = {"wall": 0.005, "wall_growth": 1.15}  # mm at size 1
LAYERS = {s: {"n_fluid_z": round(30 * s), "fluid_z": 8.0, "n_base": round(10 * s), "base_z": 0.05} for s in SIZES}
CORES, SHORT_ITER, SLICE_ITER = 4, 600, 6000
N_ITER = {1: 3000, 1.4: 4500, 2: 7000}  # guesses, to be set from the timing run
SLICE_CELLS = (6, 9, 13)
LIMITS = {**p.LIMITS, "error": 0.15, "band": 0.03, "slice": 0.02}
ERRORS = {"sensor_k": 0.3, "reading_k": 0.4, "reading_w_cm2": 0.5, "flow": 0.04, "copper": 0.03, "sensor_depth_m": 2.505e-3}


def water(flow: int) -> Fluid:
    """At its temperature 16.6 mm from the inlet."""
    f = fluid_props("water", INLET_C)
    for _ in range(4):
        f = fluid_props("water", INLET_C + FLUXES[flow] * 1e4 * WIDTH_M * MIDDLE_M / (mass_flow(flow) * f.cp))
    return f


def mass_flow(flow: int) -> float:
    return flow * DATA["flow_area_mm2"] * 1e-6


def cell(flow: int) -> lp.PinCell:
    f = water(flow)
    req = Requirements(FLUXES[flow] * 1e4 * WIDTH_M * LENGTH_M, WIDTH_M, LENGTH_M, BASE_M, COPPER, INLET_C, 1e6, "water")
    return lp.pin_cell(PINS, req, f, mass_flow(flow) / f.rho * 60e3)


def layers(size: float) -> dict:
    return {**LAYERS[size], "plan": PLAN}


def point(flow: int) -> tuple[float, float, float, float]:
    """(W/cm2, C at the foot, K above the water, its uncertainty as a fraction)"""
    q, t = next(x for x in DATA["w_ave_inlet_30"][f"{flow}"] if x[0] == FLUXES[flow])
    rise = cell(flow).coolant_rise_k * MIDDLE_M / LENGTH_M
    above, e = t - INLET_C - rise, ERRORS
    u = math.hypot(e["sensor_k"], e["reading_k"], e["reading_w_cm2"] * (t - INLET_C) / q, e["flow"] * rise, e["copper"] * q * 1e4 * e["sensor_depth_m"] / COPPER)
    return q, t, above, u / above


def foot_minus_water(c: lp.PinCell, r_th: float) -> float:
    """From the bottom of the copper to the foot of the pins, as the thesis does it: one-dimensional conduction."""
    return r_th * c.heat_load_w - c.coolant_rise_k / 2 - c.heated_flux_w_m2 * c.base_m / c.k_solid


def inputs(flow: int, size: float) -> dict:
    f = water(flow)
    return {"pins_mm": PINS, "base_mm": [WIDTH_M * 1e3, LENGTH_M * 1e3], "copper_w_mk": COPPER, "flux_w_cm2": FLUXES[flow], "mass_velocity": flow,
            "water": {k: float(f"{getattr(f, k):.4g}") for k in ("rho", "cp", "mu", "k")}, "mesh": {"size": size, **layers(size)}, "iterations": N_ITER[size], "wall_term": True}


def solve(flow: int, size: float) -> dict:
    c = cell(flow)
    r = run(prepare(PINS, "conjugate", size, N_ITER[size], n_procs=CORES, case=RUNS / "square" / f"g{flow}_{size:g}", cell=c, layers=layers(size), wall_term=True), CORES)
    return {"foot_minus_water_k": foot_minus_water(c, r["r_th_k_per_w"]), **{k: r[k] for k in (*p.KEEP, "mesh_quality")}, "solved_with": inputs(flow, size)}


def judge(flow: int, rows: dict) -> dict:
    """The rule of 020 at one flow."""
    sizes = [rows[f"{s:g}"] for s in SIZES]
    n = [r["n_cells"] for r in sizes]
    c = {k: card.convergence([r[k] for r in sizes], ((n[1] / n[0]) ** (1 / 3), (n[2] / n[1]) ** (1 / 3))) for k in ("foot_minus_water_k", "dpdx_pa_per_m")}
    ok = p.settled(p.gates(sizes)) and all(v["ok"] and v["band"] is not None and v["band"] < LIMITS["band"] for v in c.values())
    _, _, measured, u = point(flow)
    error = sizes[-1]["foot_minus_water_k"] / measured - 1
    return {"error": error, "u_measured": u, "convergence": c, "verdict": "no answer" if not ok else "match" if abs(error) <= LIMITS["error"] else "miss"}


def slice_study() -> dict:
    """An even heat flux on the pin walls in a thin slice of water, highest flow. Finite elements know this shape as strips that are as long as they are wide."""
    from level2.planforms import offset_strip
    from level2.planview import run_design
    flow, f = max(FLUXES), water(max(FLUXES))
    req = Requirements(1000.0, WIDTH_M, LENGTH_M, BASE_M, COPPER, INLET_C, 1e6, "water")
    strips = offset_strip(PINS["side"], PINS["side"], PINS["s_t"], PINS["s_l"] - PINS["side"], PINS["h_fin"], strict=False)
    out = {"mass_velocity": flow, "finite_elements": {}, "rows": {}}
    for n in SLICE_CELLS:
        r = run_design(strips, req, f, mass_flow(flow) / f.rho * 60e3, cells=n)
        out["finite_elements"][f"{n}"] = {"dpdx_pa_per_m": r.dpdx_pa_per_m, "h_w_m2k": r.h_w_m2k, "energy_balance_error": r.energy_balance_error}
    cases = [prepare(PINS, "p0", s, SLICE_ITER, case=RUNS / "square" / f"slice_{s:g}", cell=cell(flow), layers=layers(s)) for s in SIZES]  # gmsh works in the main thread only
    with ThreadPoolExecutor(len(cases)) as pool:
        for s, r in zip(SIZES, pool.map(run, cases)):
            out["rows"][f"{s:g}"] = {k: r[k] for k in ("dpdx_pa_per_m", "h_w_m2k", "n_cells", "iterations", "seconds", "max_final_residual_used", "flat_last_10pct", "energy_balance_error", "mesh_quality")}
    return out


def slice_off(s: dict) -> dict:
    """size -> how far heat transfer and pressure gradient are from the finest finite elements."""
    best = s["finite_elements"][f"{SLICE_CELLS[-1]}"]
    return {size: {k: r[k] / best[k] - 1 for k in ("h_w_m2k", "dpdx_pa_per_m")} for size, r in s["rows"].items()}


def time_it() -> dict:
    flow = max(FLUXES)
    case = prepare(PINS, "conjugate", SIZES[0], SHORT_ITER, n_procs=CORES, case=RUNS / "square" / "timing", cell=cell(flow), layers=layers(SIZES[0]), wall_term=True)
    r = run(case, CORES)
    used = r["residuals_used"]
    history = [max(v) for v in zip(*(v for k, v in residual_histories(case).items() if k in used))]
    return {"mass_velocity": flow, "size": SIZES[0], "cores": CORES, "residuals": {f"{i}": history[i - 1] for i in range(100, len(history) + 1, 100)},
            **{k: r[k] for k in ("n_cells", "iterations", "seconds", "peak_memory_mb", "flat_last_10pct", "energy_balance_error", "mesh_quality")}}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("slice", "time", "run"):
        ap.add_argument(f"--{name}", action="store_true")
    a = ap.parse_args()
    saved = json.loads(OUT.read_text()) if OUT.exists() else {}

    def save(**new):
        saved.update(new)
        OUT.write_text(json.dumps(saved, indent=1) + "\n")

    if a.slice:
        save(slice=slice_study())
    good = False
    if "slice" in saved:
        s = saved["slice"]
        for n, r in s["finite_elements"].items():
            print(f"thin slice, finite elements {n:>2s}: {r['h_w_m2k']:.0f} W/m2K, {r['dpdx_pa_per_m']:.0f} Pa/m")
        for size, off in slice_off(s).items():
            r = s["rows"][size]
            print(f"thin slice, size {size:3s} {r['n_cells']:5d} cells: heat transfer {off['h_w_m2k']:+.2%}, pressure gradient {off['dpdx_pa_per_m']:+.2%}, "
                  f"residual {r['max_final_residual_used']:.1g}, flat to {max(r['flat_last_10pct'].values()):.1g}, {r['seconds']:.0f} s")
        good = all(abs(v) < LIMITS["slice"] for v in slice_off(s)["1"].values()) and p.settled(p.gates([s["rows"]["1"]]))
        print(f"thin slice on size 1, limit {LIMITS['slice']:.0%} and settled: {'pass' if good else 'FAIL'}")
    if (a.time or a.run) and not good:
        print("No 3D solve before the thin slice passes")
        return 1
    if a.time:
        save(timing=time_it())
    if "timing" in saved:
        t = saved["timing"]
        print(f"short solve, size {t['size']}: {t['n_cells']} cells, {t['iterations']} iterations in {t['seconds']:.0f} s, residuals " + ", ".join(f"{k}: {v:.1e}" for k, v in t["residuals"].items()))
    rows = saved.get("solves", {})
    for size in SIZES if a.run else ():
        for flow in FLUXES:
            here = rows.setdefault(f"{flow}", {})
            if here.get(f"{size:g}", {}).get("solved_with") != inputs(flow, size):
                here[f"{size:g}"] = solve(flow, size)
                save(solves=rows)
    for flow in FLUXES:
        q, t, above, u = point(flow)
        print(f"{flow} kg/m2s, {q} W/cm2: foot of the pins {t:.1f} C, {above:.2f} K above the water (+-{u:.1%})")
        here = {s: r for s, r in rows.get(f"{flow}", {}).items() if r["solved_with"] == inputs(flow, next(x for x in SIZES if f"{x:g}" == s))}
        for s, r in here.items():
            print(f"  size {s}: {r['foot_minus_water_k']:.3f} K, {r['dpdx_pa_per_m']:.0f} Pa/m, residual {r['max_final_residual_used']:.1g}")
        if len(here) == len(SIZES):
            v = judge(flow, here)
            print(f"  error {v['error']:+.1%}, limit {LIMITS['error']:.0%}: {v['verdict']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
