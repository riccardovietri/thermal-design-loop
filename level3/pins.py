"""Level 3 stage two: staggered pins in 3D (OpenFOAM), circular or long diamonds: bookkeeping, gmsh mesh and case files.

Plan geometry exactly as `level2.planforms.pin_circle` (staggered pins of diameter d, transverse pitch S_T, row pitch S_L,
row B shifted S_T / 2 laterally and S_L streamwise; period 2 S_L). Coordinates in mm inside gmsh, metres in OpenFOAM:
    x streamwise, periodic over [-S_L / 2, 3 S_L / 2] (the cell boundaries pass between pins, so no pin is cut by them);
    y lateral: symmetric cell [0, S_T / 2] (half pin A on y = 0 at x = 0, half pin B on y = S_T / 2 at x = S_L, both
      lateral planes symmetry), or full pitch [-S_T / 2, S_T / 2] (whole pin A, half pins B on lateral periodic planes);
    z up from the chip interface (z = 0, uniform flux) through the base (0 .. t_b) to the cover (t_b + H).
Long diamonds (`level2.planforms.pin_long_diamond`, params x, y, gap) overlap along the flow, so the boundaries in x cut both pins; fluid and
copper are both periodic there. The full pitch joins the two halves across the wake.
The 2D plan is meshed with quads (gmsh, Frontal-Delaunay for quads, recombined) and extruded in z into hexahedra (and a
few prisms), so the fluid-solid interface is conformal: pin walls and the floor between the pins.

Flow and heat bookkeeping follows the plan view (`level2.planview`): superficial velocity U_s = Q / (W H) over the
60 mm width; heat 1 kW uniform over the whole 60 x 60 mm footprint. The periodic temperature formulation and the sink
are those of stage one (`level3.foam`).
"""
import math
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

from tools.types import Fluid, Requirements

from .foam import CU_CP, CU_RHO, IMAGE, MOLAR_MASS, PEAK_MEMORY, T_REF_K, _field, _header, _w, container_user

P0_SLAB_MM = 0.05  # P0 cross-check: a thin slab, one cell thick, slip floor and cover (the plan-view problem)
# Plan mesh sizes as fractions of the minimum fluid gap; level k divides all sizes (and multiplies z cells) by 2**k.
PLAN = {"wall": 1 / 32, "core": 1 / 12}
Z_CELLS = {"n_fluid_z": 24, "n_base": 4}  # level 0
GRADING = {"fluid_z": 4.0, "base_z": 0.25}  # last / first in each half of the fin layer; base: top / bottom cell
MESH_LEVELS = {0: 1, 1: 2, 2: 4}


def is_diamond(params: dict) -> bool:
    return "gap" in params


def is_square(params: dict) -> bool:
    return "side" in params


def design_id(params: dict) -> str:
    """Same id as `level2.planview.design_id` for the planform (square pins have none there)."""
    return "pin_square_" + "_".join(f"{k}{v * 1000:04.0f}" for k, v in params.items()) if is_square(params) else ("pin_long_diamond_" if is_diamond(params) else "pin_circle_") + "_".join(f"{k}{v * 1000:04.0f}" for k, v in params.items())


@dataclass(frozen=True)
class PinCell:
    design_id: str
    d_m: float
    s_t_m: float
    s_l_m: float
    height_m: float
    base_m: float
    footprint_w_m: float
    flow_length_m: float
    heat_load_w: float
    flow_m3_s: float
    rho: float
    cp: float
    mu: float
    k_fluid: float
    k_solid: float
    full_pitch: bool = False
    y_m: float | None = None  # length along the flow of a diamond d wide with slots gap_m wide; None for a circular pin
    gap_m: float | None = None
    square: bool = False  # d_m is the side, one flat side to the flow

    @property
    def params_mm(self) -> dict:
        if self.square:
            return {"side": self.d_m * 1e3, "s_t": self.s_t_m * 1e3, "s_l": self.s_l_m * 1e3, "h_fin": self.height_m * 1e3}
        if self.y_m:
            return {"x": self.d_m * 1e3, "y": self.y_m * 1e3, "gap": self.gap_m * 1e3, "h_fin": self.height_m * 1e3}
        return {"d": self.d_m * 1e3, "s_t": self.s_t_m * 1e3, "s_l": self.s_l_m * 1e3, "h_fin": self.height_m * 1e3}

    @property
    def lateral_m(self) -> float:
        return self.s_t_m if self.full_pitch else self.s_t_m / 2

    @property
    def period_m(self) -> float:
        return 2 * self.s_l_m

    @property
    def plan_area_m2(self) -> float:
        return self.lateral_m * self.period_m

    @property
    def pin_area_m2(self) -> float:
        n_pins = 2 if self.full_pitch else 1  # per period: half pin A + half pin B, or a whole A and two half B
        return n_pins * (self.d_m**2 if self.square else self.d_m * self.y_m / 2 if self.y_m else math.pi * self.d_m**2 / 4)

    @property
    def porosity(self) -> float:
        return 1 - self.pin_area_m2 / self.plan_area_m2

    @property
    def u_superficial(self) -> float:
        return self.flow_m3_s / (self.footprint_w_m * self.height_m)

    @property
    def cell_flow_m3_s(self) -> float:
        return self.u_superficial * self.height_m * self.lateral_m

    @property
    def heated_flux_w_m2(self) -> float:
        return self.heat_load_w / (self.footprint_w_m * self.flow_length_m)

    @property
    def cell_heat_w(self) -> float:
        return self.heated_flux_w_m2 * self.plan_area_m2

    @property
    def coolant_rise_k(self) -> float:
        return self.heat_load_w / (self.rho * self.cp * self.flow_m3_s)

    @property
    def re_d_max(self) -> float:
        u_max = self.u_superficial * self.s_t_m / (self.s_t_m - self.d_m)
        return self.rho * u_max * self.d_m / self.mu

    def ubar(self, fluid_plan_area_m2: float) -> float:
        """Volume-average streamwise velocity over the fluid (what `meanVelocityForce` holds) for the cell flow:
        Q_cell L / V_fluid = U_s A_plan / A_fluid, with the fluid area of the actual mesh."""
        return self.u_superficial * self.plan_area_m2 / fluid_plan_area_m2

    def dp_core_pa(self, dpdx_pa_per_m: float) -> float:
        return dpdx_pa_per_m * self.flow_length_m


def diamond_pitches(params: dict) -> tuple[float, float]:
    """(across the flow, row to row) in mm: one pin with half the slots around it is the same diamond, scaled up."""
    x, y = params["x"], params["y"]
    scale = 1 + params["gap"] * math.hypot(x, y) / (x * y)
    return x * scale, y * scale / 2


def pin_cell(params: dict, req: Requirements, fluid: Fluid, flow_lpm: float = 1.5, full_pitch: bool = False) -> PinCell:
    if is_diamond(params):
        p = {k: params[k] for k in ("x", "y", "gap", "h_fin")}
        s_t, s_l = diamond_pitches(p)
        return PinCell(design_id(p), p["x"] * 1e-3, s_t * 1e-3, s_l * 1e-3, p["h_fin"] * 1e-3, req.base_thickness_m, req.footprint_width_m,
                       req.flow_length_m, req.heat_load_w, flow_lpm / 60e3, fluid.rho, fluid.cp, fluid.mu, fluid.k, req.solid_k, full_pitch,
                       p["y"] * 1e-3, p["gap"] * 1e-3)
    size = "side" if is_square(params) else "d"
    p = {k: params[k] for k in (size, "s_t", "s_l", "h_fin")}
    return PinCell(design_id(p), p[size] * 1e-3, p["s_t"] * 1e-3, p["s_l"] * 1e-3, p["h_fin"] * 1e-3, req.base_thickness_m,
                   req.footprint_width_m, req.flow_length_m, req.heat_load_w, flow_lpm / 60e3, fluid.rho, fluid.cp,
                   fluid.mu, fluid.k, req.solid_k, full_pitch, square=is_square(params))


def r_th_pins(cell: PinCell, t_base_avg: float, t_bulk: float) -> float:
    """Stage-one definition: (base underside area average - period-mean bulk) / Q plus half the coolant rise."""
    return (t_base_avg - t_bulk + cell.coolant_rise_k / 2) / cell.heat_load_w


def planview_h(flux_w_m2: float, t_wall: float, t_bulk: float) -> float:
    """Plan-view h: uniform wall flux over (period-mean wall T - period-mean velocity-weighted bulk T)."""
    return flux_w_m2 / (t_wall - t_bulk)


def layer_heights(n: int, ratio: float, symmetric: bool) -> list[float]:
    """Cumulative normalised layer heights for gmsh extrusion. symmetric: geometric growth by `ratio` (last / first) from
    each end to the middle; otherwise one geometric sequence with last / first = ratio."""
    if n == 1:
        return [1.0]
    if symmetric:
        half = n // 2
        g = ratio ** (1 / (half - 1)) if half > 1 else 1.0
        dz = [g**i for i in range(half)]
        dz = dz + ([dz[-1]] if n % 2 else []) + dz[::-1]
    else:
        g = ratio ** (1 / (n - 1))
        dz = [g**i for i in range(n)]
    total = sum(dz)
    out, s = [], 0.0
    for v in dz:
        s += v
        out.append(s / total)
    out[-1] = 1.0
    return out


def pin_centres(params: dict, full_pitch: bool) -> list[tuple]:
    """(x, y, kind) in mm of the pins in the cell: kind 'up' / 'down' = half pin above / below a lateral boundary."""
    s_t, s_l = params["s_t"], params["s_l"]
    if full_pitch:
        return [(0.0, 0.0, "full"), (s_l, -s_t / 2, "up"), (s_l, s_t / 2, "down")]
    return [(0.0, 0.0, "up"), (s_l, s_t / 2, "down")]


def min_gap_mm(params: dict) -> float:
    if is_diamond(params):
        return params["gap"]
    if is_square(params):
        return min(params["s_t"] - params["side"], params["s_l"] - params["side"])
    d, s_t, s_l = params["d"], params["s_t"], params["s_l"]
    return min(s_t - d, math.hypot(s_l, s_t / 2) - d, 2 * s_l - d)


# --------------------------------------------------------------------------------------------------------------------
# gmsh: plan geometry, plan mesh, extrusion


def _plan_geometry(params: dict, full_pitch: bool, with_pins: bool):
    """Build the plan in the geo kernel. Returns dict of tags: fluid surface, pin surfaces, boundary curves."""
    import gmsh
    if is_diamond(params):
        return _diamond_plan(params, full_pitch, with_pins)
    geo = gmsh.model.geo
    d, s_t, s_l = params["d"], params["s_t"], params["s_l"]
    r = d / 2
    x0, x1 = -s_l / 2, 1.5 * s_l
    y0, y1 = (-s_t / 2, s_t / 2) if full_pitch else (0.0, s_t / 2)
    pins = pin_centres(params, full_pitch)
    pt = {}

    def P(x, y):
        key = (round(x, 9), round(y, 9))
        if key not in pt:
            pt[key] = geo.addPoint(x, y, 0)
        return pt[key]

    arcs, pin_loops = [], []

    def boundary(y, kind):  # segments along y (left to right), split by half pins of `kind` sitting on it
        cs = sorted(p for p in pins if p[2] == kind)
        xs = [x0] + [v for c in cs for v in (c[0] - r, c[0] + r)] + [x1]
        segs, solid = [], []
        for i in range(len(xs) - 1):
            ln = geo.addLine(P(xs[i], y), P(xs[i + 1], y))
            (solid if i % 2 else segs).append(ln)
        return segs, solid, cs

    bot_f, bot_s, bot_pins = boundary(y0, "up")
    top_f, top_s, top_pins = boundary(y1, "down")
    left = geo.addLine(P(x0, y0), P(x0, y1))
    right = geo.addLine(P(x1, y0), P(x1, y1))
    loop = []
    # bottom, left to right: fluid segment, (arc over pin), fluid segment ...
    for i, seg in enumerate(bot_f):
        loop.append(seg)
        if i < len(bot_pins):
            cx = bot_pins[i][0]
            c = P(cx, y0)
            a1 = geo.addCircleArc(P(cx - r, y0), c, P(cx, y0 + r))
            a2 = geo.addCircleArc(P(cx, y0 + r), c, P(cx + r, y0))
            arcs += [a1, a2]
            loop += [a1, a2]
            pin_loops.append([bot_s[i], -a2, -a1])
    loop.append(right)
    # top, right to left
    tarcs = []
    for i, cpin in enumerate(top_pins):
        cx = cpin[0]
        c = P(cx, y1)
        a1 = geo.addCircleArc(P(cx - r, y1), c, P(cx, y1 - r))
        a2 = geo.addCircleArc(P(cx, y1 - r), c, P(cx + r, y1))
        arcs += [a1, a2]
        tarcs.append((a1, a2))
        pin_loops.append([top_s[i], -a2, -a1])
    for i in reversed(range(len(top_f))):
        loop.append(-top_f[i])
        if i > 0:
            a1, a2 = tarcs[i - 1]
            loop += [-a2, -a1]
    loop.append(-left)
    holes = []
    for cx, cy, kind in pins:
        if kind == "full":
            c = P(cx, cy)
            q = [P(cx + r, cy), P(cx, cy + r), P(cx - r, cy), P(cx, cy - r)]
            ring = [geo.addCircleArc(q[k], c, q[(k + 1) % 4]) for k in range(4)]
            arcs += ring
            holes.append(ring)
            pin_loops.append(ring)
    fl = geo.addCurveLoop(loop)
    hl = [geo.addCurveLoop(h) for h in holes]
    fluid = geo.addPlaneSurface([fl] + hl)
    pin_surfs = [geo.addPlaneSurface([geo.addCurveLoop(pl)]) for pl in pin_loops] if with_pins else []
    return {"fluid": fluid, "pins": pin_surfs, "arcs": arcs, "left": [left], "right": [right], "bot": bot_f + bot_s,
            "top": top_f + top_s, "box": (x0, x1, y0, y1)}


def _diamond_plan(params: dict, full_pitch: bool, with_pins: bool) -> dict:
    """Half pin A on y = 0 at x = 0 and half pin B on y = S_T / 2 at x = S_L. The cell ends at x = -S_L / 2 and 3 S_L / 2, where it cuts A (or its image)
    at the bottom and B (or its image) at the top."""
    import gmsh
    geo = gmsh.model.geo
    a, b = params["y"] / 2, params["x"] / 2
    s_t, s_l = diamond_pitches(params)
    top, x0, x1 = s_t / 2, -s_l / 2, 1.5 * s_l
    if a <= s_l / 2:
        raise ValueError("long diamonds: the slots are too wide for the cell boundary to cut the pins")
    cut = b * (1 - s_l / 2 / a)  # half width of a pin where the boundary cuts it
    pt, ln = {}, {}

    def line(p, q):
        for v in (p, q):
            if v not in pt:
                pt[v] = geo.addPoint(*v, 0)
        if (q, p) in ln:
            return -ln[q, p]
        if (p, q) not in ln:
            ln[p, q] = geo.addLine(pt[p], pt[q])
        return ln[p, q]

    def surface(corners):
        return geo.addPlaneSurface([geo.addCurveLoop([line(p, q) for p, q in zip(corners, corners[1:] + corners[:1])])])

    lower = [(x0, cut), (0.0, b), (a, 0.0), (2 * s_l - a, 0.0), (x1, cut)]
    upper = [(x0, top - cut), (a - s_l, top), (s_l - a, top), (s_l, top - b), (x1, top - cut)]
    ends = [[(x0, top), upper[0], upper[1]], [upper[2], upper[3], upper[4], (x1, top)]]
    edges = [(lower[0], lower[1]), (lower[1], lower[2]), (lower[3], lower[4]),
             (upper[0], upper[1]), (upper[2], upper[3]), (upper[3], upper[4])]
    bottom = 0.0
    cuts = [bottom, cut, top - cut, top]
    if full_pitch:
        # Trace from one tip to the next and back on the other side. No internal wall on y = 0.
        def mirror(points):
            return [(x, -y) for x, y in reversed(points)]

        arc = lower[3:] + upper[::-1] + lower[:3]
        fluid = surface(arc + mirror(arc[1:-1]))
        middle = [[(x0, -cut), (0.0, -b), lower[2], lower[1], lower[0]], [lower[3], (x1, -cut), lower[4]]]
        ends += [mirror(e) for e in ends]
        edges += [mirror(e) for e in edges]
        bottom = -top
        cuts = [-top, cut - top, -cut, cut, top - cut, top]
    else:
        fluid = surface(lower + upper[::-1])
        middle = [[(x0, 0.0), lower[2], lower[1], lower[0]], [lower[3], (x1, 0.0), lower[4]]]
    walls = [abs(line(p, q)) for p, q in edges]
    if not with_pins:  # the water alone: only the parts of the cell boundary that it touches
        if full_pitch:
            raise ValueError("long diamonds: no fluid-only cell with a whole pin")
        flat = lambda y: [abs(t) for (p, q), t in ln.items() if p[1] == q[1] == y]
        return {"fluid": fluid, "pins": [], "arcs": walls, "left": [abs(line(lower[0], upper[0]))], "right": [abs(line(lower[-1], upper[-1]))],
                "bot": flat(0.0), "top": flat(top), "box": (x0, x1, 0.0, top)}
    pins = [surface(corners) for corners in middle + ends]
    side = lambda x: [abs(line((x, p), (x, q))) for p, q in zip(cuts, cuts[1:])]
    left, right = side(x0), side(x1)
    along = lambda y: [t for (p, q), t in ln.items() if p[1] == q[1] == y]
    return {"fluid": fluid, "pins": pins, "arcs": walls, "left": left, "right": right, "bot": along(bottom), "top": along(top), "box": (x0, x1, bottom, top)}


# Rows of cells that follow the walls of the slots, sizes in mm at factor 1. wall: first cell at the pins (slots), tip: cell along the wall at the corners of
# the pins, growth: from one cell to the next, copper_rows: rows from the middle of a pin to its side.
ALIGNED = {"wall": 0.008, "wall_growth": 1.12, "tip": 0.015, "tip_growth": 1.2, "copper_rows": 4}


def graded(length: float, first: float, growth: float, factor: float) -> tuple[int, float]:
    """(cells, growth) along a line whose first cell is first / factor. `factor` times as many cells everywhere, so the meshes of a set are similar."""
    n = max(2, round(factor * max(2, round(math.log(1 + (growth - 1) * length / first) / math.log(growth)))))
    lo, hi, d = 1.0 + 1e-9, 3.0, first / factor
    if n * d >= length:
        return n, 1.0
    for _ in range(200):
        g = (lo + hi) / 2
        lo, hi = (g, hi) if d * (g**n - 1) / (g - 1) < length else (lo, g)
    return n, (lo + hi) / 2


def _aligned_diamond_plan(params: dict, full_pitch: bool, with_pins: bool, factor: float, sizes: dict) -> dict:
    """The cell of _diamond_plan with water and copper cut into blocks between the corners of the pins. Every block has straight rows of cells along the walls,
    and the lines across stand upright, at most 14 degrees off square for the slim pins. In the copper the rows meet in the sharp tips."""
    import gmsh
    geo = gmsh.model.geo
    a, b = params["y"] / 2, params["x"] / 2
    s_t, s_l = diamond_pitches(params)
    top, x0, x1 = s_t / 2, -s_l / 2, 1.5 * s_l
    if a <= s_l / 2:
        raise ValueError("long diamonds: the slots are too wide for the cell boundary to cut the pins")
    corners = [x0, a - s_l, 0.0, s_l - a, a, s_l, 2 * s_l - a, x1]
    if corners != sorted(corners):
        raise ValueError("aligned plan: the corners of the pins are not in the order it needs")
    half = lambda x: max(0.0, b * (1 - abs(x) / a))  # half width of a pin, x from its centre
    lower = lambda x: half(x) + half(x - 2 * s_l)
    upper = lambda x: top - half(x - s_l) - half(x + s_l)
    xs = [x0]  # corners and the middle between them; from every corner the cells grow towards the middle
    for i, (p, q) in enumerate(zip(corners, corners[1:])):
        xs += [(p + q) / 2, q] if 0 < i < len(corners) - 2 else [q]
    pt, ln = {}, {}

    def line(p, q):
        p, q = [tuple(0.0 if abs(c) < 1e-12 else c for c in v) for v in (p, q)]
        for v in (p, q):
            if v not in pt:
                pt[v] = geo.addPoint(*v, 0)
        if (q, p) in ln:
            return -ln[q, p]
        if (p, q) not in ln:
            ln[p, q] = geo.addLine(pt[p], pt[q])
        return ln[p, q]

    def surface(points):
        return geo.addPlaneSurface([geo.addCurveLoop([line(p, q) for p, q in zip(points, points[1:] + points[:1])])])

    rows = [[(x, lower(x)) for x in xs], [(x, (lower(x) + upper(x)) / 2) for x in xs], [(x, upper(x)) for x in xs]]
    if full_pitch:
        rows = [[(x, -y) for x, y in row] for row in rows[::-1]] + rows
    n_y, g_y = graded((upper(x0) - lower(x0)) / 2, sizes["wall"], sizes["wall_growth"], factor)
    fluid, curves = [], []
    for low, high in zip(rows, rows[1:]):
        if full_pitch and low is rows[2]:  # between the two halves: the pin itself, open only between the pins, where both rows are the same line
            continue
        wall_below = low in (rows[0], rows[-3])
        for i in range(len(xs) - 1):
            fluid.append(surface([low[i], low[i + 1], high[i + 1], high[i]]))
            ends_right = i % 2 == 0  # the corner is at the right end of the first, third, ... part
            n_x, g_x = graded(xs[i + 1] - xs[i], sizes["tip"], sizes["tip_growth"], factor)
            curves += [((row[i + 1], row[i]) if ends_right else (row[i], row[i + 1]), n_x, g_x) for row in (low, high)]
        curves += [((p, q) if wall_below else (q, p), n_y, g_y) for p, q in zip(low, high)]
    transfinite = {}
    for (p, q), n, g in curves:
        tag = line(p, q)
        transfinite[abs(tag)] = (n + 1, g if tag > 0 else 1 / g)

    walls, pins = [], []
    y_low, y_top = (-top if full_pitch else 0.0), top
    on = lambda row, keep: [p for p in row if keep(p[0])]
    below, above = rows[-3], rows[-1]
    parts = [on(below, lambda x: x <= a + 1e-12), on(below, lambda x: x >= 2 * s_l - a - 1e-12)]
    caps = [on(above, lambda x: x <= a - s_l + 1e-12), on(above, lambda x: s_l - a - 1e-12 <= x <= s_l + a + 1e-12)]
    for chain in parts + caps:
        walls += [abs(line(p, q)) for p, q in zip(chain, chain[1:])]
    mirror = lambda chain: [(x, -y) for x, y in chain]
    if full_pitch:
        for chain in parts + caps:
            walls += [abs(line(p, q)) for p, q in zip(mirror(chain), mirror(chain)[1:])]
    tips = {}  # surfaces that end in a sharp tip: their three corners, the tip first
    if with_pins:
        n_c = round(factor * sizes["copper_rows"])
        for chain, middle in [(c, 0.0) for c in parts] + [(c, top) for c in caps]:
            for sign in (1, -1) if full_pitch else (1,):
                wall = [(x, sign * y) for x, y in chain]
                core = [(x, sign * middle) for x, _ in chain]
                for k in range(len(chain) - 1):
                    corners3 = list(dict.fromkeys([core[k], core[k + 1], wall[k + 1], wall[k]]))
                    pins.append(surface(corners3))
                    if len(corners3) == 3:
                        tip = core[k] if core[k] == wall[k] else core[k + 1]
                        tips[pins[-1]] = [pt[q] for q in [tip] + [q for q in corners3 if q != tip]]
                    side_tag = line(wall[k], wall[k + 1])
                    along = line(core[k], core[k + 1])
                    n, g = transfinite[abs(side_tag)]
                    transfinite[abs(along)] = (n, g if side_tag * along > 0 else 1 / g)
                for q, w in zip(core, wall):
                    if q != w:
                        transfinite[abs(line(q, w))] = (n_c + 1, 1.0)
    elif full_pitch:
        raise ValueError("long diamonds: no fluid-only cell with a whole pin")
    side = lambda x: [abs(t) for (p, q), t in ln.items() if p[0] == q[0] == x]
    flat = lambda y: [abs(t) for (p, q), t in ln.items() if p[1] == q[1] == y]
    return {"fluid": fluid, "pins": pins, "arcs": walls, "left": side(x0), "right": side(x1), "bot": flat(y_low), "top": flat(y_top),
            "box": (x0, x1, y_low, y_top), "transfinite": transfinite, "tips": tips}


def _aligned_square_plan(params: dict, full_pitch: bool, with_pins: bool, factor: float, sizes: dict) -> dict:
    """Square pins with a flat side to the flow, half pin A on y = 0 at x = 0 and half pin B on y = S_T / 2 at x = S_L. Lines through every side of every pin and through
    the middle between two sides cut the cell into rectangles, so all corners are square. From every side the cells grow towards the middle, in the water and in the copper.
    sizes may hold 'across', 'front', 'along_pin' and 'behind', each with its own wall and wall_growth: across the slots, and along the flow ahead of a pin, beside it and behind it."""
    import gmsh
    geo = gmsh.model.geo
    a, top, s_l = params["side"] / 2, params["s_t"] / 2, params["s_l"]
    if full_pitch or abs(top - 2 * a) > 1e-9 or s_l <= 2 * a:
        raise ValueError("square pins: only half a pin to each side, pins half a pitch wide and rows with water between them")
    x0, x1 = -s_l / 2, 1.5 * s_l
    xs = [x0, -a, 0.0, a, s_l / 2, s_l - a, s_l, s_l + a, x1]  # every second one is a side of a pin
    ys = [0.0, a, top]
    copper = lambda i, j: i in ((1, 2) if j == 0 else (5, 6))
    pt, ln, transfinite, fluid, pins, walls = {}, {}, {}, [], [], []

    def line(p, q):  # p, q: numbers of the grid lines, from left to right or from bottom to top
        for v in (p, q):
            if v not in pt:
                pt[v] = geo.addPoint(xs[v[0]], ys[v[1]], 0)
        if (p, q) not in ln:
            ln[p, q] = geo.addLine(pt[p], pt[q])
            length = xs[q[0]] - xs[p[0]] + ys[q[1]] - ys[p[1]]
            flat = p[1] == q[1]
            part = "across" if not flat else "along_pin" if p[0] in (1, 2, 5, 6) else "behind" if p[0] in (3, 7) else "front"
            own = {**sizes, **sizes.get(part, {})}
            n, growth = graded(length, own["wall"], own["wall_growth"], factor)
            side_first = (p[0] % 2 == 1) if flat else p[1] == 1
            transfinite[ln[p, q]] = (n + 1, growth if side_first else 1 / growth)
        return ln[p, q]

    for j in range(len(ys) - 1):
        for i in range(len(xs) - 1):
            if copper(i, j) and not with_pins:
                continue
            p, q, r, s = (i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)
            (pins if copper(i, j) else fluid).append(geo.addPlaneSurface([geo.addCurveLoop([line(p, q), line(q, r), -line(s, r), -line(p, s)])]))
    for i in range(len(xs) - 1):  # the sides along the flow all lie on y = a
        if copper(i, 0) or copper(i, 1):
            walls.append(line((i, 1), (i + 1, 1)))
    walls += [line((i, j), (i, j + 1)) for i, j in ((1, 0), (3, 0), (5, 1), (7, 1))]
    on = lambda axis, k: [t for (p, q), t in ln.items() if p[axis] == q[axis] == k]
    return {"fluid": fluid, "pins": pins, "arcs": walls, "left": on(0, 0), "right": on(0, len(xs) - 1), "bot": on(1, 0), "top": on(1, len(ys) - 1),
            "box": (x0, x1, 0.0, top), "transfinite": transfinite, "tips": {}}


def _size_field(arcs, wall_mm, core_mm, ramp_mm):
    import gmsh
    fd = gmsh.model.mesh.field
    dist = fd.add("Distance")
    fd.setNumbers(dist, "CurvesList", arcs)
    fd.setNumber(dist, "Sampling", 400)
    thr = fd.add("Threshold")
    fd.setNumber(thr, "InField", dist)
    fd.setNumber(thr, "SizeMin", wall_mm)
    fd.setNumber(thr, "SizeMax", core_mm)
    fd.setNumber(thr, "DistMin", 0.0)
    fd.setNumber(thr, "DistMax", ramp_mm)
    fd.setAsBackgroundMesh(thr)
    for opt in ("Mesh.MeshSizeFromPoints", "Mesh.MeshSizeFromCurvature", "Mesh.MeshSizeExtendFromBoundary"):
        gmsh.option.setNumber(opt, 0)
    gmsh.option.setNumber("Mesh.Algorithm", 8)  # Frontal-Delaunay for quads
    gmsh.option.setNumber("Mesh.RecombinationAlgorithm", 1)  # Blossom
    gmsh.option.setNumber("Mesh.RecombineAll", 1)


def _plan_stats(g: dict) -> dict:
    import gmsh
    import numpy as np

    def area(surface):
        tot, n = 0.0, 0
        types, _, conn = gmsh.model.mesh.getElements(2, surface)
        for t, c in zip(types, conn):
            nn = gmsh.model.mesh.getElementProperties(t)[3]
            c = c.reshape(-1, nn)
            for el in c:
                xy = np.array([gmsh.model.mesh.getNode(int(v))[0][:2] for v in el])
                x, y = xy[:, 0], xy[:, 1]
                tot += 0.5 * abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))
                n += 1
        return tot, n

    def length(curves):
        tot = 0.0
        for cv in curves:
            types, _, conn = gmsh.model.mesh.getElements(1, abs(cv))
            for t, c in zip(types, conn):
                for a, b in c.reshape(-1, 2):
                    pa, pb = gmsh.model.mesh.getNode(int(a))[0], gmsh.model.mesh.getNode(int(b))[0]
                    tot += math.dist(pa[:2], pb[:2])
        return tot

    def coordinates(curves, axis):
        return sorted(round(v, 9) for c in curves for v in gmsh.model.mesh.getNodes(1, c, includeBoundary=True)[1].reshape(-1, 3)[:, axis])

    fluid = g["fluid"] if isinstance(g["fluid"], list) else [g["fluid"]]
    fa, nf = map(sum, zip(*(area(s) for s in fluid)))
    x0, x1, y0, y1 = g["box"]
    fa = float(fa)
    stats = {"fluid_area_mm2": fa, "pin_area_mm2": (x1 - x0) * (y1 - y0) - fa, "pin_perimeter_mm": float(length(g["arcs"])),
             "n_plan_cells": nf, "periodic_nodes_match": coordinates(g["left"], 1) == coordinates(g["right"], 1)}
    if y0 < 0:
        stats["lateral_nodes_match"] = coordinates(g["bot"], 0) == coordinates(g["top"], 0)
    types = sorted({int(t) for s in fluid for t in gmsh.model.mesh.getElements(2, s)[0]})
    stats["plan_element_types"] = [gmsh.model.mesh.getElementProperties(t)[0] for t in types]
    return stats


def _set_periodic(g: dict, full_pitch: bool):
    import gmsh
    x0, x1, y0, y1 = g["box"]
    gmsh.model.mesh.setPeriodic(1, g["right"], g["left"], [1, 0, 0, x1 - x0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1])
    if full_pitch:
        bot = sorted(g["bot"], key=lambda c: gmsh.model.getBoundingBox(1, c)[0])
        top = sorted(g["top"], key=lambda c: gmsh.model.getBoundingBox(1, c)[0])
        gmsh.model.mesh.setPeriodic(1, top, bot, [1, 0, 0, 0, 0, 1, 0, y1 - y0, 0, 0, 1, 0, 0, 0, 0, 1])


def plan_sizes(params: dict, factor: int) -> tuple[float, float, float]:
    gap = min_gap_mm(params)
    return gap * PLAN["wall"] / factor, gap * PLAN["core"] / factor, gap / 2


def plan_mesh_stats(params: dict, wall_mm: float, core_mm: float, full_pitch: bool = False) -> dict:
    """Mesh the plan only and measure it (used by tests and to size cases)."""
    import gmsh
    gmsh.initialize()
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.add("plan")
        g = _plan_geometry(params, full_pitch, with_pins=True)
        gmsh.model.geo.synchronize()
        _set_periodic(g, full_pitch)
        _size_field(g["arcs"], wall_mm, core_mm, min_gap_mm(params) / 2)
        gmsh.model.mesh.generate(2)
        return _plan_stats(g)
    finally:
        gmsh.finalize()


def write_mesh(path: Path, params: dict, factor: float, mode: str, full_pitch: bool = False, z_factor: float | None = None,
               layers: dict | None = None) -> dict:
    """Plan mesh + extrusion, written as gmsh 2.2 (mm). mode 'conjugate': base + pins + fluid, cellZones fluid / solid;
    mode 'p0': the fluid layer only, one cell over a P0_SLAB_MM slab. Physical surface names end in 'Raw'; createPatch
    turns them into the final patches. z_factor: refine the layers along the height by this instead of by `factor`.
    layers: {'n_fluid_z', 'fluid_z', 'n_base', 'base_z'}, the layers in the slots, their largest over smallest, the layers in the base, and their top over bottom, instead of
    Z_CELLS and GRADING. layers['plan']: rows of cells that follow the walls of the slots (ALIGNED, long diamonds and square pins only) with these sizes in place of the defaults, {} for none."""
    z_factor = z_factor or factor
    import gmsh
    wall, core, ramp = plan_sizes(params, factor)
    h_mm, tb_mm = params["h_fin"], 2.0
    gmsh.initialize()
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.add("cell")
        geo = gmsh.model.geo
        aligned = None if (layers or {}).get("plan") is None else {**ALIGNED, **layers["plan"]}
        if aligned:
            g = (_aligned_square_plan if is_square(params) else _aligned_diamond_plan)(params, full_pitch, mode == "conjugate", factor, aligned)
        else:
            g = _plan_geometry(params, full_pitch, with_pins=(mode == "conjugate"))
        water = g["fluid"] if aligned else [g["fluid"]]
        plan = water + g["pins"]
        if mode == "conjugate":
            nb, nz = round(Z_CELLS["n_base"] * z_factor), round(Z_CELLS["n_fluid_z"] * z_factor)
            if "n_fluid_z" in (layers or {}):
                nb, nz = layers["n_base"], layers["n_fluid_z"]
            hb = layer_heights(nb, {**GRADING, **(layers or {})}["base_z"], symmetric=False)
            hz = layer_heights(nz, {**GRADING, **(layers or {})}["fluid_z"], symmetric=True)
            ext_b = geo.extrude([(2, s) for s in plan], 0, 0, tb_mm, [1] * nb, hb, recombine=True)
            # extrude returns, per input surface: top surface, volume, lateral surfaces
            idx = [i for i, e in enumerate(ext_b) if e[0] == 3]
            vols_b = [ext_b[i][1] for i in idx]
            tops = [ext_b[i - 1][1] for i in idx]
            ext_f = geo.extrude([(2, s) for s in tops], 0, 0, h_mm, [1] * nz, hz, recombine=True)
            vols_f = [e[1] for e in ext_f if e[0] == 3]
            fluid_vols, solid_vols = vols_f[:len(water)], vols_b + vols_f[len(water):]
            z_top = tb_mm + h_mm
        else:
            ext = geo.extrude([(2, s) for s in water], 0, 0, P0_SLAB_MM, [1], [1.0], recombine=True)
            fluid_vols, solid_vols = [e[1] for e in ext if e[0] == 3], []
            z_top = P0_SLAB_MM
        geo.synchronize()
        _set_periodic(g, full_pitch)
        if aligned:
            for tag, (n, growth) in g["transfinite"].items():
                gmsh.model.mesh.setTransfiniteCurve(tag, n, "Progression", growth)
            for s in plan:
                gmsh.model.mesh.setTransfiniteSurface(s, "Left", g["tips"].get(s, []))
            gmsh.option.setNumber("Mesh.RecombineAll", 1)
        else:
            _size_field(g["arcs"], wall, core, ramp)
        gmsh.model.mesh.generate(2)
        stats = _plan_stats(g)
        gmsh.model.mesh.generate(3)
        x0, x1, y0, y1 = g["box"]
        eps = 1e-7
        groups = {}
        for _, s in gmsh.model.getEntities(2):
            bb = gmsh.model.getBoundingBox(2, s)
            up = gmsh.model.getAdjacencies(2, s)[0]
            if abs(bb[5] - bb[2]) < eps:
                z = bb[2]
                if abs(z) < eps:
                    name = "bottomRaw" if mode == "conjugate" else "floorRaw"
                elif abs(z - z_top) < eps:
                    name = "coverRaw" if any(v in fluid_vols for v in up) else "pinTopRaw"
                else:
                    continue  # internal (floor between base and fin layer)
            elif abs(bb[3] - bb[0]) < eps and abs(bb[0] - x0) < eps:
                name = "frontRaw"
            elif abs(bb[3] - bb[0]) < eps and abs(bb[0] - x1) < eps:
                name = "backRaw"
            elif abs(bb[4] - bb[1]) < eps and abs(bb[1] - y0) < eps:
                name = "loRaw"
            elif abs(bb[4] - bb[1]) < eps and abs(bb[1] - y1) < eps:
                name = "hiRaw"
            elif mode == "p0" and len(up) == 1:
                name = "pinsRaw"
            else:
                continue  # pin wall: interface, created by splitMeshRegions
            groups.setdefault(name, []).append(s)
        for name, ss in groups.items():
            gmsh.model.addPhysicalGroup(2, ss, name=name)
        gmsh.model.addPhysicalGroup(3, fluid_vols, name="fluid")
        if solid_vols:
            gmsh.model.addPhysicalGroup(3, solid_vols, name="solid")
        gmsh.option.setNumber("Mesh.MshFileVersion", 2.2)
        gmsh.option.setNumber("Mesh.SaveAll", 0)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        gmsh.write(str(path))
        types = {}
        for dim, v in gmsh.model.getEntities(3):
            for t, tags, _ in zip(*gmsh.model.mesh.getElements(3, v)):
                nm = gmsh.model.mesh.getElementProperties(t)[0]
                types[nm] = types.get(nm, 0) + len(tags)
        stats.update({"factor": factor, "z_factor": z_factor, "wall_mm": wall, "core_mm": core, "mode": mode, "full_pitch": full_pitch,
                      "patches": sorted(groups), "element_counts": types,
                      "n_cells": sum(types.values())})
        if aligned:
            stats.update({"plan": aligned, "wall_mm": aligned["wall"] / factor, "core_mm": None})
        if mode == "conjugate":
            stats.update({"n_base_layers": nb, "n_fluid_layers": nz})
        return stats
    finally:
        gmsh.finalize()


# --------------------------------------------------------------------------------------------------------------------
# OpenFOAM case


def _create_patch_dict(entries: list[tuple]) -> str:
    out = []
    for name, info, raw in entries:
        out.append(f"    {{\n        name {name};\n        patchInfo {{ {info} }}\n        constructFrom patches;\n"
                   f"        patches ({raw});\n    }}")
    return _header("createPatchDict") + "pointSync false;\n\npatches\n(\n" + "\n".join(out) + "\n);\n"


def _cyclic_pair(a, b, raw_a, raw_b, sep):
    v = lambda s: "(" + " ".join(f"{float(c):.9g}" for c in s) + ")"
    return [(a, f"type cyclic; neighbourPatch {b}; transform translational; separationVector {v(sep)}; matchTolerance 0.001;", raw_a),
            (b, f"type cyclic; neighbourPatch {a}; transform translational; separationVector {v([-x for x in sep])}; matchTolerance 0.001;", raw_b)]


def patch_layout(cell: PinCell, mode: str) -> dict:
    """Final patches per region: name -> (createPatch info, raw patch, kind)."""
    lx, ly = cell.period_m, cell.lateral_m
    sym = "type symmetryPlane;"
    lat = (_cyclic_pair("sideLo", "sideHi", "loRaw", "hiRaw", [0.0, ly, 0.0]) if cell.full_pitch
           else [("symLo", sym, "loRaw"), ("symHi", sym, "hiRaw")])
    stream = _cyclic_pair("front", "back", "frontRaw", "backRaw", [lx, 0.0, 0.0])
    if mode == "p0":
        return {"fluid": stream + lat + [("floor", sym, "floorRaw"), ("cover", sym, "coverRaw"), ("pins", "type wall;", "pinsRaw")]}
    return {"fluid": stream + lat + [("cover", "type wall;", "coverRaw")],
            "solid": stream + lat + [("bottom", "type wall;", "bottomRaw"), ("pinTop", "type wall;", "pinTopRaw")]}


def _sink(q_cell: float, lx: float, extra: str = "") -> str:
    return f"""
periodicSink
{{
    type            scalarCodedSource;
    selectionMode   all;
    fields          (h);
    name            periodicSink;
    codeInclude
    #{{
    #}};
    codeCorrect
    #{{
    #}};
    codeConstrain
    #{{
    #}};
    codeAddSup
    #{{
        FatalErrorInFunction << "compressible solver expected" << exit(FatalError);
    #}};
    codeAddSupRho
    #{{
        const volVectorField& U = mesh_.lookupObject<volVectorField>("U");
        const volScalarField& T = mesh_.lookupObject<volScalarField>("T");
        const scalarField& V = mesh_.V();
        const scalarField ux(U.primitiveField().component(0));
        const scalar sumUV = gSum(ux*V);
        const scalar Qcell = {q_cell!r};
        eqn.source() += Qcell*ux*V/sumUV;
        Info<< "L3MON bulkT " << gSum(ux*T.primitiveField()*V)/sumUV << " flow " << sumUV/{lx!r}
            << " sink " << Qcell << " maxUy " << gMax(mag(U.primitiveField().component(1))) << endl;
    #}};
}}
"""


def _wall_term(jump_w_m2: float) -> str:
    """The solver works with the temperature minus the steady rise along the flow, G x. On a wall that leans into the flow the copper also carries heat along G, and more of it
    than the water does. Across such a wall the reduced heat flux jumps by (k_copper - k_water) G n_x, with n out of the copper (Lopez Penha et al., eq. 12, found by a review on
    2026-12-31). It is put in as heat in the copper cells at the wall, where it adds up to zero over a pin. Faces along the flow, the floor and the lid have none."""
    return _sink(0.0, 1.0).replace("periodicSink", "wallTerm").split("        const volVectorField& U")[0] + f"""        const fvPatch& wall = mesh_.boundary()["solid_to_fluid"];
        const labelUList& at = wall.faceCells();
        forAll(at, i) {{ eqn.source()[at[i]] += {jump_w_m2!r}*wall.Sf()[i].x(); }}
    #}};
}}
"""


YPLUS = """    yPlus
    {
        type yPlus; libs (fieldFunctionObjects); region fluid; writeControl writeTime; writeFields false;
    }
"""  # and the eddy viscosity, to see whether the turbulence model does anything
YPLUS += "".join(f"""    nut{op}
    {{
        type volFieldValue; libs (fieldFunctionObjects); region fluid; regionType all; operation {how}; fields (nut); writeFields false; writeControl writeTime; log false;
    }}
""" for op, how in (("Mean", "volAverage"), ("Max", "max")))


def turbulence_fields(cell: PinCell, ubar: float, start: tuple[float, float] | None = None) -> dict[str, tuple]:
    """Start and wall values of k-omega SST without wall functions: k = 0 and no eddy viscosity at the wall, omega from the distance of the first cell.
    The start (5% intensity, eddies of 7% of the hydraulic diameter of a slot) only has to be sensible: in a repeating cell the flow makes its own turbulence.
    start: (intensity, eddy viscosity over the water's own) instead, to see whether the answer depends on it."""
    k = 1.5 * ((start[0] if start else 0.05) * ubar) ** 2
    omega = k * cell.rho / (cell.mu * start[1]) if start else math.sqrt(k) / (0.09**0.25 * 0.07 * 2 * (cell.gap_m or cell.s_t_m - cell.d_m))
    fixed = "        type {};\n        value uniform {!r};\n"
    return {"k": ("[0 2 -2 0 0 0 0]", repr(k), fixed.format("fixedValue", 1e-15)), "omega": ("[0 0 -1 0 0 0 0]", repr(omega), fixed.format("omegaWallFunction", omega)),
            "nut": ("[0 2 -1 0 0 0 0]", repr(k / omega), fixed.format("fixedValue", 0.0)),
            "alphat": ("[1 -1 -1 0 0 0 0]", "0", fixed.format("fixedValue", 0.0))}


def write_pin_case(case: Path, cell: PinCell, mesh: dict, mode: str, n_iter: int, transient: dict | None = None,
                   n_procs: int = 1, turbulence: str | None = None, start: tuple[float, float] | None = None, wall_term: bool = False) -> dict:
    """Case files beside an existing mesh.msh. turbulence: None (laminar) or 'kOmegaSST', resolved down to the wall. mode 'conjugate' (two regions) or 'p0' (fluid only, flux on pin walls).
    transient: {'end_time': s, 'max_co': c, 'write_interval': s} runs chtMultiRegionFoam from the steady result.
    wall_term: with the heat flux of _wall_term on the sloping pin walls. Off by default, because every result saved before 2026-12-31 was solved without it."""
    case = Path(case)
    lx = cell.period_m
    fluid_area = float(mesh["fluid_area_mm2"]) * 1e-6
    ubar = float(cell.ubar(fluid_area))
    if mode == "p0":
        slab = P0_SLAB_MM * 1e-3
        wall_area = float(mesh["pin_perimeter_mm"]) * 1e-3 * slab
        q_wall = 5.0e4  # any value: the P0 problem is linear in the flux
        q_cell = q_wall * wall_area
    else:
        q_wall, q_cell = None, cell.cell_heat_w
    layout = patch_layout(cell, mode)
    regions = list(layout)
    for r, entries in layout.items():
        _w(case / "system" / r / "createPatchDict", _create_patch_dict([(n, i, raw) for n, i, raw in entries]))
    solid_list = "solid (solid)" if "solid" in regions else "solid ()"
    _w(case / "constant/regionProperties", _header("regionProperties") + f"regions (fluid (fluid) {solid_list});\n")
    pr = cell.cp * cell.mu / cell.k_fluid
    _w(case / "constant/fluid/thermophysicalProperties", _header("thermophysicalProperties") + f"""
thermoType {{ type heRhoThermo; mixture pureMixture; transport const; thermo hConst; equationOfState rhoConst;
             specie specie; energy sensibleEnthalpy; }}
mixture
{{
    specie {{ molWeight {MOLAR_MASS}; }}
    equationOfState {{ rho {cell.rho!r}; }}
    thermodynamics {{ Cp {cell.cp!r}; Hf 0; }}
    transport {{ mu {cell.mu!r}; Pr {pr!r}; }}
}}
""")
    _w(case / "constant/fluid/turbulenceProperties", _header("turbulenceProperties") + (
        f"simulationType RAS;\nRAS {{ RASModel {turbulence}; turbulence on; printCoeffs on; }}\n" if turbulence else "simulationType laminar;\n"))
    _w(case / "constant/fluid/radiationProperties", _header("radiationProperties") + "radiation off;\nradiationModel none;\n")
    _w(case / "constant/g", _header("g", "uniformDimensionedVectorField") + "dimensions [0 1 -2 0 0 0 0];\nvalue (0 0 0);\n")
    _w(case / "constant/fluid/fvOptions", _header("fvOptions") + f"""
meanFlow
{{
    type            meanVelocityForce;
    selectionMode   all;
    fields          (U);
    Ubar            ({ubar!r} 0 0);
}}
""" + _sink(q_cell, lx))
    if wall_term and mode == "conjugate":
        _w(case / "constant/solid/fvOptions", _header("fvOptions") + _wall_term((cell.k_solid - cell.k_fluid) * cell.coolant_rise_k / cell.flow_length_m))
    noslip = "        type noSlip;\n"
    cyc, sym = "        type cyclic;\n", "        type symmetryPlane;\n"
    coupled = ("        type compressible::turbulentTemperatureCoupledBaffleMixed;\n"
               "        Tnbr T;\n        kappaMethod {km};\n        value uniform " + f"{T_REF_K};\n")
    pfix = {"p_rgh": "        type fixedFluxPressure;\n        value uniform 1e5;\n",
            "p": "        type calculated;\n        value uniform 1e5;\n"}

    def kind(info):
        return cyc if "cyclic" in info else (sym if "symmetryPlane" in info else None)

    def fluid_bc(field):
        out = {}
        for name, info, _ in layout["fluid"]:
            k = kind(info)
            if k:
                out[name] = k
            elif name == "pins":  # P0 heated pin wall
                out[name] = {"U": noslip, "T": ("        type externalWallHeatFluxTemperature;\n        mode flux;\n"
                                                f"        q uniform {q_wall!r};\n        kappaMethod fluidThermo;\n"
                                                f"        value uniform {T_REF_K};\n")}.get(field, pfix.get(field))
            else:  # cover (wall)
                out[name] = {"U": noslip, "T": "        type zeroGradient;\n"}.get(field, pfix.get(field))
        if "solid" in layout:
            out["fluid_to_solid"] = {"U": noslip, "T": coupled.format(km="fluidThermo")}.get(field, pfix.get(field))
        return out

    z0 = "0.orig"
    u0 = f"({ubar!r} 0 0)"
    _w(case / z0 / "fluid/U", _field("U", "volVectorField", "[0 1 -1 0 0 0 0]", u0, fluid_bc("U")))
    _w(case / z0 / "fluid/T", _field("T", "volScalarField", "[0 0 0 1 0 0 0]", f"{T_REF_K}", fluid_bc("T")))
    _w(case / z0 / "fluid/p_rgh", _field("p_rgh", "volScalarField", "[1 -1 -2 0 0 0 0]", "1e5", fluid_bc("p_rgh")))
    _w(case / z0 / "fluid/p", _field("p", "volScalarField", "[1 -1 -2 0 0 0 0]", "1e5", fluid_bc("p")))
    if turbulence:
        for name, (dims, start, wall) in turbulence_fields(cell, ubar, start).items():
            _w(case / z0 / "fluid" / name, _field(name, "volScalarField", dims, start, {n: kind(i) or wall for n, i, _ in layout["fluid"]} | (
                {"fluid_to_solid": wall} if "solid" in layout else {})))
    if "solid" in layout:
        _w(case / "constant/solid/thermophysicalProperties", _header("thermophysicalProperties") + f"""
thermoType {{ type heSolidThermo; mixture pureMixture; transport constIso; thermo hConst; equationOfState rhoConst;
             specie specie; energy sensibleEnthalpy; }}
mixture
{{
    specie {{ molWeight 63.5; }}
    transport {{ kappa {cell.k_solid!r}; }}
    thermodynamics {{ Hf 0; Cp {CU_CP}; }}
    equationOfState {{ rho {CU_RHO}; }}
}}
""")
        _w(case / "constant/solid/radiationProperties", _header("radiationProperties") + "radiation off;\nradiationModel none;\n")
        flux = ("        type externalWallHeatFluxTemperature;\n        mode flux;\n"
                f"        q uniform {cell.heated_flux_w_m2!r};\n        kappaMethod solidThermo;\n        value uniform {T_REF_K};\n")
        spat = {}
        for name, info, _ in layout["solid"]:
            spat[name] = kind(info) or (flux if name == "bottom" else "        type zeroGradient;\n")
        spat["solid_to_fluid"] = coupled.format(km="solidThermo")
        _w(case / z0 / "solid/T", _field("T", "volScalarField", "[0 0 0 1 0 0 0]", f"{T_REF_K}", spat))
        _w(case / z0 / "solid/p", _field("p", "volScalarField", "[1 -1 -2 0 0 0 0]", "1e5",
                                         {k: (v if v in (cyc, sym) else "        type calculated;\n        value uniform 1e5;\n")
                                          for k, v in spat.items()}))
    # --- numerics ---
    steady = transient is None
    ddt = "steadyState" if steady else "backward"
    _w(case / "system/fluid/fvSchemes", _header("fvSchemes") + f"""
ddtSchemes {{ default {ddt}; }}
gradSchemes {{ default Gauss linear; }}
divSchemes
{{
    default none;
    div(phi,U) bounded Gauss linearUpwind grad(U);
    div(phi,h) bounded Gauss linearUpwind grad(h);
    div(phi,K) bounded Gauss linear;
    div(((rho*nuEff)*dev2(T(grad(U))))) Gauss linear;
{"    div(phi,k) bounded Gauss limitedLinear 1;" + chr(10) + "    div(phi,omega) bounded Gauss limitedLinear 1;" + chr(10) if turbulence else ""}}}
laplacianSchemes {{ default Gauss linear limited corrected 0.5; }}
interpolationSchemes {{ default linear; }}
snGradSchemes {{ default limited corrected 0.5; }}
{"wallDist { method meshWave; }" + chr(10) if turbulence else ""}""")
    if steady:
        algo = """SIMPLE
{
    momentumPredictor yes;
    nNonOrthogonalCorrectors 0;
    pRefCell 0;
    pRefValue 1e5;
}
relaxationFactors
{
    fields { rho 1; p_rgh 0.3; }
    equations { U 0.7; h 0.9; }
}
"""
    else:
        algo = """PIMPLE
{
    momentumPredictor yes;
    nOuterCorrectors 1;
    nCorrectors 2;
    nNonOrthogonalCorrectors 0;
    pRefCell 0;
    pRefValue 1e5;
}
"""
    if turbulence:
        algo = algo.replace("U 0.7; h 0.9;", "U 0.7; h 0.9; k 0.7; omega 0.7;")
    final = "" if steady else f'    "(U|h{"|k|omega" if turbulence else ""})Final" {{ solver PBiCGStab; preconditioner DILU; tolerance 1e-12; relTol 0; }}\n' \
        '    p_rghFinal { solver PCG; tolerance 1e-10; relTol 0; maxIter 1000;\n' \
        '        preconditioner { preconditioner GAMG; smoother GaussSeidel; tolerance 1e-10; relTol 0; nVcycles 1; } }\n' \
        '    rhoFinal { solver PCG; preconditioner DIC; tolerance 1e-12; relTol 0; }\n'
    _w(case / "system/fluid/fvSolution", _header("fvSolution") + f"""
solvers
{{
    rho {{ solver PCG; preconditioner DIC; tolerance 1e-12; relTol 0; }}
    p_rgh {{ solver GAMG; smoother GaussSeidel; tolerance 1e-12; relTol 0.01; maxIter 50; }}
    "(U|h{"|k|omega" if turbulence else ""})" {{ solver PBiCGStab; preconditioner DILU; tolerance 1e-14; relTol 0.01; }}
{final}}}
{algo}""")
    if "solid" in layout:
        _w(case / "system/solid/fvSchemes", _header("fvSchemes") + f"""
ddtSchemes {{ default {ddt}; }}
gradSchemes {{ default Gauss linear; }}
divSchemes {{ default none; }}
laplacianSchemes {{ default Gauss linear limited corrected 0.5; }}
interpolationSchemes {{ default linear; }}
snGradSchemes {{ default limited corrected 0.5; }}
""")
        sfinal = "" if steady else ' hFinal { solver GAMG; smoother GaussSeidel; tolerance 1e-12; relTol 0; }'
        salgo = "SIMPLE { nNonOrthogonalCorrectors 0; }\nrelaxationFactors { equations { h 1; } }\n" if steady else \
            "PIMPLE { nNonOrthogonalCorrectors 0; }\n"
        _w(case / "system/solid/fvSolution", _header("fvSolution") + f"""
solvers {{ h {{ solver GAMG; smoother DICGaussSeidel; tolerance 1e-14; relTol 0.1; maxIter 20; }}{sfinal} }}
{salgo}""")
    # top level: read by the mesh utilities (splitMeshRegions) only
    _w(case / "system/fvSchemes", _header("fvSchemes") + "ddtSchemes { default steadyState; }\ngradSchemes { default Gauss linear; }\n"
       "divSchemes { default none; }\nlaplacianSchemes { default Gauss linear corrected; }\n"
       "interpolationSchemes { default linear; }\nsnGradSchemes { default corrected; }\n")
    _w(case / "system/fvSolution", _header("fvSolution") + ("" if steady else "PIMPLE { nOuterCorrectors 1; }\n"))
    if n_procs > 1:
        dec = _header("decomposeParDict") + f"numberOfSubdomains {n_procs};\nmethod scotch;\n"
        _w(case / "system/decomposeParDict", dec)
        for r in regions:
            _w(case / "system" / r / "decomposeParDict", dec)
    zmid = (cell.base_m + cell.height_m / 2) if mode == "conjugate" else P0_SLAB_MM * 1e-3 / 2
    mon = []
    if mode == "conjugate":
        mon.append("""    baseT
    {
        type surfaceFieldValue; libs (fieldFunctionObjects); region solid; regionType patch; name bottom;
        operation areaAverage; fields (T); writeFields false; writeControl timeStep; writeInterval 1; log false;
    }
    residualsSolid
    {
        type solverInfo; libs (utilityFunctionObjects); region solid; fields (h); writeResidualFields no;
    }
    heatFluid
    {
        type wallHeatFlux; libs (fieldFunctionObjects); region fluid; patches (fluid_to_solid);
        writeControl writeTime; writeFields false;
    }
    heatSolid
    {
        type wallHeatFlux; libs (fieldFunctionObjects); region solid; patches (bottom solid_to_fluid);
        writeControl writeTime; writeFields false;
    }
    floorT
    {
        type surfaceFieldValue; libs (fieldFunctionObjects); region fluid; regionType patch; name fluid_to_solid;
        operation areaAverage; fields (T); writeFields false; writeControl writeTime; log false;
    }
    planes
    {
        type surfaces; libs (sampling); region fluid; surfaceFormat raw; fields (U T); interpolationScheme cell;
        writeControl writeTime;
        surfaces { midZ { type cuttingPlane; point (0 0 %r); normal (0 0 1); interpolate false; } }
    }
    solidPlanes
    {
        type surfaces; libs (sampling); region solid; surfaceFormat raw; fields (T); interpolationScheme cell;
        writeControl writeTime;
        surfaces { lo { type patch; patches (%s); interpolate false; } wall { type patch; patches (solid_to_fluid); interpolate false; } }
    }
""" % (zmid, "symLo" if not cell.full_pitch else "sideLo"))
    else:
        mon.append("""    wallT
    {
        type surfaceFieldValue; libs (fieldFunctionObjects); region fluid; regionType patch; name pins;
        operation areaAverage; fields (T); writeFields false; writeControl timeStep; writeInterval 1; log false;
    }
    heatFluid
    {
        type wallHeatFlux; libs (fieldFunctionObjects); region fluid; patches (pins);
        writeControl writeTime; writeFields false;
    }
""")
    if steady:
        time_ctl = f"""application     chtMultiRegionSimpleFoam;
startFrom       startTime;
startTime       0;
stopAt          endTime;
endTime         {n_iter};
deltaT          1;
writeControl    timeStep;
writeInterval   {n_iter};
purgeWrite      1;
"""
    else:
        time_ctl = f"""application     chtMultiRegionFoam;
startFrom       latestTime;
startTime       0;
stopAt          endTime;
endTime         {transient['end_time']!r};
deltaT          {transient['dt0']!r};
adjustTimeStep  yes;
maxCo           {transient['max_co']!r};
maxDi           1e6;  // solid is implicit: the time step is set by the fluid Courant number
writeControl    adjustable;
writeInterval   {transient['write_interval']!r};
purgeWrite      3;
"""
    _w(case / "system/controlDict", _header("controlDict") + time_ctl + f"""writeFormat     ascii;
writePrecision  12;
timePrecision   12;
runTimeModifiable false;

functions
{{
    residualsFluid
    {{
        type solverInfo; libs (utilityFunctionObjects); region fluid; fields (U p_rgh h{" k omega" if turbulence else ""}); writeResidualFields no;
    }}
{YPLUS if turbulence else ""}{''.join(mon)}}}
""")
    return {"ubar_m_s": ubar, "q_cell_w": q_cell, "q_wall_w_m2": q_wall, "fluid_area_m2": fluid_area, "regions": regions}


def allrun(regions: list[str], n_procs: int = 1, application: str = "chtMultiRegionSimpleFoam", mesh: bool = True, finish: tuple[int, int] | None = None) -> str:
    """Shell script run inside the container.

    finish = (n, extra): after n iterations, `extra` more with the full diffusion correction in the copper. The sharp tips of a diamond give
    copper cells up to 66 degrees off square; the limited correction keeps switching there and its residual stalls at 2e-3. The full correction needs a
    little damping, which would slow the warm-up if it were on from the start."""
    lines = ["set -e", "cd /case"]
    if mesh:
        lines += ["gmshToFoam mesh.msh > log.gmshToFoam 2>&1",
                  "transformPoints -scale '(0.001 0.001 0.001)' > log.transformPoints 2>&1"]
        if "solid" in regions:
            lines += ["splitMeshRegions -cellZonesOnly -overwrite > log.splitMeshRegions 2>&1", "rm -rf constant/polyMesh"]
        else:
            lines += ["mkdir -p constant/fluid && rm -rf constant/fluid/polyMesh && mv constant/polyMesh constant/fluid/polyMesh"]
        for r in regions:
            lines.append(f"createPatch -region {r} -overwrite > log.createPatch.{r} 2>&1")
            lines.append(f"checkMesh -region {r} > log.checkMesh.{r} 2>&1")
        lines += ["rm -rf 0 && cp -r 0.orig 0"]
    solver = application
    if n_procs > 1:
        lines += ["rm -rf processor*", "decomposePar -allRegions > log.decomposePar 2>&1"]
        solver = f"mpirun --oversubscribe -np {n_procs} {application} -parallel"
    lines += [f"{solver} > log.solver 2>&1 || true"]
    if finish:
        n, extra = finish
        lines += [f"sed -i 's/^startFrom .*/startFrom latestTime;/; s/^endTime .*/endTime {n + extra};/; s/^writeInterval .*/writeInterval {extra};/' system/controlDict",
                  "sed -i 's/limited corrected 0.5/corrected/; s/h 1;/h 0.99;/' system/solid/fvSchemes system/solid/fvSolution",
                  f"{solver} >> log.solver 2>&1 || true",
                  f"for f in postProcessing/*/*/{n}/*.dat; do grep -v '^#' $f >> ${{f/\\/{n}\\//\\/0\\/}}; done"]
    if n_procs > 1:
        lines += ["reconstructPar -allRegions -latestTime > log.reconstructPar 2>&1 || true"]
    lines += [f"({PEAK_MEMORY}) > memory.peak 2>/dev/null || true"]
    return "\n".join(lines) + "\n"


def docker_cmd(case: Path, cpus: int = 1, detach: bool = False, name: str | None = None,
               source: Path | None = None) -> list[str]:
    """`source`: another case mounted read-only at /src (to map a converged solution onto a finer mesh)."""
    case = Path(case).resolve()
    cmd = ["docker", "run"] + (["-d"] if detach else ["--rm"]) + (["--name", name] if name else [])
    src = ["-v", f"{Path(source).resolve()}:/src:ro"] if source else []
    return cmd + ["--cpus", str(cpus), "--shm-size", "1g", "--user", container_user(case), "-e", "HOME=/tmp",
                  "-v", f"{case}:/case"] + src + ["-w", "/case", IMAGE, "-c", "bash /case/Allrun"]


def run_docker(case: Path, cpus: int = 1) -> None:
    subprocess.run(docker_cmd(case, cpus), check=True)
