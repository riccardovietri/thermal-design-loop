"""Independent limiting solution and regression checks for the published map."""

import numpy as np
import pytest

from validation import hotspots as hs


@pytest.mark.parametrize("direction", [0, 1])
def test_two_heaters_without_spreading(direction):
    # In the vanishing-thickness limit, each strip absorbs its local heat flux.
    # The blocks span 30/50 of the channels, so they see 60 W/K of the 100 W/K.
    x, y, rise, flux, outlet = hs.field(
        hs.LOADS[2], direction, False, 1e5, 100, 1.25, 1e-12, 390, 1
    )
    xc, yc = (x[:-1] + x[1:]) / 2, (y[:-1] + y[1:]) / 2
    expected = np.zeros_like(flux)
    upstream = 0
    for left, power in (
        [(2.5, 625), (27.5, 375)][::-1] if direction else [(2.5, 625), (27.5, 375)]
    ):
        active = (xc > left) & (xc < left + 20)
        strip = np.ix_(active, (yc > 10) & (yc < 40))
        fraction = (xc[active] - left) / 20
        if direction:
            fraction = 1 - fraction
        expected[strip] = power / 0.0006
        bulk = (upstream + power * fraction) / 60
        reference = bulk[:, None] + expected[strip] / 1e5
        np.testing.assert_allclose(rise[strip], reference, atol=1e-5, rtol=0)
        upstream += power
    np.testing.assert_allclose(flux, expected)
    assert outlet == pytest.approx(1000, abs=1e-6)


@pytest.mark.parametrize("direction", [0, 1])
def test_published_two_source_case(direction):
    rows = hs.embedded()
    assert len(rows) == 40
    fresh = hs.run(2, 0, direction, 1.25)
    stored = rows[2, 0, direction]
    hs.compare(fresh, stored)
    with pytest.raises(AssertionError):
        hs.compare(fresh, dict(stored, peak=stored["peak"] + 1))
    assert fresh["q"] == rows[2, 0, 0]["q"]
