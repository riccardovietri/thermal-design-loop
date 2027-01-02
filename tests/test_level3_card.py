"""The card of docs/CFD.md: mesh convergence, flow model and near-wall cells. Expected values from published examples or by hand. No solver runs here."""
import math

import pytest

from level3 import card


def test_convergence_reproduces_the_worked_example_of_nasa():
    """Pressure recovery 0.96178, 0.96854, 0.97050 on meshes a factor 2 apart: order 1.786, band 0.103% (grc.nasa.gov/www/wind/valid/tutorial/spatconv.html)."""
    c = card.convergence([0.96178, 0.96854, 0.97050])
    assert c["ok"] and c["order"] == pytest.approx(1.786170, abs=1e-5) and c["band"] == pytest.approx(0.00103083, rel=1e-4)


def test_convergence_with_another_refinement():
    """f = 1 + h² at h = 2.25, 1.5 and 1: order 2, and the band is 1.25 times the true error of the finest value."""
    c = card.convergence([1 + 2.25**2, 1 + 1.5**2, 2.0], refinement=1.5)
    assert c["order"] == pytest.approx(2) and c["band"] == pytest.approx(1.25 * 0.5)


def test_convergence_with_two_different_refinements():
    """f = 1 + h^1.5 at h = 3, 1.5 and 1. With equal factors the same three values would give another order."""
    values = [1 + 3**1.5, 1 + 1.5**1.5, 2.0]
    c = card.convergence(values, (2.0, 1.5))
    assert c["order"] == pytest.approx(1.5) and c["band"] == pytest.approx(1.25 * 0.5) and card.convergence(values, 2.0)["order"] != pytest.approx(1.5, abs=0.1)
    assert card.convergence([1 + 2.25**2, 1 + 1.5**2, 2.0], (1.5, 1.5))["order"] == pytest.approx(2)
    assert not card.convergence([1.0, 2.0, 4.0], (1.4, 1.43))["ok"]


@pytest.mark.parametrize("values, ok", [([1.0, 2.0, 3.0], False), ([1.0, 2.0, 4.0], False), ([1.0, 2.0, 1.5], False), ([1.0, 1.0, 1.0], None),
                                        ([0.0, 9.0, 10.0], None)])  # equal steps, growing, swinging, no change, faster than the scheme can
def test_a_series_that_does_not_settle_gets_no_pass(values, ok):
    c = card.convergence(values)
    assert c["ok"] is ok and (ok is None or c["band"] is None)


def test_the_uncertainty_of_a_comparison_adds_in_squares():
    assert card.against_measurement(8.45, 7.60, 0.3, 0.4, 0.0) == {"error": pytest.approx(0.85), "u": pytest.approx(0.5), "lower_bound": False}
    assert card.against_measurement(8.45, 7.60, 0.6, None, None)["lower_bound"]


@pytest.mark.parametrize("re, model, eddy, in_time, status", [
    (150, None, None, False, "pass"), (750, None, None, False, "fail"), (750, None, None, True, "fail"), (750, "kOmegaSST", None, True, "unknown"),
    (750, "kOmegaSST", 0.035, False, "fail"), (750, "kOmegaSST", 0.035, True, "unknown"), (750, "kOmegaSST", 3.0, False, "fail"), (750, "kOmegaSST", 3.0, True, "pass")])
def test_pins_above_re_200_need_a_turbulence_model_that_does_something(re, model, eddy, in_time, status):
    assert card.pin_flow_line(re, model, eddy, in_time)["status"] == status


def test_missing_and_broken_numbers_never_pass():
    limits = {"residual": 1e-8, "flat": 1e-3, "energy": 0.01}
    assert {x["status"] for x in card.solve_lines([{}], limits)} == {"unknown"}
    row = {"max_final_residual_used": math.nan, "flat_last_10pct": {"r_th": math.inf}, "energy_balance_error": math.nan}
    assert [x["status"] for x in card.solve_lines([row], limits)][:3] == ["fail"] * 3


def test_y_plus_before_the_solve_matches_the_solved_one():
    """Slim pins at 3.847 L/min on the half-size mesh, 28325 Pa/m. By hand: the first floor cell is 149 µm and the pin cell 31 µm thick. The same mesh solved with k-omega SST
    (branch feat/slim-pins-unsteady) gave a mean of 1.81 and a largest value of 7.06."""
    from validation import level3_diamond_pins as p
    m = card.pin_mesh(p.cell(3.847), 0.5, 28325.0)
    assert m["wall_mm"] == pytest.approx(0.03125) and m["floor_mm"] == pytest.approx(0.1494, abs=1e-3)
    assert m["y_plus"]["pins"] == pytest.approx(1.81, rel=0.15) and m["y_plus"]["floor"] == pytest.approx(7.06, rel=0.15)


def test_the_saved_studies_read_as_they_should():
    status = lambda lines: {x["check"]: x["status"] for x in lines}  # noqa: E731
    straight, pins = status(card.straight_card()), status(card.pin_card())
    assert straight["mesh, resistance"] == straight["mesh, pressure drop"] == "pass"
    assert pins["mesh, resistance"] == pins["flow model"] == "fail" and pins["settled, residuals"] == "pass"


def test_results_solved_with_other_inputs_get_no_checks(monkeypatch):
    from validation import level3_diamond_pins as p
    from validation import level3_plate
    cell, ref = level3_plate.cell_and_reference()
    monkeypatch.setattr(level3_plate, "cell_and_reference", lambda: (cell, {**ref, "dp_pa": 1.01 * ref["dp_pa"]}))
    assert [x["status"] for x in card.straight_card()] == ["fail"]
    with monkeypatch.context() as m:
        m.setattr(p, "COPPER", 390.0)
        assert [x["status"] for x in card.pin_card()] == ["fail"]
    monkeypatch.setattr(p, "FINER_ITER", (6000, 1500))  # only the finest mesh is out of date
    assert [x["status"] for x in card.pin_card()] == ["fail"]
