"""Developing-flow comparison for the Radmard et al. (2023) split-flow plate (investigation 005).

Hand-worked reference values and physical limits, independent of the solver implementation.
"""
import math

import numpy as np
import pytest

from tools.fluids import fluid_props
from tools.screen_1d import nu_combined_sqrt_a, nu_h1
from validation import measured_plates as mp
from validation import split_flow_developing as sfd

PLATE = next(p for p in mp.DATA["plates"] if p["id"] == "split flow, copper")


def test_local_developing_h_eff_matches_hand_calculation_and_long_limit():
    """Radmard geometry at 1.46 L/min, x = 5.0 mm from the central inlet, worked directly from Muzychka & Yovanovich (2002) Part II."""
    flow_lpm = 1.46
    w, t, height = 0.232e-3, 0.076e-3, 2.29e-3
    width = 30.5e-3
    k_s = 385.0
    f = fluid_props("water", 32.0)
    n_ch = math.floor(width / (w + t))  # 99 channels
    assert n_ch == 99
    v_mean = (flow_lpm / 2 / 60e3) / (n_ch * w * height)
    eps = w / height
    dh = 2 * w * height / (w + height)
    root_a = math.sqrt(w * height)
    pr = f.cp * f.mu / f.k
    nu_fd_dh = nu_h1(eps)
    nu_fd_a = nu_fd_dh * root_a / dh
    h_cfd_fd = 75_000.0  # arbitrary positive developed anchor

    def footprint(factor):
        m = math.sqrt(2 * factor * nu_fd_dh * f.k / dh / (k_s * t))
        return factor * (w + 2 * math.tanh(m * height) / m) / (w + t)

    x_m = 5.0e-3
    z_star = x_m * f.mu / (f.rho * v_mean * root_a**2 * pr)
    factor = nu_combined_sqrt_a(eps, z_star, pr, nu_fd=nu_fd_a) / nu_fd_a
    expected = h_cfd_fd * footprint(factor) / footprint(1.0)

    local = sfd.local_h_eff_fn(PLATE, flow_lpm, h_cfd_fd, n_ch, f)
    assert local(x_m) == pytest.approx(expected, rel=1e-9)
    assert local(x_m) > h_cfd_fd
    # far downstream the developing conductance must converge to the developed CFD anchor
    assert local(100.0) == pytest.approx(h_cfd_fd, rel=1e-4)
    # monotonically decreasing with distance from the inlet
    xs = [0.1e-3, 0.5e-3, 2.0e-3, 5.0e-3, 12.7e-3, 22.5e-3]
    vals = [local(x) for x in xs]
    assert all(a > b for a, b in zip(vals, vals[1:]))


def test_cell_mean_h_eff_matches_direct_substitution_quadrature():
    """Cell-mean h_eff over [0, dx] (including the x^(-1/2) inlet singularity) and an interior cell."""
    flow_lpm = 1.46
    f = fluid_props("water", 32.0)
    local = sfd.local_h_eff_fn(PLATE, flow_lpm, 75_000.0, 99, f)
    cell_mean = sfd.cell_mean_h_eff_fn(local)

    # [0, 1.25 mm]: substitute x = dx * s^2 so dx_int = 2 * dx * s ds; integrand 2 * s * h(dx * s^2) is finite at s = 0
    dx = 1.25e-3
    s = np.linspace(0.0, 1.0, 20001)[1:]
    direct_0 = float(np.trapezoid(2.0 * s * np.array([local(dx * si**2) for si in s]), s))
    assert cell_mean(0.0, dx) == pytest.approx(direct_0, rel=1e-5)
    assert cell_mean(0.0, dx) > local(dx / 2) > local(dx)  # convex decreasing function: mean > midpoint > right end

    # interior cell [5.0 mm, 6.25 mm]
    xa, xb = 5.0e-3, 6.25e-3
    xs = np.linspace(xa, xb, 4001)
    direct_mid = float(np.trapezoid(np.array([local(x) for x in xs]), xs) / (xb - xa))
    assert cell_mean(xa, xb) == pytest.approx(direct_mid, rel=1e-6)


def test_cell_mean_and_inputs_refuse_invalid_values():
    f = fluid_props("water", 32.0)
    local = sfd.local_h_eff_fn(PLATE, 1.46, 75_000.0, 99, f)
    cell_mean = sfd.cell_mean_h_eff_fn(local)
    for bad in ((-1e-3, 1e-3), (1e-3, 1e-3), (2e-3, 1e-3), (math.nan, 1e-3), (0.0, math.inf)):
        with pytest.raises(ValueError):
            cell_mean(*bad)
    for bad_x in (0.0, -1e-3, math.nan):
        with pytest.raises(ValueError):
            local(bad_x)
    for bad_flow in (0.0, -1.0, math.nan):
        with pytest.raises(ValueError):
            sfd.split_developing(PLATE, bad_flow)
    for bad_base in (0.0, -0.5, math.nan):
        with pytest.raises(ValueError):
            sfd.split_developing(PLATE, 1.46, base_mm=bad_base)


def test_developing_flow_lowers_split_plate_resistance_and_conserves_heat():
    fd = mp.split(PLATE, 1.46)
    dev = sfd.split_developing(PLATE, 1.46, cell_m=1.25e-3, layers=8)
    assert dev["r_th_k_per_kw"] < fd
    assert abs(dev["heat_balance_error"]) < 1e-9
    assert dev["n_cells"] > 0


def test_mesh_check_refuses_order_outside_0_5_to_2_1_or_gci_above_1pct():
    assert sfd._mesh_check_ok({"ok": True, "order": 1.8, "band": 0.002}) is True
    assert sfd._mesh_check_ok({"ok": None, "order": 4.4, "band": 0.0001}) is False  # super-convergence is unknown, not pass
    assert sfd._mesh_check_ok({"ok": False, "order": 0.3, "band": None}) is False
    assert sfd._mesh_check_ok({"ok": True, "order": 1.2, "band": 0.015}) is False  # GCI > 1%


def test_saved_result_matches_inputs_and_records_strict_checks():
    import json
    saved = json.loads(sfd.OUT.read_text())
    assert saved["inputs"] == sfd.inputs_hash()
    primary = saved["primary_base_0_7_mm"]
    what_if = saved["what_if_base_0_07_mm"]
    assert primary["base_mm"] == 0.7 and what_if["base_mm"] == 0.07
    assert len(primary["flows"]) == 5 and len(what_if["flows"]) == 5
    assert primary["all_heat_balance_ok"] and what_if["all_heat_balance_ok"]
    assert primary["developed_verdict"] == "fail"
    # Nine-plate comparison verdict in validation/measured_plates.json stays unchanged
    mp_saved = json.loads(mp.OUT.read_text())
    split_row = next(r for r in mp.compare(mp_saved) if r["id"] == "split flow, copper")
    assert split_row["verdict"] == "fail"
