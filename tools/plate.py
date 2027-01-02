"""plate: from the fins to the temperature under a heat source smaller than the plate.

Level 1 gives h_eff, fin roots to local coolant per base area (W/m2K), for heat spread evenly. This module adds what a real test
has: a rectangular source centred under the finned area, copper that spreads its heat, and coolant that warms along its path.

- Base: 3D conduction, adiabatic edges, even flux under the source, h_eff to the local coolant on top.
- Coolant: warms along its own strip of channels, with no mixing between strips.
- Flow path "side": in at one edge, out at the opposite one. "split": in along the centre line, out at both edges, half each way.
- Left out: conduction along the fins (ASSUMPTIONS N5), developing flow, manifolds, uneven flow between channels.

Finite volumes, second order, one direct solve of copper and coolant together, on the part that symmetry leaves. Resistances are
(underside temperature - inlet temperature) / heat, without any interface layer: add `interface_resistance` for that.
"""
from dataclasses import dataclass

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as sla

from .types import Requirements, require_positive

FLOW_PATHS = ("side", "split")
CELL_M = 1.25e-3
LAYERS = 8  # cells through the base


@dataclass(frozen=True)
class PlateResult:
    r_centre_k_per_w: float
    r_mean_k_per_w: float  # over the source
    r_max_k_per_w: float
    heat_balance_error: float  # (heat leaving with the coolant - heat applied) / heat applied


@dataclass(frozen=True)
class PlateProblem:
    """The plate and its operating point (SPEC Amendment 5). Heat sources are listed beside it, since they do not choose the fins."""
    heat_load_w: float
    width_m: float  # finned area, across the channels
    length_m: float  # finned area, along the channels
    base_m: float
    solid_k: float
    coolant: str
    inlet_temp_c: float
    flow_lpm: float
    fin_dp_pa: float  # what the fins may use
    other_dp_pa: float  # set aside for ports and manifolds
    interface_k_cm2_w: float


def one_stream(problem: PlateProblem, flow_path: str) -> tuple[Requirements, float]:
    """What the straight-fin models need for one coolant stream, and its flow in L/min. Side to side is the whole plate. Split flow
    is two half-length plates side by side, each with half the heat and half the flow, at the same pressure drop."""
    if flow_path not in FLOW_PATHS:
        raise ValueError(f"flow_path must be one of {FLOW_PATHS}, got {flow_path!r}")
    n = 2 if flow_path == "split" else 1
    req = Requirements(problem.heat_load_w / n, problem.width_m, problem.length_m / n, problem.base_m, problem.solid_k,
                       problem.inlet_temp_c, problem.fin_dp_pa, problem.coolant)
    return req, problem.flow_lpm / n


def effective_h(r_th_k_per_w: float, heated_area_m2: float, base_m: float, solid_k: float, capacity_w_k: float) -> float:
    """Fin-root to local-coolant conductance per base area (W/m2K): an even-heat resistance (base average to inlet) without its base
    conduction and its coolant warming. In developed laminar flow it depends on the fins, the coolant and the copper only."""
    require_positive(r_th_k_per_w=r_th_k_per_w, heated_area_m2=heated_area_m2, base_m=base_m, solid_k=solid_k, capacity_w_k=capacity_w_k)
    r_fins = r_th_k_per_w - base_m / (solid_k * heated_area_m2) - 1 / (2 * capacity_w_k)
    if r_fins <= 0:
        raise ValueError(f"{r_th_k_per_w:g} K/W is less than base conduction and coolant warming alone")
    return 1 / (r_fins * heated_area_m2)


def best_within(rows: list[dict], dp_limit_pa: float) -> dict:
    """The highest h_eff that fits the pressure limit. Resistance falls as h_eff rises under any heat source, so
    this is also the lowest resistance."""
    ok = [r for r in rows if r["dp_pa"] <= dp_limit_pa]
    if not ok:
        raise ValueError(f"no design has a pressure drop at or below {dp_limit_pa:g} Pa")
    return max(ok, key=lambda r: r["h_eff_w_m2k"])


def interface_resistance(r_k_cm2_w: float, source_width_m: float, source_length_m: float) -> float:
    """Interface layer under even flux: the same drop everywhere, so it adds to centre, mean and maximum alike."""
    require_positive(r_k_cm2_w=r_k_cm2_w, source_width_m=source_width_m, source_length_m=source_length_m)
    return r_k_cm2_w * 1e-4 / (source_width_m * source_length_m)


def _edges(points, cell, even_segment=None):
    """Cell faces through every point, cells no larger than `cell`; `even_segment` gets an even number of cells."""
    faces = [0.0]
    for i, (a, b) in enumerate(zip(points[:-1], points[1:])):
        if b - a < 1e-9:
            continue
        n = max(2, int(np.ceil((b - a) / cell - 1e-9)))
        if i == even_segment:
            n += n % 2
        faces.extend(np.linspace(a, b, n + 1)[1:])
    return np.array(faces)


def plate_mesh_counts(width_m: float, length_m: float, source_width_m: float, source_length_m: float,
                      flow_path: str = "side", cell_m: float = CELL_M, layers: int = LAYERS) -> tuple[int, int, int]:
    """Solid cell counts (nx, ny, nz) on the symmetric part solved by `plate_resistance`."""
    split = flow_path == "split"
    x_pts = (0.0, source_length_m / 2, length_m / 2) if split else (0.0, (length_m - source_length_m) / 2, (length_m + source_length_m) / 2, length_m)
    xf = _edges(x_pts, cell_m, None if split else 1)
    yf = _edges((0.0, source_width_m / 2, width_m / 2), cell_m)
    return xf.size - 1, yf.size - 1, layers


def _solve(h_eff, capacity, width, length, base, k, sw, sl, flow_path, cell, layers=LAYERS):
    """Temperature rise per watt of plate heat on the symmetric part: x along the coolant path, y from the mid-line outward."""
    split = flow_path == "split"
    if split:  # from the centre line to one outlet: half the length, half the flow, half the heat
        path, x_pts = length / 2, (0.0, sl / 2, length / 2)
    else:
        path, x_pts = length, (0.0, (length - sl) / 2, (length + sl) / 2, length)
    xf = _edges(x_pts, cell, None if split else 1)
    yf = _edges((0.0, sw / 2, width / 2), cell)
    dx, dy, dz = np.diff(xf), np.diff(yf), base / layers
    x, y = xf[:-1] + dx / 2, yf[:-1] + dy / 2
    nx, ny, nz = x.size, y.size, layers
    hot = (np.abs(x - (0.0 if split else path / 2)) < sl / 2)[:, None] & (y < sw / 2)[None, :]
    area = dx[:, None] * dy[None, :]
    cell_id = np.arange(nx * ny * nz).reshape(nx, ny, nz)
    cool_id = cell_id.size + np.arange(nx * ny).reshape(nx, ny)

    if callable(h_eff):
        h_vals = np.array([float(h_eff(float(a), float(b))) for a, b in zip(xf[:-1], xf[1:])])
        if not (np.all(np.isfinite(h_vals)) and np.all(h_vals > 0)):
            raise ValueError("h_eff_w_m2k callable must return finite positive values on every streamwise cell")
        h_field = h_vals[:, None]
    else:
        h_field = h_eff

    rows, cols, vals = [], [], []

    def add(i, j, v):
        rows.append(np.ravel(i)), cols.append(np.ravel(j)), vals.append(np.ravel(np.broadcast_to(v, np.shape(i))))

    def link(a, b, g):
        add(a, a, g), add(a, b, -g), add(b, b, g), add(b, a, -g)

    link(cell_id[:-1], cell_id[1:], (k * dz * dy[None, :] / np.diff(x)[:, None])[:, :, None])
    link(cell_id[:, :-1], cell_id[:, 1:], (k * dz * dx[:, None] / np.diff(y)[None, :])[:, :, None])
    link(cell_id[:, :, :-1], cell_id[:, :, 1:], (k * area / dz)[:, :, None])

    # Top cells to coolant: q = g (T - (Tin + Tout) / 2); each coolant cell carries its outlet temperature, C dT = q.
    g = area / (1 / h_field + dz / (2 * k))
    stream = capacity * dy[None, :] / width / (2 if split else 1) * np.ones((nx, 1))  # W/K in each strip
    top = cell_id[:, :, -1]
    add(top, top, g), add(top, cool_id, -g / 2), add(top[1:], cool_id[:-1], -g[1:] / 2)
    add(cool_id, cool_id, stream + g / 2), add(cool_id, top, -g), add(cool_id[1:], cool_id[:-1], g[1:] / 2 - stream[1:])

    flux = 1 / (sw * sl)
    rhs = np.zeros(cell_id.size + cool_id.size)
    rhs[cell_id[:, :, 0]] = flux * area * hot
    m = sp.csc_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(rhs.size,) * 2)
    t = sla.spsolve(m, rhs)
    under = t[cell_id[:, :, 0]] + flux * hot * dz / (2 * k)
    leaving = (stream * t[cool_id])[-1].sum() * (4 if split else 2)
    return x, y, under, area, hot, leaving


def _checked(h_eff_w_m2k, capacity_w_k, width_m, length_m, base_m, solid_k, source_width_m, source_length_m, flow_path, cell_m, layers):
    pos = dict(capacity_w_k=capacity_w_k, width_m=width_m, length_m=length_m, base_m=base_m,
               solid_k=solid_k, source_width_m=source_width_m, source_length_m=source_length_m, cell_m=cell_m)
    if not callable(h_eff_w_m2k):
        pos["h_eff_w_m2k"] = h_eff_w_m2k
    require_positive(**pos)
    if isinstance(layers, bool) or not isinstance(layers, int) or layers < 1:
        raise ValueError(f"layers must be a positive integer, got {layers!r}")
    if source_width_m > width_m + 1e-12 or source_length_m > length_m + 1e-12:
        raise ValueError(f"the source ({source_width_m:g} x {source_length_m:g} m) does not fit on the finned area")
    if flow_path not in FLOW_PATHS:
        raise ValueError(f"flow_path must be one of {FLOW_PATHS}, got {flow_path!r}")
    return _solve(h_eff_w_m2k, capacity_w_k, width_m, length_m, base_m, solid_k, source_width_m, source_length_m, flow_path, cell_m, layers)


def plate_resistance(h_eff_w_m2k, capacity_w_k: float, width_m: float, length_m: float, base_m: float, solid_k: float,
                     source_width_m: float, source_length_m: float, flow_path: str = "side", cell_m: float = CELL_M,
                     layers: int = LAYERS) -> PlateResult:
    """Underside of the base to coolant inlet, at the centre of the source, over the source and at its hottest point.

    h_eff_w_m2k: conductance from the fin roots to the local bulk coolant, per base area (fins and channel floor together);
      a positive float, or a callable `(x_lo, x_hi) -> float` giving the cell-mean conductance on each streamwise cell [x_lo, x_hi]
      measured from the coolant inlet.
    capacity_w_k: density x specific heat x total volume flow. width_m is across the channels, length_m along them."""
    x, y, under, area, hot, leaving = _checked(h_eff_w_m2k, capacity_w_k, width_m, length_m, base_m, solid_k, source_width_m,
                                               source_length_m, flow_path, cell_m, layers)
    on_axis = (9 * under[:, 0] - under[:, 1]) / 8  # value on the symmetry line y = 0 of an even profile
    if flow_path == "split":
        centre = (9 * on_axis[0] - on_axis[1]) / 8
    else:
        i = int(np.searchsorted(x, length_m / 2))
        centre = (on_axis[i - 1] + on_axis[i]) / 2
    return PlateResult(float(centre), float((under * area)[hot].sum() / area[hot].sum()), float(under[hot].max()), float(leaving - 1))


def solve_plate(h_eff_w_m2k, capacity_w_k: float, width_m: float, length_m: float, base_m: float, solid_k: float,
                source_width_m: float, source_length_m: float, flow_path: str = "side", cell_m: float = CELL_M,
                layers: int = LAYERS):
    """Underside temperature rise per watt over the whole finned area: x (along the flow) and y from the centre in m, and r[x, y]
    in K/W. With "side" the coolant enters at negative x."""
    x, y, under, *_ = _checked(h_eff_w_m2k, capacity_w_k, width_m, length_m, base_m, solid_k, source_width_m, source_length_m,
                               flow_path, cell_m, layers)
    y, under = np.concatenate([-y[::-1], y]), np.concatenate([under[:, ::-1], under], axis=1)
    if flow_path == "split":
        return np.concatenate([-x[::-1], x]), y, np.concatenate([under[::-1], under])
    return x - length_m / 2, y, under
