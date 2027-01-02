"""What the heater of Pinkus et al. (2026) does to the temperature it reads, and what is left of our error after that (investigation 027).

    uv run python validation/heater_block.py           # the saved table (seconds)
    uv run python validation/heater_block.py --run     # work it out again (about a minute, no CFD)

Every prediction for their eight plates assumes that heat enters evenly. In the test it comes through a copper block 75 x 75 mm and 104 mm tall, heated from below. Copper moves heat sideways, so more of it
enters where the water is cold, and the middle reads warmer than with even heat. The block is solved in 2D, along the flow and over its height. The water warms up along it, and the plate between them is one
even conductance, taken from our own prediction. The reading is made as in the paper: a straight line through sensors 3, 12, 21 and 30 mm deep, up to the surface.
Conduction along the cold plate itself and heat lost at the sides are left out. This explains and does not judge: the verdicts of 010 and 011 stay as they are.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.fluids import fluid_props  # noqa: E402

HERE = Path(__file__).parent
OUT = Path(__file__).with_suffix(".json")
SIDE_M, HEIGHT_M, K_COPPER, DEPTHS_M = 0.075, 0.104, 390.0, (0.003, 0.012, 0.021, 0.030)  # Pinkus et al., section 4.2 and appendix B. 390 W/mK is ours
CELLS = (120, 166)


def reading(heat_capacity_w_k: float, to_water_k_w: float, k: float = K_COPPER, cells: tuple = CELLS) -> dict:
    """K/W at the middle of the block, over the inlet water. to_water_k_w: block surface to local water, over the whole plate."""
    nx, nz = cells
    dx, dz, n = SIDE_M / nx, HEIGHT_M / nz, nx * nz
    cell = np.arange(n).reshape(nz, nx)  # row 0 at the heaters, last row under the plate
    water = n + np.arange(nx)
    side, up = k * dz * SIDE_M / dx, k * dx * SIDE_M / dz
    film = 1 / (to_water_k_w * nx + dz / 2 / (k * dx * SIDE_M))  # one strip, from cell centre to water
    i, j, v = [], [], []

    def put(a, b, x):
        i.append(np.ravel(a)), j.append(np.ravel(b)), v.append(np.full(np.size(a), float(x)))
    for a, b, g in ((cell[:, :-1], cell[:, 1:], side), (cell[:-1], cell[1:], up)):
        put(a, a, g), put(b, b, g), put(a, b, -g), put(b, a, -g)
    top, before = cell[-1], water[:-1]
    # the water in a strip is the mean of what comes in and what goes out. water[] is what goes out, and the inlet is zero
    put(top, top, film), put(top, water, -film / 2), put(top[1:], before, -film / 2)
    put(water, water, heat_capacity_w_k + film / 2), put(water, top, -film), put(water[1:], before, film / 2 - heat_capacity_w_k)
    heat = np.zeros(n + nx)
    heat[cell[0]] = 1 / nx
    t = spsolve(coo_matrix((np.concatenate(v), (np.concatenate(i), np.concatenate(j))), shape=(n + nx, n + nx)).tocsc(), heat)
    middle = t[cell][:, [nx // 2 - 1, nx // 2]].mean(axis=1)
    sensors = np.interp(HEIGHT_M - np.array(DEPTHS_M), (np.arange(nz) + 0.5) * dz, middle)
    return {"block": float(np.polyfit(DEPTHS_M, sensors, 1)[1]), "even": 0.5 / heat_capacity_w_k + to_water_k_w, "heat_out": float(t[water[-1]] * heat_capacity_w_k)}


def predictions() -> dict:
    """Plate -> [(L/min, predicted with even heat, measured)], K/W. The slim pins in 3D are the old mesh at the two lower flows and the one of 024 at the highest."""
    from validation import level3_diamond_pins as p
    from validation import level3_pin_aligned as new
    from validation import measured_plates as mp
    saved = json.loads(mp.OUT.read_text())["predicted_k_per_kw"]
    out = {d["id"]: [(q, float(r) / 1e3, m / 1e3) for (q, m), r in zip(d["measured_lpm_mk_per_w"], saved[d["id"]].values())] for d in mp.DATA["plates"] if d["id"] in saved and "split" not in d["id"]}
    top, old = max(p.MEASURED), json.loads(p.OUT.read_text())["1"]
    r = {f: old[f"{f:g}"]["r_th_k_per_w"] for f in p.MEASURED if f != top} | {top: json.loads(new.OUT.read_text())["laminar"][f"{top:g}"]["1"]["r_th_k_per_w"]}
    return out | {"slim pins, copper, in 3D": [(f, r[f] + p.INTERFACE, 1e-3 * m) for f, m in p.MEASURED.items()]}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", action="store_true")
    if ap.parse_args().run:
        water = fluid_props("water", 30.0)
        rows = {}
        for plate, points in predictions().items():
            rows[plate] = []
            for flow, even, measured in points:
                c = flow / 6e4 * water.rho * water.cp
                r = reading(c, even - 0.5 / c)
                rows[plate].append({"flow_lpm": flow, "measured": measured, "even": even, "block": r["block"]})
        OUT.write_text(json.dumps(rows, indent=1) + "\n")
    for plate, rows in json.loads(OUT.read_text()).items():
        first, last = rows[0], rows[-1]
        error = {k: [100 * (r[k] / r["measured"] - 1) for r in rows] for k in ("even", "block")}
        print(f"{plate:40s} even heat {min(error['even']):+5.1f} to {max(error['even']):+5.1f}%, with the block {min(error['block']):+5.1f} to {max(error['block']):+5.1f}%. "
              f"At {first['flow_lpm']:.2f} L/min {error['even'][0]:+.1f} -> {error['block'][0]:+.1f}%, at {last['flow_lpm']:.2f} {error['even'][-1]:+.1f} -> {error['block'][-1]:+.1f}%")
    return 0


if __name__ == "__main__":
    sys.exit(main())
