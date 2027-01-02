"""The slim pins with a wake that is free to move: what is written to the case, and how the saved numbers are judged."""
import json
from dataclasses import asdict

import pytest

from validation import level3_diamond_pins as steady, level3_diamond_pins_sst as sst, level3_diamond_pins_transient as t


@pytest.mark.parametrize("model", t.MODELS)
def test_the_case_is_one_whole_pin_solved_in_time(tmp_path, model):
    cfg = json.loads(json.dumps(t.settings(3.847, model, 0.5)))
    t.wt.prepare(tmp_path / "case", cfg)
    case = tmp_path / "case"
    assert "backward" in (case / "system.transient/fluid/fvSchemes").read_text()
    assert ("kOmegaSST" in (case / "constant/fluid/turbulenceProperties").read_text()) == (model == "sst")
    assert ('"(U|h|k|omega)Final"' in (case / "system.transient/fluid/fvSolution").read_text()) == (model == "sst")
    assert "cyclic" in (case / "system/fluid/createPatchDict").read_text() and "symmetryPlane" not in (case / "0.orig/fluid/U").read_text()


def test_same_flow_and_heat_per_area_as_the_steady_cell():
    whole, half = t.lp.PinCell(**t.settings(3.847, "sst", 0.5)["cell"]), steady.cell(3.847)
    assert whole.u_superficial == half.u_superficial and whole.re_d_max == half.re_d_max
    assert whole.cell_heat_w == pytest.approx(2 * half.cell_heat_w) and whole.cell_flow_m3_s == pytest.approx(2 * half.cell_flow_m3_s)
    assert asdict(whole)["full_pitch"]


def test_each_model_is_compared_with_its_own_steady_solve(monkeypatch):
    monkeypatch.setattr(t.wt, "settled", lambda row: True)
    for model, base in (("sst", sst.OUT), ("laminar", steady.OUT)):
        r = json.loads(base.read_text())["0.5"]["3.847"]["r_th_k_per_w"]
        for change, word in ((1.005, "does not matter"), (0.93, "matters")):
            out = t.judge({t.name(3.847, model, 0.5, 1): {"r_th_k_per_w": r * change, "dpdx_pa_per_m": 1.0}}, model)
            assert out["wake"] == word and out["0.5"]["against_steady"] == pytest.approx(change - 1)


def test_a_wake_that_only_the_fine_mesh_lets_move_still_matters(monkeypatch):
    monkeypatch.setattr(t.wt, "settled", lambda row: row["ok"])
    still, moved = ({"r_th_k_per_w": r, "dpdx_pa_per_m": 1.0, "steady_start_k_per_w": 7e-3, "ok": True} for r in (7e-3, 6.5e-3))
    both = {t.name(3.847, "laminar", 0.5, 1): still, t.name(3.847, "laminar", 1, 1): moved}
    assert t.judge(both, "laminar")["wake"] == "matters"
    assert t.judge({k: {**r, "ok": r is still} for k, r in both.items()}, "laminar")["wake"] == "not settled"


def test_the_steady_start_on_the_same_mesh_comes_first(monkeypatch):
    monkeypatch.setattr(t.wt, "settled", lambda row: True)
    row = {"r_th_k_per_w": 7.02e-3, "dpdx_pa_per_m": 1.0, "steady_start_k_per_w": 7.01e-3}
    assert t.judge({t.name(3.847, "laminar", 0.5, 1): row}, "laminar")["wake"] == "does not matter"


def test_the_aligned_mesh_brings_the_wall_term_along(tmp_path):
    cfg = json.loads(json.dumps(t.settings(3.847, "laminar", 1, aligned=True)))
    t.wt.prepare(tmp_path / "case", cfg)
    old = json.loads(json.dumps(t.settings(3.847, "laminar", 0.5)))
    t.wt.prepare(tmp_path / "old", old)
    assert "wallTerm" in (tmp_path / "case/constant/solid/fvOptions").read_text()
    assert not (tmp_path / "old/constant/solid/fvOptions").exists() and "aligned" not in old
    assert "symGaussSeidel" in (tmp_path / "case/system.transient/fluid/fvSolution").read_text()
    assert "symGaussSeidel" not in (tmp_path / "old/system.transient/fluid/fvSolution").read_text()
    assert t.name(3.847, "laminar", 1, 1, True) != t.name(3.847, "laminar", 1, 1)


def test_long_cells_are_the_only_excuse_for_a_failed_mesh_check():
    long = " ***High aspect ratio cells found, Max aspect ratio: 1873.9, number of cells 32\n"
    assert t.wt.only_long_cells(long + "Failed 1 mesh checks.")
    assert not t.wt.only_long_cells(long + "Failed 2 mesh checks.") and not t.wt.only_long_cells("Failed 1 mesh checks.")


def test_another_start_changes_the_start_only(tmp_path):
    """The runs of 022 have to stay what they were, and a run without a push must not set the speed anywhere."""
    usual = t.settings(0.962, "laminar", 0.7, 1, 40, True)
    assert usual["dt0"] == 1e-6 and usual["kick"] == 0.2 and t.name(0.962, "laminar", 0.7, 1, True) == "aligned_laminar_q0.962_mesh0.7_co1"
    for start, change in t.STARTS.items():
        assert t.settings(0.962, "laminar", 0.7, 1, 40, True, start) == {**usual, **change}
    assert len({t.name(0.962, "laminar", 0.7, 1, True, s) for s in t.STARTS}) == len(t.STARTS)


def test_a_run_without_a_push_leaves_the_flow_alone(tmp_path, monkeypatch):
    monkeypatch.setattr(t, "ROOT", tmp_path)
    monkeypatch.setattr(t.wt, "launch", lambda case: None)
    monkeypatch.setattr(t.wt, "analyse", lambda case, cfg: {})
    monkeypatch.setattr(t, "steady_start", lambda case, cfg: 0.01)
    for start, boxes in (("no-push", 0), ("small-step", 1)):
        t.solve(0.962, "laminar", 0.7, 1, 40, True, start)
        text = (tmp_path / t.name(0.962, "laminar", 0.7, 1, True, start) / "system.transient/fluid/setFieldsDict").read_text()
        assert text.count("boxToCell") == boxes


def test_the_verdict_names_a_missed_check():
    row = next(r for k, r in json.loads(t.OUT.read_text()).items() if k.startswith("aligned_laminar") and r.get("steady_start_k_per_w"))
    bad = t.verdict({**row, "drift": {"r_th": 0.5, "dp": 0}}, 3.847)
    assert not bad["checks"]["drift"] and not bad["checks"]["settled, all checks of 022"] and bad["measured_k_per_kw"] == 7.6
    assert bad["error"] == pytest.approx(bad["mean_k_per_kw"] / 7.6 - 1)


def test_only_the_first_pass_may_be_left_out_of_the_time_step_check():
    """Decided on 1 January 2027, before the run was in: its first 16 ms used the normal step."""
    row = json.loads(t.OUT.read_text())["aligned_laminar_q3.847_mesh0.7_co0.5"]
    assert t.wt.settled(row) and row["max_co"] > 1
    assert not t.wt.settled({k: v for k, v in row.items() if k != "max_co_after_start"})
    for late in ({"from_s": 0.0321, "max_co": 0.51}, {"from_s": 0.016, "max_co": 0.76}):
        assert not t.wt.settled({**row, "max_co_after_start": late})


def test_the_plate_needs_both_meshes_and_both_time_steps():
    saved = json.loads(t.OUT.read_text())
    names = [t.name(3.847, "laminar", m, co, True) for m, co in ((1, 1), (0.7, 1), (0.7, 0.5))]
    good = saved[names[0]]
    rows = {n: {**good, "r_th_k_per_w": r, "mean_dt_s": dt} for n, r, dt in zip(names, (0.00640, 0.00655, 0.00645), (1.4e-5, 2.1e-5, 1.05e-5))}
    assert t.plate_rule(rows, "laminar")["verdict"] == "pass"
    assert t.plate_rule(rows, "sst")["not solved"]
    for n, change in ((names[1], {"r_th_k_per_w": 0.00662}), (names[2], {"r_th_k_per_w": 0.00675}), (names[1], {"drift": {"r_th": 0.0014, "dp": 0}}),
                      (names[2], {"mean_dt_s": 1.3e-5})):  # the last one: a time step that was not really halved
        assert t.plate_rule({**rows, n: {**rows[n], **change}}, "laminar")["verdict"] == "no verdict"
    far = {n: {**r, "r_th_k_per_w": 0.0075} for n, r in rows.items()}
    assert t.plate_rule(far, "laminar")["verdict"] == "fail"


def test_a_case_is_only_carried_on_with_the_settings_it_was_built_with(tmp_path):
    cfg = json.loads(json.dumps(t.settings(3.847, "laminar", 0.7, 1, 40, True)))
    old = json.loads(json.dumps(cfg))
    old["cell"]["mu"] *= 1 + 1e-12  # another machine
    del old["cell"]["square"]  # an option that came later and is off
    (tmp_path / "setup.json").write_text(json.dumps({"mesh": "kept", "solved_with": old}))
    assert t.same_case(tmp_path, cfg)["mesh"] == "kept"
    assert t.same_case(tmp_path, {**cfg, "end_time": 2 * cfg["end_time"]})
    for other in ({**cfg, "max_co": 0.5}, {**cfg, "cell": {**cfg["cell"], "mu": 1.01 * cfg["cell"]["mu"]}}, {**cfg, "aligned": {**cfg["aligned"], "n_base": 8}}):
        with pytest.raises(ValueError, match="other settings"):
            t.same_case(tmp_path, other)
    with pytest.raises(ValueError, match="already covers"):
        t.same_case(tmp_path, {**cfg, "end_time": 0.5 * cfg["end_time"]})
