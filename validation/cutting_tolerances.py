"""Cutting tolerances, tip clearance under the lid, and blocked channels on the representative 1 kW plate (investigation 018).

    uv run python validation/cutting_tolerances.py          # verify saved results (seconds)
    uv run python validation/cutting_tolerances.py --run    # solve all cases and write validation/cutting_tolerances.json

Uses the picked straight skived copper fins (0.21 / 0.20 / 4.00 mm) on the 50 x 50 mm plate of examples/plate_1kw.yaml.
Every solve is checked against the existing confidence limits (no limit loosened):
- 2D CFD: mesh refinement < 1%, linear residual < 1e-10, energy/base-flux balance < 1e-3, Re < 2000, SICN > 0.3
- 3D plate: mesh refinement < 1%, heat balance < 1e-9
"""
import argparse
import json
import math
import sys
import tempfile
from pathlib import Path

import gmsh
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as sla
from skfem import Basis, BilinearForm, ElementTriP2, FacetBasis, Functional, LinearForm, MeshTri, asm, condense, solve
from skfem.helpers import dot, grad

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import run_plate as rp  # noqa: E402
from tools.check_confidence import LIMITS, run_failures  # noqa: E402
from tools.fluids import fluid_props  # noqa: E402
from tools.mesh import mesh as mesh_level1  # noqa: E402
from tools.plate import CELL_M, LAYERS, _edges, effective_h, interface_resistance, one_stream  # noqa: E402
from tools.run_cfd import run_cfd  # noqa: E402
from tools.types import RE_LAMINAR_LIMIT, Design, Fluid, Requirements, require_positive  # noqa: E402

OUT = Path(__file__).with_suffix(".json")
STUDY = ROOT / "examples/output/plate_1kw/results.json"

# Committed rule limits from investigations/018-tolerances-and-blocked-channels.md (2027-01-01).
RULE_LIMITS = {
    "dp_max_pa": 6000.0,            # 5.0 kPa fin allocation + 20%
    "even_judged_max_mk_w": 22.0,   # must requirement (ASSUMPTIONS N9)
    "hottest_rise_max_mk_w": 2.0,   # +2.0 K at 1 kW on either source
    "center_cost_max_pct": 10.0,    # ASSUMPTIONS N15 resolution
    "cfd_linear_residual_max": 1e-10,
    "cfd_energy_error_max": 1e-3,
    "mesh_change_max_pct": 1.0,
    "plate_heat_balance_max": 1e-9,
}

GAP_DELTAS_MM = (-0.05, -0.03, -0.02, -0.01, 0.0, 0.01, 0.02, 0.03, 0.05)
TIP_CLEARANCES_MM = (0.0, 0.02, 0.05, 0.10, 0.20, 0.30, 0.50)
BLOCKED_COUNTS = (1, 2, 6)  # 0.83%, 1.65%, 4.96% of 121 channels (~1%, 2%, 5%)
WIDER_GAPS_MM = (0.21, 0.22, 0.23, 0.24, 0.25, 0.26)


@BilinearForm
def _laplace(u, v, _):
    return dot(grad(u), grad(v))


@BilinearForm
def _mass(u, v, _):
    return u * v


@LinearForm
def _unit(v, _):
    return 1.0 * v


@Functional
def _dtdy(w):
    return w["temp"].grad[1]


def _check_finite_nonneg(**kwargs):
    for name, value in kwargs.items():
        if not math.isfinite(value) or value < 0:
            raise ValueError(f"{name} must be finite and >= 0, got {value!r}")


def _mesh_tip_clearance(design: Design, base_m: float, tip_clearance_m: float, out_dir: Path, cells: int = 8) -> dict:
    """Conformal 2D unit-cell mesh with an optional fluid bypass gap `tip_clearance_m` above the fin tips."""
    require_positive(w_ch_m=design.w_ch_m, t_fin_m=design.t_fin_m, base_m=base_m, cells=cells)
    _check_finite_nonneg(h_fin_m=design.h_fin_m, tip_clearance_m=tip_clearance_m)
    if design.h_fin_m + tip_clearance_m <= 0:
        raise ValueError("h_fin_m + tip_clearance_m must be > 0")

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    mm = 1e3
    t2, w2 = design.t_fin_m / 2 * mm, design.w_ch_m / 2 * mm
    p2 = t2 + w2
    tb, h, c = base_m * mm, design.h_fin_m * mm, tip_clearance_m * mm
    h_bulk = min(w2, t2 * 2) / cells
    h_tip = min(h_bulk, c / cells) if c > 0 else h_bulk

    gmsh.initialize()
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        occ = gmsh.model.occ
        base = occ.addRectangle(0, 0, 0, p2, tb)
        tools_shapes = []
        if h > 0:
            tools_shapes.append((2, occ.addRectangle(0, tb, 0, t2, h)))
            tools_shapes.append((2, occ.addRectangle(t2, tb, 0, w2, h)))
        if c > 0:
            tools_shapes.append((2, occ.addRectangle(0, tb + h, 0, p2, c)))
        occ.fragment([(2, base)], tools_shapes)
        occ.synchronize()

        if c > 0 and h_tip < h_bulk * (1 - 1e-6):
            gmsh.option.setNumber("Mesh.MeshSizeFromPoints", 0)
            gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 0)
            gmsh.option.setNumber("Mesh.MeshSizeExtendFromBoundary", 0)
            box = gmsh.model.mesh.field.add("Box")
            gmsh.model.mesh.field.setNumber(box, "VIn", h_tip)
            gmsh.model.mesh.field.setNumber(box, "VOut", h_bulk)
            gmsh.model.mesh.field.setNumber(box, "XMin", -1.0)
            gmsh.model.mesh.field.setNumber(box, "XMax", p2 + 1.0)
            gmsh.model.mesh.field.setNumber(box, "YMin", max(tb, tb + h - max(2 * c, w2)))
            gmsh.model.mesh.field.setNumber(box, "YMax", tb + h + c + 1.0)
            gmsh.model.mesh.field.setNumber(box, "Thickness", max(0.5, 4 * c))
            gmsh.model.mesh.field.setAsBackgroundMesh(box)
        else:
            gmsh.option.setNumber("Mesh.MeshSizeMax", h_tip)
            gmsh.option.setNumber("Mesh.MeshSizeMin", h_tip)

        gmsh.model.mesh.generate(2)
        tags, coords, _ = gmsh.model.mesh.getNodes()
        _, etags, conn = gmsh.model.mesh.getElements(2)
        quality = np.asarray(gmsh.model.mesh.getElementQualities(etags[0], "minSICN"))
    finally:
        gmsh.finalize()

    idx = np.zeros(int(tags.max()) + 1, dtype=np.int64)
    idx[tags.astype(np.int64)] = np.arange(len(tags))
    p = coords.reshape(-1, 3)[:, :2].T / mm
    t = idx[conn[0].astype(np.int64)].reshape(-1, 3).T
    centroid = p[:, t].mean(axis=1)
    tb_m, h_m, t2_m = base_m, design.h_fin_m, design.t_fin_m / 2
    if h_m == 0:
        fluid = centroid[1] > tb_m
        tip = fluid.copy()
    else:
        tip = centroid[1] > tb_m + h_m
        fluid = tip | ((centroid[0] > t2_m) & (centroid[1] > tb_m))
    path = out_dir / "mesh.npz"
    np.savez(path, p=p, t=t, fluid=fluid, tip=tip)
    return {
        "path": path, "n_nodes": int(p.shape[1]), "n_elements": int(t.shape[1]),
        "n_fluid_elements": int(fluid.sum()), "n_tip_elements": int(tip.sum()),
        "min_quality_sicn": float(quality.min()), "mean_quality_sicn": float(quality.mean()),
    }


def solve_tip_clearance(design: Design, req: Requirements, fluid: Fluid, tip_clearance_m: float,
                        out_dir: Path, cells: int = 8) -> dict:
    """2D fully developed laminar conjugate solve with uniform tip clearance `tip_clearance_m` under an adiabatic lid."""
    require_positive(w_ch_m=design.w_ch_m, t_fin_m=design.t_fin_m, flow_lpm=design.flow_lpm,
                     heat_load_w=req.heat_load_w, footprint_width_m=req.footprint_width_m,
                     flow_length_m=req.flow_length_m, base_thickness_m=req.base_thickness_m,
                     solid_k=req.solid_k, rho=fluid.rho, cp=fluid.cp, k=fluid.k, mu=fluid.mu)
    _check_finite_nonneg(h_fin_m=design.h_fin_m, tip_clearance_m=tip_clearance_m)
    if design.h_fin_m + tip_clearance_m <= 0:
        raise ValueError("h_fin_m + tip_clearance_m must be > 0")

    info = _mesh_tip_clearance(design, req.base_thickness_m, tip_clearance_m, out_dir, cells=cells)
    data = np.load(info["path"])
    m = MeshTri(np.ascontiguousarray(data["p"]), np.ascontiguousarray(data["t"]))
    fluid_el = np.nonzero(data["fluid"])[0]
    solid_el = np.nonzero(~data["fluid"])[0]
    tip_el = np.nonzero(data["tip"])[0]

    elem = ElementTriP2()
    basis = Basis(m, elem)
    basis_f = Basis(m, elem, elements=fluid_el)
    basis_s = Basis(m, elem, elements=solid_el)

    t2, tb, h, c = design.t_fin_m / 2, req.base_thickness_m, design.h_fin_m, tip_clearance_m
    half_pitch = t2 + design.w_ch_m / 2
    tol = 1e-6 * min(half_pitch, c if c > 0 else half_pitch)
    n_ch = design.n_channels(req.footprint_width_m)
    vdot = design.flow_lpm / 60e3
    length = req.flow_length_m

    # --- momentum ---
    if h == 0:
        walls = m.facets_satisfying(
            lambda x: (np.abs(x[1] - tb) < tol) | (np.abs(x[1] - (tb + c)) < tol)
        )
        p_wet_half = 2.0 * half_pitch
    elif c == 0:
        walls = m.facets_satisfying(
            lambda x: ((np.abs(x[0] - t2) < tol) & (x[1] > tb - tol))
            | ((np.abs(x[1] - tb) < tol) & (x[0] > t2 - tol))
            | ((np.abs(x[1] - (tb + h)) < tol) & (x[0] > t2 - tol))
        )
        p_wet_half = design.w_ch_m + h
    else:
        walls = m.facets_satisfying(
            lambda x: ((np.abs(x[1] - tb) < tol) & (x[0] > t2 - tol))
            | ((np.abs(x[0] - t2) < tol) & (x[1] > tb - tol) & (x[1] < tb + h + tol))
            | ((np.abs(x[1] - (tb + h)) < tol) & (x[0] < t2 + tol))
            | (np.abs(x[1] - (tb + h + c)) < tol)
        )
        # floor (w/2) + fin side (h) + fin tip (t/2) + lid (p/2) = h + p
        p_wet_half = h + 2.0 * half_pitch

    wall_dofs = basis.get_dofs(facets=walls).all()
    free = np.setdiff1d(basis.get_dofs(elements=fluid_el).all(), wall_dofs)
    fixed = np.setdiff1d(np.arange(basis.N), free)
    k_f, m_f, f_f = asm(_laplace, basis_f), asm(_mass, basis_f), asm(_unit, basis_f)
    u = solve(*condense(k_f, f_f, D=fixed))
    int_u = float(f_f @ u)
    area_fluid_half = design.w_ch_m / 2 * h + half_pitch * c
    w_mean = vdot / (2 * n_ch * area_fluid_half)
    dh = 4.0 * area_fluid_half / p_wet_half
    reynolds = fluid.rho * w_mean * dh / fluid.mu
    if reynolds > RE_LAMINAR_LIMIT:
        raise ValueError(f"Reynolds number {reynolds:.0f} exceeds laminar limit {RE_LAMINAR_LIMIT:.0f}")
    grad_p = fluid.mu * vdot / (2 * n_ch * int_u)
    dp = grad_p * length

    if c == 0:
        bypass_fraction = 0.0
    elif h == 0:
        bypass_fraction = 1.0
    else:
        f_tip = asm(_unit, Basis(m, elem, elements=tip_el))
        bypass_fraction = float((f_tip @ u) / int_u)

    # --- energy ---
    q_cell_per_len = req.heat_load_w / (2 * n_ch * length)
    flux = q_cell_per_len / half_pitch
    dtdx = req.heat_load_w / (fluid.rho * fluid.cp * vdot * length)
    bottom = m.facets_satisfying(lambda x: np.abs(x[1]) < tol)
    fb_bottom = FacetBasis(m, elem, facets=bottom)
    b_bottom = asm(_unit, fb_bottom)
    a = req.solid_k * asm(_laplace, basis_s) + fluid.k * k_f
    rhs = flux * b_bottom - fluid.rho * fluid.cp * dtdx * (grad_p / fluid.mu) * (m_f @ u)
    pin = np.array([basis.nodal_dofs[0, 0]])
    temp = solve(*condense(a, rhs, D=pin))
    residual = a @ temp - rhs
    energy_residual = abs(float(residual[pin[0]])) / q_cell_per_len
    linear_residual = float(np.linalg.norm(np.delete(residual, pin)) / np.linalg.norm(rhs))
    recovered = -req.solid_k * float(_dtdy.assemble(fb_bottom, temp=fb_bottom.interpolate(temp)))
    base_flux_error = recovered / q_cell_per_len - 1.0
    temp -= float(u @ (m_f @ temp)) / int_u

    coolant_rise = req.heat_load_w / (fluid.rho * fluid.cp * vdot)
    base_avg = float(b_bottom @ temp) / half_pitch
    r_th = (base_avg + coolant_rise / 2.0) / req.heat_load_w
    heated_area = n_ch * (2.0 * half_pitch) * length
    cap = fluid.rho * fluid.cp * vdot
    h_eff = effective_h(r_th, heated_area, req.base_thickness_m, req.solid_k, cap)

    return {
        "tip_clearance_mm": tip_clearance_m * 1e3,
        "n_channels": n_ch,
        "reynolds": float(reynolds),
        "dp_pa": float(dp),
        "bypass_fraction": float(bypass_fraction),
        "r_th_k_per_w": float(r_th),
        "h_eff_w_m2k": float(h_eff),
        "n_dofs": int(basis.N),
        "min_quality_sicn": info["min_quality_sicn"],
        "linear_residual_rel": linear_residual,
        "energy_residual_rel": energy_residual,
        "base_flux_error_rel": float(base_flux_error),
    }


def blocked_dp_pa(dp_nominal_pa: float, n_channels: int, n_blocked: int, constant_flow: bool = True) -> float:
    """Fin pressure drop with `n_blocked` of `n_channels` completely blocked, open channels sharing equal header pressure."""
    require_positive(dp_nominal_pa=dp_nominal_pa, n_channels=n_channels)
    if not isinstance(n_blocked, int) or n_blocked < 0 or n_blocked >= n_channels:
        raise ValueError(f"n_blocked must be an int in [0, {n_channels}), got {n_blocked!r}")
    if not constant_flow:
        return float(dp_nominal_pa)
    return float(dp_nominal_pa * n_channels / (n_channels - n_blocked))


def solve_blocked_plate(h_eff: float, capacity: float, width_m: float, length_m: float, base_m: float, solid_k: float,
                        source_width_m: float, source_length_m: float, n_channels: int, blocked_indices: tuple[int, ...],
                        constant_flow: bool = True, cell_x_m: float = CELL_M, sub_y: int = 1, layers: int = LAYERS) -> dict:
    """Full-width 3D base conduction coupled to `n_channels` parallel coolant strips, with `blocked_indices` carrying zero flow and zero h_eff."""
    require_positive(h_eff=h_eff, capacity=capacity, width_m=width_m, length_m=length_m, base_m=base_m,
                     solid_k=solid_k, source_width_m=source_width_m, source_length_m=source_length_m,
                     n_channels=n_channels, cell_x_m=cell_x_m, sub_y=sub_y, layers=layers)
    if source_width_m > width_m + 1e-12 or source_length_m > length_m + 1e-12:
        raise ValueError("source does not fit on the finned area")
    if len(set(blocked_indices)) != len(blocked_indices):
        raise ValueError("duplicate blocked channel indices")
    for idx in blocked_indices:
        if not isinstance(idx, (int, np.integer)) or idx < 0 or idx >= n_channels:
            raise ValueError(f"blocked index {idx!r} out of range [0, {n_channels})")
    n_open = n_channels - len(blocked_indices)
    if n_open <= 0:
        raise ValueError("cannot block all channels")

    x_pts = (0.0, (length_m - source_length_m) / 2.0, (length_m + source_length_m) / 2.0, length_m)
    xf = _edges(x_pts, cell_x_m, even_segment=1)
    yf = np.linspace(0.0, width_m, n_channels * sub_y + 1)
    dx, dy, dz = np.diff(xf), np.diff(yf), base_m / layers
    x, y = xf[:-1] + dx / 2.0, yf[:-1] + dy / 2.0
    nx, ny, nz = x.size, y.size, layers

    # Exact area-overlap fraction of each (x, y) cell with the centered rectangular heat source.
    x_lo, x_hi = (length_m - source_length_m) / 2.0, (length_m + source_length_m) / 2.0
    y_lo, y_hi = (width_m - source_width_m) / 2.0, (width_m + source_width_m) / 2.0
    fx = np.clip(np.minimum(xf[1:], x_hi) - np.maximum(xf[:-1], x_lo), 0.0, None) / dx
    fy = np.clip(np.minimum(yf[1:], y_hi) - np.maximum(yf[:-1], y_lo), 0.0, None) / dy
    hot_frac = fx[:, None] * fy[None, :]
    area = dx[:, None] * dy[None, :]

    open_ch = np.ones(n_channels, dtype=bool)
    if blocked_indices:
        open_ch[list(blocked_indices)] = False
    open_y = np.repeat(open_ch, sub_y)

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

    link(cell_id[:-1], cell_id[1:], (solid_k * dz * dy[None, :] / np.diff(x)[:, None])[:, :, None])
    link(cell_id[:, :-1], cell_id[:, 1:], (solid_k * dz * dx[:, None] / np.diff(y)[None, :])[:, :, None])
    link(cell_id[:, :, :-1], cell_id[:, :, 1:], (solid_k * area / dz)[:, :, None])

    cap_per_ch = capacity / n_open if constant_flow else capacity / n_channels
    g_open = area / (1.0 / h_eff + dz / (2.0 * solid_k))
    g = np.where(open_y[None, :], g_open, 0.0)
    stream = np.where(open_y[None, :], cap_per_ch / sub_y, 0.0) * np.ones((nx, 1))
    top = cell_id[:, :, -1]

    # Open coolant strips coupled to top copper cells; blocked coolant nodes pinned to 0 with g = 0.
    op = np.nonzero(open_y)[0]
    bl = np.nonzero(~open_y)[0]
    add(top[:, op], top[:, op], g[:, op])
    add(top[:, op], cool_id[:, op], -g[:, op] / 2.0)
    add(top[1:, op], cool_id[:-1, op], -g[1:, op] / 2.0)
    add(cool_id[:, op], cool_id[:, op], stream[:, op] + g[:, op] / 2.0)
    add(cool_id[:, op], top[:, op], -g[:, op])
    add(cool_id[1:, op], cool_id[:-1, op], g[1:, op] / 2.0 - stream[1:, op])
    if bl.size:
        add(cool_id[:, bl], cool_id[:, bl], 1.0)

    flux = 1.0 / (source_width_m * source_length_m)
    rhs = np.zeros(cell_id.size + cool_id.size)
    rhs[cell_id[:, :, 0]] = flux * area * hot_frac
    mat = sp.csc_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(rhs.size,) * 2)
    t = sla.spsolve(mat, rhs)
    under = t[cell_id[:, :, 0]] + flux * hot_frac * dz / (2.0 * solid_k)

    leaving = float((stream * t[cool_id])[-1, op].sum())
    applied = float((flux * area * hot_frac).sum())
    # Exact center interpolation at (x = length_m / 2, y = width_m / 2)
    ix = int(np.searchsorted(x, length_m / 2.0))
    iy = int(np.searchsorted(y, width_m / 2.0))
    if abs(y[iy - 1] - width_m / 2.0) < 1e-12:
        col = under[:, iy - 1]
    elif iy < ny and abs(y[iy] - width_m / 2.0) < 1e-12:
        col = under[:, iy]
    else:
        w_hi = (width_m / 2.0 - y[iy - 1]) / (y[iy] - y[iy - 1])
        col = (1.0 - w_hi) * under[:, iy - 1] + w_hi * under[:, iy]
    centre = float(0.5 * (col[ix - 1] + col[ix]))
    hot_cells = hot_frac > 0.5
    r_mean = float((under * area * hot_frac).sum() / (area * hot_frac).sum())
    r_max = float(under[hot_cells].max())
    return {
        "plate_centre": centre,
        "plate_mean": r_mean,
        "plate_hottest": r_max,
        "heat_balance_error": float((leaving - applied) / applied),
        "flow_ratio": float(n_open / n_channels) if not constant_flow else 1.0,
    }


def solve_blocked_channel_2d_crosscheck(design: Design, req: Requirements, fluid: Fluid, n_half_period: int,
                                        out_dir: Path, cells: int = 6) -> dict:
    """Multi-channel 2D conjugate cross-section: half a blocked channel (u=0, stagnant fluid) beside `n_half_period - 1` open channels.

    Period = 2 * n_half_period channels with 1 channel blocked (blocked fraction = 1 / (2 * n_half_period), e.g. n_half_period=10 -> 5%).
    Checks how much the outer faces of the two fins bordering a blocked channel reduce the hotspot vs setting h_eff = 0 over the full pitch.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    mm = 1e3
    w, tf, h, tb = design.w_ch_m * mm, design.t_fin_m * mm, design.h_fin_m * mm, req.base_thickness_m * mm
    pitch = w + tf
    # Domain x in [0, width_dom]:
    # [0, w/2]: half of blocked channel (0.5 blocked channel, stagnant u=0)
    # for k in 0..n_half_period-2: fin [w/2 + k*p, w/2 + k*p + tf], open channel [w/2 + k*p + tf, w/2 + (k+1)*p]
    # final fin: [w/2 + (n_half_period-1)*p, w/2 + (n_half_period-1)*p + tf]
    # final open half-channel: [w/2 + (n_half_period-1)*p + tf, n_half_period*p] (0.5 open channel)
    width_dom = n_half_period * pitch
    size = min(w / 2, tf) / cells

    gmsh.initialize()
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        occ = gmsh.model.occ
        base = occ.addRectangle(0, 0, 0, width_dom, tb)
        parts = [(2, occ.addRectangle(0, tb, 0, w / 2, h))]  # blocked half-channel
        for k in range(n_half_period - 1):
            x0 = w / 2 + k * pitch
            parts.append((2, occ.addRectangle(x0, tb, 0, tf, h)))
            parts.append((2, occ.addRectangle(x0 + tf, tb, 0, w, h)))
        x_end = w / 2 + (n_half_period - 1) * pitch
        parts.append((2, occ.addRectangle(x_end, tb, 0, tf, h)))
        parts.append((2, occ.addRectangle(x_end + tf, tb, 0, w / 2, h)))
        occ.fragment([(2, base)], parts)
        occ.synchronize()
        gmsh.option.setNumber("Mesh.MeshSizeMax", size)
        gmsh.option.setNumber("Mesh.MeshSizeMin", size)
        gmsh.model.mesh.generate(2)
        tags, coords, _ = gmsh.model.mesh.getNodes()
        _, etags, conn = gmsh.model.mesh.getElements(2)
        quality = np.asarray(gmsh.model.mesh.getElementQualities(etags[0], "minSICN"))
    finally:
        gmsh.finalize()

    idx = np.zeros(int(tags.max()) + 1, dtype=np.int64)
    idx[tags.astype(np.int64)] = np.arange(len(tags))
    p = coords.reshape(-1, 3)[:, :2].T / mm
    t = idx[conn[0].astype(np.int64)].reshape(-1, 3).T
    cx, cy = p[:, t].mean(axis=1)

    w_m, tf_m, p_m, tb_m, h_m = design.w_ch_m, design.t_fin_m, design.w_ch_m + design.t_fin_m, req.base_thickness_m, design.h_fin_m
    blocked_fl = (cy > tb_m) & (cx < w_m / 2)
    open_fl = np.zeros_like(blocked_fl)
    for k in range(n_half_period - 1):
        xa = w_m / 2 + k * p_m + tf_m
        xb = xa + w_m
        open_fl |= (cy > tb_m) & (cx > xa) & (cx < xb)
    xa_last = w_m / 2 + (n_half_period - 1) * p_m + tf_m
    open_fl |= (cy > tb_m) & (cx > xa_last)
    all_fl = blocked_fl | open_fl
    solid = ~all_fl

    m = MeshTri(np.ascontiguousarray(p), np.ascontiguousarray(t))
    elem = ElementTriP2()
    basis = Basis(m, elem)
    basis_open = Basis(m, elem, elements=np.nonzero(open_fl)[0])
    basis_fl = Basis(m, elem, elements=np.nonzero(all_fl)[0])
    basis_s = Basis(m, elem, elements=np.nonzero(solid)[0])

    # Momentum only in open channels (blocked channel and solid have u = 0)
    tol = 1e-6 * w_m
    non_open_dofs = basis.get_dofs(elements=np.nonzero(~open_fl)[0]).all()
    top_walls = m.facets_satisfying(lambda x: np.abs(x[1] - (tb_m + h_m)) < tol)
    wall_dofs = np.union1d(non_open_dofs, basis.get_dofs(facets=top_walls).all())
    open_dofs = basis.get_dofs(elements=np.nonzero(open_fl)[0]).all()
    free = np.setdiff1d(open_dofs, wall_dofs)
    fixed = np.setdiff1d(np.arange(basis.N), free)

    k_open, m_open, f_open = asm(_laplace, basis_open), asm(_mass, basis_open), asm(_unit, basis_open)
    u = solve(*condense(k_open, f_open, D=fixed))
    int_u = float(f_open @ u)

    n_ch = design.n_channels(req.footprint_width_m)
    vdot = design.flow_lpm / 60e3
    # This half-period covers n_half_period pitches out of n_ch total pitches on the plate.
    vdot_dom = vdot * (n_half_period / n_ch)
    grad_p = fluid.mu * vdot_dom / int_u
    dp = grad_p * req.flow_length_m

    # Energy across solid + stagnant blocked fluid + open flowing channels
    k_fl = asm(_laplace, basis_fl)
    dom_w = width_dom / mm
    q_dom_per_len = req.heat_load_w * (n_half_period / n_ch) / req.flow_length_m
    flux = q_dom_per_len / dom_w
    dtdx = req.heat_load_w / (fluid.rho * fluid.cp * vdot * req.flow_length_m)
    bottom = m.facets_satisfying(lambda x: np.abs(x[1]) < tol)
    fb_bottom = FacetBasis(m, elem, facets=bottom)
    b_bottom = asm(_unit, fb_bottom)
    a = req.solid_k * asm(_laplace, basis_s) + fluid.k * k_fl
    rhs = flux * b_bottom - fluid.rho * fluid.cp * dtdx * (grad_p / fluid.mu) * (m_open @ u)
    pin = np.array([basis.nodal_dofs[0, 0]])
    temp = solve(*condense(a, rhs, D=pin))
    residual = a @ temp - rhs
    linear_residual = float(np.linalg.norm(np.delete(residual, pin)) / np.linalg.norm(rhs))
    recovered = -req.solid_k * float(_dtdy.assemble(fb_bottom, temp=fb_bottom.interpolate(temp)))
    base_flux_error = recovered / q_dom_per_len - 1.0
    temp -= float(u @ (m_open @ temp)) / int_u

    coolant_rise = req.heat_load_w / (fluid.rho * fluid.cp * vdot)
    base_avg = float(b_bottom @ temp) / dom_w
    bottom_dofs = basis.get_dofs(facets=bottom).all()
    base_max = float(temp[bottom_dofs].max())
    r_th_avg = (base_avg + coolant_rise / 2.0) / req.heat_load_w
    r_th_peak_mid = (base_max + coolant_rise / 2.0) / req.heat_load_w
    return {
        "n_half_period": n_half_period,
        "blocked_fraction": 0.5 / n_half_period,
        "dp_pa": float(dp),
        "r_th_avg_k_per_w": float(r_th_avg),
        "r_th_peak_mid_k_per_w": float(r_th_peak_mid),
        "local_peak_over_avg_k": float(base_max - base_avg),
        "min_quality_sicn": float(quality.min()),
        "linear_residual_rel": linear_residual,
        "base_flux_error_rel": float(base_flux_error),
    }


def evaluate_rule(baseline: dict, cases: list[dict]) -> dict:
    """Apply the committed 018 rule without loosening any limit."""
    triggers = []
    for c in cases:
        if c["dp_pa"] > RULE_LIMITS["dp_max_pa"]:
            triggers.append(f"{c['name']}: pressure {c['dp_pa'] / 1e3:.2f} kPa > {RULE_LIMITS['dp_max_pa'] / 1e3:.1f} kPa")
        if c["even_judged_mk_w"] > RULE_LIMITS["even_judged_max_mk_w"]:
            triggers.append(f"{c['name']}: design-case judged center {c['even_judged_mk_w']:.2f} mK/W > {RULE_LIMITS['even_judged_max_mk_w']:.0f} mK/W (must)")
        d_even = c["even_hottest_mk_w"] - baseline["even_hottest_mk_w"]
        if d_even > RULE_LIMITS["hottest_rise_max_mk_w"]:
            triggers.append(f"{c['name']}: design-case hottest +{d_even:.2f} mK/W > +{RULE_LIMITS['hottest_rise_max_mk_w']:.1f} mK/W")
        d_chip = c["chip_hottest_mk_w"] - baseline["chip_hottest_mk_w"]
        if d_chip > RULE_LIMITS["hottest_rise_max_mk_w"]:
            triggers.append(f"{c['name']}: chip-size hottest +{d_chip:.2f} mK/W > +{RULE_LIMITS['hottest_rise_max_mk_w']:.1f} mK/W")
    return {"wider_gap_triggered": bool(triggers), "triggers": triggers}


def _plate_summary(cfg: rp.Config, fluid: Fluid, h_eff: float, dp_pa: float, flow_lpm: float | None = None) -> dict:
    """Evaluate design (even) and chip-size sources side-to-side, plus split flow."""
    c_cfg = cfg if flow_lpm is None else rp.Config(
        cfg.name, rp.replace(cfg.problem, flow_lpm=flow_lpm), cfg.sources, cfg.targets, cfg.limits, cfg.shown_at
    )
    out = {"dp_pa": float(dp_pa), "h_eff_w_m2k": float(h_eff)}
    for src_name, src in c_cfg.sources.items():
        r = rp.case(c_cfg, fluid, src, "side", h_eff)
        out[src_name] = {
            "centre_mk_w": r["centre"] * 1e3,
            "mean_mk_w": (r["plate_mean"] + r["interface"]) * 1e3,
            "hottest_mk_w": r["hottest"] * 1e3,
            "judged_mk_w": r["judged"] * 1e3,
            "centre_temp_c": c_cfg.problem.inlet_temp_c + c_cfg.problem.heat_load_w * r["centre"],
            "hottest_temp_c": c_cfg.problem.inlet_temp_c + c_cfg.problem.heat_load_w * r["hottest"],
            "heat_balance_error": r["heat_balance_error"],
        }
    return out


def _solve_l1(gap_mm: float, fin_mm: float, height_mm: float, cfg: rp.Config, fluid: Fluid, workdir: Path, cells: int = 8) -> dict:
    req, flow = one_stream(cfg.problem, "side")
    d = Design(gap_mm / 1e3, fin_mm / 1e3, height_mm / 1e3, flow)
    info = mesh_level1(d, req.base_thickness_m, workdir, cells_across_half_channel=cells)
    res = run_cfd(d, req, fluid, info.path, workdir)
    if failed := run_failures(res, info.min_quality_sicn):
        raise ValueError(f"{d.design_id} failed checks: {'; '.join(failed)}")
    if res.linear_residual_rel >= RULE_LIMITS["cfd_linear_residual_max"]:
        raise ValueError(f"{d.design_id} linear residual {res.linear_residual_rel:.2e} >= 1e-10")
    if abs(res.base_flux_error_rel) >= RULE_LIMITS["cfd_energy_error_max"]:
        raise ValueError(f"{d.design_id} base flux error {res.base_flux_error_rel:.2e} >= 1e-3")
    area = d.n_channels(cfg.problem.width_m) * (d.w_ch_m + d.t_fin_m) * cfg.problem.length_m
    h_eff = effective_h(res.r_th_k_per_w, area, cfg.problem.base_m, cfg.problem.solid_k, rp.capacity(cfg.problem, fluid))
    return {
        "gap_mm": gap_mm, "fin_mm": fin_mm, "height_mm": height_mm,
        "n_channels": res.n_channels, "reynolds": res.reynolds,
        "r_th_cfd_k_per_w": res.r_th_k_per_w, "linear_residual_rel": res.linear_residual_rel,
        "base_flux_error_rel": res.base_flux_error_rel, "min_quality_sicn": info.min_quality_sicn,
        **_plate_summary(cfg, fluid, h_eff, res.dp_pa),
    }


def _blocked_indices(n_channels: int, count: int, pattern: str) -> tuple[int, ...]:
    if pattern == "clustered":
        start = (n_channels - count) // 2
        return tuple(range(start, start + count))
    if pattern == "scattered":
        # Evenly spread inside the plate, symmetric about the middle
        step = n_channels / count
        return tuple(int(round((i + 0.5) * step - 0.5)) for i in range(count))
    raise ValueError(f"unknown pattern {pattern!r}")


def run_study() -> dict:
    cfg = rp.load(ROOT / "examples/plate_1kw.yaml")
    fluid = fluid_props(cfg.problem.coolant, cfg.problem.inlet_temp_c)
    req, flow = one_stream(cfg.problem, "side")
    p = cfg.problem
    cap = rp.capacity(p, fluid)

    with tempfile.TemporaryDirectory(prefix="cuttol_") as tmp:
        work = Path(tmp)

        # --- Baseline ---
        baseline = _solve_l1(0.21, 0.20, 4.00, cfg, fluid, work / "base")
        pick_design = Design(0.21e-3, 0.20e-3, 4.00e-3, flow)
        h_eff_0 = baseline["h_eff_w_m2k"]
        dp_0 = baseline["dp_pa"]
        n_ch_0 = baseline["n_channels"]

        # --- 1. Gap tolerance sweep (fixed pitch and fixed fin thickness) ---
        gaps_fixed_pitch = []
        gaps_fixed_fin = []
        for delta in GAP_DELTAS_MM:
            tag = f"{delta:+.2f}".replace("+", "p").replace("-", "m").replace(".", "")
            r_fp = _solve_l1(round(0.21 + delta, 4), round(0.20 - delta, 4), 4.00, cfg, fluid, work / f"fp_{tag}")
            r_fp["delta_mm"] = delta
            # Also report fixed-dp flow reduction when narrower
            if delta < 0:
                flow_fixed_dp = p.flow_lpm * (dp_0 / r_fp["dp_pa"])
                r_fp["fixed_dp"] = {"flow_lpm": flow_fixed_dp, **_plate_summary(cfg, fluid, r_fp["h_eff_w_m2k"], dp_0, flow_lpm=flow_fixed_dp)}
            gaps_fixed_pitch.append(r_fp)

            r_ff = _solve_l1(round(0.21 + delta, 4), 0.20, 4.00, cfg, fluid, work / f"ff_{tag}")
            r_ff["delta_mm"] = delta
            if delta < 0:
                flow_fixed_dp = p.flow_lpm * (dp_0 / r_ff["dp_pa"])
                r_ff["fixed_dp"] = {"flow_lpm": flow_fixed_dp, **_plate_summary(cfg, fluid, r_ff["h_eff_w_m2k"], dp_0, flow_lpm=flow_fixed_dp)}
            gaps_fixed_fin.append(r_ff)

        # --- 2. Tip clearance under the lid ---
        tip_cases = []
        tip_mesh_checks = []
        for c_mm in TIP_CLEARANCES_MM:
            tag = f"c{int(round(c_mm * 1000)):03d}"
            tc = solve_tip_clearance(pick_design, req, fluid, c_mm / 1e3, work / f"tip_{tag}", cells=8)
            if tc["linear_residual_rel"] >= RULE_LIMITS["cfd_linear_residual_max"]:
                raise ValueError(f"tip c={c_mm} mm linear residual {tc['linear_residual_rel']:.2e}")
            if abs(tc["base_flux_error_rel"]) >= RULE_LIMITS["cfd_energy_error_max"]:
                raise ValueError(f"tip c={c_mm} mm flux error {tc['base_flux_error_rel']:.2e}")
            if tc["min_quality_sicn"] <= LIMITS["min_mesh_quality_sicn"]:
                raise ValueError(f"tip c={c_mm} mm quality {tc['min_quality_sicn']:.2f}")
            plate_c = _plate_summary(cfg, fluid, tc["h_eff_w_m2k"], tc["dp_pa"])
            # Adiabatic-bypass bound: channel flow = (1 - bypass_fraction) * flow at nominal h_eff_0
            flow_ch = p.flow_lpm * (1.0 - tc["bypass_fraction"])
            adiabatic_bound = _plate_summary(cfg, fluid, h_eff_0, tc["dp_pa"], flow_lpm=flow_ch)
            tip_cases.append({**tc, **plate_c, "adiabatic_bypass_bound": adiabatic_bound})

            if c_mm in (0.05, 0.10, 0.20, 0.50):
                tc_fine = solve_tip_clearance(pick_design, req, fluid, c_mm / 1e3, work / f"tip_{tag}_fine", cells=16)
                dr = 100.0 * abs(tc["r_th_k_per_w"] / tc_fine["r_th_k_per_w"] - 1.0)
                dd = 100.0 * abs(tc["dp_pa"] / tc_fine["dp_pa"] - 1.0)
                tip_mesh_checks.append({
                    "tip_clearance_mm": c_mm, "r_th_change_pct": dr, "dp_change_pct": dd,
                    "pass": dr < RULE_LIMITS["mesh_change_max_pct"] and dd < RULE_LIMITS["mesh_change_max_pct"],
                })

        # --- 3. Blocked channels (1%, 2%, 5% -> 1, 2, 6 of 121 channels) ---
        blocked_cases = []
        blocked_mesh_checks = []
        for count in BLOCKED_COUNTS:
            for pattern in ("scattered", "clustered"):
                if count == 1 and pattern == "scattered":
                    continue  # 1 blocked channel is identical for scattered and clustered
                indices = _blocked_indices(n_ch_0, count, pattern)
                for mode_name, const_flow in (("constant_flow", True), ("constant_dp", False)):
                    dp_b = blocked_dp_pa(dp_0, n_ch_0, count, constant_flow=const_flow)
                    row = {
                        "n_blocked": count,
                        "blocked_pct": 100.0 * count / n_ch_0,
                        "pattern": pattern,
                        "hydraulic_mode": mode_name,
                        "blocked_indices": list(indices),
                        "dp_pa": dp_b,
                    }
                    for src_name, src in cfg.sources.items():
                        r = solve_blocked_plate(
                            h_eff_0, cap, p.width_m, p.length_m, p.base_m, p.solid_k,
                            src[0], src[1], n_ch_0, indices, constant_flow=const_flow,
                        )
                        if abs(r["heat_balance_error"]) >= RULE_LIMITS["plate_heat_balance_max"]:
                            raise ValueError(f"blocked heat balance failed: {r['heat_balance_error']:.2e}")
                        iface = interface_resistance(p.interface_k_cm2_w, *src)
                        row[src_name] = {
                            "centre_mk_w": (r["plate_centre"] + iface) * 1e3,
                            "mean_mk_w": (r["plate_mean"] + iface) * 1e3,
                            "hottest_mk_w": (r["plate_hottest"] + iface) * 1e3,
                            "judged_mk_w": rp.judged(r["plate_centre"], iface, cfg.targets["allowance"]) * 1e3,
                            "centre_temp_c": p.inlet_temp_c + p.heat_load_w * (r["plate_centre"] + iface),
                            "hottest_temp_c": p.inlet_temp_c + p.heat_load_w * (r["plate_hottest"] + iface),
                            "heat_balance_error": r["heat_balance_error"],
                        }
                    blocked_cases.append(row)

        # Mesh refinement check on the hardest blocked case (6 clustered channels, constant flow, both sources)
        idx6 = _blocked_indices(n_ch_0, 6, "clustered")
        for src_name, src in cfg.sources.items():
            coarse = solve_blocked_plate(h_eff_0, cap, p.width_m, p.length_m, p.base_m, p.solid_k,
                                         src[0], src[1], n_ch_0, idx6, constant_flow=True, cell_x_m=CELL_M, sub_y=1)
            fine = solve_blocked_plate(h_eff_0, cap, p.width_m, p.length_m, p.base_m, p.solid_k,
                                       src[0], src[1], n_ch_0, idx6, constant_flow=True, cell_x_m=CELL_M / 2.0, sub_y=2)
            worst = 100.0 * max(abs(coarse[k] / fine[k] - 1.0) for k in ("plate_centre", "plate_mean", "plate_hottest"))
            blocked_mesh_checks.append({
                "case": f"6_clustered_{src_name}", "worst_change_pct": worst,
                "pass": worst < RULE_LIMITS["mesh_change_max_pct"],
            })

        # Multi-channel 2D conjugate cross-check of 1 blocked channel out of 20 (5% scattered)
        blocked_2d_check = solve_blocked_channel_2d_crosscheck(pick_design, req, fluid, n_half_period=10, out_dir=work / "blk2d", cells=6)

        # --- 4. Wider nominal gaps evaluated at nominal, -0.02 mm, and -0.05 mm ---
        wider_candidates = []
        for w_nom in WIDER_GAPS_MM:
            nom = _solve_l1(w_nom, 0.20, 4.00, cfg, fluid, work / f"w{int(round(w_nom * 1000))}_nom")
            # Worst-case narrower gap at fixed pitch (t grows by +delta) and fixed fin thickness (t = 0.20)
            m02_fp = _solve_l1(round(w_nom - 0.02, 4), 0.22, 4.00, cfg, fluid, work / f"w{int(round(w_nom * 1000))}_m02_fp")
            m02_ff = _solve_l1(round(w_nom - 0.02, 4), 0.20, 4.00, cfg, fluid, work / f"w{int(round(w_nom * 1000))}_m02_ff")
            m05_fp = _solve_l1(round(w_nom - 0.05, 4), 0.25, 4.00, cfg, fluid, work / f"w{int(round(w_nom * 1000))}_m05_fp")
            m05_ff = _solve_l1(round(w_nom - 0.05, 4), 0.20, 4.00, cfg, fluid, work / f"w{int(round(w_nom * 1000))}_m05_ff")
            wider_candidates.append({
                "nominal_gap_mm": w_nom,
                "nominal": nom,
                "center_cost_even_pct": 100.0 * (nom["even"]["centre_mk_w"] / baseline["even"]["centre_mk_w"] - 1.0),
                "center_cost_chip_pct": 100.0 * (nom["chip"]["centre_mk_w"] / baseline["chip"]["centre_mk_w"] - 1.0),
                "minus_002_fixed_pitch_dp_pa": m02_fp["dp_pa"],
                "minus_002_fixed_fin_dp_pa": m02_ff["dp_pa"],
                "minus_005_fixed_pitch_dp_pa": m05_fp["dp_pa"],
                "minus_005_fixed_fin_dp_pa": m05_ff["dp_pa"],
                "minus_002_within_5kpa": max(m02_fp["dp_pa"], m02_ff["dp_pa"]) <= 5000.0,
                "minus_005_within_6kpa": max(m05_fp["dp_pa"], m05_ff["dp_pa"]) <= 6000.0,
            })

        # --- 5. Level 1 mesh check on the narrowest gap (-0.05 mm, 0.16/0.25/4.00) ---
        narrow_prod = _solve_l1(0.16, 0.25, 4.00, cfg, fluid, work / "narrow_8", cells=8)
        narrow_fine = _solve_l1(0.16, 0.25, 4.00, cfg, fluid, work / "narrow_16", cells=16)
        narrow_mesh_check = {
            "design": "0.16/0.25/4.00",
            "r_th_change_pct": 100.0 * abs(narrow_prod["r_th_cfd_k_per_w"] / narrow_fine["r_th_cfd_k_per_w"] - 1.0),
            "dp_change_pct": 100.0 * abs(narrow_prod["dp_pa"] / narrow_fine["dp_pa"] - 1.0),
        }
        narrow_mesh_check["pass"] = (narrow_mesh_check["r_th_change_pct"] < RULE_LIMITS["mesh_change_max_pct"]
                                     and narrow_mesh_check["dp_change_pct"] < RULE_LIMITS["mesh_change_max_pct"])

    # --- Evaluate committed rule against reference scenarios ---
    base_metrics = {
        "dp_pa": baseline["dp_pa"],
        "even_judged_mk_w": baseline["even"]["judged_mk_w"],
        "even_hottest_mk_w": baseline["even"]["hottest_mk_w"],
        "chip_hottest_mk_w": baseline["chip"]["hottest_mk_w"],
    }

    def _pack(name: str, row: dict) -> dict:
        return {
            "name": name, "dp_pa": row["dp_pa"],
            "even_judged_mk_w": row["even"]["judged_mk_w"],
            "even_hottest_mk_w": row["even"]["hottest_mk_w"],
            "chip_hottest_mk_w": row["chip"]["hottest_mk_w"],
        }

    ref_cases = [
        _pack("gap -0.02 mm (fixed pitch)", next(r for r in gaps_fixed_pitch if r["delta_mm"] == -0.02)),
        _pack("gap +0.02 mm (fixed pitch)", next(r for r in gaps_fixed_pitch if r["delta_mm"] == 0.02)),
        _pack("gap -0.02 mm (fixed fin)", next(r for r in gaps_fixed_fin if r["delta_mm"] == -0.02)),
        _pack("gap +0.02 mm (fixed fin)", next(r for r in gaps_fixed_fin if r["delta_mm"] == 0.02)),
        _pack("tip clearance 0.10 mm", next(r for r in tip_cases if r["tip_clearance_mm"] == 0.10)),
        _pack("5% blocked scattered (const flow)", next(r for r in blocked_cases if r["n_blocked"] == 6 and r["pattern"] == "scattered" and r["hydraulic_mode"] == "constant_flow")),
        _pack("5% blocked clustered (const flow)", next(r for r in blocked_cases if r["n_blocked"] == 6 and r["pattern"] == "clustered" and r["hydraulic_mode"] == "constant_flow")),
        _pack("5% blocked clustered (const dp)", next(r for r in blocked_cases if r["n_blocked"] == 6 and r["pattern"] == "clustered" and r["hydraulic_mode"] == "constant_dp")),
    ]
    verdict = evaluate_rule(base_metrics, ref_cases)

    checks = {
        "narrow_gap_mesh": narrow_mesh_check,
        "tip_clearance_mesh": tip_mesh_checks,
        "blocked_plate_mesh": blocked_mesh_checks,
        "blocked_2d_crosscheck": blocked_2d_check,
    }
    all_checks_pass = (
        narrow_mesh_check["pass"]
        and all(c["pass"] for c in tip_mesh_checks)
        and all(c["pass"] for c in blocked_mesh_checks)
        and blocked_2d_check["linear_residual_rel"] < RULE_LIMITS["cfd_linear_residual_max"]
        and abs(blocked_2d_check["base_flux_error_rel"]) < RULE_LIMITS["cfd_energy_error_max"]
    )
    return {
        "rule_limits": RULE_LIMITS,
        "baseline": baseline,
        "gaps_fixed_pitch": gaps_fixed_pitch,
        "gaps_fixed_fin": gaps_fixed_fin,
        "tip_clearance": tip_cases,
        "blocked_channels": blocked_cases,
        "wider_candidates": wider_candidates,
        "verdict": verdict,
        "checks": checks,
        "all_checks_pass": all_checks_pass,
    }


def _print_report(data: dict) -> None:
    b = data["baseline"]
    print(f"Baseline (0.21/0.20/4.00 mm, n={b['n_channels']}): dp={b['dp_pa']/1e3:.2f} kPa, "
          f"even center={b['even']['centre_mk_w']:.2f} (judged {b['even']['judged_mk_w']:.2f}), "
          f"even hottest={b['even']['hottest_mk_w']:.2f}, chip hottest={b['chip']['hottest_mk_w']:.2f} mK/W")
    print("\n--- Gap tolerance (fixed pitch p = 0.41 mm, n = 121) ---")
    for r in data["gaps_fixed_pitch"]:
        print(f"  dw={r['delta_mm']:+.2f} mm (w={r['gap_mm']:.2f}, t={r['fin_mm']:.2f}): "
              f"dp={r['dp_pa']/1e3:.2f} kPa, even center/hot={r['even']['centre_mk_w']:.2f}/{r['even']['hottest_mk_w']:.2f}, "
              f"chip hot={r['chip']['hottest_mk_w']:.2f} mK/W")
    print("\n--- Gap tolerance (fixed fin t = 0.20 mm) ---")
    for r in data["gaps_fixed_fin"]:
        print(f"  dw={r['delta_mm']:+.2f} mm (w={r['gap_mm']:.2f}, n={r['n_channels']}): "
              f"dp={r['dp_pa']/1e3:.2f} kPa, even center/hot={r['even']['centre_mk_w']:.2f}/{r['even']['hottest_mk_w']:.2f}, "
              f"chip hot={r['chip']['hottest_mk_w']:.2f} mK/W")
    print("\n--- Tip clearance under lid ---")
    for r in data["tip_clearance"]:
        ad = r["adiabatic_bypass_bound"]
        print(f"  c={r['tip_clearance_mm']:.2f} mm: bypass={100*r['bypass_fraction']:.1f}%, dp={r['dp_pa']/1e3:.2f} kPa, "
              f"even center/hot={r['even']['centre_mk_w']:.2f}/{r['even']['hottest_mk_w']:.2f} "
              f"(adiab {ad['even']['centre_mk_w']:.2f}/{ad['even']['hottest_mk_w']:.2f}), "
              f"chip hot={r['chip']['hottest_mk_w']:.2f} (adiab {ad['chip']['hottest_mk_w']:.2f}) mK/W")
    print("\n--- Blocked channels ---")
    for r in data["blocked_channels"]:
        print(f"  {r['n_blocked']}/121 ({r['blocked_pct']:.2f}%) {r['pattern']:9s} {r['hydraulic_mode']:13s}: "
              f"dp={r['dp_pa']/1e3:.2f} kPa, even center/hot={r['even']['centre_mk_w']:.2f}/{r['even']['hottest_mk_w']:.2f}, "
              f"chip hot={r['chip']['hottest_mk_w']:.2f} mK/W")
    print("\n--- Wider nominal gaps ---")
    for r in data["wider_candidates"]:
        n = r["nominal"]
        print(f"  w={r['nominal_gap_mm']:.2f} mm: nom dp={n['dp_pa']/1e3:.2f} kPa, "
              f"-0.02 fp/ff={r['minus_002_fixed_pitch_dp_pa']/1e3:.2f}/{r['minus_002_fixed_fin_dp_pa']/1e3:.2f} kPa, "
              f"-0.05 fp/ff={r['minus_005_fixed_pitch_dp_pa']/1e3:.2f}/{r['minus_005_fixed_fin_dp_pa']/1e3:.2f} kPa, "
              f"center cost even/chip={r['center_cost_even_pct']:+.1f}%/{r['center_cost_chip_pct']:+.1f}%")
    print("\n--- Verdict ---")
    print(f"  Wider gap triggered: {data['verdict']['wider_gap_triggered']}")
    for t in data["verdict"]["triggers"]:
        print(f"    - {t}")
    print(f"  All checks pass: {data['all_checks_pass']}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", action="store_true", help="solve all cases and write validation/cutting_tolerances.json")
    args = ap.parse_args()
    if args.run:
        data = run_study()
        OUT.write_text(json.dumps(data, indent=2) + "\n")
    else:
        data = json.loads(OUT.read_text())
    _print_report(data)
    return 0 if data["all_checks_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
