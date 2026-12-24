"""Verify the production Level 1 conjugate solver (tools.mesh + tools.run_cfd) against an independent solution (issue #24).

    uv run python validation/level1_conjugate.py

The reference solves the same idealised problem by another method: cell-centred finite volumes on a rectilinear grid, written with
numpy and scipy only. It shares no mesher, element, material tagging, assembly or post-processing with the production solver, and
is Richardson-extrapolated from three grids. `validation/duct_fully_developed.py` does not cover this: it assembles its own
fluid-only problem and never calls run_cfd().

Problem, per half cell (half fin, half channel, base): fully developed laminar flow, no slip on fin, floor and cover;
div(k grad T) = rho cp w dT/dz in the fluid and 0 in the solid; uniform flux on the chip face; every other outer boundary adiabatic.

Both codes solve the same equations, so this is verification. It says nothing about how well those equations describe a real plate.
"""
import sys
import tempfile
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.mesh import mesh  # noqa: E402
from tools.run_cfd import run_cfd  # noqa: E402
from tools.types import Design, Fluid, Requirements  # noqa: E402

FLUID = Fluid("PG25-like", 40.0, 1010.6, 3958.0, 0.481, 1.394e-3)  # rounded values of the study's coolant (SPEC)
COPPER, STEEL = 390.0, 16.0  # 16 W/m.K is a round low value that makes the fin and base terms dominate, not a design material
CASES = {
    "recommended design": (Design(0.3873e-3, 0.3873e-3, 3.75e-3, 1.5), COPPER),
    "wide channel": (Design(1.0e-3, 0.3e-3, 2.0e-3, 1.5), COPPER),
    "low-conductivity fins": (Design(0.5e-3, 0.5e-3, 2.0e-3, 1.5), STEEL),
}
GATE_PCT = 0.1  # on R_th, its conduction and convection part, peak R_th and dP
GRIDS = (1, 2, 4)


def requirements(solid_k: float, base_m: float = 2e-3, heat_w: float = 1000.0) -> Requirements:
    return Requirements(heat_w, 0.060, 0.060, base_m, solid_k, 40.0, 30e3, "PG25")


def _diffusion(k, dx, dy, dirichlet=None):
    """Matrix of -div(k grad) on cells k[ix, iy] (0 = not part of the domain); harmonic face values, zero-flux outer boundary.
    dirichlet: treat faces between a cell and a k = 0 neighbour, and the top boundary, as walls at zero (the no-slip condition)."""
    nx, ny = k.shape
    idx = np.arange(nx * ny).reshape(nx, ny)
    rows, cols, vals, diag = [], [], [], np.zeros(nx * ny)

    def faces(a, b, ka, kb, da, db, area):
        with np.errstate(divide="ignore", invalid="ignore"):
            g = np.where((ka > 0) & (kb > 0), area / (da / (2 * ka) + db / (2 * kb)), 0.0)
        rows.extend([a, b]), cols.extend([b, a]), vals.extend([-g, -g])
        np.add.at(diag, a, g), np.add.at(diag, b, g)
        if dirichlet:
            for me, km, ko, d in ((a, ka, kb, da), (b, kb, ka, db)):
                np.add.at(diag, me, np.where((km > 0) & (ko == 0), area * 2 * km / d, 0.0))

    gx, gy = np.meshgrid(dx, dy, indexing="ij")
    faces(idx[:-1].ravel(), idx[1:].ravel(), k[:-1].ravel(), k[1:].ravel(), gx[:-1].ravel(), gx[1:].ravel(), gy[:-1].ravel())
    faces(idx[:, :-1].ravel(), idx[:, 1:].ravel(), k[:, :-1].ravel(), k[:, 1:].ravel(), gy[:, :-1].ravel(), gy[:, 1:].ravel(),
          gx[:, :-1].ravel())
    if dirichlet:
        np.add.at(diag, idx[:, -1], 2 * k[:, -1] * dx / dy[-1])  # cover
    a = coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(nx * ny,) * 2).tocsr()
    a.setdiag(diag)
    return a


def finite_volume(design: Design, req: Requirements, fluid: Fluid, refine: int) -> np.ndarray:
    """[R_th, R_th without coolant heating, peak R_th, dP] on one grid."""
    t2, w2, tb, h = design.t_fin_m / 2, design.w_ch_m / 2, req.base_thickness_m, design.h_fin_m
    n = 8 * refine
    size = min(t2, w2) / n
    count = lambda length: max(n, 4 * refine * round(length / size / (4 * refine)))
    ns, nf, nb, nh = n if t2 <= w2 else count(t2), n if w2 <= t2 else count(w2), count(tb) // 2, count(h) // 2
    dx = np.r_[np.full(ns, t2 / ns), np.full(nf, w2 / nf)]
    dy = np.r_[np.full(nb, tb / nb), np.full(nh, h / nh)]
    vol = np.outer(dx, dy)
    wet = np.zeros(vol.shape, bool)
    wet[ns:, nb:] = True

    f = wet.ravel()
    a = _diffusion(wet.astype(float), dx, dy, dirichlet=True)[f][:, f]
    u = np.zeros(f.size)
    u[f] = spsolve(a.tocsc(), vol.ravel()[f])  # -lap(u) = 1
    int_u = u @ vol.ravel()
    channels, length = design.n_channels(req.footprint_width_m), req.flow_length_m
    v_half = design.flow_lpm / 60e3 / (2 * channels)
    dp = fluid.mu * v_half / int_u * length

    q = req.heat_load_w / (2 * channels * length)  # W per metre of half cell
    rhs = -q * u * vol.ravel() / int_u  # the coolant takes up q in proportion to the local velocity
    rhs = rhs.reshape(vol.shape)
    rhs[:, 0] += q * dx / dx.sum()
    a = _diffusion(np.where(wet, fluid.k, req.solid_k), dx, dy).tocsc()
    temp = np.r_[0.0, spsolve(a[1:, 1:], rhs.ravel()[1:])]
    temp -= (temp * u) @ vol.ravel() / int_u  # above the local bulk temperature
    face = temp.reshape(vol.shape)[:, 0] + q / dx.sum() * dy[0] / (2 * req.solid_k)
    r_mean, r_max = face @ dx / dx.sum() / req.heat_load_w, face.max() / req.heat_load_w
    caloric = 1 / (fluid.rho * fluid.cp * design.flow_lpm / 60e3)
    return np.array([r_mean + caloric / 2, r_mean, r_max + caloric, dp])


def reference(design: Design, req: Requirements, fluid: Fluid) -> tuple[np.ndarray, np.ndarray]:
    """Richardson-extrapolated values from three grids, and the change over the last refinement as a relative error bound."""
    a, b, c = (finite_volume(design, req, fluid, g) for g in GRIDS)
    ratio = np.clip((b - a) / (c - b), 2.0, 4.0)  # error reduction per halving, held between first and second order
    best = c + (c - b) / (ratio - 1)
    return best, np.maximum(np.abs(best / c - 1), np.abs(c / b - 1))


def production(design: Design, req: Requirements, fluid: Fluid, work: Path, cells: int = 8) -> np.ndarray:
    r = run_cfd(design, req, fluid, mesh(design, req.base_thickness_m, work, cells).path)
    return np.array([r.r_th_k_per_w, r.r_th_k_per_w - r.coolant_rise_k / 2 / req.heat_load_w, r.r_th_max_k_per_w, r.dp_pa])


def main() -> int:
    names = ("R_th", "R_th less coolant heating", "peak R_th", "dP")
    worst = 0.0
    for case, (design, k) in CASES.items():
        req = requirements(k)
        ref, uncertainty = reference(design, req, FLUID)
        with tempfile.TemporaryDirectory() as tmp:
            got = production(design, req, FLUID, Path(tmp))
        err = 100 * (got / ref - 1)
        worst = max(worst, np.abs(err).max())
        print(f"{case} ({design.design_id}, k = {k:g} W/m.K)")
        for n, g, r, e, s in zip(names, got, ref, err, uncertainty):
            print(f"  {n:26s} run_cfd {g:<12.6g} reference {r:<12.6g} {e:+.3f}%  (reference grid change {100 * s:.3f}%)")
    print(f"worst difference: {worst:.3f}% (gate: {GATE_PCT}%)")
    return 0 if worst < GATE_PCT else 1


if __name__ == "__main__":
    sys.exit(main())
