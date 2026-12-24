"""Issue #24: the production conjugate solve (tools.mesh + tools.run_cfd) against solutions it did not produce.

The reference in validation/level1_conjugate.py is a separate finite-volume code; the other tests are exact properties of the
equations or a hand derivation. Together they cover solid and fluid tagging, the interfaces, the fin, the base and the cover.
"""
from dataclasses import replace

import pytest

from tools.mesh import mesh
from tools.run_cfd import run_cfd
from tools.types import Design, Fluid
from validation.level1_conjugate import CASES, COPPER, FLUID, GATE_PCT, STEEL, production, reference, requirements

DESIGN = Design(0.5e-3, 0.5e-3, 2.0e-3, 1.5)  # 60 channels fill the 60 mm width exactly


def _solve(tmp_path, design=DESIGN, req=requirements(COPPER), fluid=FLUID, cells=8):
    return run_cfd(design, req, fluid, mesh(design, req.base_thickness_m, tmp_path, cells).path)


def _wall_to_bulk(r, heat_w=1000.0):
    """R_th without the coolant heating term: the part that depends on the conductivities."""
    return r.r_th_k_per_w - r.coolant_rise_k / 2 / heat_w


@pytest.mark.parametrize("case", CASES)
def test_run_cfd_matches_an_independent_finite_volume_solution(tmp_path, case):
    design, k = CASES[case]
    ref, uncertainty = reference(design, requirements(k), FLUID)
    assert uncertainty.max() < 3e-3
    assert production(design, requirements(k), FLUID, tmp_path) == pytest.approx(ref, rel=GATE_PCT / 100)


def test_heat_load_scales_temperatures_and_leaves_resistance_alone(tmp_path):
    """The energy equation is linear with constant properties: twice the heat doubles every rise above the inlet."""
    one, two = _solve(tmp_path), _solve(tmp_path, req=requirements(COPPER, heat_w=2000.0))
    assert two.r_th_k_per_w == pytest.approx(one.r_th_k_per_w, rel=1e-9)
    assert two.r_th_max_k_per_w == pytest.approx(one.r_th_max_k_per_w, rel=1e-9)
    assert two.base_avg_temp_c - 40 == pytest.approx(2 * (one.base_avg_temp_c - 40), rel=1e-9)
    assert two.base_max_temp_c - 40 == pytest.approx(2 * (one.base_max_temp_c - 40), rel=1e-9)
    assert two.dp_pa == one.dp_pa


def test_scaling_both_conductivities_scales_the_conductive_part_exactly(tmp_path):
    """div(k grad T) = source: k -> 3k in solid and fluid divides wall-to-bulk temperatures by 3 and leaves coolant heating."""
    one = _solve(tmp_path)
    three = _solve(tmp_path, req=requirements(3 * COPPER), fluid=replace(FLUID, k=3 * FLUID.k))
    assert _wall_to_bulk(three) == pytest.approx(_wall_to_bulk(one) / 3, rel=1e-8)
    assert three.coolant_rise_k == pytest.approx(one.coolant_rise_k, rel=1e-12)


def test_perfectly_conducting_solid_is_isothermal(tmp_path):
    """k_solid -> infinity: the chip face is uniform, and only fluid conductivity is left, so R scales as 1/k_fluid."""
    one = _solve(tmp_path, req=requirements(1e8))
    two = _solve(tmp_path, req=requirements(1e8), fluid=replace(FLUID, k=2 * FLUID.k))
    assert one.base_max_temp_c - one.coolant_rise_k / 2 == pytest.approx(one.base_avg_temp_c, abs=1e-3)
    assert _wall_to_bulk(two) == pytest.approx(_wall_to_bulk(one) / 2, rel=1e-4)


@pytest.mark.parametrize("k", [COPPER, STEEL])
def test_thicker_base_adds_one_dimensional_conduction(tmp_path, k):
    """Below about one pitch from the fins the flux is uniform, so 1 mm more base adds exactly 1 mm / (k A)."""
    thin, thick = (_solve(tmp_path / str(tb), req=requirements(k, base_m=tb)) for tb in (2e-3, 3e-3))
    assert thick.r_th_k_per_w - thin.r_th_k_per_w == pytest.approx(1e-3 / (k * 0.060 * 0.060), rel=1e-3)


def test_tall_fin_limit_hand_derivation(tmp_path):
    """Tall narrow channel, worked by hand. Per metre of half cell, heat q enters at the fin root.

    Away from the ends the flow is that between parallel plates and does not vary with height, and dT/dz is uniform, so the coolant
    takes q/h per unit height at every height. Fin and coolant then share one parabolic profile along the height,
    (k_s t + k_f w)/2 T'' = q/h with T' = 0 at the cover, whose root stands q h / (3 K), K = (k_s t + k_f w)/2, above its mean.
    The coolant bulk stands 17 q'' w / (70 k_f) below the wall (Nu = 140/17 on Dh = 2w, uniform flux), q'' = q/h.
    Left out: end effects at floor and cover, and heat spreading into the fin root, all of which fade as h/w grows.
    """
    w, t, k_s, k_f = 0.1e-3, 0.4e-3, COPPER, FLUID.k
    gaps = []
    for h in (4e-3, 8e-3):
        d = Design(w, t, h, 1.5)
        n = d.n_channels(0.060)
        q_per_watt = 1 / (2 * n * 0.060)
        fin = h / (3 * (k_s * t + k_f * w) / 2)
        film = 17 * w / (70 * k_f * h)
        base = 2e-3 / (k_s * (w + t) / 2)
        by_hand = q_per_watt * (base + fin + film)
        r = _solve(tmp_path / str(h), design=d, cells=4)
        gaps.append(_wall_to_bulk(r) / by_hand - 1)
    assert abs(gaps[0]) < 0.01 and abs(gaps[1]) < 0.8 * abs(gaps[0])  # 0.62% at h/w = 40, 0.44% at 80 (0.27% at 160)
