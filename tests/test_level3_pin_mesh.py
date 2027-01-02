"""Step 1 of investigation 024: the mesh can be refined in one direction, and the rule picks the direction. No solver runs here."""
import math

import pytest

from level3 import pins as lp
from validation import level3_pin_mesh as v


def rows(height, plan, residual=1e-9):
    ok = {"max_final_residual_used": residual, "flat_last_10pct": {"r_th": 1e-6, "dp": 1e-6}, "energy_balance_error": 1e-6}
    return {"height": {"r_th_k_per_w": height, **ok}, "plan": {"r_th_k_per_w": plan, **ok}}


@pytest.mark.parametrize("height, plan, fix", [(1.8, 1.1, ["height"]), (1.1, 1.9, ["plan"]), (1.3, 1.4, ["height", "plan"]), (1.6, 1.7, ["height", "plan"])])
def test_the_direction_with_more_than_half_of_the_step_is_fixed(height, plan, fix):
    out = v.judge(rows(height, plan), 1.0, 2.0)
    assert out["fix"] == fix and out["share"] == pytest.approx({"height": height - 1, "plan": plan - 1})


@pytest.mark.parametrize("residual", [1e-7, math.nan])
def test_an_unsettled_solve_gives_no_answer(residual):
    assert v.judge(rows(1.8, 1.1, residual), 1.0, 2.0)["fix"] is None


def test_height_and_plan_refine_apart(tmp_path):
    a, plan, height = (lp.write_mesh(tmp_path / f"{i}.msh", v.p.PINS, f, "conjugate", z_factor=z) for i, (f, z) in enumerate([(0.5, 0.5), (1, 0.5), (0.5, 1)]))
    assert (a["n_fluid_layers"], a["n_base_layers"]) == (plan["n_fluid_layers"], plan["n_base_layers"]) == (12, 2)
    assert (height["n_fluid_layers"], height["n_base_layers"]) == (24, 4)
    assert height["n_plan_cells"] == a["n_plan_cells"] and height["n_cells"] == 2 * a["n_cells"]
    assert plan["wall_mm"] == a["wall_mm"] / 2 and plan["n_cells"] > 3.5 * a["n_cells"]
