"""Issue #25: impossible inputs stop with a ValueError naming the quantity, instead of giving a number."""
import itertools
import random
from dataclasses import replace

import pytest

import run_study as rs
from tools.mesh import mesh
from tools.pareto import (capacity_ratios, cutoff_sensitivity, knee_index, local_returns, marginal_return, pareto_indices, recommend,
                          recommend_marginal_return, recommend_marginal_return_objective, spread_along_front)
from tools.run_cfd import run_cfd
from tools.screen_1d import analyze_1d
from tools.types import Design, Fluid, Requirements, check_unique_ids

NAN, INF = float("nan"), float("inf")
BAD = (NAN, INF, -INF, 0.0, -1.0)
REQ = Requirements(1000.0, 0.060, 0.060, 0.002, 390.0, 40.0, 5e3, "PG25")
FLUID = Fluid("PG25-like", 40.0, 1010.6, 3958.0, 0.481, 1.394e-3)
DESIGN = Design(0.4e-3, 0.4e-3, 3e-3, 1.5)
GOOD = [(500.0, 18e-3), (1000.0, 14e-3), (2000.0, 13e-3)]
RULES = (recommend, recommend_marginal_return, recommend_marginal_return_objective)


def _rule(rule, candidates, budget=5e3, threshold=20e-3, **kw):
    return rule(candidates, budget, threshold, **kw)


# --- selection ---

@pytest.mark.parametrize("rule", RULES)
@pytest.mark.parametrize("bad", BAD)
def test_rules_reject_impossible_candidates(rule, bad):
    for point, name in (((bad, 15e-3), "dp_pa"), ((700.0, bad), "r_th_k_per_w")):
        with pytest.raises(ValueError, match=name):
            _rule(rule, GOOD + [point])


@pytest.mark.parametrize("rule", RULES)
def test_rules_reject_empty_input_and_bad_limits(rule):
    with pytest.raises(ValueError):
        _rule(rule, [])
    for bad in BAD:
        with pytest.raises(ValueError, match="dp_budget"):
            _rule(rule, GOOD, budget=bad)
        with pytest.raises(ValueError, match="r_th_t"):
            _rule(rule, GOOD, threshold=bad)
    assert _rule(rule, GOOD, threshold=None)["rule"] == "fallback_lowest_r_th"


@pytest.mark.parametrize("bad", BAD)
def test_rule_parameters_are_checked(bad):
    for rule in RULES[1:]:
        with pytest.raises(ValueError, match="cutoff"):
            _rule(rule, GOOD, cutoff=bad)
        with pytest.raises(ValueError, match="r_th_objective"):
            _rule(rule, GOOD, r_th_objective=bad)
    with pytest.raises(ValueError, match="min_dp_ratio"):
        _rule(recommend_marginal_return_objective, GOOD, min_dp_ratio=bad)
    with pytest.raises(ValueError, match="cutoff"):
        cutoff_sensitivity(GOOD, 5e3, 20e-3, cutoffs=(0.25, bad))


def test_guard_ratio_below_one_is_rejected():
    with pytest.raises(ValueError, match="min_dp_ratio"):
        _rule(recommend_marginal_return_objective, GOOD, min_dp_ratio=0.9)
    assert _rule(recommend_marginal_return_objective, GOOD, min_dp_ratio=1.0)["index"] == 1


@pytest.mark.parametrize("rule", RULES)
def test_order_and_duplicates_do_not_change_the_pick(rule):
    cands = [(500.0, 18.36e-3), (790.0, 16.55e-3), (990.0, 15.86e-3), (1570.0, 14.58e-3), (2290.0, 13.53e-3), (2300.0, 19e-3)]
    pick = cands[_rule(rule, cands)["index"]]
    rng = random.Random(25)
    for _ in range(20):
        shuffled = cands + rng.choices(cands, k=3)
        rng.shuffle(shuffled)
        assert shuffled[_rule(rule, shuffled)["index"]] == pick


@pytest.mark.parametrize("bad", BAD)
def test_front_helpers_reject_impossible_values(bad):
    with pytest.raises(ValueError):
        marginal_return(1000.0, 20e-3, bad, 15e-3)
    with pytest.raises(ValueError):
        local_returns([1000.0, 2000.0], [20e-3, bad])
    with pytest.raises(ValueError):
        knee_index([1.0, 10.0, bad], [3.0, 2.0, 1.0])
    with pytest.raises(ValueError):
        spread_along_front([1.0, 10.0, bad], 2)
    with pytest.raises(ValueError):
        capacity_ratios(1000.0, bad, 1000.0, 2.5e-5, 20e-3)


def test_pareto_indices_needs_finite_values_and_equal_lengths():
    assert pareto_indices([], []) == []
    for bad in (NAN, INF):
        with pytest.raises(ValueError):
            pareto_indices([1.0, bad], [2.0, 1.0])
    with pytest.raises(ValueError):
        pareto_indices([1.0, 2.0], [1.0])


def test_equal_pressure_drops_have_no_marginal_return():
    with pytest.raises(ValueError, match="same pressure drop"):
        marginal_return(1000.0, 20e-3, 1000.0, 15e-3)


# --- solver boundary ---

CHANGES = [("design", f) for f in ("w_ch_m", "t_fin_m", "h_fin_m", "flow_lpm")] + [
    ("req", f) for f in ("heat_load_w", "footprint_width_m", "flow_length_m", "base_thickness_m", "solid_k")] + [
    ("fluid", f) for f in ("rho", "cp", "k", "mu")]


def _inputs(which, field, bad):
    args = {"design": DESIGN, "req": REQ, "fluid": FLUID}
    args[which] = replace(args[which], **{field: bad})
    return args["design"], args["req"], args["fluid"]


@pytest.fixture(scope="module")
def grid(tmp_path_factory):
    return mesh(DESIGN, REQ.base_thickness_m, tmp_path_factory.mktemp("mesh"), 4).path


@pytest.mark.parametrize("which, field", CHANGES)
@pytest.mark.parametrize("bad", BAD)
def test_screen_and_solver_reject_impossible_inputs(grid, which, field, bad):
    args = _inputs(which, field, bad)
    with pytest.raises(ValueError, match=field):
        analyze_1d(*args)
    with pytest.raises(ValueError, match=field):
        run_cfd(*args, grid)


@pytest.mark.parametrize("bad", BAD)
def test_mesh_rejects_impossible_geometry(tmp_path, bad):
    for f in ("w_ch_m", "t_fin_m", "h_fin_m"):
        with pytest.raises(ValueError, match=f):
            mesh(replace(DESIGN, **{f: bad}), 2e-3, tmp_path)
    with pytest.raises(ValueError, match="base_thickness_m"):
        mesh(DESIGN, bad, tmp_path)


def test_inlet_temperature_must_be_a_number_but_may_be_negative():
    with pytest.raises(ValueError, match="inlet_temp_c"):
        analyze_1d(DESIGN, replace(REQ, inlet_temp_c=NAN), FLUID)
    assert analyze_1d(DESIGN, replace(REQ, inlet_temp_c=-10.0), FLUID).feasible


def test_pitch_wider_than_the_plate_is_rejected(grid):
    wide = replace(DESIGN, w_ch_m=0.070)
    for call in (lambda: analyze_1d(wide, REQ, FLUID), lambda: run_cfd(wide, REQ, FLUID, grid)):
        with pytest.raises(ValueError, match="no channel fits"):
            call()


def test_run_cfd_enforces_the_laminar_limit(grid):
    """Re is proportional to flow, so the flow that gives Re = 2000 follows from one case."""
    limit = 1.5 * 2000 / analyze_1d(DESIGN, REQ, FLUID).reynolds
    assert run_cfd(replace(DESIGN, flow_lpm=0.999 * limit), REQ, FLUID, grid).reynolds == pytest.approx(1998, rel=1e-6)
    with pytest.raises(ValueError, match="laminar"):
        run_cfd(replace(DESIGN, flow_lpm=1.001 * limit), REQ, FLUID, grid)


# --- identifiers ---

def test_different_designs_with_one_identifier_are_detected():
    near = replace(DESIGN, w_ch_m=DESIGN.w_ch_m + 0.2e-6)
    assert near.design_id == DESIGN.design_id
    with pytest.raises(ValueError, match=DESIGN.design_id):
        check_unique_ids([DESIGN, near])
    check_unique_ids([DESIGN, DESIGN, replace(DESIGN, w_ch_m=0.5e-3)])  # the same design twice is harmless


def _study(tmp_path, space=None, flows=(1.5,)):
    import yaml
    cfg = yaml.safe_load(open("examples/gpu_coldplate.yaml"))
    cfg["name"] = "checks"
    cfg["design_space"].update({"w_ch_mm": [0.4], "t_fin_mm": [0.4], "h_fin_mm": [3.0], "flow_lpm": [1.5], **(space or {})})
    cfg["study"] = {"n_cfd": "all", "mesh_cells_across_half_channel": 4, "flow_sensitivity_lpm": list(flows)}
    path = tmp_path / "c.yaml"
    path.write_text(yaml.safe_dump(cfg))
    return rs.run_study(path, tmp_path / "out", tmp_path / "runs")


def test_study_stops_before_overwriting_a_run_directory(tmp_path):
    with pytest.raises(ValueError, match="w0401_t0400_h3000_q150"):
        _study(tmp_path, {"w_ch_mm": [0.401, 0.4012]})
    assert not (tmp_path / "runs").exists()


@pytest.mark.parametrize("flows, word", [((1.5, 1.501), "q150"), ((1.5, 40.0), "laminar")])
def test_study_checks_its_flow_sensitivity_points(tmp_path, flows, word):
    with pytest.raises(ValueError, match=word):
        _study(tmp_path, flows=flows)
