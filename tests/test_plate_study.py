"""run_plate: the representative plate study (SPEC Amendment 5). Search, targets and requirements file, checked by hand or by brute force."""
import dataclasses
import random

import pytest

import run_plate as rp
from tools.fluids import fluid_props
from tools.plate import best_within

CONFIG = "examples/plate_1kw.yaml"


def fake_rows(seed, n=400):
    """Designs whose 'CFD' h_eff runs from 20% under to 10% over the 1D value and whose pressure drop is unrelated to it."""
    rng = random.Random(seed)
    rows = [{"design_id": f"d{i}", "h_eff_1d": rng.uniform(1e4, 1e5), "dp_side_1d": rng.uniform(500, 9000)} for i in range(n)]
    truth = {r["design_id"]: {**r, "h_eff_w_m2k": r["h_eff_1d"] * rng.uniform(0.8, 1.1), "dp_pa": r["dp_side_1d"] * rng.uniform(0.998, 1.002)}
             for r in rows}
    return rows, truth


@pytest.mark.parametrize("seed", range(5))
def test_search_finds_the_brute_force_best_with_fewer_solves(seed):
    rows, truth = fake_rows(seed)
    asked = []

    def solve(batch):
        asked.extend(r["design_id"] for r in batch)
        return [truth[r["design_id"]] for r in batch]

    best = rp.search(rows, 5000.0, solve, batch=8)
    assert best["design_id"] == best_within(list(truth.values()), 5000.0)["design_id"]
    assert len(asked) == len(set(asked)) < len(rows) / 2


def test_search_stops_if_the_quick_estimate_ever_reads_low():
    """The shortcut rests on the 1D h_eff never reading more than 10% low; a design that breaks it must stop the study."""
    rows, truth = fake_rows(1)
    top = max((r for r in rows if r["dp_side_1d"] <= 5000), key=lambda r: r["h_eff_1d"])
    truth[top["design_id"]]["h_eff_w_m2k"] = 1.101 * top["h_eff_1d"]
    with pytest.raises(ValueError, match="reads low"):
        rp.search(rows, 5000.0, lambda batch: [truth[r["design_id"]] for r in batch])


def test_search_with_nothing_inside_the_limit():
    rows, truth = fake_rows(2)
    with pytest.raises(ValueError):
        rp.search(rows, 100.0, lambda batch: [truth[r["design_id"]] for r in batch])


def test_judged_resistance_by_hand():
    """Plate 12.0 divided by 0.8 is 15.0; the interface, 3.2, is measured data and is not scaled: 18.2 mK/W."""
    assert rp.judged(12.0e-3, 3.2e-3, 0.8) == pytest.approx(18.2e-3)


def test_requirements_file():
    c = rp.load(CONFIG)
    p = c.problem
    assert (p.heat_load_w, p.width_m, p.length_m, p.base_m, p.flow_lpm) == (1000.0, 0.05, 0.05, 2e-3, 1.5)
    assert p.fin_dp_pa + p.other_dp_pa == pytest.approx(15e3)  # the whole plate
    assert c.sources["even"] == (0.05, 0.05)
    assert c.targets["must"] == pytest.approx(22e-3) and c.targets["want"] == pytest.approx(17e-3)


def test_every_screened_fin_respects_the_limits():
    c = rp.load(CONFIG)
    rows = rp.fins(c.problem, c.limits, fluid_props(c.problem.coolant, c.problem.inlet_temp_c))
    assert rows
    for r in rows:
        gap, fin, height = r["gap_m"], r["fin_m"], r["height_m"]
        assert min(gap, fin) >= c.limits["min_feature_m"] - 1e-12 and height <= c.limits["max_height_m"] + 1e-12
        assert height <= c.limits["max_aspect"] * min(gap, fin) + 1e-12
    tight = rp.fins(c.problem, {**c.limits, "max_aspect": 10}, fluid_props(c.problem.coolant, c.problem.inlet_temp_c))
    assert {r["design_id"] for r in tight} < {r["design_id"] for r in rows}


def test_one_solved_fin_serves_both_flow_paths_and_every_flow():
    """Developed laminar flow: pressure drop goes with speed and length. Split flow halves both; 2.0 against 1.5 L/min is 4/3."""
    c = rp.load(CONFIG)
    assert rp.fin_dp(4000.0, "side", c.problem) == pytest.approx(4000.0)
    assert rp.fin_dp(4000.0, "split", c.problem) == pytest.approx(1000.0)
    faster = dataclasses.replace(c.problem, flow_lpm=2.0)
    assert rp.fin_dp(4000.0, "side", faster, rated_lpm=1.5) == pytest.approx(4000.0 * 4 / 3)


FLUID = fluid_props("PG25", 40.0)


def test_a_case_adds_the_interface_to_every_reading_and_judges_the_centre():
    c = rp.load(CONFIG)
    r = rp.case(c, FLUID, c.sources["even"], "side", 8e4)
    # 0.08 K cm2/W over 25 cm2 is 3.2 mK/W; even heating on thin copper: centre close to the mean, hottest at the outlet
    assert r["interface"] == pytest.approx(3.2e-3)
    assert r["centre"] == pytest.approx(r["plate_centre"] + 3.2e-3) and r["hottest"] == pytest.approx(r["plate_hottest"] + 3.2e-3)
    assert r["judged"] == pytest.approx(r["plate_centre"] / 0.8 + 3.2e-3)
    assert r["plate_hottest"] > r["plate_centre"]


def test_even_heating_side_to_side_by_hand():
    """Centre of an evenly heated 50 x 50 mm plate, in K/W, C = 100.0 W/K, far enough from the edges:
    base 2e-3 / (390 x 0.0025) + fins 1 / (80000 x 0.0025) + half the coolant rise 1 / (2 C)
    + the heat that the warmer outlet end conducts back upstream, k b W / (L C) per watt, which warms the coolant by that over C."""
    c = rp.load(CONFIG)
    cap = rp.capacity(c.problem, FLUID)
    assert cap == pytest.approx(1010.6 * 3958 * 1.5 / 60e3, rel=1e-3)
    by_hand = 2e-3 / (390 * 0.0025) + 1 / (8e4 * 0.0025) + 1 / (2 * cap) + 390 * 2e-3 / cap**2
    r = rp.case(c, FLUID, c.sources["even"], "side", 8e4)
    assert r["plate_centre"] == pytest.approx(by_hand, rel=2e-4)


def test_changes_shown_beside_the_design_case_move_the_right_way():
    """Direction of every one-at-a-time change, from physics: signs only, no values from the code."""
    c = rp.load(CONFIG)
    rows = rp.plate_changes(c, FLUID, 8e4)
    get = lambda key, value: next(r for r in rows if r["key"] == key and r["value"] == value)["change"]
    assert get("flow_lpm", 1.25) > 0 > get("flow_lpm", 2.0)
    assert get("interface_k_cm2_w", 0.04) == pytest.approx(-1.6e-3) and get("interface_k_cm2_w", 0.2) == pytest.approx(4.8e-3)
    assert get("base_mm", 1) < 0 < get("base_mm", 3)
    assert get("source", "chip") > 0
    assert get("flow_path", "split") < 0
