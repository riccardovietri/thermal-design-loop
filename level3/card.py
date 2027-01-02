"""One card per 3D study: what is known about the mesh, the flow and the solve, each line pass, fail or unknown. The practice behind it is docs/CFD.md.

    uv run python -m level3.card            # the picked straight fins and the slim pins, from the saved results (seconds, no solver)
    uv run python -m level3.card --before   # the pin meshes before anything is solved: cells near the walls and the y+ to expect

A card never changes a verdict. Those rules are set before each run, in investigations/. "unknown" means that nobody checked, and it is not a pass.
"""
import argparse
import json
import math

from . import pins as lp
from .straight import GATES, richardson

FORMAL_ORDER, ORDER_RANGE = 2.0, (0.5, 2.1)  # Weinmeister (2024): 0.5 up to the formal order, 5% over it allowed
SAFETY = 1.25  # Roache, for three or more meshes
RE_PINS_LAMINAR, RE_DUCT_LAMINAR = 200, 2300  # above the first, pins also need a turbulence model and a run in time (Riccardo, 2026-12-31). A project rule, not a published limit
EDDY_ON = 0.1  # mean eddy viscosity over the water's own. Below this the turbulence model has all but switched itself off
Y_PLUS = 1.0
CELLS_ACROSS, WALL_JUMP = 10, 2  # at least so many cells across a slot, first cells of different walls at most this far apart. Our own choices
U_SLIM_PINS = 0.6  # K/kW at the highest flow, Pinkus et al. (2026), a standard deviation (appendix C)


def line(check: str, ok: bool | None, value: str) -> dict:
    return {"check": check, "status": "unknown" if ok is None else "pass" if ok else "fail", "value": value}


def _order(ratio: float, coarse: float, fine: float) -> float:
    """Order p at which an error c h^p gives this ratio of the first step to the second, for two refinements that may differ (Celik et al. 2008)."""
    step = lambda p: fine**p * (coarse**p - 1) / (fine**p - 1) if p else math.log(coarse) / math.log(fine)  # noqa: E731
    if ratio <= step(0):
        return 0.0
    lo, hi = 0.0, 20.0
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if step(mid) < ratio else (lo, mid)
    return lo


def convergence(values: list[float], refinement: float | tuple[float, float] = 2.0) -> dict:
    """Coarse, middle and fine value of one quantity. The order says how fast the change shrinks, the band (GCI) how far the fine value may still be off, as a fraction.
    refinement: one factor, or two if the step to the middle mesh and the step to the fine one differ.
    No band without a usable order: if the last step is as large as the one before, nothing says where the value ends."""
    first, last = values[1] - values[0], values[2] - values[1]
    out = {"steps": [first / values[2], last / values[2]], "order": None, "band": None, "ok": False}
    if first * last <= 0:
        return {**out, "ok": None if last == 0 else False}  # no change left, or it swings
    if isinstance(refinement, tuple):
        order, refinement = _order(first / last, *refinement), refinement[1]
    else:
        order = richardson(values)["order"] * math.log(2) / math.log(refinement) if first != last else 0.0
    lo, hi = ORDER_RANGE
    if order < lo:
        return {**out, "order": order}
    band = SAFETY * abs(last / values[2]) / (refinement ** min(order, FORMAL_ORDER) - 1)
    return {**out, "order": order, "band": band, "ok": True if order <= hi else None}


def against_measurement(solved: float, measured: float, u_measured: float, u_mesh: float | None, u_inputs: float | None) -> dict:
    """ASME V&V 20: the error E beside the standard uncertainty of the comparison. An error inside it cannot be put down to the model. Without a mesh band or an input
    uncertainty the sum is a lower bound."""
    known = [u for u in (u_measured, u_mesh, u_inputs) if u is not None]
    return {"error": solved - measured, "u": math.hypot(*known), "lower_bound": len(known) < 3}


def order_line(name: str, values: list[float] | None) -> dict:
    if not values or len(values) < 3:
        return line(f"mesh, {name}", None, "needs three meshes")
    c = convergence(values)
    steps = " then ".join(f"{100 * s:+.2f}%" for s in c["steps"])
    return line(f"mesh, {name}", c["ok"], f"changes by {steps}" + (f", order {c['order']:.1f}" if c["order"] is not None else ", swings")
                + (f", within {100 * c['band']:.2f}%" if c["band"] is not None else ", no error band"))


def solve_lines(rows: list[dict], limits: dict) -> list[dict]:
    """The checks inside one solve, worst of `rows`. A number that is missing is unknown, one that is not finite fails."""
    def worst(name, get, limit):
        try:
            v = [abs(x) for r in rows for x in get(r)]
        except KeyError:
            return line(name, None, "not saved")
        bad = not all(map(math.isfinite, v))
        return line(name, not bad and max(v) < limit, "not finite" if bad else f"{max(v):.1e} (limit {limit:g})")

    quality = [q for r in rows for q in r.get("mesh_quality", {}).values()]
    return [worst("settled, residuals", lambda r: [r["max_final_residual_used"]] if "max_final_residual_used" in r else
                  [x for k, x in r["final_residuals"].items() if k != "p_rgh"], limits["residual"]),
            worst("settled, answer flat", lambda r: r["flat_last_10pct"].values(), limits["flat"]),
            worst("heat balance", lambda r: [r["energy_balance_error"]], limits["energy"]),
            line("cell shapes (checkMesh)", all(q["mesh_ok"] for q in quality) if quality else None, f"{len(quality)} regions" if quality else "not saved")]


def pin_flow_line(re: float, turbulence: str | None, eddy_ratio: float | None, in_time: bool) -> dict:
    """Has the model been given a chance to be turbulent or to move, and did it take it?"""
    name, at = "flow model", f"Reynolds number {re:.0f}"
    if re <= RE_PINS_LAMINAR:
        return line(name, True, at + ", laminar")
    if turbulence and eddy_ratio is None:
        return line(name, None, f"{at}, {turbulence}, eddy viscosity not saved")
    if turbulence and eddy_ratio < EDDY_ON:
        return line(name, None if in_time else False, f"{at}, {turbulence} switched itself off (eddy viscosity {eddy_ratio:.0%} of the water's)")
    missing = [w for w, there in (("a turbulence model", turbulence), ("a run in time", in_time)) if not there]
    return line(name, not missing, at + (", needs " + " and ".join(missing) if missing else f", {turbulence}, also in time"))


def pin_mesh(cell: lp.PinCell, factor: float, dpdx_pa_per_m: float) -> dict:
    """What a pin mesh looks like before it is solved. The pressure gradient comes from a hand estimate or a coarser mesh. It gives the mean wall friction and with it
    the y+ of the first cell at the pin walls and at the floor (Pinkus slim pins, half-size mesh: 1.2 to 1.6 and 5.8 to 7.8 against 1.3 to 1.8 mean and 5.5 to 7.1 largest once solved)."""
    params = cell.params_mm
    wall, core, _ = lp.plan_sizes(params, factor)
    plan = lp.plan_mesh_stats(params, wall, core)
    h, area, perimeter = params["h_fin"], plan["fluid_area_mm2"], plan["pin_perimeter_mm"]
    floor = lp.layer_heights(round(lp.Z_CELLS["n_fluid_z"] * factor), lp.GRADING["fluid_z"], symmetric=True)[0] * h
    wet = perimeter * h + 2 * area
    u_friction = math.sqrt(dpdx_pa_per_m * area * h / wet * 1e-3 / cell.rho)
    y_plus = {k: cell.rho * u_friction * mm / 2 * 1e-3 / cell.mu for k, mm in (("pins", wall), ("floor", floor))}
    d_h = 4 * area * h / wet * 1e-3
    pr = cell.cp * cell.mu / cell.k_fluid
    entry = 0.05 * cell.rho * cell.ubar(area * 1e-6) * d_h / cell.mu * pr * d_h
    return {"wall_mm": wall, "floor_mm": floor, "cells_across_slot": 2 * params["gap"] / (wall + core), "y_plus": y_plus, "entry_m": entry}


def before_lines(cell: lp.PinCell, m: dict) -> list[dict]:
    jump = max(m["wall_mm"], m["floor_mm"]) / min(m["wall_mm"], m["floor_mm"])
    return [line("cells across a slot", m["cells_across_slot"] >= CELLS_ACROSS, f"about {m['cells_across_slot']:.0f} (at least {CELLS_ACROSS})"),
            *(line(f"first cell at the {k}", v < Y_PLUS, f"y+ about {v:.1f} (limit {Y_PLUS:g})") for k, v in m["y_plus"].items()),
            line("same first cell at every wall", jump <= WALL_JUMP, f"{1e3 * m['wall_mm']:.0f} µm at the pins, {1e3 * m['floor_mm']:.0f} µm at the floor"),
            line("one repeating pin is enough", m["entry_m"] < cell.flow_length_m / 2, f"by hand the water needs {1e3 * m['entry_m']:.0f} mm to settle, the sensor is at {500 * cell.flow_length_m:.0f} mm")]


STALE = "solved with other inputs than the ones in use now, so nothing was checked. Solve again"


def straight_card() -> list[dict]:
    from validation import level3_plate as p
    data, (cell, ref) = json.loads(p.OUT.read_text()), p.cell_and_reference()
    if p.stale(data, cell, ref):
        return [line("saved result", False, STALE)]
    levels = data["levels"]
    rows = [levels[k] for k in sorted(levels)]
    return [line("flow model", cell.reynolds < RE_DUCT_LAMINAR, f"Reynolds number {cell.reynolds:.0f}, laminar"), *solve_lines(rows, GATES),
            order_line("resistance", [r["r_th_k_per_w"] for r in rows]), order_line("pressure drop", [r["dp_pa"] for r in rows])]


def pin_card() -> list[dict]:
    from validation import level3_diamond_pins as p
    flow = max(p.MEASURED)
    saved, q = json.loads(p.OUT.read_text()), f"{flow:g}"
    finer = json.loads(p.FINER_OUT.read_text())
    if p.changed(saved) or finer.get("solved_with") != p.finer_inputs():
        return [line("saved result", False, STALE)]
    rows = [saved["0.5"][q], saved["1"][q], finer]
    r = [x["r_th_k_per_w"] for x in rows]
    c = convergence(r)
    v = against_measurement(1e3 * (r[-1] + p.INTERFACE), p.MEASURED[flow], U_SLIM_PINS, None if c["band"] is None else 1e3 * r[-1] * c["band"] / 2, None)
    return [pin_flow_line(rows[-1]["re_d_max"], None, None, False), *before_lines(p.cell(flow), pin_mesh(p.cell(flow), p.FINER, rows[-1]["dpdx_pa_per_m"])),
            *solve_lines(rows, p.LIMITS), order_line("resistance", r), order_line("pressure drop", [x["dpdx_pa_per_m"] for x in rows]),
            line("against the measurement", None, f"off by {v['error']:+.2f} K/kW, uncertainty of the comparison {'at least ' if v['lower_bound'] else ''}{v['u']:.2f}")]


def show(title: str, lines: list[dict]) -> str:
    n = {s: sum(x["status"] == s for x in lines) for s in ("pass", "fail", "unknown")}
    return "\n".join([f"\n{title}: {n['pass']} pass, {n['fail']} fail, {n['unknown']} unknown", *(f"  {x['status']:8s}{x['check']}: {x['value']}" for x in lines)])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--before", action="store_true", help="only what can be known before a solve, for the slim pins at each mesh")
    if ap.parse_args().before:
        from validation import level3_diamond_pins as p
        cell = p.cell(max(p.MEASURED))
        dpdx = json.loads(p.OUT.read_text())["0.5"][f"{max(p.MEASURED):g}"]["dpdx_pa_per_m"]  # the coarsest mesh stands in for a hand estimate
        for mesh in (*p.MESHES, p.FINER):
            print(show(f"Slim pins, mesh {mesh:g}", before_lines(cell, pin_mesh(cell, mesh, dpdx))))
        return 0
    print(show("Picked straight fins, 1 kW plate", straight_card()))
    print(show("Slim copper pins, highest flow", pin_card()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
