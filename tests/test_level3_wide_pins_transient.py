"""Hand calculations for the time-varying high-flow comparison in issue #46."""
import math

import numpy as np
import pytest

from validation import level3_wide_pins_transient as t


def test_full_pitch_and_time_scales():
    cfg = t.settings(0.5, 0.5)
    assert cfg["cell"]["full_pitch"] and cfg["cell"]["flow_m3_s"] == pytest.approx(3.769 / 60000)
    # Pitch = 2 + 0.5 sqrt(5) / 2 mm, area = 2 pitch², two 4 mm² pins.
    # Transit = 5.118 mm * 0.38918 / (3.769 L/min / 300 mm²).
    assert cfg["pass_s"] == pytest.approx(0.009513, rel=1e-4)
    assert cfg["end_time"] == pytest.approx(20 * cfg["pass_s"])
    assert cfg["cu_cp"] == 385 and cfg["cu_rho"] == 8960
    assert t.settings(1, 1)["pass_s"] == pytest.approx(0.017377, rel=1e-4)


def test_prepare(tmp_path):
    cfg = t.settings(1, 0.5, smoke=True)
    t.prepare(tmp_path, cfg)
    assert "limited" not in (tmp_path / "system.transient/solid/fvSchemes").read_text()
    assert "sideLo" in (tmp_path / "0.orig/fluid/U").read_text()
    assert "|| true" not in (tmp_path / "Allrun").read_text()
    assert "latestTime" in (tmp_path / "system.transient/controlDict").read_text()


def series():
    # Window (5,10]. Steps ending at 6, 8 and 10 carry 1, 2 and 2 seconds.
    return np.array([[t, r, 200, 2, -2, 2, 1e-11, 1] for t, r in
                     [(1, 900), (4, 400), (6, 2), (8, 4), (10, 5)]], dtype=float)


def test_physical_time_not_sample_count():
    a = series()
    a[2, 3] = 2.1
    data = t.average(a, 2)
    assert data["r_th_k_per_w"] == pytest.approx(4)
    assert data["dpdx_pa_per_m"] == 200
    # Quarter means (2+1.5*4)/2.5, (0.5*4+2*5)/2.5. Running mean at 9 = 15/4.
    assert data["drift"]["r_th"] == pytest.approx(4.8 / 3.2 - 1)
    assert data["flat_last_10pct"]["r_th"] == pytest.approx(1 - 3.75 / 4)
    assert data["energy_balance_error"] == pytest.approx(0.01)
    assert data["max_final_residual_used"] == 1e-11


@pytest.mark.parametrize("col,value", [(0, 4), (0, 3), (1, math.nan), (3, math.inf), (6, math.nan)])
def test_bad_records_rejected(col, value):
    a = series()
    a[2, col] = value
    with pytest.raises(ValueError):
        t.average(a, 2)


def saved(error=0, shift=0, cases=t.CASES):
    rows = {}
    for mesh, co in cases:
        cfg = t.settings(0.5, mesh, co)
        a = series()
        a[:, 1] = (0.00692 * (1 + error) - 0.0012) * (1 + (shift if mesh == cases[0][0] else 0))  # the shift is on the plate, not the interface
        a[:, 7] = co
        a[:, 0] *= co
        rows[t.key(cfg)] = {**t.average(a, 2), "solved_with": cfg}
    return rows


def test_endpoint_and_mesh():
    result = t.judge(saved(0.099, 0.029), 0.5)
    assert result["verdict"] == "pass"
    assert result["r_k_per_w"] == pytest.approx(0.00692 * 1.099)
    assert t.judge(saved(-0.101), 0.5)["verdict"] == "fail"
    assert t.judge(saved(shift=0.031), 0.5)["verdict"] == "no verdict"
    assert t.judge({}, 0.5)["verdict"] == "not solved"


def test_finer_set_replaces_a_failed_mesh_check():
    rows = saved(0.05, shift=0.2)
    assert t.judge(rows, 0.5)["verdict"] == "no verdict"
    finer = saved(0.099, 0.029, t.FINER)
    partial = {k: v for k, v in finer.items() if "mesh2" not in k}
    assert t.judge({**rows, **partial}, 0.5)["mesh"] == 1
    result = t.judge({**rows, **finer}, 0.5)
    assert result["verdict"] == "pass" and result["mesh"] == 2
    # A finer set that fails its own check is not hidden by a coarser one that passes.
    assert t.judge({**saved(), **saved(0.05, 0.031, t.FINER)}, 0.5)["verdict"] == "no verdict"


@pytest.mark.parametrize("changes", [
    {"energy_balance_error": -0.01}, {"max_final_residual_used": 1e-8},
    {"flat_last_10pct": {"r_th": 0, "dp": 0.001}}, {"drift": {"dp": math.nan, "r_th": 0}},
    {"r_th_k_per_w": 0.0061}, {"r_th_k_per_w": math.nan},
])
def test_even_the_time_step_check_must_settle(changes):
    rows = saved()
    rows[t.key(t.settings(0.5, 0.5, 0.5))].update(changes)
    assert t.judge(rows, 0.5)["verdict"] == "no verdict"


def test_stale_or_smoke_cannot_be_reused():
    rows = saved()
    row = rows[t.key(t.settings(0.5, 1))]
    for prop in ["smoke", "max_co", "cu_cp", "image", "version", "end_time"]:
        row["solved_with"] = {**t.settings(0.5, 1), prop: "changed"}
        assert t.judge(rows, 0.5)["verdict"] == "not solved"


def step(time, dt=0.1):
    return f"""Region: fluid Courant Number mean: 0.3 max: 0.99
deltaT = {dt}
Time = {time}
Solving for Ux, Initial residual = 0.3, Final residual = 1e-12, No Iterations 4
Solving for Uy, Initial residual = 0.4, Final residual = 1e-12, No Iterations 4
Solving for Uz, Initial residual = 0.5, Final residual = 1e-12, No Iterations 4
L3MON bulkT 310 flow 2.1433189004e-06 sink 2.32837972533 maxUy 0.4
Solving for h, Initial residual = 0.1, Final residual = 2e-10, No Iterations 4
Solving for p_rgh, Initial residual = 0.1, Final residual = 0.001, No Iterations 4
Pressure gradient source: uncorrected Ubar = 0.5, pressure gradient = 333
Solving for p_rgh, Initial residual = 0.01, Final residual = 1e-10, No Iterations 4
Pressure gradient source: uncorrected Ubar = 0.5, pressure gradient = 123
Solving for solid region solid
Solving for h, Initial residual = 0.002, Final residual = 1e-12, No Iterations 4
ExecutionTime = 3 s  ClockTime = 4 s
    min/max/integ(fluid_to_solid) = 0, 1, 2
    min/max/integ(solid_to_fluid) = 0, 1, -2
    min/max/integ(bottom) = 0, 1, 2
"""


def test_restart_discards_steps_beyond_checkpoint_and_checks_alignment(tmp_path):
    cfg = t.settings(0.5, 0.5)
    cfg["end_time"] = 0.3
    for start, data in (("0", "0.1 315\n0.2 316\n0.25 999\n"), ("0.2", "0.3 317\n")):
        path = tmp_path / "postProcessing/solid/baseT" / start
        path.mkdir(parents=True)
        (path / "surfaceFieldValue.dat").write_text(data)
    (tmp_path / "log.solver").write_text(step(0.1) + step(0.2) + step(0.25, 0.05))
    end = tmp_path / "log.restart.0.2"
    end.write_text(step(0.3) + "End\n")
    series, seconds = t.read_series(tmp_path, cfg)
    assert series[:, 0] == pytest.approx([0.1, 0.2, 0.3])
    assert series[:, 1] == pytest.approx([0.00691127, 0.00791127, 0.00891127])
    assert series[-1, 2:] == pytest.approx([123, 2, -2, 2, 2e-10, 0.99])
    assert seconds == 8
    for broken in (step(0.3), step(0.3, 0.05) + "End\n", step(0.31) + "End\n"):
        end.write_text(broken)
        with pytest.raises(ValueError):
            t.read_series(tmp_path, cfg)


def test_resume_and_skip(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(t, "ROOT", tmp_path)
    monkeypatch.setattr(t, "OUT", tmp_path / "results.json")
    cfg = t.settings(1, 0.5)
    calls = []

    def fake_launch(case):
        calls.append((case / "Allrun").read_text())
        if len(calls) == 1:
            (case / "transient.started").touch()
            (case / "system/controlDict").write_text((case / "system.transient/controlDict").read_text())
            stale = case / "postProcessing/solid/baseT/0.01"
            stale.mkdir(parents=True)
            for rank in range(4):
                (case / f"processor{rank}/0.01").mkdir(parents=True)
            (case / "log.solver").write_text("Time = 0.01\nExecutionTime = 3 s  ClockTime = 4 s\n")
            raise RuntimeError("interrupted")

    monkeypatch.setattr(t, "launch", fake_launch)
    monkeypatch.setattr(t, "analyse", lambda case, cfg: {**t.average(series(), 2), "solved_with": cfg})
    with pytest.raises(RuntimeError, match="interrupted"):
        t.solve(cfg)
    assert not t.OUT.exists()
    t.solve(cfg)
    assert t.current(json.loads(t.OUT.read_text()), cfg)
    t.solve(cfg)
    assert len(calls) == 2 and "log.restart.0.01" in calls[1] and "setFields" not in calls[1]
    assert not list(tmp_path.glob("*/postProcessing/solid/baseT/0.01")) and list(tmp_path.glob("*/baseT.stale.0.01.*"))
    assert "fluid/uniform/meanFlowProperties" in calls[1] and "cd /case" in calls[1]
    t.solve(t.settings(1, 0.5, passes=40))
    assert len(calls) == 3 and "gmshToFoam" not in calls[-1]
    assert t.current(json.loads(t.OUT.read_text()), cfg) is None


def test_co_target_and_real_refinement():
    rows = saved()
    check = rows[t.key(t.settings(0.5, 0.5, 0.5))]
    check["max_co"] = 1.2
    assert t.judge(rows, 0.5)["verdict"] == "no verdict"
    check["max_co"] = 0.5
    check["mean_dt_s"] = rows[t.key(t.settings(0.5, 0.5))]["mean_dt_s"]
    assert t.judge(rows, 0.5)["verdict"] == "no verdict"


@pytest.mark.parametrize("bad", [{"dpdx_pa_per_m": math.nan}, {"dpdx_pa_per_m": 0}, {"mean_dt_s": math.inf},
                                  {"flat_last_10pct": {"r_th": 0.0}}, {"max_co": math.nan}])
def test_invalid_saved_row_cannot_pass(bad):
    rows = saved()
    rows[t.key(t.settings(0.5, 1))].update(bad)
    assert t.judge(rows, 0.5)["verdict"] == "no verdict"


def test_saved_inputs_distinguish_solver_changes(monkeypatch):
    rows = saved()
    monkeypatch.setattr(t.lp, "write_pin_case", lambda *args: None)
    assert t.judge(rows, 0.5)["verdict"] == "not solved"


def interrupted(tmp_path, log, *ranks):
    for r, times in enumerate(ranks):
        for name in times:
            (tmp_path / f"processor{r}" / name).mkdir(parents=True)
    (tmp_path / "log.solver").write_text(log)
    (tmp_path / "system").mkdir()
    (tmp_path / "system.transient").mkdir()
    (tmp_path / "system.transient/controlDict").write_text("endTime 1;")
    (tmp_path / "system/controlDict").write_text("endT")
    return {"cores": len(ranks), "end_time": 0.4}


def done(*times):
    return "".join(f"Time = {x}\nExecutionTime = 3 s  ClockTime = 4 s\n" for x in times)


def left(tmp_path):
    return [sorted(p.name for p in (tmp_path / f"processor{r}").iterdir()) for r in range(2)]


def test_restart_goes_back_to_a_checkpoint_every_rank_finished(tmp_path):
    # 0.3 exists on both ranks but the step never ended, 0.2 is whole.
    cfg = interrupted(tmp_path, done(0.1, 0.2) + "Time = 0.3\n", ["0", "0.1", "0.2", "0.3"], ["0", "0.1", "0.2", "0.3"])
    assert t.clean(tmp_path, cfg) == "0.2"
    assert left(tmp_path) == [["0", "0.1", "0.2"]] * 2
    assert len(list(tmp_path.glob("aside.*/processor*/0.3"))) == 2
    assert (tmp_path / "system/controlDict").read_text() == "endTime 1;"


def test_restart_when_one_rank_has_no_directory(tmp_path):
    cfg = interrupted(tmp_path, done(0.1, 0.2), ["0", "0.1", "0.2"], ["0", "0.1"])
    assert t.clean(tmp_path, cfg) == "0.1" and left(tmp_path) == [["0", "0.1"]] * 2


def test_the_last_time_counts_only_if_the_solver_ended(tmp_path):
    cfg = interrupted(tmp_path, done(0.3, 0.4), ["0.3", "0.4"], ["0.3", "0.4"])
    assert t.clean(tmp_path, cfg) == "0.3"


def test_a_finished_solve_is_kept(tmp_path):
    cfg = interrupted(tmp_path, done(0.3, 0.4) + "End\n", ["0.3", "0.4"], ["0.3", "0.4"])
    assert t.clean(tmp_path, cfg) == "0.4" and left(tmp_path) == [["0.3", "0.4"]] * 2


def test_going_further_back_sets_the_newer_restart_log_aside(tmp_path):
    cfg = interrupted(tmp_path, done(0.1, 0.2, 0.3), ["0.2", "0.3"], ["0.2"])
    (tmp_path / "log.restart.0.3").write_text("")
    assert t.clean(tmp_path, cfg) == "0.2" and not (tmp_path / "log.restart.0.3").exists()


def test_an_end_before_an_extension_does_not_count(tmp_path):
    cfg = interrupted(tmp_path, done(0.2) + "End\n", ["0.2", "0.3", "0.4"], ["0.2", "0.3", "0.4"])
    (tmp_path / "log.restart.0.2").write_text(done(0.3, 0.4))
    assert t.clean(tmp_path, cfg) == "0.3"


def test_an_older_log_does_not_vouch_for_a_step_written_again(tmp_path):
    # The first try finished 0.2, went back to 0.1 and was interrupted while it wrote 0.2 once more.
    cfg = interrupted(tmp_path, done(0.1, 0.2), ["0.1", "0.2"], ["0.1", "0.2"])
    (tmp_path / "log.restart.0.1").write_text("Time = 0.2\n")
    assert t.clean(tmp_path, cfg) == "0.1"


def test_no_whole_checkpoint_is_an_error(tmp_path):
    cfg = interrupted(tmp_path, "", ["0.3"], ["0.3"])
    with pytest.raises(ValueError, match="no complete checkpoint"):
        t.clean(tmp_path, cfg)


def test_copper_tungsten_changes_the_conductivity_and_keeps_its_own_results():
    cu, cuw = t.settings(0.5, 0.5), t.settings(0.5, 0.5, metal="copper-tungsten")
    assert (cu["cell"]["k_solid"], cuw["cell"]["k_solid"]) == (380, 174.1)
    assert cuw["flow_lpm"] == 3.674 and t.key(cu) != t.key(cuw)
    assert t.judge(saved(), 0.5)["verdict"] == "pass" and t.judge(saved(), 0.5, "copper-tungsten")["verdict"] == "not solved"
