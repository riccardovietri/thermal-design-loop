"""Short square pins (investigation 020): the mesh, the points that are compared and the rule. No solver runs here."""
import pytest

from level3 import pins as lp
from validation import level3_square_pins as v


@pytest.mark.parametrize("mode", ["p0", "conjugate"])
def test_the_mesh_has_the_shape_of_the_pins(tmp_path, mode):
    m = lp.write_mesh(tmp_path / "m.msh", v.PINS, 1, mode, layers=v.layers(1))
    # half a pitch by two rows, 0.2 x 0.8 mm, with two half pins of 0.1 x 0.2 mm in it, each with three sides in the water
    assert m["pin_area_mm2"] == pytest.approx(0.04) and m["fluid_area_mm2"] == pytest.approx(0.12)
    assert m["pin_perimeter_mm"] == pytest.approx(0.8)
    assert m["plan_element_types"] == ["Quadrilateral 4"] and m["periodic_nodes_match"]
    assert set(m["element_counts"]) == {"Hexahedron 8"}
    assert m["patches"] == sorted(["frontRaw", "backRaw", "loRaw", "hiRaw", "coverRaw"] + (["floorRaw", "pinsRaw"] if mode == "p0" else ["bottomRaw", "pinTopRaw"]))


def test_every_direction_is_refined_by_the_same_factor():
    n = {f: lp.graded(0.1, v.PLAN["wall"], v.PLAN["wall_growth"], f)[0] for f in v.SIZES}
    across = {f: lp.graded(0.1, v.PLAN["across"]["wall"], v.PLAN["across"]["wall_growth"], f)[0] for f in v.SIZES}
    assert n == {1: 14, 1.4: 20, 2: 28} and across == {1: 17, 1.4: 24, 2: 34}  # so 34 cells across a slot of 0.2 mm on the coarsest mesh
    for f in v.SIZES:
        assert v.LAYERS[f]["n_fluid_z"] == pytest.approx(40 * f) and v.LAYERS[f]["n_base"] == pytest.approx(10 * f)


def test_first_cells_at_all_walls_are_within_a_factor_of_two():
    for f in v.SIZES:
        floor = v.PINS["h_fin"] * lp.layer_heights(v.LAYERS[f]["n_fluid_z"], v.LAYERS[f]["fluid_z"], symmetric=True)[0]
        assert 0.5 < floor / (v.PLAN["wall"] / f) < 2


def test_only_pins_in_line_with_each_other_are_meshed(tmp_path):
    with pytest.raises(ValueError, match="square pins"):
        lp.write_mesh(tmp_path / "m.msh", {**v.PINS, "s_t": 0.5}, 1, "p0", layers=v.layers(1))


def test_the_cell_carries_the_measured_flow_and_heat():
    c = v.cell(420)
    assert c.porosity == pytest.approx(0.75)
    # mass velocity where the flow is narrowest, and the heat flux of the saved point, over the whole base
    assert c.rho * c.u_superficial * 2 == pytest.approx(420, rel=1e-3)
    assert c.heated_flux_w_m2 == pytest.approx(50.62e4)
    # by hand: 50.62 W/cm2 x 1 cm x 33.8 mm = 171.1 W into 1.408 g/s of water with 4180 J/kgK is 29.07 K
    assert c.coolant_rise_k == pytest.approx(29.07, rel=2e-3)
    assert c.re_d_max == pytest.approx(420 * 0.2e-3 / c.mu, rel=1e-3) and 130 < c.re_d_max < 150


def test_the_points_are_those_of_the_rule():
    got = {g: (q, t, round(d, 1)) for g, (q, t, d, _) in ((g, v.point(g)) for g in v.FLUXES)}
    assert got == {420: (50.62, 52.66, 8.4), 264: (33.18, 53.18, 8.3), 183: (21.68, 52.18, 8.1)}
    assert [round(100 * v.point(g)[3], 1) for g in (420, 264, 183)] == pytest.approx([9.5, 10.3, 11.2], abs=0.15)


def test_the_foot_of_the_pins_from_the_bottom_of_the_copper():
    c = v.cell(420)
    # bottom 11 K above the water: 2 mm of copper at 50.62 W/cm2 and 385 W/mK take 2.630 K of it
    r = lp.r_th_pins(c, 311.0, 300.0)
    assert v.foot_minus_water(c, r) == pytest.approx(11 - 2.6296, abs=1e-3)


def row(r, residual=1e-9, n=1e5):
    return {"foot_minus_water_k": r, "dpdx_pa_per_m": r, "n_cells": n, "max_final_residual_used": residual, "flat_last_10pct": {"r_th": 1e-6, "dp": 1e-6}, "energy_balance_error": 1e-6}


@pytest.mark.parametrize("factor, kw, verdict", [(1.0, {}, "match"), (1.14, {}, "match"), (1.17, {}, "miss"), (0.84, {}, "miss"), (1.0, {"residual": 1e-7}, "no answer")])
def test_rule(factor, kw, verdict):
    d = v.point(420)[2] * factor
    rows = {f"{s:g}": row(d * e, n=64000 * s**3, **kw) for s, e in zip(v.SIZES, (1.02, 1.01, 1.0045))}
    assert v.judge(420, rows)["verdict"] == verdict


def test_no_verdict_when_the_mesh_does_not_settle():
    d = v.point(420)[2]
    rows = {f"{s:g}": row(d * e, n=64000 * s**3) for s, e in zip(v.SIZES, (1.0, 1.02, 1.04))}
    assert v.judge(420, rows)["verdict"] == "no answer"


def test_an_order_above_two_gets_its_band_at_order_two():
    """Added on 2027-01-02 by Riccardo, before any of the nine solves."""
    d = v.point(420)[2]
    def judge(*steps):
        return v.judge(420, {f"{s:g}": row(d * e, n=64000 * s**3) for s, e in zip(v.SIZES, steps)})
    fast = judge(1.02, 1.002, 1.0)
    c = fast["convergence"]["foot_minus_water_k"]
    assert c["order"] > 2.1 and fast["verdict"] == "match"
    assert c["band"] == pytest.approx(1.25 * 0.002 / ((2 / 1.4) ** 2 - 1))
    assert judge(1.5, 1.05, 1.0)["verdict"] == "no answer"  # the limit of 3% stays
    assert judge(1.0, 1.002, 1.0)["verdict"] == "no answer"  # it swings


def test_cells_can_be_added_in_one_direction_alone(tmp_path):
    # size 1 of the first mesh: 10 cells on every line of 0.1 mm, 12 blocks of water, so 1,200. 20 cells instead of 10, by hand:
    n = {k: lp.write_mesh(tmp_path / "m.msh", v.PINS, 1, "p0", layers=v.layers(1, plan))["n_cells"] for k, plan in v.TRIES.items() if not k.startswith(("first", "growth"))}
    # across doubles all 12; ahead of the pins and behind them are 4 blocks each, beside them 4
    assert n == {"as it was": 1200, "20 cells across": 2400, "20 cells front": 1600, "20 cells behind": 1600, "20 cells along_pin": 1600}


def test_one_of_the_nine_runs_alone_and_leaves_the_others(tmp_path, monkeypatch):
    done, kept = [], v.OUT.read_text()
    monkeypatch.setattr(v, "SOLVES", tmp_path / "solves")
    monkeypatch.setattr(v, "solve", lambda flow, size: done.append((flow, size)) or {**row(8.0), "solved_with": v.inputs(flow, size)})
    assert v.main(["--run", "--flow", "264", "--size", "1.4"]) == 0
    assert done == [(264, 1.4)] and [f.name for f in (tmp_path / "solves").iterdir()] == ["g264_1.4.json"]
    assert v.main(["--run", "--size", "1.4"]) == 0  # the saved one is not solved again
    assert done == [(264, 1.4), (420, 1.4), (183, 1.4)]
    assert v.OUT.read_text() == kept  # machines that run at the same time do not write the same file


def test_a_saved_solve_with_other_inputs_does_not_count(tmp_path, monkeypatch):
    monkeypatch.setattr(v, "SOLVES", tmp_path)
    v.solve_file(420, 1).write_text(v.json.dumps({**row(8.0), "solved_with": {**v.inputs(420, 1), "copper_w_mk": 400.0}}))
    assert v.solved(420, 1) is None
