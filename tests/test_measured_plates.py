"""Nine published measured plates against our models: the bookkeeping by hand, and the committed result."""
import json
import math

import pytest

from validation import measured_plates as mp


def test_error_is_prediction_over_measurement_at_the_measured_flow():
    curve = {1.0: 10.0, 2.0: 8.0}  # L/min: K/kW, straight lines in between
    assert mp.errors(curve, [[1.0, 10.0], [1.5, 10.0], [2.0, 6.4]]) == pytest.approx([0.0, -0.10, 0.25])


def test_no_error_is_reported_outside_the_solved_flows():
    with pytest.raises(ValueError, match="outside"):
        mp.errors({1.0: 10.0, 2.0: 8.0}, [[3.0, 7.0]])


def test_one_point_outside_ten_percent_fails_the_plate():
    assert mp.verdict([0.02, -0.09, 0.10]) == "pass"
    assert mp.verdict([0.0, 0.0, 0.101]) == "fail"
    assert mp.verdict([-0.12, 0.0]) == "fail"


def test_order_counts_only_pairs_the_measurement_separates():
    # b is 10% below a when measured but 10% above when predicted: wrong. c is 2% below a, too close to call.
    assert mp.wrong_pairs({"a": 10.0, "b": 9.0, "c": 9.8}, {"a": 10.0, "b": 11.0, "c": 12.0}) == [("a", "b")]
    assert mp.wrong_pairs({"a": 10.0, "b": 9.0}, {"a": 10.0, "b": 9.9}) == []


def test_the_committed_order_test_fails_and_says_where():
    rows = {(r["metal"], r["flow_lpm"]): r for r in mp.order(json.loads(mp.OUT.read_text()))}
    assert all(("straight", "wide pins") in rows["copper", q]["wrong_pairs"] for q in (1.5, 2.5, 3.5))
    assert rows["copper-tungsten", 1.5]["plates"] == 3 and "lead_measured" not in rows["copper-tungsten", 1.5]  # straight fins readable from 2.6 L/min only


def test_water_is_taken_at_the_mean_of_inlet_and_outlet():
    # 1 kW into 1 L/min of water: 1000 / (995 * 4178 / 60e3) = 14.4 K, so 26 + 7.2 = 33.2 C
    f = mp.water(1.0)
    assert 26 + 1000 / (2 * f.rho * f.cp * 1 / 60e3) == pytest.approx(33.2, abs=0.05)
    assert f.mu == pytest.approx(7.46e-4, rel=0.01)  # IAPWS: 7.97e-4 at 30 C, 7.19e-4 at 35 C


def test_reference_data_have_the_papers_shape():
    plates = {p["id"]: p for p in mp.DATA["plates"]}
    assert len(plates) == 9
    for p in plates.values():
        r = [r for _, r in p["measured_lpm_mk_per_w"]]
        assert r == sorted(r, reverse=True), p["id"]  # resistance falls with flow; a gap read as a marker breaks this
    # the paper's table 5 gives 51,638 mm2 for the straight fins: 75 of them, two 4 mm sides and a 0.5 mm top each
    assert 75 * (2 * 4 + 0.5) * mp.DATA["sources"]["pinkus"]["straight_fin_length_mm"] == pytest.approx(51638, abs=1)


def test_committed_result_matches_the_data_and_keeps_the_misses():
    saved = json.loads(mp.OUT.read_text())
    table = {row["id"]: row for row in mp.compare(saved)}
    assert set(table) == {p["id"] for p in mp.DATA["plates"]}
    for name in ("straight, copper", "straight, copper-tungsten"):
        assert table[name]["verdict"] == "pass"
    assert table["slim pins, copper"]["verdict"] == "fail"
    assert all(math.isfinite(e) for row in table.values() for e in row["errors"])
    assert saved["inputs"] == mp.inputs(), "the data or the solver settings changed after the run: solve again with --run"
