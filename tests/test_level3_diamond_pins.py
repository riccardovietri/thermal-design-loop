"""The rules of piece 10 in docs/work-plan.md: slim diamond pins in 3D against a published measurement. No solver runs here."""
import copy

import pytest

from validation import level3_diamond_pins as v


def saved(errors=(0.0, 0.0, 0.0), coarse_shift=0.0, **bad):
    """Results that miss the measurement by `errors`, with every gate met unless overridden."""
    rows = {}
    for (flow, measured), e in zip(v.MEASURED.items(), errors):
        rows[f"{flow:g}"] = {"r_th_k_per_w": 1e-3 * measured * (1 + e) - v.INTERFACE, "max_final_residual_used": 1e-10,
                             "flat_last_10pct": {"r_th": 1e-6, "dp": 1e-6}, "energy_balance_error": 1e-6, **bad}
    coarse = copy.deepcopy(rows)
    for row in coarse.values():
        row["r_th_k_per_w"] += coarse_shift * (row["r_th_k_per_w"] + v.INTERFACE)
    return {"1": rows, "0.5": coarse}


def test_the_limits_are_the_ones_written_down_before_the_run():
    assert v.LIMITS == {"error": 0.10, "residual": 1e-8, "flat": 1e-3, "energy": 0.01, "mesh": 0.03}
    assert list(v.MEASURED) == [0.962, 2.446, 3.847]


@pytest.mark.parametrize("errors, verdict", [((-0.099, 0.0, 0.099), "pass"), ((-0.101, 0.0, 0.0), "fail"), ((0.0, 0.0, 0.101), "fail"),
                                             ((0.0, 0.5, 0.0), "pass")])  # the rule looks at the lowest and the highest flow
def test_the_verdict_needs_both_ends(errors, verdict):
    out = v.judge(saved(errors))
    assert out["verdict"] == verdict
    assert list(out["error"].values()) == pytest.approx(errors, abs=1e-12)


@pytest.mark.parametrize("bad", [{"max_final_residual_used": 2e-8}, {"flat_last_10pct": {"r_th": 1e-6, "dp": 2e-3}}, {"energy_balance_error": -0.02}])
def test_an_unsettled_solve_is_no_verdict(bad):
    assert v.judge(saved(**bad))["verdict"] == "no verdict"
    assert v.judge(saved((0.5, 0, 0), **bad))["verdict"] == "no verdict"


def test_a_mesh_that_moves_the_answer_is_no_verdict():
    assert v.judge(saved(coarse_shift=0.031))["verdict"] == "no verdict"
    assert v.judge(saved(coarse_shift=0.029))["verdict"] == "pass"


def test_the_water_is_at_the_mean_of_inlet_and_outlet():
    # 1 kW at 0.962 L/min: 1000 / (995 x 4180 x 1.603e-5) = 15.0 K of warming, so the water is taken at 26 + 7.5 C
    f = v.water(0.962)
    assert 1000 / (f.rho * f.cp * 0.962 / 60e3) == pytest.approx(15.0, abs=0.1)
    assert f.mu == pytest.approx(7.4e-4, rel=0.01)  # IAPWS, 33.5 C
