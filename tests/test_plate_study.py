"""run_plate: the representative plate study (SPEC Amendment 5). Search, targets and requirements file, checked by hand or by brute force."""
import dataclasses
import importlib.util
import json
import random
import shutil
from pathlib import Path

import pytest

import run_plate as rp
from tools import plate_report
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


def test_search_holds_the_solved_pressure_to_the_limit():
    """The 1D screen lets fins through slightly above the limit, so the CFD pressure decides: 5,010 Pa is over 5,000, however good the fin."""
    rows = [{"design_id": "over", "h_eff_1d": 9e4, "dp_side_1d": 4990.0}, {"design_id": "fits", "h_eff_1d": 8e4, "dp_side_1d": 4980.0}]
    solved = {"over": {"h_eff_w_m2k": 9e4, "dp_pa": 5010.0}, "fits": {"h_eff_w_m2k": 8e4, "dp_pa": 4990.0}}
    assert rp.search(rows, 5000.0, lambda now: [{**r, **solved[r["design_id"]]} for r in now])["design_id"] == "fits"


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
    assert c.targets["yardstick"] == pytest.approx((75 - 45) / p.heat_load_w)  # lid centre less coolant, both OCP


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


def test_finned_area_is_changed_on_the_source_that_fits_on_it():
    """40 mm of fins cannot carry the 50 mm heater, so the smaller plate shows up on the chip-size source only, never as a silent gap there."""
    c = rp.load(CONFIG)
    sides = lambda source: [r["value"] for r in rp.plate_changes(c, FLUID, 8e4, source) if r["key"] == "finned_side_mm"]
    assert sides("even") == [60] and sides("chip") == [40, 60]


def test_changes_carry_the_hottest_point_too():
    """The interface adds the same to the centre and to the hottest point; split flow helps the hottest point less than the centre."""
    c = rp.load(CONFIG)
    rows = {(r["key"], r["value"]): r for r in rp.plate_changes(c, FLUID, 8e4)}
    i = rows["interface_k_cm2_w", 0.2]
    assert i["hottest_change"] == pytest.approx(i["change"])
    f = rows["flow_path", "split"]
    assert f["change"] < f["hottest_change"] < 0


def test_earlier_3d_results_on_the_new_scale_by_hand():
    """Pins at 14.684 mK/W on 60 x 60 mm: less 1.4245 of base and 5.0004 of coolant leaves 8.2591 mK/W, so
    h_eff = 1 / (0.0082591 x 0.0036) = 33,633 W/m2K."""
    e = rp.earlier_shapes(FLUID)
    pin = next(p for p in e["pins"] if p["dp_pa"] == pytest.approx(1479.7, abs=0.1))
    assert pin["h_eff_w_m2k"] == pytest.approx(33633, rel=1e-3)
    assert e["slot_jet"]["h_eff_w_m2k"] < min(p["h_eff_w_m2k"] for p in e["pins"])


def test_front_rises_with_pressure_and_with_a_looser_fin_limit():
    rows, truth = fake_rows(3)
    solve = lambda batch: [truth[r["design_id"]] for r in batch]
    f = rp.front(rows, [2.0, 5.0, 9.0], solve)
    assert [p["limit_kpa"] for p in f] == [2.0, 5.0, 9.0]
    assert f[0]["h_eff_w_m2k"] <= f[1]["h_eff_w_m2k"] <= f[2]["h_eff_w_m2k"]
    assert all(p["dp_pa"] <= 1e3 * p["limit_kpa"] for p in f)


RESULTS = "examples/output/plate_1kw"


def test_committed_results_are_what_the_code_gives_now(tmp_path):
    """The two picks solved again: a change to fluid, solver, plate model or requirements that moves a published number shows up here."""
    c, study = rp.load(CONFIG), plate_report.read(Path(RESULTS) / "results.json")
    for name, path in (("side", "side"), ("split", "split"), ("earlier", "side")):
        old = study["plates"][name]
        new = rp.on_plate(c, FLUID, rp._solve((old["fins"], c.problem, FLUID, tmp_path / name)), path)
        assert new["fin_dp_pa"] == pytest.approx(old["fin_dp_pa"], rel=1e-3)
        for source, was in old["cases"].items():
            assert new["cases"][source] == pytest.approx(was, rel=1e-3, abs=1e-9)


def test_committed_summary_matches_the_committed_results():
    study = plate_report.read(Path(RESULTS) / "results.json")
    assert (Path(RESULTS) / "summary.md").read_text() == plate_report.summary(study)


def test_flat_part_of_the_front_by_hand():
    """From 10, within 10% is 9 to 11. The chip-size heater's hottest point leaves that at 10 kPa (8.9), so the range ends at 7 there."""
    def row(k, even, chip_hot):
        return {"limit_kpa": k, "side": {"cases": {"even": {"centre": even, "hottest": even}, "chip": {"centre": even, "hottest": chip_hot}}}}
    front = [row(1, 20, 20), row(3, 11, 11), row(5, 10, 10), row(7, 9.5, 9.5), row(10, 9.1, 8.9), row(20, 8.9, 8.9)]
    assert plate_report.flat_range(front, front[2]["side"]["cases"], 0.10) == (3, 7)


def test_best_fin_at_each_thickness():
    """The best fit inside the limit among fins of one thickness, for each thickness asked for: checked against looking at every design."""
    rows, truth = fake_rows(3)
    for i, r in enumerate(rows):
        r["fin_m"] = truth[r["design_id"]]["fin_m"] = (2e-4, 3e-4, 4e-4)[i % 3]
    best = rp.by_thickness(rows, 5000.0, [0.2, 0.3], lambda batch: [truth[r["design_id"]] for r in batch])
    for b, t in zip(best, (2e-4, 3e-4)):
        assert b["design_id"] == best_within([r for r in truth.values() if r["fin_m"] == t], 5000.0)["design_id"]
    assert len(best) == 2


def test_more_flow_needs_more_pressure_by_hand():
    """4.824 kPa at 1.5 L/min is 6.43 kPa at 2.0, over the 5 kPa set aside for the fins, and the report has to say so."""
    study = plate_report.read(Path(RESULTS) / "results.json")
    assert plate_report.flow_note(study, 2.0) == ", which takes 6.4 kPa in the fins"
    assert plate_report.flow_note(study, 1.25) == ""


def test_3d_sentence_by_hand(tmp_path):
    """12.24 against 12.00 is +2.0%, 4900 against 5000 is -2.0%. A saved 3D result for other fins must not be quoted."""
    saved = tmp_path / "level3.json"
    level = {"r_th_k_per_w": 0.01224, "dp_pa": 4900.0}
    saved.write_text(json.dumps({"design_id": "a", "level1": {"r_th_k_per_w": 0.012, "dp_pa": 5000.0}, "levels": {"0": {}, "1": level, "2": {}}}))
    assert plate_report.in_3d("a", saved) == "3D gives +2.0% in resistance and -2.0% in pressure drop on the new fins"
    assert plate_report.in_3d("b", saved) == "The new fins have not been solved in 3D"


def test_saved_3d_result_is_for_the_current_pick_and_passes(monkeypatch):
    """The committed OpenFOAM result has to be for the fins the study picks, against the values the study holds, and inside every gate."""
    monkeypatch.setattr("sys.argv", ["level3_plate.py"])
    spec = importlib.util.spec_from_file_location("level3_plate", "validation/level3_plate.py")
    check = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(check)
    assert check.main() == 0


def test_a_failed_check_withdraws_the_recommendation():
    """A 5% fin-mesh change: the summary must open with the failure, call the fins provisional and stop saying they meet a target."""
    study = plate_report.read(Path(RESULTS) / "results.json")
    assert "**Pick: " in plate_report.summary(study) and "meets must" in plate_report.summary(study)
    study["checks"][0].update(value="5.000%", **{"pass": False})
    text = plate_report.summary(study)
    assert "**Pick: " not in text and "meets" not in text.split("## Earlier findings")[0]
    assert text.index(study["checks"][0]["check"]) < text.index("Provisional") < text.index("## Plates")


@pytest.mark.parametrize("old, new, named", [("flow_lpm: 1.5\n", "flow_lpm: 2.0\n", "flow_lpm"), ("chip: [35.3, 35.3]", "chip: [30, 30]", "chip"),
                                             ("solid_k_w_mk: 390", "solid_k_w_mk: 200", "solid_k"), ("fin_mm: [0.15, ", "fin_mm: [", "fin_mm")])
def test_plot_only_refuses_results_saved_for_other_inputs(tmp_path, old, new, named):
    """Redrawing must not put a map solved at 2.0 L/min beside results saved at 1.5."""
    text = Path(CONFIG).read_text()
    assert text.count(old) == 1
    changed, out = tmp_path / "changed.yaml", tmp_path / "out"
    changed.write_text(text.replace(old, new))
    out.mkdir()
    shutil.copy(Path(RESULTS) / "results.json", out)
    with pytest.raises(SystemExit, match=named):
        rp.main([str(changed), "--out", str(out), "--plot-only"])
    assert [f.name for f in out.iterdir()] == ["results.json"]
