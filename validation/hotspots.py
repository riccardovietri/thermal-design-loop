"""One cold plate, two heat sources, coolant from either side: which way is cooler, and would a sensor at the center know?

    uv run python -m validation.hotspots          # solve again and compare with the saved numbers (seconds)
    uv run python -m validation.hotspots --write  # solve again, save the numbers and redraw the figure

Uses the fins picked in examples/output/plate_1kw/results.json. The plate model is the one in tools/plate.py, solved over the full plate because
uneven loads break the symmetry that one relies on. For even heat it has to give the same center and hottest point. Inputs: docs/ASSUMPTIONS.md H1, H2.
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
OUT, FIGURE = Path(__file__).with_suffix(".json"), ROOT / "docs/img/hotspot_reversal.png"
REFERENCE = json.loads((ROOT / "examples/output/plate_1kw/results.json").read_text())
P, PICK = REFERENCE["problem"], REFERENCE["plates"]["side"]
C = REFERENCE["fluid"]["rho"] * REFERENCE["fluid"]["cp"] * P["flow_lpm"] / 60000
assert P["length_m"] == P["width_m"] == 0.05 and P["heat_load_w"] == 1000
# Source rectangles, fixed on the plate: x0, x1, y0, y1 in mm and power in W. Coolant runs along x.
LOADS = {"even": [(0, 50, 0, 50, 1000)], "pair": [(2.5, 22.5, 10, 40, 625), (27.5, 47.5, 10, 40, 375)]}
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
    """Both loads, both directions, and how far the hottest point moves on a grid twice as fine."""
    out = {}
    for load in LOADS:
        out[load] = {}
        for direction in (FORWARD, REVERSE):
            r = run(load, direction)
            fine = run(load, direction, 0.625)["hottest_c"] - r["hottest_c"]
            out[load][direction] = {"hottest_c": round(r["hottest_c"], 4), "sensor_c": round(r["sensor_c"], 4), "finer_grid_k": round(fine, 4)}
    return out


def plot(path: Path = FIGURE) -> None:
    fig, axes = ps.figure(4.9, 1, 2, sharey=True)
    maps = [run("pair", d) for d in (FORWARD, REVERSE)]
    lo, hi = P["inlet_temp_c"], max(m["hottest_c"] for m in maps)
    for ax, m, title, tail, head in zip(axes, maps, ("Coolant meets 625 W first", "Coolant meets 375 W first"), (1, 49), (49, 1)):
        im = ax.pcolormesh(m["x"], m["y"], np.ma.masked_where(~m["heated"], m["t"]).T, cmap="inferno", vmin=lo, vmax=hi)
        ax.set_facecolor("#e5e7eb")
        i, j = np.unravel_index(np.where(m["heated"], m["t"], -1).argmax(), m["t"].shape)
        ax.plot((m["x"][i] + m["x"][i + 1]) / 2, 25, "x", color="black", ms=10, mew=2.5)
        ax.plot(25, 25, "o", color="white", mec=ps.INK, mew=1.5, ms=9)
        for (a, b, c, d, w) in LOADS["pair"]:
            ax.text((a + b) / 2, 41.5, f"{w} W", ha="center", fontsize=ps.SMALL, color=ps.INK)
        ax.annotate("", (head, 4.5), (tail, 4.5), arrowprops={"arrowstyle": "-|>", "color": ps.BLUE, "lw": 2})
        ax.text(25, 5.6, "coolant", ha="center", fontsize=ps.SMALL, color=ps.BLUE)
        ax.set(aspect="equal", xlim=(0, 50), ylim=(0, 50), title=title)
        ax.set_xlabel(f"Hottest point {m['hottest_c']:.1f} °C\nCenter sensor {m['sensor_c']:.1f} °C", fontsize=12.5)
        ax.set_xticks([]), ax.set_yticks([])
    ps.no_grid(*axes)
    fig.colorbar(im, ax=axes, shrink=0.75, label="Heated side (°C)")
    ps.save(fig, path)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--write", action="store_true", help="save the numbers and redraw the figure")
    now = solve_all()
    if ap.parse_args().write:
        OUT.write_text(json.dumps(now, indent=1) + "\n")
        plot()
    for load, rows in now.items():
        for direction, r in rows.items():
            print(f"{load:5s} {direction:8s} hottest {r['hottest_c']:.2f}  center sensor {r['sensor_c']:.2f}  finer grid {r['finer_grid_k']:+.3f} K")
    same = now == json.loads(OUT.read_text())
    print("Matches the saved numbers." if same else "Differs from the saved numbers.")
    return 0 if same else 1


if __name__ == "__main__":
    raise SystemExit(main())
