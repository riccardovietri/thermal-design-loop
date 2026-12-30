"""One cold plate, 1 kW, four heat layouts: how hot does the hottest point get, and does the flow direction matter?

    uv run python -m validation.hotspots          # solve again and compare with the saved numbers (seconds)
    uv run python -m validation.hotspots --write  # solve again, save the numbers, redraw the figures and the maps behind the 3D view

Uses the fins picked in examples/output/plate_1kw/results.json. The plate model is the one in tools/plate.py, solved over the full plate because
uneven loads break the symmetry that one relies on. For the two square heaters it has to give the same hottest point. Inputs: docs/ASSUMPTIONS.md H1, H2.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as sla
from scipy.interpolate import RegularGridInterpolator

from tools import plotstyle as ps
from tools.plate import _edges

ROOT = Path(__file__).resolve().parents[1]
OUT, IMG, MAPS = Path(__file__).with_suffix(".json"), ROOT / "docs/img", ROOT / "docs/js/maps.js"
REFERENCE = json.loads((ROOT / "examples/output/plate_1kw/results.json").read_text())
P, PICK = REFERENCE["problem"], REFERENCE["plates"]["side"]
C = REFERENCE["fluid"]["rho"] * REFERENCE["fluid"]["cp"] * P["flow_lpm"] / 60000
assert P["length_m"] == P["width_m"] == 0.05 and P["heat_load_w"] == 1000
# Source rectangles, fixed on the plate: x0, x1, y0, y1 in mm and power in W. Coolant runs along x.
LOADS = {
    "even": [(0, 50, 0, 50, 1000)],
    "chip": [(7.35, 42.65, 7.35, 42.65, 1000)],
    "memory": [(12.5, 37.5, 10, 40, 800)] + [(x, x + 7.5, y, y + 12.5, 50) for x in (2.5, 40) for y in (10, 27.5)],
    "pair": [(2.5, 22.5, 10, 40, 625), (27.5, 47.5, 10, 40, 375)],
}
FORWARD, REVERSE = "forward", "reverse"  # inlet at x = 0, inlet at x = 50 mm


def solve(h_eff, capacity, regions, cell, base=0.002, k=390.0, layers=8):
    # All rectangles (x0,x1,y0,y1,W) are in mm and watts.
    width = 0.05

    def faces(j):
        a = sorted({0, 25, 50} | {r[i] for r in regions for i in [j, j + 1]})
        assert a[0] == 0 and a[-1] == 50
        return _edges(np.array(a) * 0.001, cell)

    xf, yf = faces(0), faces(2)
    dx, dy, dz = np.diff(xf), np.diff(yf), base / layers
    x, y = xf[:-1] + dx / 2, yf[:-1] + dy / 2
    nx, ny, nz = len(x), len(y), layers
    flux = np.zeros((nx, ny))
    for a, b, c, d, w in regions:
        mask = (
            (x[:, None] > a * 0.001)
            & (x[:, None] < b * 0.001)
            & (y > c * 0.001)
            & (y < d * 0.001)
        )
        assert mask.any() and not flux[mask].any() and w > 0
        flux[mask] = 1e6 * w / ((b - a) * (d - c))
    area = dx[:, None] * dy[None, :]
    cell_id = np.arange(nx * ny * nz).reshape(nx, ny, nz)
    cool_id = cell_id.size + np.arange(nx * ny).reshape(nx, ny)

    rows, cols, vals = [], [], []

    def add(i, j, v):
        rows.append(np.ravel(i))
        cols.append(np.ravel(j))
        vals.append(np.ravel(np.broadcast_to(v, np.shape(i))))

    def link(a, b, g):
        add(a, a, g)
        add(a, b, -g)
        add(b, b, g)
        add(b, a, -g)

    link(
        cell_id[:-1],
        cell_id[1:],
        (k * dz * dy[None, :] / np.diff(x)[:, None])[:, :, None],
    )
    link(
        cell_id[:, :-1],
        cell_id[:, 1:],
        (k * dz * dx[:, None] / np.diff(y)[None, :])[:, :, None],
    )
    link(cell_id[:, :, :-1], cell_id[:, :, 1:], (k * area / dz)[:, :, None])

    # Top cells to coolant: q = g (T - (Tin + Tout) / 2); each coolant cell carries its outlet temperature, C dT = q.
    g = area / (1 / h_eff + dz / (2 * k))
    stream = capacity * dy[None, :] / width * np.ones((nx, 1))  # W/K in each strip
    top = cell_id[:, :, -1]

    add(top, top, g)
    add(top, cool_id, -g / 2)
    add(cool_id, cool_id, stream + g / 2)
    add(cool_id, top, -g)
    # Coolant enters with zero rise at x = 0 and carries its heat along x.
    cur, prev = np.arange(1, nx), np.arange(nx - 1)
    add(top[cur], cool_id[prev], -g[cur] / 2)
    add(cool_id[cur], cool_id[prev], g[cur] / 2 - stream[cur])
    rhs = np.zeros(cell_id.size + cool_id.size)
    rhs[cell_id[:, :, 0]] = flux * area
    matrix = sp.csc_matrix(
        (np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
        shape=(rhs.size,) * 2,
    )
    t = sla.spsolve(matrix, rhs)
    under = t[cell_id[:, :, 0]] + flux * dz / (2 * k)

    leaving = (stream * t[cool_id])[-1].sum()
    assert abs((flux * area).sum() - 1000) < 1e-6 and abs(leaving - 1000) < 0.1
    return xf * 1000, yf * 1000, under, flux, leaving


def field(sources, reverse, h, capacity, step_mm, base, k, layers):
    """Mirror the sources for reversed flow, solve, and mirror the answer back so the sources stay where they are."""
    if reverse:
        sources = [(50 - b, 50 - a, c, d, w) for a, b, c, d, w in sources]
    x, y, rise, q, out = solve(h, capacity, sources, step_mm * 0.001, base, k, layers)
    return (50 - x[::-1], y, rise[::-1], q[::-1], out) if reverse else (x, y, rise, q, out)


def run(load, direction, step_mm=1.25):
    """Hottest point on the heated side of the interface and copper temperature at the center of the plate, in deg C."""
    x, y, rise, q, _ = field(LOADS[load], direction == REVERSE, PICK["fins"]["h_eff_w_m2k"], C, step_mm, P["base_m"], P["solid_k"], 8)
    t = rise + q * P["interface_k_cm2_w"] * 1e-4 + P["inlet_temp_c"]
    middle = ((x[1:] + x[:-1]) / 2, (y[1:] + y[:-1]) / 2)
    sensor = RegularGridInterpolator(middle, rise)([[25, 25]])[0] + P["inlet_temp_c"]
    return {"hottest_c": float(t[q > 0].max()), "sensor_c": float(sensor), "x": x, "y": y, "t": t, "heated": q > 0}


def solve_all() -> dict:
    """Every load, both directions, and how far the hottest point moves on a grid twice as fine."""
    out = {}
    for load in LOADS:
        out[load] = {}
        for direction in (FORWARD, REVERSE):
            r = run(load, direction)
            fine = run(load, direction, 0.625)["hottest_c"] - r["hottest_c"]
            out[load][direction] = {"hottest_c": round(r["hottest_c"], 4), "sensor_c": round(r["sensor_c"], 4), "finer_grid_k": round(fine, 4)}
    return out


SCALE = (40, 80)  # deg C, the same in every map


def flux(load: str) -> float:
    """Highest heat flux of a load in W/cm2."""
    return max(100 * w / ((b - a) * (d - c)) for a, b, c, d, w in LOADS[load])


def _map(ax, load, m, reverse=False):
    im = ax.pcolormesh(m["x"], m["y"], np.ma.masked_where(~m["heated"], m["t"]).T, cmap="inferno", vmin=SCALE[0], vmax=SCALE[1])
    ax.set_facecolor("#dfe3e8")
    hot = np.argwhere(np.where(m["heated"], m["t"], -1) > m["hottest_c"] - 0.005)
    i, j = hot[len(hot) // 2]
    ax.plot(min((m["x"][i] + m["x"][i + 1]) / 2, 47), (m["y"][j] + m["y"][j + 1]) / 2 if len(hot) > 1 else 25, "x", color="black", ms=9, mew=2.4)
    tail, head = (48, 2) if reverse else (2, 48)
    ax.annotate("", (head, -4), (tail, -4), arrowprops={"arrowstyle": "-|>", "color": ps.BLUE, "lw": 2}, annotation_clip=False)
    ax.set(aspect="equal", xlim=(0, 50), ylim=(0, 50))
    ax.set_xticks([]), ax.set_yticks([])
    ps.no_grid(ax)
    for side in ax.spines.values():
        side.set_visible(False)
    return im


def plot_layouts(path: Path) -> None:
    """The same 1 kW in four footprints, on one temperature scale."""
    fig, axes = ps.figure(3.9, 1, 4)
    names = {"even": "Spread evenly", "chip": "One 35 mm chip", "pair": "Two chips", "memory": "Processor + memory"}
    for ax, (load, name) in zip(axes, names.items()):
        m = run(load, FORWARD)
        im = _map(ax, load, m)
        ax.set_title(name, fontsize=11.5, color=ps.INK)
        ax.text(25, -9, f"{m['hottest_c']:.1f} °C", ha="center", va="top", fontsize=17, fontweight="bold", color=ps.INK)
        ax.text(25, -21, f"{flux(load):.0f} W/cm² peak", ha="center", va="top", fontsize=ps.SMALL, color=ps.MUTED)
        if load in ("memory", "pair"):
            for a, b, c, d, w in LOADS[load]:
                if w > 50:
                    ax.text((a + b) / 2, d + 1.5, f"{w} W", ha="center", fontsize=ps.SMALL, color=ps.INK)
        if load == "memory":
            ax.text(6.25, 41.5, "50 W", ha="center", fontsize=8.5, color=ps.INK)
    bar = fig.colorbar(im, ax=axes, orientation="horizontal", shrink=0.45, aspect=40, pad=0.1)
    bar.set_label("Temperature (°C)")
    ps.save(fig, path, trim=True)


def plot_reversal(path: Path) -> None:
    """Two chips, coolant from either side, with what a sensor at the center of the plate would read."""
    fig, axes = ps.figure(5.0, 1, 2)
    for ax, direction, title in zip(axes, (FORWARD, REVERSE), ("Coolant meets the 625 W chip first", "Coolant meets the 375 W chip first")):
        m = run("pair", direction)
        im = _map(ax, "pair", m, direction == REVERSE)
        ax.plot(25, 25, "o", color="white", mec=ps.INK, mew=1.6, ms=10)
        ax.text(25, 21, "sensor", ha="center", va="top", rotation=90, fontsize=ps.SMALL, color=ps.INK)
        for a, b, c, d, w in LOADS["pair"]:
            ax.text((a + b) / 2, d + 1.5, f"{w} W", ha="center", fontsize=ps.SMALL, color=ps.INK)
        ax.set_title(title, color=ps.INK)
        ax.text(25, -7, f"hottest {m['hottest_c']:.1f} °C", ha="center", va="top", fontsize=16, fontweight="bold", color=ps.INK)
        ax.text(25, -13.5, f"sensor reads {m['sensor_c']:.1f} °C", ha="center", va="top", fontsize=12, color=ps.MUTED)
    fig.colorbar(im, ax=axes, shrink=0.7, label="Temperature (°C)")
    ps.save(fig, path, trim=True)


def write_maps(path: Path) -> None:
    """The maps behind the 3D view on the page, as a script so that the page also works from disk."""
    out = {}
    for load, direction in [(k, FORWARD) for k in LOADS] + [("pair", REVERSE)]:
        m = run(load, direction)
        out[load if direction == FORWARD else load + "_reversed"] = {
            "hottest": round(m["hottest_c"], 2), "sensor": round(m["sensor_c"], 2), "x": m["x"].round(3).tolist(), "y": m["y"].round(3).tolist(),
            "t": [[round(float(t), 1) if h else None for t, h in zip(*row)] for row in zip(m["t"], m["heated"])]}
    path.parent.mkdir(exist_ok=True)
    path.write_text("// Written by validation/hotspots.py --write. Temperatures in deg C on the heated side of the interface; null is unheated.\n"
                    f"const MAPS = {json.dumps(out, separators=(',', ':'))};\n")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--write", action="store_true", help="save the numbers and redraw the figures")
    now = solve_all()
    if ap.parse_args().write:
        OUT.write_text(json.dumps(now, indent=1) + "\n")
        plot_layouts(IMG / "heat_layouts.png")
        plot_reversal(IMG / "hotspot_reversal.png")
        write_maps(MAPS)
    for load, rows in now.items():
        for direction, r in rows.items():
            print(f"{load:6s} {direction:8s} hottest {r['hottest_c']:.2f}  center sensor {r['sensor_c']:.2f}  finer grid {r['finer_grid_k']:+.3f} K")
    same = now == json.loads(OUT.read_text())
    print("Matches the saved numbers." if same else "Differs from the saved numbers.")
    return 0 if same else 1


if __name__ == "__main__":
    raise SystemExit(main())
