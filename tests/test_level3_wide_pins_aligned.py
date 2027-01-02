"""The mesh with rows along the slots for the wide pins, its rule and its cost estimate (investigation 013). No solver runs here."""
import math

import pytest

from level3 import pins as lp
from validation import level3_wide_pins_aligned as v

OK = {"max_final_residual_used": 1e-10, "flat_last_10pct": {"h": 1e-6, "dpdx": 1e-6}}


@pytest.mark.parametrize("plate", v.PLATES)
def test_the_slice_has_the_shape_of_the_pins(tmp_path, plate):
    m = lp.write_mesh(tmp_path / "m.msh", v.wide.pins(plate), 1, "p0", layers={"plan": v.PLAN})
    gap = v.wide.pins(plate)["gap"]
    scale = 1 + gap * math.hypot(2, 4) / 8  # pin plus half the slots around it, 2 x 4 mm
    assert m["pin_area_mm2"] == pytest.approx(4.0) and m["fluid_area_mm2"] == pytest.approx(4.0 * (scale**2 - 1))
    assert m["pin_perimeter_mm"] == pytest.approx(4 * math.hypot(1, 2))
    assert m["plan_element_types"] == ["Quadrilateral 4"] and m["periodic_nodes_match"]


def test_first_cells_at_all_walls_are_within_a_factor_of_two():
    for size, layers in v.LAYERS.items():
        floor = 4.0 * lp.layer_heights(layers["n_fluid_z"], v.Z_RATIO, symmetric=True)[0]
        assert floor == pytest.approx(0.008 / size, rel=0.03)
        assert 0.5 < floor / (v.PLAN["wall"] / size) < 2


def case(values, n=(1000, 2000, 4000), reference=1.0, **bad):
    fe = {f"{c}": {"h_w_m2k": reference, "dpdx_pa_per_m": reference} for c in v.CELLS}
    return {"finite_elements": fe, "aligned_full": {f"{s:g}": {"h_w_m2k": x, "dpdx_pa_per_m": x, "n_cells": k, **OK, **bad} for s, x, k in zip(v.SIZES, values, n)}}


# One cell thick, so twice the cells is a step of sqrt(2). Errors of 1.6, 0.8 and 0.4% then shrink with order 2, and equal steps have order 0.
@pytest.mark.parametrize("values, verdict", [((1.016, 1.008, 1.004), "good enough"), ((1.024, 1.012, 1.006), "not good enough"), ((1.01, 1.005, 1.0), "not good enough"),
                                             ((1.01, 1.0, 1.005), "not good enough"), ((0.984, 0.992, 0.996), "good enough")])
def test_the_rule_of_the_slice(values, verdict):
    out = v.judge(case(values))
    assert out["verdict"] == verdict
    if verdict == "good enough":
        assert out["order"]["h_w_m2k"] == pytest.approx(2.0, abs=1e-6)


@pytest.mark.parametrize("bad", [{"max_final_residual_used": 1e-5}, {"flat_last_10pct": {"h": 1e-2, "dpdx": 0}}, {"h_w_m2k": math.nan}, {"failed": "stopped"}])
def test_an_unsettled_slice_gives_no_answer(bad):
    assert v.judge(case((1.016, 1.008, 1.004), **bad))["verdict"].startswith("no answer")


def test_finite_elements_that_did_not_settle_give_no_answer():
    c = case((1.016, 1.008, 1.004))
    c["finite_elements"]["13"] = {"failed": "Newton"}
    assert v.judge(c)["verdict"].startswith("no answer")


def test_the_cost_grows_with_cells_and_with_shorter_steps():
    # 80 passes of 0.01 s in steps of 10 us at 0.9 s each: 80,000 steps, 20 h. Eight times the cells and half the step: 16 times that.
    row = {"pass_s": 0.01, "step_s": 1e-5, "seconds_per_step": 0.9, "n_cells": 100, "warm_up_h": 0.5, "memory_gb": 2.0}
    out = v.estimate(row, {1: 100, 2: 800})
    assert out["1"]["hours"] == pytest.approx(20) and out["1"]["hours_half_step"] == pytest.approx(40)
    assert out["2"]["hours"] == pytest.approx(320) and out["2"]["memory_gb"] == pytest.approx(16) and out["2"]["warm_up_h"] == pytest.approx(4)


def test_the_timing_run_starts_calm_and_on_the_coarsest_size():
    cfg = v.cost_settings(v.PLATES[0])
    assert cfg["dt0"] == 1e-7 and cfg["mesh"] == 1 and cfg["aligned"]["plan"] == v.PLAN and cfg["flow_lpm"] == 3.802


def test_the_full_correction_changes_the_water_and_nothing_else(tmp_path):
    plate = v.PLATES[0]
    case = v.prepare(v.wide.pins(plate), "p0", 1, 1, case=tmp_path / "c", cell=v.wide.cell(plate, 0.962), layers={"plan": v.PLAN})
    before = {f: f.read_text() for f in (case / "system").rglob("*") if f.is_file()}
    v.full_correction(case / "system")
    changed = [f for f, text in before.items() if f.read_text() != text]
    assert changed == [case / "system/fluid/fvSchemes"]
    text = changed[0].read_text()
    assert "laplacianSchemes { default Gauss linear corrected; }" in text and "snGradSchemes { default corrected; }" in text
    with pytest.raises(ValueError):
        v.full_correction(case / "system")


@pytest.mark.parametrize("plate", v.PLATES)
def test_the_last_try_refines_every_direction_by_the_same_factor(tmp_path, plate):
    n = [lp.write_mesh(tmp_path / f"{s}.msh", v.wide.pins(plate), s, "p0", layers={"plan": v.PLANS["even"]})["n_cells"] for s in v.EVEN_SIZES]
    assert n[1] == 1.5**2 * n[0] and n[2] == 4 * n[0]
    assert [v.LAYERS[s]["n_fluid_z"] / s for s in v.EVEN_SIZES] == [48] * 3 and [v.LAYERS[s]["n_base"] / s for s in v.EVEN_SIZES] == [4] * 3
