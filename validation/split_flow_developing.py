"""Developing-flow second column for the split-flow plate of Radmard et al. (2023) (investigation 005).

    uv run python validation/split_flow_developing.py         # print the saved comparison table (seconds)
    uv run python validation/split_flow_developing.py --run   # solve all five flows on three meshes and save json

Level 1 conjugate cross-section CFD gives the fully developed fin conductance h_eff for one half-plate (half the flow over
half the length, as in `validation/measured_plates.py`). Along each 22.5 mm half-channel from the central inlet (x = 0),
local h_eff(x) is scaled by the 1D fin-array effective-conductance ratio using the published simultaneously developing local
Nusselt relation of Muzychka & Yovanovich (2002) Part II (Eqs. 48, 50-52, anchored to Shah & London Nu_H1, `tools/screen_1d.py`),
with cell-mean h_eff integrated over each streamwise cell of `tools/plate.py`.

Nothing is fitted to the measurement. The verdict of the nine plates in `validation/measured_plates.py` does not change here.
The 0.07 mm base from the paper's text (ASSUMPTIONS C6) is saved beside the 0.7 mm table base as a what-if only, never as a result.
"""
import argparse
import hashlib
import json
import math
import sys
from collections.abc import Callable
from pathlib import Path

from scipy.integrate import quad

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from level3.card import against_measurement, convergence  # noqa: E402
from tools.fluids import fluid_props  # noqa: E402
from tools.plate import effective_h, interface_resistance, plate_mesh_counts, plate_resistance  # noqa: E402
from tools.screen_1d import nu_combined_sqrt_a, nu_h1  # noqa: E402
from tools.types import Design, Fluid, require_positive  # noqa: E402
from validation import measured_plates as mp  # noqa: E402

OUT = Path(__file__).with_suffix(".json")
PLATE = next(p for p in mp.DATA["plates"] if p["id"] == "split flow, copper")
RADMARD = mp.RADMARD
LIMIT = mp.DATA["limit"]  # 10%, same as the nine plates
DIGITIZATION_U_K_PER_KW = 0.1  # Radmard figure 11 reading uncertainty (ASSUMPTIONS C1)
WHAT_IF_BASE_MM = 0.07  # paper's text value (ASSUMPTIONS C6); what-if only, never a result
MESHES = (("coarse", 1.25e-3, 4), ("medium", 0.625e-3, 8), ("fine", 0.3125e-3, 16))
HEAT_BALANCE_LIMIT = 0.01
GCI_LIMIT = 0.01


def inputs_hash() -> str:
    fixed = {"source": RADMARD, "plate": {k: PLATE[k] for k in ("id", "kind", "k_w_mk", "geometry_mm", "measured_lpm_mk_per_w")},
             "meshes": MESHES, "what_if_base_mm": WHAT_IF_BASE_MM}
    return hashlib.sha256(json.dumps(fixed, sort_keys=True).encode()).hexdigest()[:16]


def local_h_eff_fn(plate: dict, flow_lpm: float, h_cfd_fd: float, n_channels: int, fluid: Fluid) -> Callable[[float], float]:
    """Local fin-root conductance h_eff(x) (W/m2K) at distance x (m) from the central inlet of a split-flow half-channel."""
    require_positive(flow_lpm=flow_lpm, h_cfd_fd=h_cfd_fd)
    if isinstance(n_channels, bool) or not isinstance(n_channels, int) or n_channels < 1:
        raise ValueError(f"n_channels must be a positive integer, got {n_channels!r}")
    g, k_s = plate["geometry_mm"], plate["k_w_mk"]
    w, t, height = g["gap"] * 1e-3, g["fin"] * 1e-3, g["height"] * 1e-3
    eps = min(w, height) / max(w, height)
    dh = 2 * w * height / (w + height)
    root_a = math.sqrt(w * height)
    v_mean = (flow_lpm / 2 / 60e3) / (n_channels * w * height)
    pr = fluid.cp * fluid.mu / fluid.k
    nu_fd_dh = nu_h1(eps)
    nu_fd_a = nu_fd_dh * root_a / dh

    def footprint_h(factor: float) -> float:
        m = math.sqrt(2 * factor * nu_fd_dh * fluid.k / dh / (k_s * t))
        return factor * (w + 2 * math.tanh(m * height) / m) / (w + t)

    fp_fd = footprint_h(1.0)
    z_coeff = fluid.mu / (fluid.rho * v_mean * root_a**2 * pr)

    def local_h(x_m: float) -> float:
        require_positive(x_m=x_m)
        factor = nu_combined_sqrt_a(eps, x_m * z_coeff, pr, nu_fd=nu_fd_a) / nu_fd_a
        return h_cfd_fd * footprint_h(factor) / fp_fd

    return local_h


def cell_mean_h_eff_fn(local_h: Callable[[float], float]) -> Callable[[float, float], float]:
    """Cell-mean conductance (1 / (x_hi - x_lo)) * integral_{x_lo}^{x_hi} local_h(x) dx.
    On cell 0 ([0, x_hi]), the substitution x = x_hi * s^2 removes the integrable x^(-1/2) inlet singularity."""
    def cell_mean(x_lo: float, x_hi: float) -> float:
        if not (math.isfinite(x_lo) and math.isfinite(x_hi)) or x_lo < 0.0 or x_hi <= x_lo:
            raise ValueError(f"need 0 <= x_lo < x_hi finite, got ({x_lo!r}, {x_hi!r})")
        if x_lo == 0.0:
            val, _ = quad(lambda s: 2.0 * s * local_h(x_hi * s * s), 0.0, 1.0, epsabs=0, epsrel=1e-9, limit=200)
            return float(val)
        val, _ = quad(local_h, x_lo, x_hi, epsabs=0, epsrel=1e-9, limit=200)
        return float(val / (x_hi - x_lo))

    return cell_mean


def split_developing(plate: dict, flow_lpm: float, *, cell_m: float = 0.3125e-3, layers: int = 16,
                     base_mm: float | None = None, cfd_cache: dict | None = None) -> dict:
    """Split-flow plate resistance with combined-entry developing flow along each half-channel."""
    require_positive(flow_lpm=flow_lpm, cell_m=cell_m)
    g, k = plate["geometry_mm"], plate["k_w_mk"]
    b_mm = g["base"] if base_mm is None else base_mm
    require_positive(base_mm=b_mm)
    width, length = (x * 1e-3 for x in RADMARD["finned_mm"])
    heater, base, f = RADMARD["heater_mm"][0] * 1e-3, b_mm * 1e-3, fluid_props("water", RADMARD["inlet_c"])
    key = (flow_lpm, b_mm)
    if cfd_cache is not None and key in cfd_cache:
        c = cfd_cache[key]
    else:
        c = mp._fins(Design(g["gap"] * 1e-3, g["fin"] * 1e-3, g["height"] * 1e-3, flow_lpm / 2),
                     mp._req(k, width, length / 2, base, RADMARD["inlet_c"]), f)
        if cfd_cache is not None:
            cfd_cache[key] = c
    cap = f.rho * f.cp * flow_lpm / 60e3
    h_fd = effective_h(c.r_th_k_per_w, width * length / 2, base, k, cap / 2)
    h_cell = cell_mean_h_eff_fn(local_h_eff_fn(plate, flow_lpm, h_fd, c.n_channels, f))
    p = plate_resistance(h_cell, cap, width, length, base, k, heater, heater, flow_path="split", cell_m=cell_m, layers=layers)
    r_tim = interface_resistance(RADMARD["interface_k_cm2_per_w"], heater, heater)
    nx, ny, nz = plate_mesh_counts(width, length, heater, heater, "split", cell_m, layers)
    return {
        "r_th_k_per_kw": 1e3 * (p.r_centre_k_per_w + r_tim),
        "r_mean_k_per_kw": 1e3 * (p.r_mean_k_per_w + r_tim),
        "r_max_k_per_kw": 1e3 * (p.r_max_k_per_w + r_tim),
        "heat_balance_error": p.heat_balance_error,
        "reynolds": c.reynolds,
        "h_eff_fd_w_m2k": h_fd,
        "n_channels": c.n_channels,
        "nx": nx,
        "ny": ny,
        "nz": nz,
        "n_cells": nx * ny * nz,
    }


DIAGNOSTIC_MESHES = ((1.25e-3, 4), (0.88e-3, 6), (0.625e-3, 8), (0.44e-3, 11), (0.3125e-3, 16))


def _mesh_check_ok(conv: dict) -> bool:
    """Strict docs/CFD.md and investigation 005 rule check: observed order in [0.5, 2.1] (conv['ok'] is True) and GCI < 1%."""
    return conv["ok"] is True and conv["band"] is not None and conv["band"] < GCI_LIMIT


def _study_for_base(base_mm: float) -> dict:
    p_case = dict(PLATE, geometry_mm=dict(PLATE["geometry_mm"], base=base_mm))
    cfd_cache: dict = {}
    rows = []
    for flow, measured in PLATE["measured_lpm_mk_per_w"]:
        developed = mp.split(p_case, flow)
        meshes = {}
        for name, cell_m, layers in MESHES:
            meshes[name] = split_developing(p_case, flow, cell_m=cell_m, layers=layers, base_mm=base_mm, cfd_cache=cfd_cache)
        vals = [meshes[name]["r_th_k_per_kw"] for name, _, _ in MESHES]
        mean_vals = [meshes[name]["r_mean_k_per_kw"] for name, _, _ in MESHES]
        n_cells = [meshes[name]["n_cells"] for name, _, _ in MESHES]
        r_cm = (n_cells[1] / n_cells[0]) ** (1 / 3)
        r_mf = (n_cells[2] / n_cells[1]) ** (1 / 3)
        conv = convergence(vals, refinement=(r_cm, r_mf))
        conv_mean = convergence(mean_vals, refinement=(r_cm, r_mf))
        r_fine = vals[-1]
        u_meas = math.hypot(RADMARD["uncertainty"] * measured, DIGITIZATION_U_K_PER_KW)
        u_mesh = None if conv["band"] is None else r_fine * conv["band"] / 2.0
        vv = against_measurement(r_fine, measured, u_meas, u_mesh, None)
        rows.append({
            "flow_lpm": flow,
            "measured_k_per_kw": measured,
            "reynolds": meshes["fine"]["reynolds"],
            "developed_k_per_kw": round(developed, 4),
            "developed_error": developed / measured - 1.0,
            "developing_k_per_kw": round(r_fine, 4),
            "developing_error": r_fine / measured - 1.0,
            "shift_vs_developed": r_fine / developed - 1.0,
            "meshes": meshes,
            "refinement_ratios": [r_cm, r_mf],
            "mesh_convergence": conv,
            "mean_mesh_convergence": conv_mean,
            "vv20": vv,
            "heat_balance_ok": all(abs(meshes[name]["heat_balance_error"]) < HEAT_BALANCE_LIMIT for name, _, _ in MESHES),
            "mesh_order_ok": conv["ok"] is True,
            "mesh_band_ok": _mesh_check_ok(conv),
        })
    dev_errs = [r["developing_error"] for r in rows]
    fd_errs = [r["developed_error"] for r in rows]
    return {
        "base_mm": base_mm,
        "developed_verdict": mp.verdict(fd_errs, LIMIT),
        "developing_verdict": mp.verdict(dev_errs, LIMIT),
        "all_heat_balance_ok": all(r["heat_balance_ok"] for r in rows),
        "all_mesh_order_ok": all(r["mesh_order_ok"] for r in rows),
        "all_mesh_band_ok": all(r["mesh_band_ok"] for r in rows),
        "developed_error_range": [min(fd_errs), max(fd_errs)],
        "developing_error_range": [min(dev_errs), max(dev_errs)],
        "flows": rows,
    }


def _diagnostic_five_grids() -> list[dict]:
    """Five-grid check at 0.93 L/min, base = 0.7 mm, diagnosing why the 3-mesh observed order on r_centre exceeds 2.1."""
    flow = PLATE["measured_lpm_mk_per_w"][0][0]
    cfd_cache: dict = {}
    out = []
    for cell_m, layers in DIAGNOSTIC_MESHES:
        r = split_developing(PLATE, flow, cell_m=cell_m, layers=layers, cfd_cache=cfd_cache)
        out.append({"cell_mm": round(cell_m * 1e3, 4), "layers": layers, "n_cells": r["n_cells"],
                    "r_th_k_per_kw": r["r_th_k_per_kw"], "r_mean_k_per_kw": r["r_mean_k_per_kw"],
                    "heat_balance_error": r["heat_balance_error"]})
    return out


def run_study() -> dict:
    return {
        "inputs": inputs_hash(),
        "limit": LIMIT,
        "primary_base_0_7_mm": _study_for_base(PLATE["geometry_mm"]["base"]),
        "what_if_base_0_07_mm": _study_for_base(WHAT_IF_BASE_MM),
        "diagnostic_0_93_lpm_five_grids": _diagnostic_five_grids(),
    }


def _print_table(title: str, block: dict) -> None:
    print(f"\n{title} (base = {block['base_mm']:g} mm)")
    print(f"{'Flow':>6s} {'Re':>6s} {'Meas':>7s} {'Devel':>8s} {'Err_fd':>8s} {'Deving':>8s} {'Err_dev':>8s} {'Shift':>7s} {'Order':>6s} {'OrdOK':>6s} {'GCI':>6s} {'VV20_u':>7s}")
    for r in block["flows"]:
        c = r["mesh_convergence"]
        order_s = f"{c['order']:.2f}" if c["order"] is not None else "n/a"
        ord_ok = "pass" if c["ok"] is True else "unkn" if c["ok"] is None else "fail"
        gci_s = f"{100 * c['band']:.2f}%" if c["band"] is not None else "n/a"
        print(f"{r['flow_lpm']:6.2f} {r['reynolds']:6.1f} {r['measured_k_per_kw']:7.2f} "
              f"{r['developed_k_per_kw']:8.3f} {100 * r['developed_error']:+7.2f}% "
              f"{r['developing_k_per_kw']:8.3f} {100 * r['developing_error']:+7.2f}% "
              f"{100 * r['shift_vs_developed']:+6.2f}% {order_s:>6s} {ord_ok:>6s} {gci_s:>6s} {r['vv20']['u']:7.2f}")
    lo_fd, hi_fd = block["developed_error_range"]
    lo_d, hi_d = block["developing_error_range"]
    print(f"  Developed:  {100 * lo_fd:+.1f}% to {100 * hi_fd:+.1f}% ({block['developed_verdict']})")
    print(f"  Developing: {100 * lo_d:+.1f}% to {100 * hi_d:+.1f}% ({block['developing_verdict']}); "
          f"heat balance ok={block['all_heat_balance_ok']}, mesh order in [0.5,2.1] ok={block['all_mesh_order_ok']}, "
          f"mesh check ok={block['all_mesh_band_ok']}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", action="store_true", help="solve all five flows on three meshes and save json")
    if ap.parse_args().run:
        OUT.write_text(json.dumps(run_study(), indent=1) + "\n")
    saved = json.loads(OUT.read_text())
    if saved.get("inputs") != inputs_hash():
        print("Inputs changed after the saved run. Use --run.")
        return 1
    _print_table("Primary result (Table 1 base)", saved["primary_base_0_7_mm"])
    _print_table("What-if only (text base, ASSUMPTIONS C6 — not a result)", saved["what_if_base_0_07_mm"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
