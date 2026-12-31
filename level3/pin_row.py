"""Level 3: one whole row of long diamond pins from inlet to outlet (OpenFOAM), for plates that are shorter than the length the flow needs to develop.

`level3.pins` solves one repeating pin, so it is the plate far downstream of the inlet. Here the strip runs over all rows: half a lateral pitch wide with symmetry on
both sides, a uniform inlet ahead of the fins, a pressure outlet behind them, copper base and pins solved with the water. Coordinates as in `level3.pins`:
x along the flow with the heated copper over [0, L], y across, z up from the heated face. Units: mm in gmsh, metres in OpenFOAM.
"""
import json
import math
import shutil
from dataclasses import asdict
from pathlib import Path

import numpy as np
from numpy.polynomial import Polynomial

from tools.fluids import fluid_props

from . import pins as lp
from .foam import CU_CP, CU_RHO, MOLAR_MASS, T_REF_K, _field, _header, _w
from .pins_study import _wall_integral, flatness, parse_check_mesh, parse_dat, residual_histories

UPSTREAM_MM, DOWNSTREAM_MM = 5.0, 10.0  # plain channel ahead of and behind the copper, no heat
INTENSITY = 0.05  # of the inlet velocity


def rows(params: dict, length_mm: float) -> list[float]:
    """Pin centres along the flow: as many whole pins as fit, the rest of the length split between both ends."""
    a, s_l = params["y"] / 2, lp.diamond_pitches(params)[1]
    n = int((length_mm - 2 * a) / s_l + 1e-9) + 1
    first = (length_mm - (n - 1) * s_l) / 2
    return [first + i * s_l for i in range(n)]


def write_mesh(path: Path, params: dict, length_mm: float, base_mm: float, factor: float) -> dict:
    import gmsh
    a, b, h = params["y"] / 2, params["x"] / 2, params["h_fin"]
    top, centres = lp.diamond_pitches(params)[0] / 2, rows(params, length_mm)
    wall, core, ramp = lp.plan_sizes(params, factor)
    x0, x3, z1, z2 = -UPSTREAM_MM, length_mm + DOWNSTREAM_MM, base_mm, base_mm + h
    gmsh.initialize()
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.add("row")
        geo, pt, ln = gmsh.model.geo, {}, {}

        def line(p, q):
            for v in (p, q):
                if v not in pt:
                    pt[v] = geo.addPoint(*v, 0)
            if (q, p) in ln:
                return -ln[q, p]
            if (p, q) not in ln:
                ln[p, q] = geo.addLine(pt[p], pt[q])
            return ln[p, q]

        def surface(c):
            return geo.addPlaneSurface([geo.addCurveLoop([line(p, q) for p, q in zip(c, c[1:] + c[:1])])])

        low, up, pins, walls = [(0.0, 0.0)], [(0.0, top)], [], []
        for i, c in enumerate(centres):  # odd rows sit on the far side of the strip
            side, y, tip = (up, top, top - b) if i % 2 else (low, 0.0, b)
            corner = [(c - a, y), (c, tip), (c + a, y)]
            side += corner
            pins.append(corner)
        low.append((length_mm, 0.0)), up.append((length_mm, top))
        ahead = surface([(x0, 0.0), low[0], up[0], (x0, top)])
        between = surface(low + up[::-1])
        behind = surface([low[-1], (x3, 0.0), (x3, top), up[-1]])
        pin_surfaces = [surface(c) for c in pins]
        for c in pins:
            walls += [abs(line(c[0], c[1])), abs(line(c[1], c[2]))]
        nb, nz = max(2, round(lp.Z_CELLS["n_base"] * factor)), round(lp.Z_CELLS["n_fluid_z"] * factor)
        plan = [ahead, between, behind] + pin_surfaces
        below = geo.extrude([(2, s) for s in plan], 0, 0, base_mm, [1] * nb, lp.layer_heights(nb, lp.GRADING["base_z"], False), recombine=True)
        at = [i for i, e in enumerate(below) if e[0] == 3]
        above = geo.extrude([(2, below[i - 1][1]) for i in at], 0, 0, h, [1] * nz, lp.layer_heights(nz, lp.GRADING["fluid_z"], True), recombine=True)
        v_below, v_above = [below[i][1] for i in at], [e[1] for e in above if e[0] == 3]
        fluid, solid = v_above[:3], [v_below[1]] + v_below[3:] + v_above[3:]  # the space under the plain channels is meshed but not written
        geo.synchronize()
        lp._size_field(walls, wall, core, ramp)
        gmsh.model.mesh.generate(3)
        eps, groups = 1e-6, {}
        for _, s in gmsh.model.getEntities(2):
            x_lo, y_lo, z_lo, x_hi, y_hi, z_hi = gmsh.model.getBoundingBox(2, s)
            owners = [v for v in gmsh.model.getAdjacencies(2, s)[0] if v in fluid + solid]
            if len(owners) != 1:
                continue  # inside, or not written
            flat = lambda lo, hi, v: abs(hi - lo) < eps and abs(lo - v) < eps
            name = ("bottom" if flat(z_lo, z_hi, 0) else ("cover" if owners[0] in fluid else "pinTop") if flat(z_lo, z_hi, z2) else "plain" if flat(z_lo, z_hi, z1) else
                    "inlet" if flat(x_lo, x_hi, x0) else "outlet" if flat(x_lo, x_hi, x3) else "ends" if abs(x_hi - x_lo) < eps else
                    "lo" if flat(y_lo, y_hi, 0) else "hi" if flat(y_lo, y_hi, top) else None)
            if name is None:
                raise RuntimeError(f"surface {s} at x {x_lo}..{x_hi}, z {z_lo}..{z_hi} has no name")
            groups.setdefault(name + "Raw", []).append(s)
        for name, ss in groups.items():
            gmsh.model.addPhysicalGroup(2, ss, name=name)
        gmsh.model.addPhysicalGroup(3, fluid, name="fluid"), gmsh.model.addPhysicalGroup(3, solid, name="solid")
        gmsh.option.setNumber("Mesh.MshFileVersion", 2.2)
        gmsh.option.setNumber("Mesh.SaveAll", 0)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        gmsh.write(str(path))
        n = sum(len(t) for v in fluid + solid for t in gmsh.model.mesh.getElements(3, v)[1])
        return {"factor": factor, "wall_mm": wall, "core_mm": core, "n_rows": len(centres), "patches": sorted(groups), "n_cells": n, "box": [x0, x3, 0.0, top]}
    finally:
        gmsh.finalize()


LAYOUT = {"fluid": [("inlet", "type patch;", "inletRaw"), ("outlet", "type patch;", "outletRaw"), ("symLo", "type symmetryPlane;", "loRaw"), ("symHi", "type symmetryPlane;", "hiRaw"),
                    ("cover", "type wall;", "coverRaw"), ("plain", "type wall;", "plainRaw")],
          "solid": [("symLo", "type symmetryPlane;", "loRaw"), ("symHi", "type symmetryPlane;", "hiRaw"), ("bottom", "type wall;", "bottomRaw"),
                    ("ends", "type wall;", "endsRaw"), ("pinTop", "type wall;", "pinTopRaw")]}


def water_fits(inlet_c: float, name: str = "water", low_c: float = 15.0, high_c: float = 90.0) -> dict[str, list[float]]:
    """Viscosity and conductivity as polynomials in the temperature of the solver, where the inlet sits at T_REF_K."""
    t = np.linspace(low_c, high_c, 60)
    props = [fluid_props(name, float(x)) for x in t]
    return {k: [float(c) for c in Polynomial.fit(t - inlet_c + T_REF_K, [getattr(p, a) for p in props], 5).convert().coef] for k, a in (("mu", "mu"), ("kappa", "k"))}


def varying_water(cell: lp.PinCell, inlet_c: float) -> str:
    """Viscosity and conductivity follow the local temperature. Density and heat capacity stay at the mean value, so that mass flow and heat are those of the constant case."""
    fits = water_fits(inlet_c)
    coeffs = lambda v: "( " + " ".join(repr(x) for x in v + [0.0] * (8 - len(v))) + " )"
    return _header("thermophysicalProperties") + f"""
thermoType {{ type heRhoThermo; mixture pureMixture; transport polynomial; thermo hPolynomial; equationOfState icoPolynomial;
             specie specie; energy sensibleEnthalpy; }}
mixture
{{
    specie {{ molWeight {MOLAR_MASS}; }}
    equationOfState {{ rhoCoeffs<8> {coeffs([cell.rho])}; }}
    thermodynamics {{ Hf 0; Sf 0; CpCoeffs<8> {coeffs([cell.cp])}; }}
    transport {{ muCoeffs<8> {coeffs(fits["mu"])}; kappaCoeffs<8> {coeffs(fits["kappa"])}; }}
}}
"""


def write_case(case: Path, cell: lp.PinCell, mesh: dict, n_iter: int, n_procs: int, turbulence: str | None, intensity: float = INTENSITY,
               water_inlet_c: float | None = None) -> None:
    """The solver settings are those of `level3.pins`. Only the ends of the strip differ: velocity and temperature are given at the inlet, pressure at the outlet."""
    case, u = Path(case), cell.u_superficial
    lp.write_pin_case(case, cell, {"fluid_area_mm2": 1e6 * cell.plan_area_m2 * cell.porosity}, "conjugate", n_iter, n_procs=n_procs, turbulence=turbulence)
    (case / "constant/fluid/fvOptions").unlink()
    if water_inlet_c is not None:
        _w(case / "constant/fluid/thermophysicalProperties", varying_water(cell, water_inlet_c))
    shutil.rmtree(case / "0.orig")
    for region, entries in LAYOUT.items():
        _w(case / "system" / region / "createPatchDict", lp._create_patch_dict(entries))
    sym, coupled = "        type symmetryPlane;\n", ("        type compressible::turbulentTemperatureCoupledBaffleMixed;\n        Tnbr T;\n        kappaMethod {};\n"
                                                     f"        value uniform {T_REF_K};\n")
    given, free, wall = "        type fixedValue;\n        value uniform {};\n", "        type zeroGradient;\n", ("cover", "plain", "fluid_to_solid")

    def fluid(inlet, outlet, walls):
        return {"inlet": inlet, "outlet": outlet, "symLo": sym, "symHi": sym, **(walls if isinstance(walls, dict) else {w: walls for w in wall})}

    p_wall = "        type {};\n        value uniform 1e5;\n"
    z = case / "0.orig/fluid"
    _w(z / "U", _field("U", "volVectorField", "[0 1 -1 0 0 0 0]", f"({u!r} 0 0)", fluid(
        given.format(f"({u!r} 0 0)"), "        type inletOutlet;\n        inletValue uniform (0 0 0);\n        value uniform (0 0 0);\n", "        type noSlip;\n")))
    _w(z / "T", _field("T", "volScalarField", "[0 0 0 1 0 0 0]", f"{T_REF_K}", fluid(
        given.format(T_REF_K), f"        type inletOutlet;\n        inletValue uniform {T_REF_K};\n        value uniform {T_REF_K};\n",
        {"cover": free, "plain": free, "fluid_to_solid": coupled.format("fluidThermo")})))
    _w(z / "p_rgh", _field("p_rgh", "volScalarField", "[1 -1 -2 0 0 0 0]", "1e5", fluid(p_wall.format("fixedFluxPressure"), given.format("1e5"), p_wall.format("fixedFluxPressure"))))
    _w(z / "p", _field("p", "volScalarField", "[1 -1 -2 0 0 0 0]", "1e5", fluid(*[p_wall.format("calculated")] * 3)))
    if turbulence:
        base = lp.turbulence_fields(cell, u)
        k = 1.5 * (intensity * u) ** 2
        omega = math.sqrt(k) / (0.09**0.25 * 0.07 * 2 * cell.gap_m)
        for name, value in {"k": k, "omega": omega, "nut": k / omega, "alphat": 0.0}.items():
            dims, _, at_wall = base[name]
            calculated = f"        type calculated;\n        value uniform {value!r};\n"
            ends = (given.format(repr(value)), free) if name in ("k", "omega") else (calculated, calculated)
            _w(z / name, _field(name, "volScalarField", dims, repr(value), fluid(*ends, at_wall)))
    flux = (f"        type externalWallHeatFluxTemperature;\n        mode flux;\n        q uniform {cell.heated_flux_w_m2!r};\n        kappaMethod solidThermo;\n"
            f"        value uniform {T_REF_K};\n")
    z = case / "0.orig/solid"
    solid = {"symLo": sym, "symHi": sym, "bottom": flux, "ends": free, "pinTop": free, "solid_to_fluid": coupled.format("solidThermo")}
    _w(z / "T", _field("T", "volScalarField", "[0 0 0 1 0 0 0]", f"{T_REF_K}", solid))
    _w(z / "p", _field("p", "volScalarField", "[1 -1 -2 0 0 0 0]", "1e5", {k: v if v == sym else p_wall.format("calculated") for k, v in solid.items()}))
    control = case / "system/controlDict"
    text = control.read_text()
    text = text.replace("lo { type patch; patches (symLo); interpolate false; }", "lo { type patch; patches (bottom); interpolate false; }")
    points = " ".join(f"({x:.6e} {cell.lateral_m / 2:.6e} 1e-5)" for x in (cell.flow_length_m * f for f in (0.25, 0.5, 0.75)))
    text = text.replace("functions\n{", f"""functions
{{
    baseX
    {{
        type probes; libs (sampling); region solid; fields (T); probeLocations ({points}); writeControl timeStep; writeInterval 1;
    }}
    inletP
    {{
        type surfaceFieldValue; libs (fieldFunctionObjects); region fluid; regionType patch; name inlet;
        operation areaAverage; fields (p_rgh); writeFields false; writeControl timeStep; writeInterval 1; log false;
    }}""", 1)
    control.write_text(text)


def prepare(case: Path, params: dict, cell: lp.PinCell, factor: float, n_iter: tuple[int, int], n_procs: int = 1, turbulence: str | None = "kOmegaSST",
            intensity: float = INTENSITY, water_inlet_c: float | None = None) -> Path:
    case = Path(case)
    shutil.rmtree(case, ignore_errors=True)
    mesh = write_mesh(case / "mesh.msh", params, 1e3 * cell.flow_length_m, 1e3 * cell.base_m, factor)
    write_case(case, cell, mesh, n_iter[0], n_procs, turbulence, intensity, water_inlet_c)
    (case / "Allrun").write_text(lp.allrun(["fluid", "solid"], n_procs, finish=n_iter))
    (case / "setup.json").write_text(json.dumps({"params_mm": params, "mesh": mesh, "n_procs": n_procs, "cell": asdict(cell), "turbulence": turbulence, "intensity": intensity, "water_inlet_c": water_inlet_c}, indent=2))
    return case


def bottom_mean(points: list[tuple], x_lo: float, x_hi: float, width: float, n: int = 12) -> float:
    """Mean temperature of the heated face between two x, from values at face centres. Boxes of equal size weigh the same, so that fine cells do not count more."""
    boxes = {}
    for x, y, t in points:
        if x_lo <= x < x_hi:
            boxes.setdefault((int(n * (x - x_lo) / (x_hi - x_lo)), min(n - 1, int(n * y / width))), []).append(t)
    if not boxes:
        raise ValueError("no faces between the two x")
    return sum(sum(v) / len(v) for v in boxes.values()) / len(boxes)


def analyse(case: Path) -> dict:
    case = Path(case)
    s = json.loads((case / "setup.json").read_text())
    c = s["cell"]
    cell = lp.PinCell(**c)
    probes = [r[1:] for f in sorted((case / "postProcessing/baseX/solid").glob("*/T"), key=lambda f: float(f.parent.name)) for r in parse_dat(f)]
    p_in = [r[1] - 1e5 for r in parse_dat(case / "postProcessing/fluid/inletP/0/surfaceFieldValue.dat")]
    raw = sorted((case / "postProcessing/solidPlanes").glob("*/T_lo.raw"), key=lambda f: float(f.parent.name))[-1]
    pts = [(float(v[0]), float(v[1]), float(v[3])) for v in (line.split() for line in raw.read_text().splitlines()) if v and not v[0].startswith("#")]
    mid, period = cell.flow_length_m / 2, cell.period_m
    r = lambda x: (bottom_mean(pts, x - period / 2, x + period / 2, cell.lateral_m) - T_REF_K) / cell.heat_load_w
    q_strip = cell.heated_flux_w_m2 * cell.flow_length_m * cell.lateral_m
    q_fluid = _wall_integral(case / "postProcessing/fluid/heatFluid/0/wallHeatFlux.dat", "fluid_to_solid")
    res = residual_histories(case, ["fluid", "solid"])
    out = {"r_th_k_per_w": r(mid), "r_along_k_per_w": {f"{f:g}": r(f * cell.flow_length_m) for f in (0.1, 0.25, 0.5, 0.75, 0.9)}, "dp_pa": p_in[-1], "n_cells": s["mesh"]["n_cells"],
           "iterations": len(p_in), "residuals": {k: v[-1] for k, v in res.items()},
           "flat_last_10pct": {"r_th": flatness([(p[1] - T_REF_K) for p in probes]), "dp": flatness(p_in)},
           "energy_balance_error": abs(q_fluid) / q_strip - 1, "re_d_max": cell.re_d_max,
           "mesh_quality": {x: parse_check_mesh((case / f"log.checkMesh.{x}").read_text()) for x in ("fluid", "solid")}}
    if s["turbulence"]:
        lines = [v.split() for f in sorted((case / "postProcessing/fluid/yPlus").glob("*/yPlus.dat")) for v in f.read_text().splitlines() if "fluid_to_solid" in v]
        out["y_plus"] = dict(zip(("min", "max", "average"), map(float, lines[-1][2:5])))
    return out
