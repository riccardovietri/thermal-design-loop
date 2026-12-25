"""Diamond pins on the 1 kW plate: the conversion from a solved cell, and the straight fins they are set beside. The pin solve itself is not repeated here."""
import pytest

from level3 import pins_on_plate as pp


def fake_solve(rows):
    return [{**r, "h_eff_w_m2k": r["h_eff_1d"], "dp_pa": r["dp_side_1d"]} for r in rows]


SOLVED = {"r_th_k_per_w": 0.0184, "dpdx_pa_per_m": 20_000.0}


def test_the_pins_become_a_row_of_the_plate_study():
    cfg, fluid = pp.problem()
    row = pp.pin_row(SOLVED, cfg, fluid)
    assert row["dp_pa"] == pytest.approx(1000)  # 20 kPa/m over 50 mm
    # by hand: base 0.002/(390 x 0.0025) = 2.051 mK/W; coolant 1/(2 x rho cp Q); what is left is the fins, over 25 cm2
    left = 0.0184 - 0.002051 - 1 / (2 * fluid.rho * fluid.cp * 1.5 / 60e3)
    assert row["h_eff_w_m2k"] == pytest.approx(1 / (left * 0.0025), rel=1e-3)


def test_straight_fins_stay_inside_the_pins_pressure_drop_and_slot():
    cfg, fluid = pp.problem()
    out = pp.compare(SOLVED, cfg, fluid, fake_solve)
    assert out["any"]["fin_dp_pa"] <= 1000 and out["same_slot"]["fin_dp_pa"] <= 1000
    assert out["same_slot"]["fins"]["gap_m"] >= 0.0005 - 1e-12 and out["same_slot"]["fins"]["fin_m"] >= 0.0005 - 1e-12
    assert out["any"]["fins"]["h_eff_w_m2k"] > out["same_slot"]["fins"]["h_eff_w_m2k"]
    assert set(out["pins"]["cases"]) == {"even", "chip"}
