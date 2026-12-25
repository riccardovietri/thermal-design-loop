"""Nine published, measured cold plates against the models this project uses. Nothing is fitted.

    uv run python validation/measured_plates.py          # compare the saved predictions with the measurements, redraw the figure
    uv run python validation/measured_plates.py --run    # predict again first (about 2 min on 4 cores)

Measurements and geometry: `measured_plates_data.json` (Pinkus et al. 2026, eight plates; Radmard et al. 2023, one). Inputs and objections: docs/ASSUMPTIONS.md C1 to C8.
The rules were fixed before the first run. The main one: every measured point from 0.95 L/min up within 10%, plate by plate. Then the four layouts in the
measured order, and the slim pins' lead over straight fins within 5 points. The pressure drop was compared too, but not published: those points are not checked by eye.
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
OUT, FIGURE = HERE / "measured_plates.json", HERE.parent / "docs/img/measured_plates.png"
DATA = json.loads((HERE / "measured_plates_data.json").read_text())
FLOWS = (0.95, 1.5, 2.0, 2.5, 3.0, 3.5, 3.9)  # L/min; straight lines in between
CELLS = 6.0  # plan-view cells across half a slot
PINKUS, RADMARD = DATA["sources"]["pinkus"], DATA["sources"]["radmard"]


def inputs() -> dict:
    """What a saved prediction depends on: geometry and conditions, not the measured points."""
    fixed = {"sources": DATA["sources"], "plates": [{k: v for k, v in p.items() if k in ("id", "kind", "k_w_mk", "geometry_mm")} for p in DATA["plates"]]}
    return {"flows_lpm": list(FLOWS), "cells": CELLS, "data": hashlib.sha256(json.dumps(fixed, sort_keys=True).encode()).hexdigest()[:16]}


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


def straight(plate: dict, flow_lpm: float) -> float:
    """Level 1 cross-section CFD, then the 1D correction for flow that is still developing at the middle of the heater, where the sensor is."""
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
    return _centre(h * footprint_h(factor) / footprint_h(1.0), flow_lpm, k, base, f)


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
    jobs = [("straight", p, q) for p in DATA["plates"] if p["kind"] == "straight" for q in FLOWS]
    jobs += [("split", p, q) for p in DATA["plates"] if p["kind"] == "split" for q, _ in p["measured_lpm_mk_per_w"]]
    shapes = {json.dumps(p["geometry_mm"]): p["geometry_mm"] for p in DATA["plates"] if p["kind"] == "pins"}
    jobs += [("pins", g, q) for g in shapes.values() for q in FLOWS]
    with Pool(workers) as pool:
        done = dict(zip([json.dumps(j) for j in jobs], pool.map(_job, jobs, chunksize=1)))
    out = {}
    for p in DATA["plates"]:
        flows = FLOWS if p["kind"] != "split" else [q for q, _ in p["measured_lpm_mk_per_w"]]
        what = p["geometry_mm"] if p["kind"] == "pins" else p
        got = {q: done[json.dumps((p["kind"], what, q))] for q in flows}
        out[p["id"]] = {f"{q:g}": round(pins(p, q, *v) if p["kind"] == "pins" else v, 4) for q, v in got.items()}
    return {"inputs": inputs(), "predicted_k_per_kw": out}


def _at(curve: dict, q: float) -> float:
    xs = sorted(curve)
    if not xs[0] <= q <= xs[-1]:
        raise ValueError(f"{q} L/min is outside the solved flows")
    a, b = next((a, b) for a, b in zip(xs, xs[1:]) if a <= q <= b)
    return curve[a] + (curve[b] - curve[a]) * (q - a) / (b - a)


def errors(curve: dict, measured: list) -> list[float]:
    """Prediction over measurement, minus one, at each measured flow."""
    return [_at(curve, q) / r - 1 for q, r in measured]


def wrong_pairs(measured: dict, predicted: dict, apart: float = 0.05) -> list[tuple]:
    """Pairs of layouts more than `apart` from each other in the measurement that the prediction puts the other way round."""
    names = list(measured)
    pairs = [(a, b) for i, a in enumerate(names) for b in names[i + 1:] if abs(measured[a] - measured[b]) > apart * max(measured[a], measured[b])]
    return [(a, b) for a, b in pairs if (measured[a] - measured[b]) * (predicted[a] - predicted[b]) <= 0]


def order(saved: dict, flows=(1.5, 2.5, 3.5)) -> list[dict]:
    """The second and third rules of the run: the four Pinkus layouts in the measured order, and the slim pins' lead over straight fins within 5 points.
    A plate with no readable points around a flow is left out there."""
    out = []
    for metal in ("copper", "copper-tungsten"):
        plates = {p["id"]: p for p in DATA["plates"] if p["source"] == "pinkus" and p["id"].endswith(", " + metal)}
        for q in flows:
            read = {k: dict(p["measured_lpm_mk_per_w"]) for k, p in plates.items()}
            read = {k: r for k, r in read.items() if min(r) <= q <= max(r)}
            m = {shape({"id": k}): _at(r, q) for k, r in read.items()}
            c = {shape({"id": k}): _at({float(f): r for f, r in saved["predicted_k_per_kw"][k].items()}, q) for k in read}
            row = {"metal": metal, "flow_lpm": q, "plates": len(m), "wrong_pairs": wrong_pairs(m, c)}
            if {"slim pins", "straight"} <= set(m):
                row["lead_measured"], row["lead_predicted"] = (x["slim pins"] / x["straight"] - 1 for x in (m, c))
            out.append(row)
    return out


def verdict(err: list[float], limit: float = DATA["limit"]) -> str:
    return "pass" if max(abs(e) for e in err) <= limit + 1e-12 else "fail"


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
    """The slim copper pins again, with the 3D model (validation/level3_diamond_pins.py), once both of its meshes are saved."""
    from validation.level3_diamond_pins import MEASURED, MESHES, OUT as saved, judge
    d = json.loads(saved.read_text()) if saved.exists() else {}
    if set(d) != {f"{m:g}" for m in MESHES}:
        return []
    v = judge(d)
    e = list(v["error"].values())
    return [{"id": "slim pins, copper, in 3D", "points": len(MEASURED), "errors": e, "low": min(e), "high": max(e),
             "inside": sum(abs(x) <= DATA["limit"] for x in e), "verdict": v["verdict"]}]


def plot(rows: list[dict], path: Path = FIGURE) -> None:
    """One line per plate: the error at every measured flow against the 10% band."""
    fig, ax = ps.figure(4.9)
    ax.axvspan(-100 * DATA["limit"], 100 * DATA["limit"], color="#dcfce7", zorder=0)
    ax.axvline(0, color=ps.MUTED, lw=1)
    for y, row in enumerate(reversed(rows)):
        e, ok = [100 * x for x in row["errors"]], row["verdict"] == "pass"
        ax.plot([min(e), max(e)], [y, y], color=ps.FAINT, lw=5, solid_capstyle="round", zorder=2)
        ax.plot(e, [y] * len(e), "o" if ok else "s", ms=5.5, color=ps.BLUE if ok else ps.ACCENT, mec="white", mew=0.7, zorder=3)
        ax.annotate(f"{row['inside']} of {row['points']}", (1.01, y), xycoords=("axes fraction", "data"), va="center", fontsize=ps.SMALL, color=ps.INK)
    ax.annotate("within 10%", (1.01, len(rows) - 0.35), xycoords=("axes fraction", "data"), va="center", fontsize=ps.SMALL, color=ps.MUTED)
    ax.set_yticks(range(len(rows)), [r["id"] for r in reversed(rows)])
    ax.set_ylim(-0.6, len(rows) - 0.4)
    ax.set_xlabel("Predicted resistance against measured (%)")
    ax.xaxis.set_major_formatter(lambda v, _: f"{v:+g}" if v else "0")
    ax.grid(axis="y", visible=False)
    ps.save(fig, path)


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
    for r in order(saved):
        wrong = "; ".join(" / ".join(p) for p in r["wrong_pairs"]) or "none"
        lead = f". Slim pins against straight: measured {100 * r['lead_measured']:+.0f}%, predicted {100 * r['lead_predicted']:+.0f}%" if "lead_measured" in r else ""
        print(f"{r['metal']}, {r['flow_lpm']} L/min, {r['plates']} layouts, wrong order: {wrong}{lead}")
    plot(rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
