"""Level 3: where along the fin height the heat leaves, from the saved OpenFOAM cases (issue #10).

    uv run python -m level3.height_profile --runs runs/level3   # read the saved cases, write height_profiles.json
    uv run python -m level3.height_profile --plot-only          # redraw height_profiles.png from the committed json

Per fluid cell layer in z: heat flux through the fin wall, fin wall temperature and the coolant mixing-cup temperature of
that layer, both relative to the period-mean bulk temperature, and the layer's mean streamwise velocity. Reads the cases only.
"""
import argparse
import json
import re
from pathlib import Path

import numpy as np

OUT = Path("examples/output/level3_pins_vs_straight")
PIN, STRAIGHT = "pin_circle_d0400_s_t0800_s_l0900_h_fin4000", "w0400_t0400_h4000_q150"  # the two plan-view picks
CASES = {PIN: f"pins/{PIN}/conj_f2_np3", STRAIGHT: f"{STRAIGHT}/level1"}  # production-mesh case under --runs


def _body(text: str, start: int) -> tuple[int, str]:
    """Count and parenthesised body of the first 'N ( ... )' list at or after start."""
    m = re.compile(r"(\d+)\s*\(").search(text, start)
    n, i = int(m.group(1)), m.end()
    depth, j = 1, i
    while depth:
        c = text[j]
        depth += (c == "(") - (c == ")")
        j += 1
    return n, text[i:j - 1]


def _scalars(text: str, start: int) -> np.ndarray:
    n, b = _body(text, start)
    a = np.array(b.split(), dtype=float)
    assert a.size == n
    return a


def _vectors(text: str, start: int) -> np.ndarray:
    n, b = _body(text, start)
    a = np.array(b.replace("(", " ").replace(")", " ").split(), dtype=float).reshape(-1, 3)
    assert len(a) == n
    return a


def _after_header(text: str) -> int:
    return text.index("}", text.index("FoamFile")) + 1


def _patch_value(text: str, patch: str) -> np.ndarray:
    k = text.index(patch, text.index("boundaryField"))
    return _scalars(text, re.compile(r"\n\s*value\s").search(text, k).start() + 1)


def _patches(text: str) -> dict:
    return {m.group(1): (int(m.group(3)), int(m.group(2)))
            for m in re.finditer(r"\n\s*(\w+)\s*\{[^}]*?nFaces\s+(\d+);\s*startFace\s+(\d+);", text)}


def layer_profile(z_edges, cell_layer, wall_layer, n, vol, ux, temp, wall_area, wall_q, wall_t) -> dict:
    """Layer values from cell and wall-face data (pure; tested on a hand case)."""
    bulk = float((ux * temp * vol).sum() / (ux * vol).sum())
    ubar = float((ux * vol).sum() / vol.sum())
    flux, tw, tc, u = [], [], [], []
    for k in range(n):
        c, s = cell_layer == k, wall_layer == k
        flux.append(float(wall_q[s] @ wall_area[s] / wall_area[s].sum()))
        tw.append(float(wall_t[s] @ wall_area[s] / wall_area[s].sum() - bulk))
        tc.append(float((ux[c] * temp[c] * vol[c]).sum() / (ux[c] * vol[c]).sum() - bulk))
        u.append(float((ux[c] * vol[c]).sum() / vol[c].sum() / ubar))
    z = (np.asarray(z_edges[1:]) + np.asarray(z_edges[:-1])) / 2
    return {"bulk": bulk, "z_mm": [round(float(v) * 1e3, 4) for v in z], "flux_kw_m2": [round(v / 1e3, 3) for v in flux],
            "t_wall_k": [round(v, 3) for v in tw], "t_coolant_k": [round(v, 3) for v in tc], "u_rel": [round(v, 4) for v in u]}


def profile(case: Path) -> dict:
    case = Path(case)
    time = max((d.name for d in case.iterdir() if d.name.isdigit()), key=int)
    mesh = case / "constant/fluid/polyMesh"
    t = (mesh / "points").read_text()
    pts = _vectors(t, _after_header(t))
    t = (mesh / "faces").read_text()
    n_faces, b = _body(t, _after_header(t))
    faces = np.array(re.sub(r"\d+\(", " ", b).replace(")", " ").split(), dtype=int).reshape(n_faces, 4)  # hexahedra only
    t = (mesh / "owner").read_text()
    owner = _scalars(t, _after_header(t)).astype(int)
    t = (mesh / "neighbour").read_text()
    neigh = _scalars(t, _after_header(t)).astype(int)
    s0, nf = _patches((mesh / "boundary").read_text())["fluid_to_solid"]
    p = pts[faces]
    fc = p.mean(1)
    sf = 0.5 * np.cross(p[:, 2] - p[:, 0], p[:, 3] - p[:, 1])  # outward from the owner cell
    area = np.linalg.norm(sf, axis=1)
    n_cells = int(owner.max()) + 1
    vol, cz, wsum = np.zeros(n_cells), np.zeros(n_cells), np.zeros(n_cells)
    flux = (fc * sf).sum(1) / 3
    ni = len(neigh)
    np.add.at(vol, owner, flux)
    np.add.at(vol, neigh, -flux[:ni])
    np.add.at(cz, owner, fc[:, 2] * area)
    np.add.at(wsum, owner, area)
    np.add.at(cz, neigh, (fc[:, 2] * area)[:ni])
    np.add.at(wsum, neigh, area[:ni])
    cz /= wsum
    f = case / time / "fluid"
    tt = (f / "T").read_text()
    temp = _scalars(tt, tt.index("internalField"))
    ut = (f / "U").read_text()
    ux = _vectors(ut, ut.index("internalField"))[:, 0]
    q = _patch_value((f / "wallHeatFlux").read_text(), "fluid_to_solid")
    tw = _patch_value(tt, "fluid_to_solid")
    w_area, w_z, w_nz = area[s0:s0 + nf], fc[s0:s0 + nf, 2], np.abs(sf[s0:s0 + nf, 2]) / area[s0:s0 + nf]
    z0, z1 = pts[:, 2].min(), pts[:, 2].max()
    levels = np.unique(np.round(cz, 9))
    edges = np.concatenate([[z0], (levels[1:] + levels[:-1]) / 2, [z1]])
    side, floor = w_nz < 0.5, (w_nz > 0.99) & (w_z < z0 + 1e-7)
    layer = lambda z: np.clip(np.searchsorted(edges, z) - 1, 0, len(levels) - 1)
    out = layer_profile(edges - z0, layer(cz), np.where(side, layer(w_z), -1), len(levels), vol, ux, temp, w_area, q, tw)
    bulk = out.pop("bulk")
    qs, qf = float(q[side] @ w_area[side]), float(q[floor] @ w_area[floor])
    out.update({"source": str(case), "time": time, "n_cells_fluid": n_cells, "fin_height_mm": round(float(z1 - z0) * 1e3, 4),
                "heat_fin_wall_w": round(qs, 7), "heat_floor_w": round(qf, 7), "floor_fraction": round(qf / (qs + qf), 4),
                "area_fin_wall_mm2": round(float(w_area[side].sum()) * 1e6, 5), "area_floor_mm2": round(float(w_area[floor].sum()) * 1e6, 5),
                "t_floor_k": round(float(tw[floor] @ w_area[floor] / w_area[floor].sum() - bulk), 3),
                "t_fin_wall_mean_k": round(float(tw[side] @ w_area[side] / w_area[side].sum() - bulk), 3)})
    return out


def plot(data: dict, out: Path) -> Path:
    from tools import plotstyle as ps
    pin, st = data[PIN], data[STRAIGHT]
    fig, axes = ps.figure(4.3, 1, 3, sharey=True)
    for ax, d, title in ((axes[0], pin, "Circular pins"), (axes[1], st, "Straight fins")):
        z, tw, tc = np.array(d["z_mm"]), np.array(d["t_wall_k"]), np.array(d["t_coolant_k"])
        ax.fill_betweenx(z, tc, tw, color=ps.FAINT, alpha=0.6, lw=0)
        ax.plot(tw, z, color=ps.COPPER, lw=2.4)
        ax.plot(tc, z, color=ps.BLUE, lw=2.4)
        ax.axvline(0, color=ps.MUTED, lw=0.8)
        ax.set_title(title, loc="left")
        ax.set_xlim(-6.5, 9.5)
        ax.set_xlabel("Temperature above\nmean coolant (K)")
    axes[0].set_ylabel("Height above the channel floor (mm)")
    axes[0].set_ylim(0, pin["fin_height_mm"])
    fall = lambda d: d["t_wall_k"][0] - d["t_wall_k"][-1]
    axes[0].text(9.2, 3.3, f"fin wall\nfalls {fall(pin):.1f} K\nroot to tip", color=ps.COPPER, fontsize=ps.SMALL, ha="right", va="center")
    axes[0].text(-6.2, 1.0, "coolant at\nthat height", color=ps.BLUE, fontsize=ps.SMALL, ha="left", va="center")
    axes[1].text(-6.2, 2.0, f"fin wall\nfalls {fall(st):.1f} K", color=ps.COPPER, fontsize=ps.SMALL, ha="left", va="center")
    ax = axes[2]
    ax.plot(pin["flux_kw_m2"], pin["z_mm"], color=ps.ACCENT, lw=2.4, label="Pins")
    ax.plot(st["flux_kw_m2"], st["z_mm"], color=ps.INK, lw=2.4, ls="--", label="Straight")
    ax.set_title("Heat flux at the fin wall", loc="left")
    ax.set_xlim(0, 48)
    ax.set_xlabel("Heat flux (kW/m²)\n ")
    ax.legend(loc="center left", bbox_to_anchor=(0.02, 0.5))
    ps.save(fig, out)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", default="runs/level3")
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--plot-only", action="store_true")
    a = ap.parse_args(argv)
    out = Path(a.out)
    if not a.plot_only:
        data = {k: profile(Path(a.runs) / v) for k, v in CASES.items()}
        for k, v in data.items():
            v["source"] = "runs/level3/" + CASES[k]
        (out / "height_profiles.json").write_text(json.dumps(data, separators=(",", ":")) + "\n")
    print(plot(json.loads((out / "height_profiles.json").read_text()), out / "height_profiles.png"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
