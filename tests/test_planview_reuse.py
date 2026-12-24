"""Issue #23: a saved plan-view result is reused only if everything that determined it is unchanged."""
import json
from dataclasses import replace

import pytest

from level2 import planview_sweep as ps
from tools.fluids import fluid_props

DESIGNS = [{"w": 0.4, "t": 0.4, "h_fin": 4.0}, {"w": 0.5, "t": 0.4, "h_fin": 4.0}]
FLUID = fluid_props("PG25", 40.0)


@pytest.fixture
def sweep(tmp_path, monkeypatch):
    """A two-design sweep solved for real on a coarse mesh, and a counter of the solves made after that."""
    monkeypatch.setattr(ps, "OUT", tmp_path / "out")
    monkeypatch.setattr(ps, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(ps, "CELLS", 4.0)
    monkeypatch.setattr(ps, "sweep_designs", lambda: {"straight": DESIGNS})
    ps.run_sweep(FLUID, {})
    real, solved = ps.run_design, []

    def counting(pf, *args, **kw):
        solved.append(pf.params["w"])
        return real(pf, *args, **kw)
    monkeypatch.setattr(ps, "run_design", counting)
    return solved


def _extend(fluid=FLUID):
    return ps.run_sweep(fluid, ps._load(), extend=True)


def test_unchanged_results_are_reused_after_a_round_trip_to_disk(sweep):
    saved = ps._load()["designs"]
    assert _extend() == saved and sweep == []


def test_only_a_new_design_is_solved(sweep, monkeypatch):
    monkeypatch.setattr(ps, "sweep_designs", lambda: {"straight": DESIGNS + [{"w": 0.7, "t": 0.4, "h_fin": 4.0}]})
    assert len(_extend()) == 3 and sweep == [0.7]


REQ_CHANGES = {"solid_k": 200.0, "heat_load_w": 500.0, "footprint_width_m": 0.05, "flow_length_m": 0.05, "base_thickness_m": 1e-3}


@pytest.mark.parametrize("field", REQ_CHANGES)
def test_changed_plate_or_conductivity_forces_a_new_solve(sweep, monkeypatch, field):
    before = ps._load()["designs"]
    monkeypatch.setattr(ps, "REQ", replace(ps.REQ, **{field: REQ_CHANGES[field]}))
    after = _extend()
    assert sweep == [0.4, 0.5]
    if field != "heat_load_w":  # R_th does not depend on the load
        assert all(a["result"]["r_th_k_per_w"] != b["result"]["r_th_k_per_w"] for a, b in zip(after, before))


@pytest.mark.parametrize("name, value", [("FLOW_LPM", 1.0), ("CELLS", 5.0), ("SOLVER", "another version")])
def test_changed_flow_mesh_or_solver_forces_a_new_solve(sweep, monkeypatch, name, value):
    monkeypatch.setattr(ps, name, value)
    _extend()
    assert sweep == [0.4, 0.5]
    _extend()  # the new results carry the new settings, so they are reused
    assert sweep == [0.4, 0.5]


@pytest.mark.parametrize("field", ["rho", "cp", "k", "mu"])
def test_changed_coolant_forces_a_new_solve(sweep, field):
    _extend(replace(FLUID, **{field: 1.01 * getattr(FLUID, field)}))
    assert sweep == [0.4, 0.5]


def test_a_result_that_does_not_say_how_it_was_solved_is_not_reused(sweep):
    data = ps._load()
    del data["designs"][0]["solved_with"]
    ps._save(data)
    _extend()
    assert sweep == [0.4]


def test_selection_limits_do_not_force_a_new_solve(sweep, monkeypatch):
    monkeypatch.setattr(ps, "REQ", replace(ps.REQ, dp_budget_pa=4e3, r_th_objective_k_per_w=14e-3, marginal_return_cutoff=0.3))
    _extend()
    assert sweep == []


def test_redrawing_refuses_results_from_other_conditions(sweep, monkeypatch):
    data = ps._load()
    ps.check_saved(data["designs"], FLUID)
    monkeypatch.setattr(ps, "SOLVER", "another version")  # redrawing an old result is fine; relabelling it is not
    ps.check_saved(data["designs"], FLUID)
    monkeypatch.setattr(ps, "FLOW_LPM", 1.0)
    with pytest.raises(SystemExit, match="flow_lpm"):
        ps.check_saved(data["designs"], FLUID)


def test_redrawing_checks_what_older_results_do_record(monkeypatch):
    """The committed results predate the full record but do hold flow and mesh."""
    rows = json.loads((ps.OUT / "results.json").read_text())["designs"]
    ps.check_saved(rows, FLUID)
    monkeypatch.setattr(ps, "FLOW_LPM", 1.0)
    with pytest.raises(SystemExit, match="flow_lpm"):
        ps.check_saved(rows, FLUID)
