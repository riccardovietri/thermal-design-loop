"""The rules of issue #46: wide diamond pins in 3D against published measurements. No solver runs here."""
import copy
import math

import pytest

from validation import level3_diamond_pins as slim
from validation import level3_wide_pins as w

PLATE = "wide pins, copper"


def saved(errors=(0.0, 0.0, 0.0), coarse_shift=0.0, **bad):
    out = {}
    for mesh, shift in ((1, 0.0), (0.5, coarse_shift)):
        out[f"{mesh:g}"] = {f"{q:g}": {"r_th_k_per_w": 1e-3 * m * (1 + e) * (1 + shift) - w.INTERFACE, "max_final_residual_used": 1e-10,
                                       "flat_last_10pct": {"r_th": 1e-6, "dp": 1e-6}, "energy_balance_error": 1e-6, **bad,
                                       "solved_with": w.solved_with(PLATE, q, mesh)} for (q, m), e in zip(w.measured(PLATE).items(), errors)}
    return {PLATE: out}


def test_the_rules_are_the_ones_of_the_slim_pins():
    assert w.LIMITS is slim.LIMITS and w.N_ITER is slim.N_ITER
    assert w.pins(PLATE) == {"x": 2.0, "y": 4.0, "gap": 0.5, "h_fin": 4.0}
    assert w.pins("wide pins, wide slots, copper")["gap"] == 1.0


def test_the_flows_are_the_lowest_one_in_the_middle_and_the_highest():
    for plate, flows in w.FLOWS.items():
        q = sorted(p[0] for p in w.PLATES[plate]["measured_lpm_mk_per_w"])
        assert flows[0] == q[0] >= 0.95 and flows[2] == q[-1] and flows[1] in q


@pytest.mark.parametrize("errors, verdict", [((-0.099, 0.0, 0.099), "pass"), ((-0.101, 0.0, 0.0), "fail"), ((0.0, 0.0, 0.101), "fail"), ((0.0, 0.5, 0.0), "pass")])
def test_the_verdict_needs_both_ends(errors, verdict):
    out = w.judge(saved(errors), PLATE)
    assert out["verdict"] == verdict and out["error"] == pytest.approx(errors, abs=1e-12)


@pytest.mark.parametrize("bad", [{"max_final_residual_used": 2e-8}, {"flat_last_10pct": {"r_th": 1e-6, "dp": 2e-3}}, {"energy_balance_error": -0.02},
                                 {"r_th_k_per_w": math.nan}])
def test_an_unsettled_solve_is_no_verdict(bad):
    assert w.judge(saved(**bad), PLATE)["verdict"] == "no verdict"


def test_a_mesh_that_moves_the_answer_is_no_verdict():
    assert w.judge(saved(coarse_shift=0.031), PLATE)["verdict"] == "no verdict"
    assert w.judge(saved(coarse_shift=0.029), PLATE)["verdict"] == "pass"


def test_a_missing_solve_or_one_with_other_inputs_is_not_judged():
    assert w.judge({}, PLATE)["verdict"] == "not solved"
    data = saved()
    del data[PLATE]["1"]["2.401"]
    assert w.judge(data, PLATE)["verdict"] == "not solved"
    data = copy.deepcopy(saved())
    data[PLATE]["1"]["2.401"]["solved_with"]["metal_w_mk"] = 174.1
    assert w.judge(data, PLATE)["verdict"] == "not solved"
