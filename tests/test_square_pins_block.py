"""The copper block under the square pins (investigation 020), against cases with a known answer. No CFD."""
import numpy as np
import pytest

from validation import level3_square_pins as v
from validation import square_pins_block as b


def test_all_the_heat_ends_up_in_the_water():
    r = b.block(420, 1.12e-5, 0.003, (0.0113, 0.0225))
    assert r["outlet_k"] == pytest.approx(r["balance_k"], rel=1e-9)


def test_a_poor_film_forces_even_heat():
    """If the film is by far the largest resistance, the heat stays even and the foot is the water plus film times heat flux."""
    film, flow = 1e-2, 420
    q, rise = v.point(flow)[0] * 1e4, v.cell(flow).coolant_rise_k
    r = b.block(flow, film, 0.003)
    assert r["foot_k"][1] - rise * v.MIDDLE_M / v.LENGTH_M == pytest.approx(film * q, rel=2e-3)


def test_copper_that_hardly_conducts_gives_the_even_answer():
    """A block 3 mm deep that conducts 100 times worse moves no heat along the flow. The drop down to the sensor is taken off again."""
    film, flow = 1.12e-5, 420
    q, rise = v.point(flow)[0] * 1e4, v.cell(flow).coolant_rise_k
    r = b.block(flow, film, 0.003, copper=3.88, depth_m=0.003)
    assert r["foot_k"][1] - rise * v.MIDDLE_M / v.LENGTH_M == pytest.approx(film * q, rel=0.02)


def test_more_copper_evens_out_the_plate_and_half_the_cells_say_the_same():
    thin, thick = (b.block(183, 1.37e-5, n, (0.0113, 0.0225))["foot_k"] for n in (0.002, 0.008))
    assert np.ptp(thick) < np.ptp(thin) and thick[1] > thin[1]
    coarse = b.block(183, 1.37e-5, 0.002, (0.0113, 0.0225), dx=4e-4)["foot_k"]
    assert coarse == pytest.approx(thin, abs=0.35)
