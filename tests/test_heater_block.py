"""The copper block under the plates of Pinkus et al. Limits with an exact answer."""
import json
import math

import pytest

from validation import heater_block as b

C, R = 66.0, 0.0085  # W/K of the water and K/W from block to water, near the lowest flow


def test_heat_is_conserved_and_cells_do_not_matter():
    r, fine = b.reading(C, R), b.reading(C, R, cells=(240, 332))
    assert r["heat_out"] == pytest.approx(1, rel=1e-9) and r["block"] == pytest.approx(fine["block"], rel=1e-3)


def test_a_perfect_conductor_has_one_temperature():
    """All of the surface at one temperature: 1 / (C (1 - exp(-1 / (C R))))."""
    assert b.reading(C, R, k=1e7)["block"] == pytest.approx(1 / (C * (1 - math.exp(-1 / (C * R)))), rel=2e-3)


def test_a_poor_conductor_takes_the_heat_straight_up():
    """With almost no heat moving sideways the surface is the one with even heat. The line through the sensors then ends at that surface."""
    assert b.reading(C, R, k=5.0)["block"] == pytest.approx(b.reading(C, R)["even"], rel=0.03)


def test_saved_table_matches_the_saved_predictions():
    rows = json.loads(b.OUT.read_text())
    now = b.predictions()
    assert rows.keys() == now.keys()
    for plate, points in now.items():
        assert [(r["flow_lpm"], r["measured"]) for r in rows[plate]] == [(q, pytest.approx(m)) for q, _, m in points]
        assert [r["even"] for r in rows[plate]] == pytest.approx([e for _, e, _ in points], rel=1e-3)


def test_a_second_calculation_in_3d_agrees():
    """By another agent, without the first results. The base of the plate adds a little more, and ours leaves it out."""
    saved = json.loads(b.OUT.with_name("heater_block_check.json").read_text())
    for p in saved["points"]:
        c = p["flow_lpm"] / 6e4 * saved["heat_capacity"]["rho"] * saved["heat_capacity"]["cp"]
        ours = 1e3 * b.reading(c, p["even_k_per_kw"] / 1e3 - 0.5 / c)["block"]
        assert ours == pytest.approx(p["block_only_k_per_kw"], rel=5e-4)
        assert 0 < p["block_and_base_k_per_kw"] / p["block_only_k_per_kw"] - 1 < 0.004
