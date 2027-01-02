"""How much of the miss on the square pins (investigation 020) comes from heat that runs along the copper block toward the cold inlet?

    uv run python validation/square_pins_block.py    # about 20 s, no CFD

The 3D solves take one pin and even heat. In the test the pins stand on a deep copper block, and copper carries heat toward the inlet. Then more heat enters where the water is cold, and the middle of the plate reads warmer.
Here the block is solved in 2D, along the flow and down into the copper, with the film of the 3D solve on top and the water warming along the way. The foot of the pins is read as the thesis does it: the sensor 2.505 mm down, less the drop of even heat.

Nothing is fitted. But it was worked out after the miss was seen, so it explains and does not change the verdict of 020.
The thesis (Siu-Ho 2007, page 9) says that three narrow slots were cut from below "up through most of the heat sinks height" and gives no depth. Its figure 2.9 shows two of them, at one and two thirds of the length, with 2 to 3 mm of
copper above. Read off a drawing that may not be to scale, so a range is given.
"""
import sys
from pathlib import Path

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as sla

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from validation import level3_square_pins as v  # noqa: E402

COPPER, DEPTH_M, SLOT_M = 388.0, 0.025, 0.001  # W/mK for 110 copper. Depth to the heaters and slot width are read off the drawing as well, and matter little
SENSORS_M = tuple(x * 1e-3 for x in v.DATA["geometry_mm"]["sensors_from_inlet"])
SLOTS_M = {"two slots, as drawn": (0.0113, 0.0225), "three slots, as written": (0.0085, 0.0195, 0.0253)}  # the third place is a guess that keeps clear of the sensors
NECKS_M = (0.002, 0.003)


def block(flow: int, film: float, neck_m: float, slots_m=(), copper: float = COPPER, dx: float = 2e-4, depth_m: float = DEPTH_M) -> dict:
    """film: K m2/W over the base, between the foot of the pins and the water. Returns the foot above the inlet at the three sensors, and the water at the outlet with its heat balance."""
    q, c = v.point(flow)[0] * 1e4, v.cell(flow)
    mcp = q * v.WIDTH_M * v.LENGTH_M / c.coolant_rise_k
    nx, nz = round(v.LENGTH_M / dx), round(depth_m / dx)
    x, z = (np.arange(nx) + 0.5) * v.LENGTH_M / nx, (np.arange(nz) + 0.5) * dx
    dx = v.LENGTH_M / nx
    solid = np.ones((nx, nz), bool)
    for s in slots_m:
        solid[np.ix_(abs(x - s) < SLOT_M / 2, z > neck_m)] = False
    n_solid = int(solid.sum())
    idx = np.full((nx, nz), -1)
    idx[solid] = np.arange(n_solid)
    rows, cols, vals, rhs = [], [], [], np.zeros(n_solid + nx)

    def add(i, j, a):
        rows.append(i)
        cols.append(j)
        vals.append(a)

    for i, j in zip(*np.nonzero(solid)):
        n = idx[i, j]
        for a, b in ((i + 1, j), (i, j + 1)):
            if a < nx and b < nz and solid[a, b]:
                m = idx[a, b]
                for p, r, k in ((n, n, copper), (m, m, copper), (n, m, -copper), (m, n, -copper)):
                    add(p, r, k)
        if j == nz - 1:
            rhs[n] += q * v.LENGTH_M / solid[:, -1].sum()
    h = 1 / (film + dx / 2 / copper)
    for i in range(nx):  # the water leaves cell i with the heat of cells 0 to i, and its mean there is half way
        n, w, f = idx[i, 0], n_solid + i, v.WIDTH_M * h * dx / mcp
        add(n, n, h * dx)
        add(n, w, -h * dx / 2)
        add(w, w, 1 + f / 2)
        add(w, n, -f)
        if i:
            add(n, w - 1, -h * dx / 2)
            add(w, w - 1, -1 + f / 2)
    t = sla.spsolve(sp.csr_matrix((vals, (rows, cols)), shape=(n_solid + nx,) * 2), rhs)
    depth = v.ERRORS["sensor_depth_m"]
    j = int(depth / dx - 0.5)
    level = lambda jj: np.array([np.interp(s, x[solid[:, jj]], t[idx[solid[:, jj], jj]]) for s in SENSORS_M])  # noqa: E731
    part = depth / dx - 0.5 - j
    return {"foot_k": (1 - part) * level(j) + part * level(j + 1) - q * depth / copper, "outlet_k": float(t[-1]), "balance_k": q * v.WIDTH_M * v.LENGTH_M / mcp}


def measured_warming(flow: int) -> float:
    """From the first sensor to the mean of the three, over what the heat balance gives with even heat. 1 means that no heat moves along the plate."""
    q, t, _, _ = v.point(flow)
    first = np.interp(q, *zip(*v.DATA["first_position_inlet_30"][f"{flow}"]))
    return float((t - first) / even_warming(flow))


def even_warming(flow: int) -> float:
    return v.cell(flow).coolant_rise_k * (np.mean(SENSORS_M) - SENSORS_M[0]) / v.LENGTH_M


def compare(flow: int) -> dict | None:
    """Mean of the three sensors above the water at the middle one, as in the rule of 020, with even heat and with the block. None without a saved 3D solve."""
    row = next((r for s in reversed(v.SIZES) if (r := v.solved(flow, s))), None)
    if row is None:
        return None
    q, _, measured, u = v.point(flow)
    rise, film = v.cell(flow).coolant_rise_k * v.MIDDLE_M / v.LENGTH_M, row["foot_minus_water_k"] / (q * 1e4)
    off = lambda k: float(k / measured - 1)  # noqa: E731
    out = {"measured_k": measured, "u": u, "even heat": off(row["foot_minus_water_k"]), "warming": {"measured": measured_warming(flow)}}
    for name, slots in SLOTS_M.items():
        feet = [block(flow, film, n, slots)["foot_k"] for n in NECKS_M]
        out[name] = [off(f.mean() - rise) for f in feet]
        out["warming"][name] = [float((f.mean() - f[0]) / even_warming(flow)) for f in feet]
    return out


def main() -> int:
    for flow in v.FLUXES:
        c = compare(flow)
        if c is None:
            print(f"{flow} kg/m2s: no 3D solve saved")
            continue
        print(f"{flow} kg/m2s, {c['measured_k']:.1f} K measured (uncertain by {c['u']:.0%}): even heat {c['even heat']:+.0%}, "
              + ", ".join(f"{k} {c[k][0]:+.0%} to {c[k][1]:+.0%} with {NECKS_M[0] * 1e3:.0f} to {NECKS_M[1] * 1e3:.0f} mm above" for k in SLOTS_M))
        w = c["warming"]
        print(f"    warming from the first sensor to the mean, over even heat: {w['measured']:.2f} measured, " + ", ".join(f"{w[k][0]:.2f} to {w[k][1]:.2f} {k}" for k in SLOTS_M))
    return 0


if __name__ == "__main__":
    sys.exit(main())
