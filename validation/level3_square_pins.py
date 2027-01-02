"""Short square copper pins (Siu-Ho 2007) in 3D against a measurement with sensors in the copper (investigation 020).

    uv run python validation/level3_square_pins.py           # what is saved, and the verdict where there is one (seconds, no solver)
    uv run python validation/level3_square_pins.py --slice   # thin slice of water against finite elements (Docker, one core each)
    uv run python validation/level3_square_pins.py --tries  # the same slice on size 1 with one thing changed at a time in the plan mesh (Docker)
    uv run python validation/level3_square_pins.py --time    # one short solve on the coarsest mesh, for the hours only. Its temperature is not an answer
    uv run python validation/level3_square_pins.py --run     # the full set (Docker, 4 cores). Riccardo decides when
    uv run python validation/level3_square_pins.py --run --flow 420 --size 1.4    # one of the nine alone. Each writes a file of its own in validation/square_pins/, so that they can run on nine machines

Compared is the temperature at the foot of the pins minus that of the water, 16.6 mm from the inlet, at the three points of the rule. The water is taken at its temperature there.
"""
import argparse
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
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
SOLVES = Path(__file__).with_name("square_pins")  # one file for each of the nine
PINS = {"side": 0.2, "s_t": 0.4, "s_l": 0.4, "h_fin": 0.67}
WIDTH_M, LENGTH_M, BASE_M, COPPER, INLET_C, MIDDLE_M = 0.010, 0.0338, 0.002, 385.0, 30.0, 0.0166  # the base is 2 mm here, because its own drop is taken off again
FLUXES = {420: 50.62, 264: 33.18, 183: 21.68}  # kg/m2s: W/cm2 of the saved point whose water is nearest to 45 C in the middle
SIZES = (1, 1.4, 2)
PLAN = {"wall": 0.0025, "wall_growth": 1.15, "across": {"wall": 0.0025, "wall_growth": 1.1}}  # mm at size 1
FIRST_PLAN, EVEN = {"wall": 0.005, "wall_growth": 1.15}, {"wall": 0.005, "wall_growth": 1.0001}  # the mesh that missed the slice, and 20 equal cells instead of 10 graded ones
TRIES = {"as it was": FIRST_PLAN, **{f"20 cells {k}": {**FIRST_PLAN, k: EVEN} for k in ("across", "front", "behind", "along_pin")},
         "first cell 2.5 um": {"wall": 0.0025, "wall_growth": 1.3}, "growth 1.05": {"wall": 0.005, "wall_growth": 1.05}}
LAYERS = {s: {"n_fluid_z": round(40 * s), "fluid_z": 10.0, "n_base": round(10 * s), "base_z": 0.05} for s in SIZES}
CORES, SHORT_ITER, SLICE_ITER = 4, 600, 6000
N_ITER = {1: 3000, 1.4: 4500, 2: 7000}  # 1e-8 was reached after 1,800, 3,300 and 5,100 on the slice, and is expected after about 1,700 in 3D on size 1 (timing)
SLICE_CELLS = ((6, 0), (9, 0), (13, 0), (18, 0), (25, 0), (6, 9), (9, 9), (13, 9))  # cells, and how often the cells at the corners of the pins are halved. The last one is compared with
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


def layers(size: float, plan: dict = PLAN) -> dict:
    return {**LAYERS[size], "plan": plan}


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


def solve_file(flow: int, size: float) -> Path:
    return SOLVES / f"g{flow}_{size:g}.json"


def solved(flow: int, size: float) -> dict | None:
    """What is saved for one of the nine, unless it was solved with other inputs."""
    f = solve_file(flow, size)
    row = json.loads(f.read_text()) if f.exists() else {}
    return row if row.get("solved_with") == inputs(flow, size) else None


def judge(flow: int, rows: dict) -> dict:
    """The rule of 020 at one flow."""
    sizes = [rows[f"{s:g}"] for s in SIZES]
    n = [r["n_cells"] for r in sizes]
    c = {k: card.convergence([r[k] for r in sizes], ((n[1] / n[0]) ** (1 / 3), (n[2] / n[1]) ** (1 / 3))) for k in ("foot_minus_water_k", "dpdx_pa_per_m")}
    # An order above 2.1 is allowed since 2027-01-02 (rule of 020). card.convergence then works the band out at order 2. A value that swings or an order below 0.5 has no band.
    ok = p.settled(p.gates(sizes)) and all(v["band"] is not None and v["band"] < LIMITS["band"] for v in c.values())
    _, _, measured, u = point(flow)
    error = sizes[-1]["foot_minus_water_k"] / measured - 1
    return {"error": error, "u_measured": u, "convergence": c, "verdict": "no answer" if not ok else "match" if abs(error) <= LIMITS["error"] else "miss"}


def finite_elements(cells: int, halvings: int) -> dict:
    """The thin slice, highest flow. Finite elements know this shape as strips that are as long as they are wide. The pressure is not smooth at the sharp corners, so cells of even size
    settle very slowly there. halvings: how often the triangles around every corner are split, inside 20 um at first and half of that each time."""
    from dataclasses import replace

    import numpy as np

    from level2 import planview as pv
    from level2.planforms import mesh_planform, offset_strip
    f, flow = water(max(FLUXES)), max(FLUXES)
    req = Requirements(1000.0, WIDTH_M, LENGTH_M, BASE_M, COPPER, INLET_C, 1e6, "water")
    a, s_l, top = PINS["side"] / 2, PINS["s_l"], PINS["s_t"] / 2
    strips = offset_strip(PINS["side"], PINS["side"], PINS["s_t"], s_l - PINS["side"], PINS["h_fin"], strict=False)
    lpm = mass_flow(flow) / f.rho * 60e3
    pm = mesh_planform(strips, periodic=True, cells=cells)
    m, near = pm.mesh, 0.02
    for _ in range(halvings):
        x, y = m.p[:, m.t].mean(axis=1)
        m = m.refined(np.nonzero(np.min([np.hypot(x - c, y - a) for c in (a, s_l - a, s_l + a, 2 * s_l - a)], axis=0) < near)[0])
        near /= 2
    edge = m.boundary_facets()
    x, y = m.p[:, m.facets[:, edge]].mean(axis=1)
    at_in, at_out, sym = abs(x - pm.x_in) < 1e-6, abs(x - pm.x_out) < 1e-6, (abs(y) < 1e-6) | (abs(y - top) < 1e-6)
    wall = edge[~(at_in | at_out | sym)]
    pm = replace(pm, mesh=m, inlet=edge[at_in], outlet=edge[at_out], walls=wall, heated=wall, symmetry=edge[sym & ~at_in & ~at_out])
    re = pv.reynolds_b(req, f, lpm, PINS["h_fin"])
    u = pv.solve_flow_periodic(m, pv.continuation(re), pv._flow_bcs(pm), pm.inlet, pm.outlet, pm.x_out - pm.x_in, pm.flow_rate)
    t = pv.solve_energy_periodic(u, f.cp * f.mu / f.k, wall, pm.inlet, pm.outlet)
    dpdx, h = pv._dimensional(strips, req, f, lpm, u.pressure_gradient, pv.window_means(u, t, wall, pm.x_in, pm.x_out)["nusselt_b"])
    return {"dpdx_pa_per_m": dpdx, "h_w_m2k": h, "unknowns": int(u.basis_u.N + u.basis_p.N + 1 + t.basis.N), "energy_balance_error": t.energy_balance_error}


def thin_slices(cases: dict, n_iter: int) -> dict:
    """name -> (size, plan mesh) solved with an even heat flux on the pin walls, highest flow."""
    made = [prepare(PINS, "p0", s, n_iter, case=RUNS / "square" / f"slice_{name.replace(' ', '_')}", cell=cell(max(FLUXES)), layers=layers(s, plan)) for name, (s, plan) in cases.items()]
    with ThreadPoolExecutor(3) as pool:  # gmsh works in the main thread only, so the meshes come first
        return {name: {k: r[k] for k in ("dpdx_pa_per_m", "h_w_m2k", "n_cells", "iterations", "seconds", "max_final_residual_used", "flat_last_10pct", "energy_balance_error", "mesh_quality")}
                for name, r in zip(cases, pool.map(run, made))}


def slice_study() -> dict:
    with ProcessPoolExecutor(3) as pool:
        fe = dict(zip((f"{n}+{k}" for n, k in SLICE_CELLS), pool.map(finite_elements, *zip(*SLICE_CELLS))))
    return {"mass_velocity": max(FLUXES), "plan": PLAN, "finite_elements": fe, "rows": thin_slices({f"{s:g}": (s, PLAN) for s in SIZES}, SLICE_ITER)}


def slice_off(s: dict, rows: dict | None = None) -> dict:
    """name -> how far heat transfer and pressure gradient are from the finest finite elements."""
    best = s["finite_elements"]["{}+{}".format(*SLICE_CELLS[-1])]
    return {name: {k: r[k] / best[k] - 1 for k in ("h_w_m2k", "dpdx_pa_per_m")} for name, r in (rows or s["rows"]).items()}


def time_it() -> dict:
    flow = max(FLUXES)
    case = prepare(PINS, "conjugate", SIZES[0], SHORT_ITER, n_procs=CORES, case=RUNS / "square" / "timing", cell=cell(flow), layers=layers(SIZES[0]), wall_term=True)
    r = run(case, CORES)
    used = r["residuals_used"]
    history = [max(v) for v in zip(*(v for k, v in residual_histories(case).items() if k in used))]
    return {"mass_velocity": flow, "size": SIZES[0], "mesh": layers(SIZES[0]), "cores": CORES, "residuals": {f"{i}": history[i - 1] for i in range(100, len(history) + 1, 100)},
            **{k: r[k] for k in ("n_cells", "iterations", "seconds", "peak_memory_mb", "flat_last_10pct", "energy_balance_error", "mesh_quality")}}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("slice", "tries", "time", "run"):
        ap.add_argument(f"--{name}", action="store_true")
    ap.add_argument("--flow", type=int, choices=FLUXES, help="with --run: this mass velocity only")
    ap.add_argument("--size", type=float, choices=SIZES, help="with --run: this mesh size only")
    a = ap.parse_args(argv)
    saved = json.loads(OUT.read_text()) if OUT.exists() else {}

    def save(**new):
        saved.update(new)
        OUT.write_text(json.dumps(saved, indent=1) + "\n")

    if a.slice:
        save(slice=slice_study())
    if a.tries:
        save(tries=thin_slices({k: (1, plan) for k, plan in TRIES.items()}, 3000))
    good = False
    if saved.get("slice", {}).get("plan") == PLAN:
        s = saved["slice"]
        for n, r in s["finite_elements"].items():
            print(f"thin slice, finite elements {n:>4s}: {r['h_w_m2k']:.0f} W/m2K, {r['dpdx_pa_per_m']:.0f} Pa/m")
        for size, off in slice_off(s).items():
            r = s["rows"][size]
            print(f"thin slice, size {size:3s} {r['n_cells']:5d} cells: heat transfer {off['h_w_m2k']:+.2%}, pressure gradient {off['dpdx_pa_per_m']:+.2%}, "
                  f"residual {r['max_final_residual_used']:.1g}, flat to {max(r['flat_last_10pct'].values()):.1g}, {r['seconds']:.0f} s")
        for k, name in (("h_w_m2k", "heat transfer"), ("dpdx_pa_per_m", "pressure gradient")):
            n = [s["rows"][f"{x:g}"]["n_cells"] for x in SIZES]
            c = card.convergence([s["rows"][f"{x:g}"][k] for x in SIZES], ((n[1] / n[0]) ** 0.5, (n[2] / n[1]) ** 0.5))
            print(f"thin slice, {name}: steps {c['steps'][0]:+.2%} and {c['steps'][1]:+.2%}, order " + ("none" if c["order"] is None else f"{c['order']:.1f}") + ", band " + ("none" if c["band"] is None else f"{c['band']:.2%}"))
        for name, off in slice_off(s, saved.get("tries", {})).items() if "tries" in saved else ():
            print(f"tried on size 1, {name}: {saved['tries'][name]['n_cells']} cells, heat transfer {off['h_w_m2k']:+.2%}, pressure gradient {off['dpdx_pa_per_m']:+.2%}")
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
    for size in SIZES if a.run else ():
        for flow in FLUXES:
            if a.flow in (None, flow) and a.size in (None, size) and solved(flow, size) is None:
                row = solve(flow, size)
                SOLVES.mkdir(exist_ok=True)
                solve_file(flow, size).write_text(json.dumps(row, indent=1) + "\n")
    for flow in FLUXES:
        q, t, above, u = point(flow)
        print(f"{flow} kg/m2s, {q} W/cm2: foot of the pins {t:.1f} C, {above:.2f} K above the water (+-{u:.1%})")
        here = {f"{s:g}": r for s in SIZES if (r := solved(flow, s))}
        for s, r in here.items():
            print(f"  size {s}: {r['foot_minus_water_k']:.3f} K, {r['dpdx_pa_per_m']:.0f} Pa/m, residual {r['max_final_residual_used']:.1g}")
        if len(here) == len(SIZES):
            v = judge(flow, here)
            print(f"  error {v['error']:+.1%}, limit {LIMITS['error']:.0%}: {v['verdict']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
