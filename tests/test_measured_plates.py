"""Nine published measured plates against our models: the bookkeeping by hand, and the committed result."""
import json
import math

import pytest

from level2.planforms import pin_long_diamond
from level2.planview import network
from validation import measured_plates as mp


PLATES = {p["id"]: p for p in mp.DATA["plates"]}
PINKUS = [p for p in mp.DATA["plates"] if p["source"] == "pinkus"]


def test_error_is_prediction_over_measurement_at_the_measured_flow():
    assert mp.errors({1.0: 9.0, 2.0: 8.0}, [[1.0, 10.0], [2.0, 6.4]]) == pytest.approx([-0.10, 0.25])


def test_no_error_is_reported_at_a_flow_that_was_not_solved():
    with pytest.raises(KeyError):  # a straight line between solved flows hid 2 points of error on the straight fins
        mp.errors({1.0: 10.0, 2.0: 8.0}, [[1.5, 9.0]])


def test_one_point_outside_ten_percent_fails_the_plate():
    assert mp.verdict([0.02, -0.09, 0.10]) == "pass"
    assert mp.verdict([0.0, 0.0, 0.101]) == "fail"
    assert mp.verdict([-0.12, 0.0]) == "fail"
    assert mp.verdict([]) == mp.verdict([0.0, math.nan]) == "fail"  # nothing compared is not a pass


def test_order_counts_only_pairs_the_measurement_separates():
    # b is 10% below a when measured but 10% above when predicted: wrong. c is 2% below a, too close to call.
    assert mp.wrong_pairs({"a": 10.0, "b": 9.0, "c": 9.8}, {"a": 10.0, "b": 11.0, "c": 12.0}) == [("a", "b")]
    assert mp.wrong_pairs({"a": 10.0, "b": 9.0}, {"a": 10.0, "b": 9.9}) == []


def test_the_committed_order_test_fails_and_says_where():
    rows = {(r["metal"], r["flow_lpm"]): r for r in mp.order(json.loads(mp.OUT.read_text()))}
    assert all(("straight", "wide pins") in rows["copper", q]["wrong_pairs"] for q in (1.5, 2.5, 3.5))
    assert all(r["plates"] == 4 and "lead_measured" in r for r in rows.values())


def test_water_is_taken_at_the_mean_of_inlet_and_outlet():
    # 1 kW into 1 L/min of water: 1000 / (995 * 4178 / 60e3) = 14.4 K, so 26 + 7.2 = 33.2 C
    f = mp.water(1.0)
    assert 26 + 1000 / (2 * f.rho * f.cp * 1 / 60e3) == pytest.approx(33.2, abs=0.05)
    assert f.mu == pytest.approx(7.46e-4, rel=0.01)  # IAPWS: 7.97e-4 at 30 C, 7.19e-4 at 35 C


@pytest.mark.parametrize("plate", PINKUS, ids=lambda p: p["id"])
def test_no_marker_is_left_out(plate):
    """The authors set 18 or 19 flows about 0.16 L/min apart on every plate. A wider gap means a marker on the chart was missed."""
    flows = [q for q, _ in plate["measured_lpm_mk_per_w"]]
    assert flows[0] < 1.12 and flows[-1] > 3.6 and len(flows) >= 18
    assert max(b - a for a, b in zip(flows, flows[1:])) < 0.21


@pytest.mark.parametrize("plate", PINKUS, ids=lambda p: p["id"])
def test_no_marker_is_misread(plate):
    """Each reading against the power law through its two neighbours. One marker 0.27 K/kW off (2.4%) breaks this."""
    points = [(math.log(q), math.log(r)) for q, r in plate["measured_lpm_mk_per_w"]]
    for (a, ra), (b, rb), (c, rc) in zip(points, points[1:], points[2:]):
        assert abs(rb - (ra + (rc - ra) * (b - a) / (c - a))) < 0.012, (plate["id"], math.exp(b))


def test_reference_data_have_the_papers_shape():
    plates = PLATES
    assert len(plates) == 9
    for p in plates.values():
        r = [r for _, r in p["measured_lpm_mk_per_w"]]
        assert r == sorted(r, reverse=True), p["id"]  # resistance falls with flow; a gap read as a marker breaks this
    # the paper's table 5 gives 51,638 mm2 for the straight fins: 75 of them, two 4 mm sides and a 0.5 mm top each
    assert 75 * (2 * 4 + 0.5) * mp.DATA["sources"]["pinkus"]["straight_fin_length_mm"] == pytest.approx(51638, abs=1)


# K/kW at L/min from a second solver, written by the reviewer of this comparison: 2D finite-difference fins, its own developing-flow factor and its own plate
REVIEWER = [("straight, copper", 2.306, 10.93), ("straight, copper", 3.886, 9.46), ("straight, copper-tungsten", 3.858, 12.01),
            ("split flow, copper", 0.93, 38.15), ("split flow, copper", 1.27, 37.28), ("split flow, copper", 1.46, 36.98)]


@pytest.mark.parametrize("name, flow, other", REVIEWER)
def test_the_models_agree_with_a_second_solver(name, flow, other):
    out = mp.straight(PLATES[name], flow)[0] if name.startswith("straight") else mp.split(PLATES[name], flow)
    assert out == pytest.approx(other, rel=0.012)


def test_the_plate_under_the_pins_by_hand():
    # even heat over the whole 75 x 75 mm: interface + fins + base (2 mm of copper) + half the water's warming, as resistances in series
    plate, flow, area = PLATES["slim pins, copper"], 2.0, 0.075**2
    f, h = mp.water(flow), 6000.0
    g = plate["geometry_mm"]
    fins = network(pin_long_diamond(g["x"], g["y"], g["gap"], h_fin=g["height"]), 1e4, h, mp._req(380.0, 0.075, 0.075, 0.002, 26.0), f, flow)["r_conv"]
    by_hand = 1.2 + 1e3 * (fins + 0.002 / (380 * area) + 1 / (2 * f.rho * f.cp * flow / 60e3))
    assert mp.pins(plate, flow, 1e4, h) == pytest.approx(by_hand, rel=0.005)  # sideways conduction is left out by hand


def test_most_of_a_reading_is_not_the_fins():
    # copper at 0.969 L/min by hand: interface 1.2; base 0.002/(380 x 0.075^2) = 0.936; water 1/(2 x 994.8 x 4178 x 0.969/60e3) = 7.45. In all 9.58 of 16.70 K/kW
    plate = PLATES["straight, copper"]
    assert mp.given(plate, 0.969) == pytest.approx(9.58, abs=0.02)
    # a prediction of 15.46 is 7.4% low on the reading, and 17% low on the 7.12 that belong to the fins
    assert mp.fins_error(plate, {0.969: 15.46}, [[0.969, 16.70]]) == pytest.approx([-0.174], abs=0.002)


def test_without_developing_flow_the_straight_fins_read_warmer():
    # the pick on the 1 kW plate leaves this correction out, so both numbers are kept
    with_it, without = mp.straight(PLATES["straight, copper"], 3.886)
    assert 1.01 < without / with_it < 1.10


def test_committed_result_matches_the_data_and_keeps_the_misses():
    saved = json.loads(mp.OUT.read_text())
    table = {row["id"]: row for row in mp.compare(saved)}
    assert set(table) == {p["id"] for p in mp.DATA["plates"]}
    assert {name for name, row in table.items() if row["verdict"] == "pass"} == {"straight, copper", "straight, copper-tungsten"}
    assert all(row["points"] == len(PLATES[name]["measured_lpm_mk_per_w"]) for name, row in table.items())
    assert all(math.isfinite(e) for row in table.values() for e in row["errors"])
    assert saved["inputs"] == mp.inputs(), "the data or the solver settings changed after the run: solve again with --run"


def test_the_interface_values_that_pass_by_hand():
    # 10.5 against 10 passes from -1.5 to +0.5, 8.4 against 8 from -1.2 to +0.4. Both hold from -1.2 to +0.4 around a stated 1.2.
    assert mp.passing_interface({1.0: 10.5, 2.0: 8.4}, [[1.0, 10.0], [2.0, 8.0]], 1.2) == pytest.approx((0.0, 1.6))
    assert mp.passing_interface({1.0: 12.0, 2.0: 5.0}, [[1.0, 10.0], [2.0, 8.0]], 1.2) is None  # too high at one flow, too low at the other


def test_every_pass_holds_at_the_stated_interface_and_the_3d_one_just_misses():
    saved = json.loads(mp.OUT.read_text())
    got = mp.interfaces(saved)
    for r in mp.compare(saved) + mp.solved_in_3d():
        own, span = got[r["id"]]
        assert (r["verdict"] == "pass") == bool(span and span[0] <= own <= span[1])
    assert got["slim pins, copper, in 3D"][1] == pytest.approx((0.72, 1.11), abs=0.01)
