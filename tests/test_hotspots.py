"""The two-source map: an independent limiting solution, the plate study's own answer for even heat, and the saved numbers."""
import json

import numpy as np
import pytest

from validation import hotspots as hs

RUNS = pytest.mark.parametrize("direction", [hs.FORWARD, hs.REVERSE])


@RUNS
def test_two_heaters_without_spreading(direction):
    # In the vanishing-thickness limit, each strip absorbs its local heat flux.
    # The blocks span 30/50 of the channels, so they see 60 W/K of the 100 W/K.
    reverse = direction == hs.REVERSE
    x, y, rise, flux, outlet = hs.field(hs.LOADS["pair"], reverse, 1e5, 100, 1.25, 1e-12, 390, 1)
    xc, yc = (x[:-1] + x[1:]) / 2, (y[:-1] + y[1:]) / 2
    expected, upstream = np.zeros_like(flux), 0
    for left, power in [(2.5, 625), (27.5, 375)][:: -1 if reverse else 1]:
        active = (xc > left) & (xc < left + 20)
        strip = np.ix_(active, (yc > 10) & (yc < 40))
        fraction = (xc[active] - left) / 20
        if reverse:
            fraction = 1 - fraction
        expected[strip] = power / 0.0006
        bulk = (upstream + power * fraction) / 60
        np.testing.assert_allclose(rise[strip], bulk[:, None] + expected[strip] / 1e5, atol=1e-5, rtol=0)
        upstream += power
    np.testing.assert_allclose(flux, expected)
    assert outlet == pytest.approx(1000, abs=1e-6)


@RUNS
def test_even_heat_gives_the_plate_study_answer(direction):
    # tools/plate.py solves half the plate on its own grid. For even heat the hottest point has to be the one on the pressure curve.
    even = hs.PICK["cases"]["even"]
    assert hs.run("even", direction)["hottest_c"] - hs.P["inlet_temp_c"] == pytest.approx(hs.P["heat_load_w"] * even["hottest"], abs=0.05)


def test_saved_numbers_are_current_and_settled():
    saved = json.loads(hs.OUT.read_text())
    assert hs.solve_all() == {load: {d: pytest.approx(r, abs=2e-3) for d, r in rows.items()} for load, rows in saved.items()}
    assert max(abs(r["finer_grid_k"]) for rows in saved.values() for r in rows.values()) < 0.02
