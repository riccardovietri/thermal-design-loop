"""Heat in the plain channel (investigation 025): the hand calculation against exact and published values, and the rule. No solver runs here."""
import json

import numpy as np
import pytest

from validation import level3_channel_heat as v


def test_laminar_profile_gives_the_exact_value():
    y = np.linspace(0, 20, 4001)
    assert v.nusselt_from_profiles(y, y - y**2 / 40, 0 * y, 7.0, 1.0) == pytest.approx(70 / 17, rel=1e-5)  # 140/17 on the hydraulic diameter


@pytest.mark.parametrize("name", ["re9044_pr7", "re20395_pr7", "re9045_pr4"])
def test_hand_calculation_is_near_the_direct_simulation(name):
    """Cess's eddy viscosity knows nothing of the simulation, so a misread Nu (other length, other temperature) would show as a factor of 2 or a few percent."""
    _, pr, re_tau, known, _ = v.CASES[name]
    assert v.nusselt_from_profiles(*v.hand_profiles(re_tau), pr, 1.0) == pytest.approx(known, rel=0.02)


def rows(values=(100.0, 101.0, 102.0, 102.5, 102.75), **change):
    out = [{"nu": x, "nu_second_method": x, "re_tau": 500 - 4 / 2**i, "flat": {"nu": 1e-6, "friction": 1e-6}, "n_across": 30 * 1.5**i, "y_plus_max": 0.4, "heat_balance_error": 1e-6,
            "eddy_ratio_mean": 30.0, "residual": 1e-9, "mesh_ok": True} for i, x in enumerate(values)]
    out[-1].update(change)
    return out


def test_both_sides_of_the_limit():
    assert v.judge_one(rows(), 102.75 / 1.0499, 0.05, True)["verdict"] == "pass"
    assert v.judge_one(rows(), 102.75 / 1.0501, 0.05, True)["verdict"] == "fail"
    assert v.judge_one(rows(), 102.75 / 0.9499, 0.05, True)["verdict"] == "fail"
    assert v.judge_one(rows(), 50.0, None, True)["verdict"] == "reported only"


@pytest.mark.parametrize("change", [{"residual": 1e-5}, {"residual": float("nan")}, {"flat": {"nu": 2e-3, "friction": 0}}, {"heat_balance_error": 0.02}, {"y_plus_max": 1.1},
                                    {"nu_second_method": 104.0}, {"eddy_ratio_mean": 0.05}, {"mesh_ok": False}, {"nu": 103.2}, {"nu": float("nan")}])
def test_a_missed_check_gives_no_verdict(change):
    assert v.judge_one(rows(**change), 102.0, 0.05, True)["verdict"] == "no verdict"


def test_steps_that_do_not_shrink_give_no_verdict():
    assert v.judge_one(rows((100.0, 100.5, 101.0, 101.5, 102.0)), 102.0, 0.05, True)["verdict"] == "no verdict"


def test_the_saved_result_has_no_verdict_because_the_last_mesh_step_is_too_large():
    """The numbers quoted in investigation 025."""
    out = v.judge(json.loads(v.OUT.read_text()))
    assert out["unset"] == out["0.85"] == "no verdict"
    for name, by in out["cases"].items():
        for c in by.values():
            assert [k for k, ok in c["checks"].items() if not ok] == ([] if name == "laminar_pr7" else ["last mesh step"])
    errors = {(n, p): 100 * c["errors"][-1] for n, by in out["cases"].items() for p, c in by.items()}
    assert errors["re9044_pr7", "unset"] == pytest.approx(-1.35, abs=0.01) and errors["re9044_pr7", "0.85"] == pytest.approx(4.94, abs=0.01)
    assert errors["re20395_pr7", "unset"] == pytest.approx(-1.70, abs=0.01) and errors["re20395_pr7", "0.85"] == pytest.approx(4.91, abs=0.01)
