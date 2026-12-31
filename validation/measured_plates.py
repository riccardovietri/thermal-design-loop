"""Nine published, measured cold plates against the models this project uses. Nothing is fitted.

    uv run python validation/measured_plates.py          # compare the saved predictions with the measurements, redraw the figure
    uv run python validation/measured_plates.py --run    # predict again first (about 6 min on 4 cores)

Measurements and geometry: `measured_plates_data.json` (Pinkus et al. 2026, eight plates; Radmard et al. 2023, one). Inputs and objections: docs/ASSUMPTIONS.md C1 to C8.
The rules were fixed before the first run. The main one: every measured point from 0.95 L/min up within 10%, plate by plate, solved at the measured flow. Then
the four layouts in the measured order, and the slim pins' lead over straight fins within 5 points. The pressure drop was compared too, but is not quoted: those
points have not been checked against the chart the way the temperatures have.
"""
import argparse
import hashlib
import json
import math
import sys
import tempfile
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from level2.planforms import pin_long_diamond  # noqa: E402
from level2.planview import network, run_design  # noqa: E402
from tools import plotstyle as ps  # noqa: E402
from tools.fluids import fluid_props  # noqa: E402
from tools.mesh import mesh  # noqa: E402
from tools.plate import effective_h, interface_resistance, plate_resistance  # noqa: E402
from tools.run_cfd import run_cfd  # noqa: E402
from tools.screen_1d import nu_combined_sqrt_a, nu_h1  # noqa: E402
from tools.types import Design, Fluid, Requirements  # noqa: E402

HERE = Path(__file__).parent
OUT, IMG = HERE / "measured_plates.json", HERE.parent / "docs/img"
FIGURES = {IMG / "straight_fins.png": {"straight, copper": "Copper", "straight, copper-tungsten": "Copper-tungsten"},
           IMG / "measured_plates.png": {"straight, copper": "Straight fins", "slim pins, copper": "Slim pins", "wide pins, copper": "Wide pins", "wide pins, wide slots, copper": "Wide pins, wide slots"}}
DATA = json.loads((HERE / "measured_plates_data.json").read_text())
CELLS = 6.0  # plan-view cells across half a slot
PINKUS, RADMARD = DATA["sources"]["pinkus"], DATA["sources"]["radmard"]


def _flows(plate: dict) -> list[float]:
    return [q for q, _ in plate["measured_lpm_mk_per_w"]]


def inputs() -> dict:
    """What a saved prediction depends on: geometry, conditions and flows, not the measured temperatures."""
    fixed = {"sources": DATA["sources"], "plates": [{k: v for k, v in p.items() if k in ("id", "kind", "k_w_mk", "geometry_mm")} for p in DATA["plates"]],
             "flows_lpm": [_flows(p) for p in DATA["plates"]]}
    return {"cells": CELLS, "data": hashlib.sha256(json.dumps(fixed, sort_keys=True).encode()).hexdigest()[:16]}


def water(flow_lpm: float) -> Fluid:
    """Water at the mean of inlet and outlet for the Pinkus plates."""
    t_in, q = PINKUS["inlet_c"], PINKUS["heat_w"]
    f = fluid_props("water", t_in)
    for _ in range(4):
        f = fluid_props("water", t_in + q / (2 * f.rho * f.cp * flow_lpm / 60e3))
    return f


def _req(k, width_m, length_m, base_m, t_in) -> Requirements:
    return Requirements(1000.0, width_m, length_m, base_m, k, t_in, 1e6, "water", r_th_threshold_k_per_w=1.0, r_th_objective_k_per_w=0.5)


def _fins(d: Design, rq: Requirements, f: Fluid):
    with tempfile.TemporaryDirectory() as run:
        return run_cfd(d, rq, f, mesh(d, rq.base_thickness_m, Path(run)).path, Path(run))


def _centre(h_eff: float, flow_lpm: float, k: float, base_m: float, f: Fluid) -> float:
    side = PINKUS["heater_mm"][0] * 1e-3
    p = plate_resistance(h_eff, f.rho * f.cp * flow_lpm / 60e3, side, side, base_m, k, side, side)
    return 1e3 * p.r_centre_k_per_w + PINKUS["interface_k_per_kw"]


def straight(plate: dict, flow_lpm: float) -> tuple[float, float]:
    """Level 1 cross-section CFD, then the 1D correction for flow that is still developing at the middle of the heater, where the sensor is.
    Returns the result with and without that correction: the pick on the 1 kW plate leaves it out."""
    g, k, f = plate["geometry_mm"], plate["k_w_mk"], water(flow_lpm)
    w, t, height, base = (g[x] * 1e-3 for x in ("gap", "fin", "height", "base"))
    side, length = PINKUS["heater_mm"][0] * 1e-3, PINKUS["straight_fin_length_mm"] * 1e-3
    c = _fins(Design(w, t, height, flow_lpm), _req(k, side, length, base, PINKUS["inlet_c"]), f)
    h = effective_h(c.r_th_k_per_w, side * length, base, k, f.rho * f.cp * flow_lpm / 60e3)
    dh, root_a, v = 2 * w * height / (w + height), math.sqrt(w * height), flow_lpm / 60e3 / (c.n_channels * w * height)
    pr, nu = f.cp * f.mu / f.k, nu_h1(w / height)
    developed = nu * root_a / dh
    factor = nu_combined_sqrt_a(w / height, side / 2 * f.mu / (f.rho * v * root_a**2) / pr, pr, nu_fd=developed) / developed

    def footprint_h(x):
        m = math.sqrt(2 * x * nu * f.k / dh / (k * t))
        return x * (w + 2 * math.tanh(m * height) / m) / (w + t)
    return _centre(h * footprint_h(factor) / footprint_h(1.0), flow_lpm, k, base, f), _centre(h, flow_lpm, k, base, f)


def pin_flow(geometry: dict, flow_lpm: float):
    """Level 2 plan-view solve; the conductivity of the pins enters later."""
    side, f = PINKUS["heater_mm"][0] * 1e-3, water(flow_lpm)
    rq = _req(380.0, side, side, geometry["base"] * 1e-3, PINKUS["inlet_c"])
    r = run_design(pin_long_diamond(geometry["x"], geometry["y"], geometry["gap"], h_fin=geometry["height"]), rq, f, flow_lpm, cells=CELLS)
    return r.dpdx_pa_per_m, r.h_w_m2k


def pins(plate: dict, flow_lpm: float, dpdx: float, h: float) -> float:
    g, side, f = plate["geometry_mm"], PINKUS["heater_mm"][0] * 1e-3, water(flow_lpm)
    pf = pin_long_diamond(g["x"], g["y"], g["gap"], h_fin=g["height"])
    net = network(pf, dpdx, h, _req(plate["k_w_mk"], side, side, g["base"] * 1e-3, PINKUS["inlet_c"]), f, flow_lpm)
    return _centre(1 / (net["r_conv"] * side * side), flow_lpm, plate["k_w_mk"], g["base"] * 1e-3, f)


def split(plate: dict, flow_lpm: float) -> float:
    """Water enters over the middle and leaves at both ends, so each half carries half the flow over half the length."""
    g, k = plate["geometry_mm"], plate["k_w_mk"]
    width, length = (x * 1e-3 for x in RADMARD["finned_mm"])
    heater, base, f = RADMARD["heater_mm"][0] * 1e-3, g["base"] * 1e-3, fluid_props("water", RADMARD["inlet_c"])
    c = _fins(Design(g["gap"] * 1e-3, g["fin"] * 1e-3, g["height"] * 1e-3, flow_lpm / 2), _req(k, width, length / 2, base, RADMARD["inlet_c"]), f)
    cap = f.rho * f.cp * flow_lpm / 60e3
    p = plate_resistance(effective_h(c.r_th_k_per_w, width * length / 2, base, k, cap / 2), cap, width, length, base, k, heater, heater, flow_path="split")
    return 1e3 * (p.r_centre_k_per_w + interface_resistance(RADMARD["interface_k_cm2_per_w"], heater, heater))


def _job(args):
    kind, what, flow = args
    return {"straight": straight, "split": split, "pins": pin_flow}[kind](what, flow)


def predict(workers: int | None = None) -> dict:
    """Every plate at its own measured flows. The straight fins also without the developing-flow correction."""
    jobs = [(p["kind"], p["geometry_mm"] if p["kind"] == "pins" else p, q) for p in DATA["plates"] for q in _flows(p)]
    with Pool(workers) as pool:
        done = pool.map(_job, jobs, chunksize=1)
    got = iter(done)
    out, developed = {}, {}
    for p in DATA["plates"]:
        rows = {q: next(got) for q in _flows(p)}
        if p["kind"] == "pins":
            rows = {q: pins(p, q, *v) for q, v in rows.items()}
        elif p["kind"] == "straight":
            developed[p["id"]] = {f"{q:g}": round(v[1], 4) for q, v in rows.items()}
            rows = {q: v[0] for q, v in rows.items()}
        out[p["id"]] = {f"{q:g}": round(v, 4) for q, v in rows.items()}
    return {"inputs": inputs(), "predicted_k_per_kw": out, "without_developing_flow_k_per_kw": developed}


def _at(curve: dict, q: float) -> float:
    """Straight line between neighbours, only for comparing plates at one flow: their measured flows differ by a few hundredths."""
    xs = sorted(curve)
    if not xs[0] <= q <= xs[-1]:
        raise ValueError(f"{q} L/min is outside the solved flows")
    a, b = next((a, b) for a, b in zip(xs, xs[1:]) if a <= q <= b)
    return curve[a] + (curve[b] - curve[a]) * (q - a) / (b - a)


def errors(curve: dict, measured: list) -> list[float]:
    """Prediction over measurement, minus one. Every measured flow has to be solved, not filled in."""
    return [curve[q] / r - 1 for q, r in measured]


def given(plate: dict, flow_lpm: float) -> float:
    """K/kW that is not the fins, for the evenly heated plates: interface, conduction through the base, half of the water's warming."""
    side, f = PINKUS["heater_mm"][0] * 1e-3, water(flow_lpm)
    return PINKUS["interface_k_per_kw"] + 1e3 * (plate["geometry_mm"]["base"] * 1e-3 / (plate["k_w_mk"] * side**2) + 1 / (2 * f.rho * f.cp * flow_lpm / 60e3))


def fins_error(plate: dict, curve: dict, measured: list) -> list[float]:
    """The error on the part that belongs to the fins, with the rest taken off both sides."""
    return [(curve[q] - given(plate, q)) / (r - given(plate, q)) - 1 for q, r in measured]


def wrong_pairs(measured: dict, predicted: dict, apart: float = 0.05) -> list[tuple]:
    """Pairs of layouts more than `apart` from each other in the measurement that the prediction puts the other way round."""
    names = list(measured)
    pairs = [(a, b) for i, a in enumerate(names) for b in names[i + 1:] if abs(measured[a] - measured[b]) > apart * max(measured[a], measured[b])]
    return [(a, b) for a, b in pairs if (measured[a] - measured[b]) * (predicted[a] - predicted[b]) <= 0]


def order(saved: dict, flows=(1.5, 2.5, 3.5)) -> list[dict]:
    """The second and third rules of the run: the four Pinkus layouts in the measured order, and the slim pins' lead over straight fins within 5 points."""
    out = []
    for metal in ("copper", "copper-tungsten"):
        plates = {p["id"]: p for p in DATA["plates"] if p["source"] == "pinkus" and p["id"].endswith(", " + metal)}
        for q in flows:
            m = {shape(p): _at(dict(p["measured_lpm_mk_per_w"]), q) for p in plates.values()}
            c = {shape(p): _at({float(f): r for f, r in saved["predicted_k_per_kw"][k].items()}, q) for k, p in plates.items()}
            lead_m, lead_c = (x["slim pins"] / x["straight"] - 1 for x in (m, c))
            out.append({"metal": metal, "flow_lpm": q, "plates": len(m), "wrong_pairs": wrong_pairs(m, c), "lead_measured": lead_m, "lead_predicted": lead_c})
    return out


def verdict(err: list[float], limit: float = DATA["limit"]) -> str:
    return "pass" if err and all(abs(e) <= limit + 1e-12 for e in err) else "fail"


def passing_interface(curve: dict, measured: list, stated: float, limit: float = DATA["limit"]) -> tuple[float, float] | None:
    """The interface values, K/kW, that would put every point inside the limit. The interface adds the same amount at every flow, so nothing is solved again."""
    low = stated + max((1 - limit) * r - curve[q] for q, r in measured)
    high = stated + min((1 + limit) * r - curve[q] for q, r in measured)
    return (low, high) if low <= high else None


def interfaces(saved: dict) -> dict[str, tuple]:
    """Per plate: the interface the paper states, and the range that passes. The 3D slim pins too."""
    out = {}
    for p in DATA["plates"]:
        own = PINKUS["interface_k_per_kw"] if p["source"] == "pinkus" else 1e3 * interface_resistance(RADMARD["interface_k_cm2_per_w"], *[RADMARD["heater_mm"][0] * 1e-3] * 2)
        out[p["id"]] = own, passing_interface({float(q): r for q, r in saved["predicted_k_per_kw"][p["id"]].items()}, p["measured_lpm_mk_per_w"], own)
    for r in solved_in_3d():
        from validation.level3_diamond_pins import MEASURED
        curve = {q: m * (1 + e) for (q, m), e in zip(MEASURED.items(), r["errors"])}
        out[r["id"]] = PINKUS["interface_k_per_kw"], passing_interface(curve, list(MEASURED.items()), PINKUS["interface_k_per_kw"])
    return out


def compare(saved: dict) -> list[dict]:
    rows = []
    for p in DATA["plates"]:
        e = errors({float(q): r for q, r in saved["predicted_k_per_kw"][p["id"]].items()}, p["measured_lpm_mk_per_w"])
        rows.append({"id": p["id"], "points": len(e), "errors": e, "low": min(e), "high": max(e), "inside": sum(abs(x) <= DATA["limit"] for x in e), "verdict": verdict(e)})
    shapes = list(dict.fromkeys(shape(r) for r in rows))
    return sorted(rows, key=lambda r: shapes.index(shape(r)))


def shape(row: dict) -> str:
    return row["id"].rsplit(", ", 1)[0]


def solved_in_3d() -> list[dict]:
    """The slim copper pins again, with the 3D model (validation/level3_diamond_pins.py), once both of its meshes are saved. The highest flow is on the finer one."""
    from validation.level3_diamond_pins import MEASURED, MESHES, OUT as saved, latest
    d = json.loads(saved.read_text()) if saved.exists() else {}
    if set(d) != {f"{m:g}" for m in MESHES}:
        return []
    v = latest(d)
    e = list(v["error"].values())
    return [{"id": "slim pins, copper, in 3D", "points": len(MEASURED), "errors": e, "low": min(e), "high": max(e),
             "inside": sum(abs(x) <= DATA["limit"] for x in e), "verdict": v["verdict"]}]


def _top_view(ax, g: dict) -> None:
    """The fins of one plate from above, to scale, water from left to right."""
    from matplotlib.patches import Polygon, Rectangle
    ax.set(xlim=(0, 12), ylim=(0, 7), aspect="equal")
    if "fin" in g:
        for k in range(8):
            ax.add_patch(Rectangle((0, k * (g["fin"] + g["gap"])), 12, g["fin"], color=ps.COPPER, lw=0))
    else:
        side = math.hypot(g["x"], g["y"]) / 2
        scale = 1 + g["gap"] / (g["x"] * g["y"] / 2 / side)
        across, along = g["x"] * scale, g["y"] * scale
        for i in range(-1, 10):
            for j in range(-1, 14):
                cx, cy = i * along / 2, j * across + (across / 2 if i % 2 else 0)
                ax.add_patch(Polygon([(cx - g["y"] / 2, cy), (cx, cy + g["x"] / 2), (cx + g["y"] / 2, cy), (cx, cy - g["x"] / 2)], color=ps.COPPER, lw=0))
    ax.set_facecolor("#dbeafe")
    ax.set_xticks([]), ax.set_yticks([])
    ps.no_grid(ax)
    for spine in ax.spines.values():
        spine.set_visible(False)


def plot(saved: dict, rows: list[dict], path: Path, shapes: dict[str, str]) -> None:
    """Model against measurement for some of the plates tested in one rig, with each layout drawn above its panel."""
    fig, axes = ps.figure(4.7, 2, len(shapes), sharex="row", gridspec_kw={"height_ratios": [1, 2.6]})
    for k, (name, title) in enumerate(shapes.items()):
        plate, row = next(p for p in DATA["plates"] if p["id"] == name), next(r for r in rows if r["id"] == name)
        _top_view(axes[0, k], plate["geometry_mm"])
        axes[0, k].set_title(title, fontsize=11.5, color=ps.INK)
        ax = axes[1, k]
        q, measured = zip(*plate["measured_lpm_mk_per_w"])
        model = [saved["predicted_k_per_kw"][name][f"{x:g}"] for x in q]
        ax.fill_between(q, measured, model, color="#fdba74", alpha=0.55, lw=0)
        ax.plot(q, model, color=ps.BLUE, lw=2.2)
        ax.plot(q, measured, "o", color=ps.INK, ms=4.5, mec="white", mew=0.6)
        off = 100 * max(abs(row["low"]), abs(row["high"]))
        ok = row["verdict"] == "pass"
        ax.set_title(f"{'Match' if ok else 'Miss'}: {'within' if ok else 'up to'} {math.ceil(off - 1e-9)}%", fontsize=11.5, fontweight="bold", color=ps.THRESHOLD if ok else ps.ACCENT)
        ax.set(xlim=(0.6, 4.2), ylim=(0, 26), xticks=(1, 2, 3, 4))
        if k:
            ax.tick_params(labelleft=False)
    first = axes[1, 0]
    first.set_ylabel("Heater above water inlet\n(°C at 1 kW)")
    first.annotate("model", (1.9, 11.6), (2.4, 15.6), color=ps.BLUE, fontsize=11, arrowprops={"arrowstyle": "-", "color": ps.BLUE, "lw": 1})
    first.annotate("measured", (1.55, 13.6), (1.5, 20), color=ps.INK, fontsize=11, arrowprops={"arrowstyle": "-", "color": ps.INK, "lw": 1})
    fig.supxlabel("Water flow (L/min)", fontsize=11.5, color=ps.INK)
    ps.save(fig, path, trim=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", action="store_true", help="predict again before comparing")
    ap.add_argument("--jobs", type=int, help="processes for --run (default: all cores)")
    a = ap.parse_args()
    if a.run:
        OUT.write_text(json.dumps(predict(a.jobs), indent=1) + "\n")
    saved = json.loads(OUT.read_text())
    if saved["inputs"] != inputs():
        print("The geometry, conditions or solver settings changed after the saved run. Use --run.")
        return 1
    rows = compare(saved)
    at = 1 + [r["id"] for r in rows].index("slim pins, copper")
    rows[at:at] = solved_in_3d()
    for r in rows:
        print(f"{r['id']:44s} {100 * r['low']:+5.1f} to {100 * r['high']:+5.1f}%  {r['inside']:2d} of {r['points']:2d} within 10%  {r['verdict']}")
    for name, (own, span) in interfaces(saved).items():
        print(f"{name:44s} interface {own:.2f} K/kW as stated, passes " + (f"from {max(span[0], 0):.2f} to {span[1]:.2f}" if span and span[1] >= 0 else "at no value"))
    for r in order(saved):
        wrong = "; ".join(" / ".join(p) for p in r["wrong_pairs"]) or "none"
        print(f"{r['metal']}, {r['flow_lpm']} L/min, wrong order: {wrong}. "
              f"Slim pins against straight: measured {100 * r['lead_measured']:+.0f}%, predicted {100 * r['lead_predicted']:+.0f}%")
    for name, curve in saved["without_developing_flow_k_per_kw"].items():
        e = errors({float(q): v for q, v in curve.items()}, next(p for p in DATA["plates"] if p["id"] == name)["measured_lpm_mk_per_w"])
        plate = next(p for p in DATA["plates"] if p["id"] == name)
        first, last = plate["measured_lpm_mk_per_w"][0], plate["measured_lpm_mk_per_w"][-1]
        fins = fins_error(plate, {float(q): v for q, v in saved["predicted_k_per_kw"][name].items()}, [first, last])
        print(f"{name}, without the developing-flow correction: {100 * min(e):+.1f} to {100 * max(e):+.1f}%")
        for (q, reading), own in zip((first, last), fins):
            print(f"  at {q:g} L/min {100 * given(plate, q) / reading:.0f}% of the reading is interface, base and water; on the rest the model is {100 * own:+.0f}% off")
    for path, shapes in FIGURES.items():
        plot(saved, rows, path, shapes)
    return 0


if __name__ == "__main__":
    sys.exit(main())
