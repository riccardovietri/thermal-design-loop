"""3D thermal solve of the 0.194 x 0.884 mm water channel of Lee, Garimella and Liu (2005) for investigation 007.

    uv run python validation/fine_channel_3d.py          # print the saved results (seconds, no solver)
    uv run python validation/fine_channel_3d.py --run    # solve again and save validation/fine_channel_3d.json

Only the developed-inlet (TD) case is solved here. Velocity comes from the 2D cross-section Poisson equation, so no
OpenFOAM and no Docker are needed. The uniform-inlet (SD) cases needed OpenFOAM and stay out. Isothermal walls,
thermocouple-probe sensitivities and paper curve checks from the original study also stay out.

Heated boundary conditions: H1 on three heated walls with an insulated lid, and the copper (Cu) conjugate variant
(400 W/(m K), 0.194 mm web, 1.5 mm base, uniform bottom heat flux). Mean Nusselt number uses Eq. 2 of the paper:
net advective heat divided by heated area and (area-mean wall temperature minus inlet/outlet midpoint).
"""
import argparse
import json
import math
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.linalg import eigh
from scipy.sparse import coo_matrix, csc_matrix, diags
from scipy.sparse.linalg import LinearOperator, gmres, splu, spsolve

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from level3.card import ORDER_RANGE, convergence  # noqa: E402
from level3.geometry import duct_f_re_exact  # noqa: E402
from tools.fluids import fluid_props  # noqa: E402
from validation.fine_channels import DEPTH_MM, LENGTH_MM, MEASURED, RE_MAX, WIDTH_MM, nusselt  # noqa: E402

OUT = Path(__file__).with_suffix(".json")
W_M, H_M, L_M = WIDTH_MM * 1e-3, DEPTH_MM * 1e-3, LENGTH_MM * 1e-3
DH_M = 2 * W_M * H_M / (W_M + H_M)
HALF_W, DEPTH, LENGTH = W_M / (2 * DH_M), H_M / DH_M, L_M / DH_M
COPPER_K, WEB_M, BASE_M = 400.0, W_M, 1.5e-3
CASES = ((560, 35), (1100, 25), (1100, 35), (1100, 45), (1500, 35))
BASE_N, MESHES, REFINE_CASE = 12, (8, 12, 18), (1100, 35)
X_RATIO, Y_HALF_RATIO, Z_RATIO, WEB_RATIO, BASE_RATIO = 0.25, 8.0, 60.0, 4.0, 25.0
SWEEP_TOL, GMRES_RTOL = 2e-11, 1e-9


def solved_with() -> dict:
    return {
        "inlet": "TD", "definition": "eq2", "channel_mm": [WIDTH_MM, DEPTH_MM, LENGTH_MM],
        "copper_w_mk": COPPER_K, "web_mm": WEB_M * 1e3, "base_mm": BASE_M * 1e3, "water_pressure_pa": 200000.0,
        "cases": [list(c) for c in CASES], "base_n": BASE_N, "meshes": list(MESHES), "refine_case": list(REFINE_CASE),
        "grading": [X_RATIO, Y_HALF_RATIO, Z_RATIO, WEB_RATIO, BASE_RATIO], "tolerances": [SWEEP_TOL, GMRES_RTOL],
    }


def exact_series(terms: int = 1000) -> dict:
    """Exact fully developed rectangular-duct f*Re and four-wall H1 Nu from the series in methods.md."""
    odd = np.arange(1, 2 * terms, 2, dtype=float)
    lam = math.pi**2 * ((odd / (2 * HALF_W)) ** 2 + (odd[:, None] / DEPTH) ** 2)
    weight = 64.0 / (math.pi**4 * odd**2 * odd[:, None] ** 2)
    mean = float((weight / lam).sum())
    return {"f_re": float(duct_f_re_exact(W_M / H_M)), "nu_h1": mean**2 / (4.0 * float((weight / lam**3).sum()))}


def grade(span: float, count: int, ratio: float) -> np.ndarray:
    q = np.geomspace(1.0, ratio, count)
    return span * q / q.sum()


def grid(n: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    y_half = grade(DEPTH / 2, 5 * n // 2, Y_HALF_RATIO)
    return grade(HALF_W, n, X_RATIO), np.r_[y_half, y_half[::-1]], grade(LENGTH, 10 * n, Z_RATIO)


def laplacian_2d(dx: np.ndarray, dy: np.ndarray, mask: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray, csc_matrix]:
    """2D finite-volume cell areas, index map and diffusive conductance matrix on a Cartesian grid."""
    active = np.ones((len(dy), len(dx)), dtype=bool) if mask is None else mask
    count = int(active.sum())
    idx = np.full(active.shape, -1, dtype=int)
    idx[active] = np.arange(count)
    xx, yy = np.meshgrid(dx, dy)
    i = np.r_[idx[:, :-1].ravel(), idx[:-1].ravel()]
    j = np.r_[idx[:, 1:].ravel(), idx[1:].ravel()]
    g = np.r_[(2 * yy[:, :-1] / (xx[:, 1:] + xx[:, :-1])).ravel(), (2 * xx[:-1] / (yy[1:] + yy[:-1])).ravel()]
    keep = (i >= 0) & (j >= 0)
    i, j, g = i[keep], j[keep], g[keep]
    mat = coo_matrix((np.r_[g, g, -g, -g], (np.r_[i, j, i, j], np.r_[i, j, j, i])), shape=(count, count)).tocsc()
    return (xx * yy)[active], idx, mat


def wall_faces(n: int, four_walls: bool = False) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Boundary cell indices, face lengths and wall conductances (sidewall, floor and optional lid)."""
    dx, dy, _ = grid(n)
    j = np.arange(dx.size * dy.size).reshape(-1, n)
    ids = np.r_[j[:, -1], j[0], j[-1] if four_walls else j[-1, :0]]
    ds = np.r_[dy, dx, dx if four_walls else dx[:0]]
    dist = np.r_[np.full(len(dy), dx[-1]), np.full(len(ds) - len(dy), dy[0])]
    return ids, ds, 2.0 * ds / dist


def developed_flow(n: int) -> tuple[np.ndarray, dict]:
    """Solve the cross-section Poisson equation for developed velocity and 4-wall H1 Nu."""
    dx, dy, _ = grid(n)
    area, _, lap = laplacian_2d(dx, dy)
    ids, ds, cond = wall_faces(n, four_walls=True)
    a_mat = lap + diags(np.bincount(ids, cond, minlength=area.size))
    u = spsolve(a_mat, area)
    u_mean = float((area @ u) / area.sum())
    flow = u * area / u_mean
    theta = spsolve(a_mat, flow)
    return flow, {"f_re": 1.0 / (2.0 * u_mean), "nu_h1": float(area.sum() ** 2 / (ds.sum() * (theta @ flow)))}


class ThermalSolver:
    """Steady 3D finite-volume advection-diffusion with axial conduction on the extruded cross-section."""

    def __init__(self, n: int, flow: np.ndarray, pe: float, four_walls: bool = False):
        dx, dy, self.z = grid(n)
        area, _, lap = laplacian_2d(dx, dy)
        self.flow = pe * flow
        self.ids, self.ds, self.c = wall_faces(n, four_walls)
        self.g = np.bincount(self.ids, self.c, minlength=area.size)
        self.dz = np.r_[2.0 / self.z[0], 2.0 / (self.z[1:] + self.z[:-1]), 0.0][:, None] * area
        frac = self.z / np.r_[self.z[0], self.z[1:] + self.z[:-1]]
        frac[0] = 1.0
        self.down, self.prev = (1.0 + frac[:, None]) * self.flow[None, :], frac[:, None] * self.flow[None, :]
        self.lu = [splu((d * lap + diags(d * self.g + self.down[k] + self.dz[k] + self.dz[k + 1])).tocsc()) for k, d in enumerate(self.z)]
        self.resp = [lu.solve(d * self.g) for lu, d in zip(self.lu, self.z)]
        self.den = [float(self.g @ (1.0 - v)) for v in self.resp]

    def solve(self, wall: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, int]:
        nz, n_cells = self.down.shape
        perim = float(self.ds.sum())
        t = np.zeros((nz, n_cells))
        tw = np.zeros((nz, len(self.c))) if wall is None else np.array(wall, dtype=float)
        src = None if wall is None else np.array([np.bincount(self.ids, self.c * w, minlength=n_cells) for w in tw])
        for sweep in range(1, 161):
            old, front = t.copy(), np.zeros((nz + 1, n_cells))
            for k, d in enumerate(self.z):
                rhs = front[k] + (self.prev[k] + self.dz[k]) * t[k - 1] if k else front[k].copy()
                if k + 1 < nz:
                    rhs += self.dz[k + 1] * old[k + 1]
                if src is not None:
                    rhs += d * src[k]
                t[k] = self.lu[k].solve(rhs)
                if src is None:
                    tw[k] = (perim + float(self.g @ t[k])) / self.den[k]
                    t[k] += tw[k, 0] * self.resp[k]
                front[k + 1] = self.down[k] * t[k] - (self.prev[k] * t[k - 1] if k else 0.0)
            if float(np.abs(t - old).max()) < SWEEP_TOL * max(float(np.abs(t).max()), 1e-6):
                return (tw - t[:, self.ids]) * self.c, tw, front, t, sweep
        raise RuntimeError("Thermal sweep did not converge")

    def metrics(self, sol: tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, int]) -> dict:
        q, tw, front, t, sweeps = sol
        cap, perim = float(self.flow.sum()), float(self.ds.sum())
        tb = front.sum(axis=1) / cap
        wall_mean = float(((tw @ self.ds / perim) @ self.z) / LENGTH)
        q_wall, q_net, q_inlet = float(q.sum(axis=1) @ self.z), float(tb[-1] * cap), float(self.dz[0] @ t[0])
        return {"eq2": float(q_net / (LENGTH * perim) / (wall_mean - tb[-1] / 2.0)), "bulk_out": float(tb[-1]),
                "wall_mean": wall_mean, "heat_error": abs(1.0 - q_net / q_wall), "inlet_conduction": q_inlet / q_wall,
                "balance": abs(1.0 - (q_net + q_inlet) / q_wall), "sweeps": sweeps, "t_min": float(t.min())}


@lru_cache(maxsize=6)
def copper_operator(n: int, k_ratio: float):
    """Exact extruded 3D copper Robin-to-Dirichlet operator via axial eigenmode decomposition."""
    x, y, z = grid(n)
    ext, sub = grade(WEB_M / (2 * DH_M), n, WEB_RATIO), grade(BASE_M / DH_M, 3 * n, BASE_RATIO)
    dx, dy = np.r_[x, ext], np.r_[sub[::-1], y]
    solid = np.ones((len(dy), len(dx)), dtype=bool)
    solid[len(sub):, :n] = False
    mass, idx, k_mat = laplacian_2d(dx, dy, solid)
    ids, ds = np.r_[idx[len(sub):, n], idx[len(sub) - 1, :n]], np.r_[y, x]
    cond = 2.0 * ds / np.r_[np.full(len(y), ext[0]), np.full(n, sub[0])]
    robin = 8.0 * ds / k_ratio
    factor = cond / (cond + robin)
    s_mat = k_mat + diags(np.bincount(ids, factor * robin, minlength=mass.size))
    rhs_cols = np.zeros((mass.size, len(ids) + 1))
    rhs_cols[ids, np.arange(len(ids))] = factor
    rhs_cols[idx[0], -1] = dx * ds.sum() / dx.sum() / k_ratio
    v = 2.0 / (z[:-1] + z[1:])
    lam, eig = eigh(diags([-v, np.r_[0.0, v] + np.r_[v, 0.0], -v], [-1, 0, 1]).toarray(), np.diag(z))
    lam[0] = 0.0
    diag_r = np.diag(1.0 / (cond + robin))
    modes = []
    for e_val in lam:
        r_mat = factor[:, None] * splu((s_mat + diags(e_val * mass)).tocsc()).solve(rhs_cols)[ids]
        r_mat[:, :-1] += diag_r
        modes.append(r_mat)
    r_arr, proj = np.array(modes), eig.T * z
    return lambda wall, q, heat: eig @ np.einsum("kij,kj->ki", r_arr, proj @ np.c_[wall * robin - q / k_ratio, np.full(len(z), heat)])


def solve_copper(th: ThermalSolver, n: int, k_ratio: float) -> dict:
    """Couple fluid and 3D copper across the three heated walls via Robin-preconditioned GMRES."""
    op = copper_operator(n, k_ratio)
    shape = (len(th.z), len(th.ds))
    zero = np.zeros(shape)
    rhs = op(zero, zero, 1.0).ravel()
    hist: list[float] = []
    matvec = lambda vec: (vec.reshape(shape) - op(vec.reshape(shape), th.solve(wall=vec.reshape(shape))[0], 0.0)).ravel()  # noqa: E731
    ans, info = gmres(LinearOperator((rhs.size, rhs.size), matvec=matvec, dtype=float), rhs, rtol=GMRES_RTOL, maxiter=6, callback_type="pr_norm", callback=hist.append)
    if info != 0:
        raise RuntimeError(f"Copper GMRES failed with info={info}")
    sol = th.solve(wall=ans.reshape(shape))
    q, tw = sol[:2]
    res = th.metrics(sol)
    return {**res, "base_balance": abs(1.0 - float(th.z @ q.sum(axis=1)) / (LENGTH * float(th.ds.sum()))),
            "interface_iterations": len(hist), "interface_defect": float(np.abs(tw - op(tw, q, 1.0)).max())}


def solve_case(n: int, re: float, temp_c: float, include_cu: bool = True) -> dict:
    f = fluid_props("water", temp_c)
    pe = re * f.mu * f.cp / f.k
    flow, known = developed_flow(n)
    th = ThermalSolver(n, flow, pe, four_walls=False)
    out = {"Re": re, "T_C": temp_c, "n": n, "cells": [n, 5 * n, 10 * n], "Pe": pe, "known": known,
           "screen_1d": nusselt(re, mean_water_c=temp_c), "H1": th.metrics(th.solve())}
    if include_cu:
        out["Cu"] = solve_copper(th, n, COPPER_K / f.k)
    for r in (out[k] for k in ("H1", "Cu") if k in out):
        assert r["heat_error"] < 0.01 and r["balance"] < 1e-8 and r["t_min"] > -1e-7
        assert r.get("base_balance", 0.0) < 1e-7 and r.get("interface_defect", 0.0) < 1e-7
    return out


def mesh_order(values: list[float]) -> dict:
    c = convergence(values, refinement=MESHES[1] / MESHES[0])
    lo, hi = ORDER_RANGE
    order = c["order"]
    in_range = order is not None and lo <= order <= hi
    return {"values": values, "steps": c["steps"], "order": order, "in_range": in_range, "gci": c["band"] if in_range else None}


def compare_measured(n: int = BASE_N, temp_c: float = 35.0) -> dict:
    """Compare 3-wall TD H1 (Eq. 2) and the 1D formula against the 23 measured points up to Re 1500."""
    pts = [p for p in json.loads(MEASURED.read_text())["channels"][0]["vector"] if p[0] <= RE_MAX]
    f = fluid_props("water", temp_c)
    pr, (flow, _) = f.mu * f.cp / f.k, developed_flow(n)
    err_3d = [(th := ThermalSolver(n, flow, re * pr)).metrics(th.solve())["eq2"] / obs - 1.0 for re, obs in pts]
    err_1d = [nusselt(re, mean_water_c=temp_c) / obs - 1.0 for re, obs in pts]
    return {"points": len(pts), "T_C": temp_c, "n": n, "mean_3d_h1_err": sum(err_3d) / len(err_3d),
            "mean_1d_err": sum(err_1d) / len(err_1d), "near_re_1100": [p for p in pts if abs(p[0] / 1100.0 - 1.0) <= 0.03]}


def run_all() -> dict:
    cases = [solve_case(BASE_N, re, t_c) for re, t_c in CASES]
    base_ref = next(c for c in cases if (c["Re"], c["T_C"]) == REFINE_CASE)
    meshes = [base_ref if n == BASE_N else solve_case(n, *REFINE_CASE) for n in MESHES]
    refinement = {"meshes": list(MESHES), "cases": meshes, "H1": mesh_order([m["H1"]["eq2"] for m in meshes]),
                  "Cu": mesh_order([m["Cu"]["eq2"] for m in meshes]), "f_re": mesh_order([m["known"]["f_re"] for m in meshes]),
                  "nu_h1": mesh_order([m["known"]["nu_h1"] for m in meshes])}
    return {"solved_with": solved_with(), "exact": exact_series(), "cases": cases, "refinement": refinement, "measured_23pts": compare_measured()}


def report(saved: dict) -> int:
    if saved.get("solved_with") != solved_with():
        print("Saved results were solved with different inputs. Run with --run to update.")
        return 1
    ex, ref, (lo, hi) = saved["exact"], saved["refinement"], ORDER_RANGE
    print(f"Known series: Fanning f*Re = {ex['f_re']:.4f}, four-wall Nu_H1 = {ex['nu_h1']:.4f}")
    for m in ref["cases"]:
        fe, ne = 100 * (m["known"]["f_re"] / ex["f_re"] - 1), 100 * (m["known"]["nu_h1"] / ex["nu_h1"] - 1)
        print(f"  n={m['n']:2d} ({m['cells'][0]}x{m['cells'][1]}x{m['cells'][2]}): f*Re = {m['known']['f_re']:.4f} ({fe:+.2f}%), Nu_H1 = {m['known']['nu_h1']:.4f} ({ne:+.2f}%)")
    print(f"\nDeveloped-inlet (TD) Eq. 2 Nusselt numbers on n={BASE_N} (three heated walls, insulated lid):\n  {'Re':>5} {'T(C)':>5} {'1D':>7} {'H1':>7} {'Cu':>7}")
    for c in saved["cases"]:
        print(f"  {c['Re']:5d} {c['T_C']:5d} {c['screen_1d']:7.3f} {c['H1']['eq2']:7.3f} {c['Cu']['eq2']:7.3f}")
    print(f"\nMesh study at Re {REFINE_CASE[0]}, {REFINE_CASE[1]} C (n = {', '.join(map(str, MESHES))}):")
    for label in ("H1", "Cu"):
        r = ref[label]
        vals, steps = " -> ".join(f"{v:.4f}" for v in r["values"]), ", ".join(f"{100 * s:+.2f}%" for s in r["steps"])
        ord_txt = f"order {r['order']:.2f}" if r["order"] is not None else "order undefined"
        note = f"GCI {100 * r['gci']:.2f}%" if r["in_range"] else f"outside {lo} to {hi}, so no formal GCI band is claimed"
        print(f"  {label:2s}: {vals} (steps {steps}, {ord_txt}, {note})")
    m23 = saved["measured_23pts"]
    pts_txt = ", ".join(f"{nu:.2f} at Re {re:.0f}" for re, nu in m23["near_re_1100"])
    print(f"\nAll {m23['points']} measured points up to Re {RE_MAX} at {m23['T_C']:.0f} C: TD H1 is {100 * m23['mean_3d_h1_err']:+.1f}% on average, 1D is {100 * m23['mean_1d_err']:+.1f}% (nearest to Re 1100: {pts_txt}).")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", action="store_true", help="solve all cases again and overwrite the saved JSON")
    if ap.parse_args().run:
        OUT.write_text(json.dumps(run_all(), indent=2) + "\n")
    return report(json.loads(OUT.read_text()))


if __name__ == "__main__":
    sys.exit(main())
