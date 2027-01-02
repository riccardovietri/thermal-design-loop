"""Tests for investigation 018 (cutting tolerances, tip clearance, blocked channels).

Written against hand calculations and known analytical solutions before the study runs.
"""
import math

import numpy as np
import pytest

from tools.fluids import fluid_props
from tools.mesh import mesh
from tools.plate import one_stream, plate_resistance
from tools.run_cfd import run_cfd
from tools.types import Design

import run_plate as rp
from validation import cutting_tolerances as ct


@pytest.fixture(scope="module")
def plate_setup():
    cfg = rp.load("examples/plate_1kw.yaml")
    fluid = fluid_props(cfg.problem.coolant, cfg.problem.inlet_temp_c)
    req, flow = one_stream(cfg.problem, "side")
    pick = Design(0.21e-3, 0.20e-3, 4.00e-3, flow)
    return cfg, fluid, req, pick


def test_tip_clearance_parallel_plate_exact(tmp_path):
    """H = 0 reduces to flow between parallel plates (gap c), heated on one side: exact f*Re = 24, Nu = 140/26 = 5.3846."""
    cfg = rp.load("examples/plate_1kw.yaml")
    fluid = fluid_props(cfg.problem.coolant, cfg.problem.inlet_temp_c)
    req, flow = one_stream(cfg.problem, "side")
    c = 0.20e-3
    # One nominal pitch across 50 mm (n = 121 channels -> modeled width = 121 * 0.41 mm)
    design = Design(0.21e-3, 0.20e-3, 0.0, flow)
    res = ct.solve_tip_clearance(design, req, fluid, tip_clearance_m=c, out_dir=tmp_path, cells=8)

    width_modeled = design.n_channels(req.footprint_width_m) * (design.w_ch_m + design.t_fin_m)
    vdot = flow / 60e3
    # Exact Poiseuille flow between infinite parallel plates of separation c: dp = 12 * mu * L * Q / (W * c^3)
    dp_exact = 12.0 * fluid.mu * req.flow_length_m * vdot / (width_modeled * c**3)
    # Exact one-sided uniform-flux Nusselt number (Shah & London): Nu = 140 / 26, Dh = 2*c
    nu_exact = 140.0 / 26.0
    h_exact = nu_exact * fluid.k / (2.0 * c)
    area = width_modeled * req.flow_length_m
    cap = fluid.rho * fluid.cp * vdot
    r_th_exact = req.base_thickness_m / (req.solid_k * area) + 1.0 / (h_exact * area) + 1.0 / (2.0 * cap)

    assert res["dp_pa"] == pytest.approx(dp_exact, rel=1e-3)
    assert res["r_th_k_per_w"] == pytest.approx(r_th_exact, rel=1e-3)
    assert res["h_eff_w_m2k"] == pytest.approx(h_exact, rel=2e-3)
    assert res["bypass_fraction"] == pytest.approx(1.0, abs=1e-9)
    assert res["linear_residual_rel"] < 1e-10
    assert abs(res["base_flux_error_rel"]) < 1e-3


def test_tip_clearance_zero_matches_level1(tmp_path, plate_setup):
    """At c = 0 the tip-clearance solver must match the production Level 1 solver."""
    cfg, fluid, req, pick = plate_setup
    info = mesh(pick, req.base_thickness_m, tmp_path / "l1")
    ref = run_cfd(pick, req, fluid, info.path, tmp_path / "l1")
    res = ct.solve_tip_clearance(pick, req, fluid, tip_clearance_m=0.0, out_dir=tmp_path / "c0", cells=8)

    assert res["dp_pa"] == pytest.approx(ref.dp_pa, rel=1e-3)
    assert res["r_th_k_per_w"] == pytest.approx(ref.r_th_k_per_w, rel=1e-3)
    assert res["bypass_fraction"] == pytest.approx(0.0, abs=1e-12)


def test_tip_clearance_monotonic_physics(tmp_path, plate_setup):
    """Opening a clearance above the fin tips lowers dp, increases bypass flow, and raises thermal resistance."""
    _, fluid, req, pick = plate_setup
    r0 = ct.solve_tip_clearance(pick, req, fluid, tip_clearance_m=0.0, out_dir=tmp_path / "c0", cells=6)
    r1 = ct.solve_tip_clearance(pick, req, fluid, tip_clearance_m=0.10e-3, out_dir=tmp_path / "c10", cells=6)
    r2 = ct.solve_tip_clearance(pick, req, fluid, tip_clearance_m=0.30e-3, out_dir=tmp_path / "c30", cells=6)

    assert r0["dp_pa"] > r1["dp_pa"] > r2["dp_pa"]
    assert 0.0 == r0["bypass_fraction"] < r1["bypass_fraction"] < r2["bypass_fraction"] < 1.0
    assert r0["r_th_k_per_w"] < r1["r_th_k_per_w"] < r2["r_th_k_per_w"]


def test_blocked_plate_unblocked_matches_tools_plate(plate_setup):
    """With zero blocked channels, the full-width variable-strip solver matches tools.plate.plate_resistance."""
    cfg, fluid, _, _ = plate_setup
    p = cfg.problem
    cap = rp.capacity(p, fluid)
    h_eff = 78682.77
    for name, src in cfg.sources.items():
        ref = plate_resistance(h_eff, cap, p.width_m, p.length_m, p.base_m, p.solid_k, *src, "side")
        got = ct.solve_blocked_plate(
            h_eff=h_eff, capacity=cap, width_m=p.width_m, length_m=p.length_m, base_m=p.base_m,
            solid_k=p.solid_k, source_width_m=src[0], source_length_m=src[1],
            n_channels=121, blocked_indices=(), constant_flow=True,
        )
        assert got["plate_centre"] == pytest.approx(ref.r_centre_k_per_w, rel=2e-3), name
        assert got["plate_mean"] == pytest.approx(ref.r_mean_k_per_w, rel=2e-3), name
        assert got["plate_hottest"] == pytest.approx(ref.r_max_k_per_w, rel=2e-3), name
        assert abs(got["heat_balance_error"]) < 1e-11


def test_blocked_plate_1d_lateral_spreading_exact():
    """Analytical check: low-Biot thin base with an adiabatic central strip of width 2a and isothermal coolant outside.

    For Bi = h_eff * t_b / k << 1, T(y) satisfies exact 1D ODEs:
      |y| < a:          -k*t_b * T'' = q''
      a < |y| < W/2:    -k*t_b * T'' + h_eff * T = q'',  T'(W/2) = 0,  -k*t_b*T'(a+) = q''*a
    giving T(0) = q''/h_eff + q''*a/(k*t_b*m*tanh(m*(W/2 - a))) + q''*a^2/(2*k*t_b), m = sqrt(h_eff/(k*t_b)).
    """
    width_m = 0.05
    length_m = 0.05
    base_m = 0.0002  # Bi = 1e4 * 2e-4 / 390 = 0.0051 << 1 -> 1D in z
    solid_k = 390.0
    h_eff = 1e4
    n_channels = 100  # 0.5 mm pitch
    # Block 20 central channels: width 2a = 10 mm -> a = 5 mm
    blocked = tuple(range(40, 60))
    res = ct.solve_blocked_plate(
        h_eff=h_eff, capacity=1e9, width_m=width_m, length_m=length_m, base_m=base_m,
        solid_k=solid_k, source_width_m=width_m, source_length_m=length_m,
        n_channels=n_channels, blocked_indices=blocked, constant_flow=True, sub_y=2,
    )
    a = 0.005
    l_open = width_m / 2.0 - a
    flux_per_w = 1.0 / (width_m * length_m)
    m = math.sqrt(h_eff / (solid_k * base_m))
    r_exact = flux_per_w * (
        1.0 / h_eff
        + a / (solid_k * base_m * m * math.tanh(m * l_open))
        + a**2 / (2.0 * solid_k * base_m)
    )
    assert res["plate_centre"] == pytest.approx(r_exact, rel=5e-3)
    assert res["plate_hottest"] == pytest.approx(r_exact, rel=5e-3)
    assert abs(res["heat_balance_error"]) < 1e-10


def test_blocked_dp_scaling():
    """Open channels in parallel at equal header pressure scale dp by N / (N - k) at fixed total flow."""
    dp0 = 4824.44
    assert ct.blocked_dp_pa(dp0, n_channels=121, n_blocked=1, constant_flow=True) == pytest.approx(dp0 * 121 / 120)
    assert ct.blocked_dp_pa(dp0, n_channels=121, n_blocked=6, constant_flow=True) == pytest.approx(dp0 * 121 / 115)
    assert ct.blocked_dp_pa(dp0, n_channels=121, n_blocked=6, constant_flow=False) == pytest.approx(dp0)


def test_rule_evaluation_boundaries():
    """Verify the committed 018 rule trips on each of the three limits and does not loosen them."""
    base = {"dp_pa": 4824.4, "even_judged_mk_w": 18.47, "even_hottest_mk_w": 19.66, "chip_hottest_mk_w": 30.81}
    # Just below every limit -> does not trip
    ok = ct.evaluate_rule(base, [{"name": "ok", "dp_pa": 5999.0, "even_judged_mk_w": 21.99,
                                  "even_hottest_mk_w": 21.65, "chip_hottest_mk_w": 32.80}])
    assert not ok["wider_gap_triggered"]
    # Pressure limit: > 6.0 kPa trips
    p_trip = ct.evaluate_rule(base, [{"name": "dp", "dp_pa": 6001.0, "even_judged_mk_w": 18.0,
                                      "even_hottest_mk_w": 19.5, "chip_hottest_mk_w": 30.5}])
    assert p_trip["wider_gap_triggered"] and any("pressure" in r for r in p_trip["triggers"])
    # Must limit: judged center > 22 mK/W trips
    m_trip = ct.evaluate_rule(base, [{"name": "must", "dp_pa": 4000.0, "even_judged_mk_w": 22.01,
                                      "even_hottest_mk_w": 21.0, "chip_hottest_mk_w": 32.0}])
    assert m_trip["wider_gap_triggered"] and any("must" in r for r in m_trip["triggers"])
    # Hottest rise > +2.0 mK/W trips
    h_trip = ct.evaluate_rule(base, [{"name": "hot", "dp_pa": 4824.4, "even_judged_mk_w": 19.0,
                                      "even_hottest_mk_w": 20.0, "chip_hottest_mk_w": 32.82}])
    assert h_trip["wider_gap_triggered"] and any("hottest" in r for r in h_trip["triggers"])


def test_invalid_inputs_rejected(tmp_path, plate_setup):
    """Try to break: negative, NaN, and all-blocked inputs must raise ValueError."""
    cfg, fluid, req, pick = plate_setup
    p = cfg.problem
    cap = rp.capacity(p, fluid)
    with pytest.raises(ValueError):
        ct.solve_tip_clearance(pick, req, fluid, tip_clearance_m=-0.01e-3, out_dir=tmp_path)
    with pytest.raises(ValueError):
        ct.solve_tip_clearance(pick, req, fluid, tip_clearance_m=math.nan, out_dir=tmp_path)
    with pytest.raises(ValueError):
        ct.solve_blocked_plate(78683.0, cap, p.width_m, p.length_m, p.base_m, p.solid_k,
                               0.05, 0.05, n_channels=121, blocked_indices=tuple(range(121)))
    with pytest.raises(ValueError):
        ct.solve_blocked_plate(78683.0, cap, p.width_m, p.length_m, p.base_m, p.solid_k,
                               0.05, 0.05, n_channels=121, blocked_indices=(-1,))
    with pytest.raises(ValueError):
        ct.blocked_dp_pa(4824.0, n_channels=121, n_blocked=121, constant_flow=True)


def test_blocked_2d_crosscheck_exact_dp(tmp_path, plate_setup):
    """In the 2D multi-channel blocked cross-check (1 blocked per 2*n channels), dp must equal dp_0 / (1 - 0.5/n)."""
    _, fluid, req, pick = plate_setup
    info = mesh(pick, req.base_thickness_m, tmp_path / "ref")
    ref = run_cfd(pick, req, fluid, info.path, tmp_path / "ref")
    got = ct.solve_blocked_channel_2d_crosscheck(pick, req, fluid, n_half_period=5, out_dir=tmp_path / "b2d", cells=4)
    assert got["blocked_fraction"] == pytest.approx(0.10)
    assert got["dp_pa"] == pytest.approx(ref.dp_pa / 0.90, rel=1e-3)
    assert got["linear_residual_rel"] < 1e-10
    assert abs(got["base_flux_error_rel"]) < 1e-3
