"""The rules of piece 10 in docs/notes/history/work-plan.md: slim diamond pins in 3D against a published measurement. No solver runs here."""
import copy
import json
import math

import pytest

from validation import level3_diamond_pins as v
from validation import measured_plates as mp


def saved(errors=(0.0, 0.0, 0.0), coarse_shift=0.0, **bad):
    """Results that miss the measurement by `errors`, with every gate met unless overridden."""
    rows = {}
    for (flow, measured), e in zip(v.MEASURED.items(), errors):
        rows[f"{flow:g}"] = {"r_th_k_per_w": 1e-3 * measured * (1 + e) - v.INTERFACE, "max_final_residual_used": 1e-10,
                             "flat_last_10pct": {"r_th": 1e-6, "dp": 1e-6}, "energy_balance_error": 1e-6, **bad}
    coarse = copy.deepcopy(rows)
    for row in coarse.values():
        row["r_th_k_per_w"] += coarse_shift * (row["r_th_k_per_w"] + v.INTERFACE)
    for mesh, solved in ((1, rows), (0.5, coarse)):
        for flow, row in zip(v.MEASURED, solved.values()):
            row["solved_with"] = v.solved_with(flow, mesh)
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


@pytest.mark.parametrize("key", ["r_th_k_per_w", "max_final_residual_used", "energy_balance_error"])
@pytest.mark.parametrize("mesh", ["1", "0.5"])
def test_a_number_that_is_not_finite_is_no_verdict(key, mesh):
    for flow in ("0.962", "2.446", "3.847"):
        data = saved()
        data[mesh][flow][key] = math.nan  # max() and abs() let a nan through
        assert v.judge(data)["verdict"] == "no verdict", flow


@pytest.mark.parametrize("bad", [{"max_final_residual_used": 2e-8}, {"flat_last_10pct": {"r_th": 1e-6, "dp": 2e-3}}, {"energy_balance_error": -0.02}])
def test_the_half_size_mesh_has_to_settle_too(bad):
    data = saved()
    data["0.5"]["2.446"].update(bad)
    assert v.judge(data)["verdict"] == "no verdict"


def test_the_middle_flow_and_the_trend_are_always_reported():
    # the rule judges the two ends, so what it leaves out has to be printed: here +50% in the middle
    out = v.judge(saved((-0.05, 0.5, 0.05)))
    assert out["verdict"] == "pass" and out["outside"] == ["2.446"]
    # 16.06 to 7.60 K/kW is a fall of 52.7%; 0.95 x 16.06 to 1.05 x 7.60 a fall of 47.7%
    assert out["fall"] == pytest.approx({"measured": 0.527, "solved": 0.477}, abs=1e-3)


def test_the_measurement_and_the_interface_are_those_of_the_nine_plate_comparison():
    plate = next(p for p in mp.DATA["plates"] if p["id"] == "slim pins, copper")
    points = dict(map(tuple, plate["measured_lpm_mk_per_w"]))
    assert v.MEASURED == {q: points[q] for q in v.MEASURED}
    assert v.INTERFACE == pytest.approx(1e-3 * mp.PINKUS["interface_k_per_kw"]) == 1.2e-3
    assert v.PINS == {"x": 1.0, "y": 4.0, "gap": 0.5, "h_fin": 4.0} and (v.COPPER, v.BASE_M) == (plate["k_w_mk"], 1e-3 * plate["geometry_mm"]["base"])


@pytest.mark.parametrize("name, value", [("COPPER", 174.1), ("HEAT_W", 500.0), ("INLET_C", 40.0), ("PINS", {**v.PINS, "h_fin": 2.0}),
                                         ("N_ITER", {0.5: (200, 100), 1: (2500, 1000)})])
def test_a_result_solved_with_other_inputs_is_no_verdict(monkeypatch, name, value):
    data = json.loads(v.OUT.read_text())
    assert v.changed(data) == [] and v.judge(data)["verdict"] == "pass"
    monkeypatch.setattr(v, name, value)
    assert "0.5" in v.changed(data) and v.judge(data)["verdict"] == "no verdict"


def test_one_mesh_from_an_older_setup_or_without_a_record_is_no_verdict():
    data = saved()
    data["0.5"]["2.446"]["solved_with"]["copper_w_mk"] = 174.1
    assert v.changed(data) == ["0.5"] and v.judge(data)["verdict"] == "no verdict"
    data = saved()
    del data["1"]["0.962"]["solved_with"]
    assert v.changed(data) == ["1"] and v.judge(data)["verdict"] == "no verdict"


def test_the_committed_result():
    data = json.loads(v.OUT.read_text())
    assert set(data) == {"0.5", "1"}
    assert all(list(rows) == [f"{f:g}" for f in v.MEASURED] for rows in data.values())
    out = v.judge(data)
    assert out["verdict"] == "pass" and out["outside"] == []  # the first verdict, on the two meshes it was declared for
    last = v.latest(data)
    assert last["verdict"] == "fail" and last["outside"] == ["3.847"] and last["error"]["3.847"] == pytest.approx(0.112, abs=5e-4)
    assert {f: e for f, e in last["error"].items() if f != "3.847"} == {f: e for f, e in out["error"].items() if f != "3.847"}


def test_the_finer_mesh_counts_only_with_the_same_inputs_and_settled(monkeypatch, tmp_path):
    data, row = json.loads(v.OUT.read_text()), json.loads(v.FINER_OUT.read_text())
    monkeypatch.setattr(v, "FINER_OUT", tmp_path / "finer.json")
    assert v.latest(data) == v.judge(data)  # not solved
    v.FINER_OUT.write_text(json.dumps({**row, "solved_with": {**row["solved_with"], "copper_w_mk": 174.1}}))
    assert v.latest(data) == v.judge(data)
    v.FINER_OUT.write_text(json.dumps({**row, "max_final_residual_used": 1e-6}))
    assert v.latest(data)["verdict"] == "no verdict" and v.latest(data)["error"] == v.judge(data)["error"]
    monkeypatch.setitem(v.MEASURED, 0.962, 10.0)  # the first two meshes fail as well: an unsettled finer solve still leaves no verdict
    assert v.judge(data)["verdict"] == "fail" and v.latest(data)["verdict"] == "no verdict"
    v.FINER_OUT.write_text(json.dumps(row))
    assert v.latest(data)["verdict"] == "fail"


def test_the_finer_mesh_is_judged_by_the_same_limits():
    row = saved()["1"]["3.847"]
    full = row["r_th_k_per_w"] + v.INTERFACE
    assert v.judge_finer(row, full, 7.60)["verdict"] == "pass"
    assert v.judge_finer(row, full, 6.80)["verdict"] == "fail"  # 11.8% high
    plate = row["r_th_k_per_w"]
    assert v.judge_finer(row, 1.029 * plate + v.INTERFACE, 7.60)["verdict"] == "pass"
    assert v.judge_finer(row, 1.031 * plate + v.INTERFACE, 7.60)["verdict"] == "no verdict"  # 2.6% with the interface, 3.1% on the plate itself
    assert v.judge_finer({**row, "max_final_residual_used": 1e-6}, full, 7.60)["verdict"] == "no verdict"


def test_the_finer_mesh_is_not_solved_or_judged_against_an_outdated_full_mesh(monkeypatch, tmp_path, capsys):
    data = json.loads(v.OUT.read_text())
    flow = data["1"]["3.847"]
    inputs = {**v.solved_with(3.847, 1), "mesh": v.FINER, "iterations": list(v.FINER_ITER)}
    monkeypatch.setattr(v, "OUT", tmp_path / "full.json")
    monkeypatch.setattr(v, "FINER_OUT", tmp_path / "finer.json")
    monkeypatch.setattr(v, "run", lambda *a: pytest.fail("a solve was started"))
    v.FINER_OUT.write_text(json.dumps({**flow, "solved_with": inputs}))
    v.OUT.write_text(json.dumps(data))
    assert v.finer(True) == 0 and "On the finer mesh: pass" in capsys.readouterr().out
    flow["solved_with"]["copper_w_mk"] = 300.0
    v.OUT.write_text(json.dumps(data))
    assert v.finer(True) == 1 and "pass" not in capsys.readouterr().out
