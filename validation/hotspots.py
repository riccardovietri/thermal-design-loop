"""Derived from tools/plate.py at 05caa20 (MIT). Full domain with arbitrary rectangular fluxes."""

import json
from pathlib import Path

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as sla
from scipy.interpolate import RegularGridInterpolator

from tools.plate import _edges

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "docs/hotspots/index.html"
REFERENCE = json.loads((ROOT / "examples/output/plate_1kw/results.json").read_text())
P = REFERENCE["problem"]
C = REFERENCE["fluid"]["rho"] * REFERENCE["fluid"]["cp"] * P["flow_lpm"] / 60000
assert P["length_m"] == P["width_m"] == 0.05 and P["heat_load_w"] == 1000
# Fixed source coordinates (x0, x1, y0, y1 in mm, power in W).
LOADS = [
    [(0, 50, 0, 50, 1000)],
    [(7.35, 42.65, 7.35, 42.65, 1000)],
    [(2.5, 22.5, 10, 40, 625), (27.5, 47.5, 10, 40, 375)],
    [(12.5, 37.5, 10, 40, 800)]
    + [(x, x + 7.5, y, y + 12.5, 50) for x in (2.5, 40) for y in (10, 27.5)],
]
PLATES = [
    REFERENCE["plates"]["side"],
    REFERENCE["front"][2]["side"],
    REFERENCE["plates"]["side_fins_split"],
    REFERENCE["plates"]["split"],
]
assert [p["fins"]["gap_m"] for p in PLATES] == [0.00021, 0.00026, 0.00021, 0.00015]


def solve(h_eff, capacity, regions, split, cell, base=0.002, k=390.0, layers=8):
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
    stream = (
        capacity * dy[None, :] / width / (2 if split else 1) * np.ones((nx, 1))
    )  # W/K in each strip
    top = cell_id[:, :, -1]

    add(top, top, g)
    add(top, cool_id, -g / 2)
    add(cool_id, cool_id, stream + g / 2)
    add(cool_id, top, -g)
    # Each branch begins with zero rise at its inlet.
    m = np.searchsorted(x, 0.025)
    paths = [np.arange(m)[::-1], np.arange(m, nx)] if split else [np.arange(nx)]
    for path in paths:
        cur, prev = path[1:], path[:-1]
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

    leaving = sum((stream * t[cool_id])[path[-1]].sum() for path in paths)
    assert abs((flux * area).sum() - 1000) < 1e-6 and abs(leaving - 1000) < 0.1
    return xf * 1000, yf * 1000, under, flux, leaving


def field(sources, direction, split, h, capacity, step_mm, base, k, layers):
    """Orient the grid along flow, then return both fields in fixed plate coordinates."""
    if direction == 1:
        sources = [(50 - b, 50 - a, c, d, w) for a, b, c, d, w in sources]
    elif direction == 2:
        sources = [(c, d, a, b, w) for a, b, c, d, w in sources]
    x, y, rise, q, out = solve(
        h, capacity, sources, split, step_mm * 0.001, base, k, layers
    )
    if direction == 1:
        x, rise, q = 50 - x[::-1], rise[::-1], q[::-1]
    elif direction == 2:
        x, y, rise, q = y, x, rise.T, q.T
    return x, y, rise, q, out


def run(i, j, d, step_mm):
    plate = PLATES[j]
    assert plate["fin_dp_pa"] <= P["fin_dp_pa"]
    x, y, rise, q, out = field(
        LOADS[i],
        d,
        j >= 2,
        plate["fins"]["h_eff_w_m2k"],
        C,
        step_mm,
        P["base_m"],
        P["solid_k"],
        8,
    )
    inlet = P["inlet_temp_c"]
    temperature = rise + q * P["interface_k_cm2_w"] * 1e-4 + inlet
    peak = temperature[q > 0].max()
    centres = ((x[1:] + x[:-1]) / 2, (y[1:] + y[:-1]) / 2)
    copper = RegularGridInterpolator(centres, rise)([[25, 25]])[0] + inlet
    if i < 2 and step_mm == 1.25:
        ref = plate["cases"][("even", "chip")[i]]
        assert abs(peak - inlet - 1000 * ref["hottest"]) < 0.1
        assert abs(copper - inlet - 1000 * ref["plate_centre"]) < 0.1
    return {
        "case": i,
        "plate": j,
        "direction": d,
        "peak": round(float(peak), 4),
        "copper": round(float(copper), 4),
        "watts": float(out),
        "x": x.round(4).tolist(),
        "y": y.round(4).tolist(),
        "map": temperature.round(2).tolist(),
        "q": (q / 1e4).round(2).tolist(),
    }


def embedded():
    rows, _ = json.JSONDecoder().raw_decode(PAGE.read_text().split("const data=", 1)[1])
    result = {(r["case"], r["plate"], r["direction"]): r for r in rows}
    assert len(result) == len(rows) == 40
    return result


def compare(fresh, saved):
    for key in ("case", "plate", "direction", "peak", "copper", "x", "y", "q", "map"):
        assert fresh[key] == saved[key], (
            fresh["case"],
            fresh["plate"],
            fresh["direction"],
            key,
        )
    assert abs(fresh["watts"] - saved["watts"]) < 1e-6
    # Symmetry can move the selected cell between tied maxima.
    x, y = saved["point"]
    assert fresh["q"][x][y] > 0 and abs(fresh["map"][x][y] - fresh["peak"]) < 0.0051


def main():
    rows = embedded()
    refined = 0
    for i in range(4):
        for j in range(4):
            for d in (0, 1, 2) if j < 2 else (0, 2):
                saved = rows[i, j, d]
                coarse = run(i, j, d, 1.25)
                compare(coarse, saved)
                assert coarse["q"] == rows[i, j, 0]["q"]
                if d == 0 or i >= 2:
                    delta = round(run(i, j, d, 0.625)["peak"] - coarse["peak"], 4)
                    assert delta == saved["refinement"] and abs(delta) < 0.01 * (
                        coarse["peak"] - P["inlet_temp_c"]
                    )
                    refined += 1
                else:
                    assert "refinement" not in saved
                print(i, j, d, coarse["peak"], flush=True)
    print(f"Matched {len(rows)} maps and {refined} refinements.")


if __name__ == "__main__":
    main()
