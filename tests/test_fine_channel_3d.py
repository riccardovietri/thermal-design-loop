"""Fast checks for the 3D developed-inlet channel solver (investigation 007). No Docker, no network."""
import json

import numpy as np
import pytest

from tools.screen_1d import f_re_fanning, nu_h1
from validation import fine_channel_3d as v


def test_exact_series_matches_shah_and_london_polynomials():
    ex = v.exact_series()
    alpha = v.W_M / v.H_M
    assert ex["f_re"] == pytest.approx(f_re_fanning(alpha), rel=5e-4)
    assert ex["nu_h1"] == pytest.approx(nu_h1(alpha), rel=5e-4)


def test_known_answers_on_coarse_meshes_converge_to_series():
    ex = v.exact_series()
    flow4, k4 = v.developed_flow(4)
    flow8, k8 = v.developed_flow(8)
    assert flow8.sum() == pytest.approx(v.HALF_W * v.DEPTH, rel=1e-12)
    for key in ("f_re", "nu_h1"):
        err4, err8 = abs(k4[key] / ex[key] - 1), abs(k8[key] / ex[key] - 1)
        assert err8 < 0.015 and err8 < err4


def test_coarse_3d_solve_conserves_energy_and_copper_lowers_nu():
    case = v.solve_case(4, 1100, 35, include_cu=True)
    for key in ("H1", "Cu"):
        r = case[key]
        assert r["heat_error"] < 0.01 and r["balance"] < 1e-8 and r["t_min"] > -1e-7
    assert case["Cu"]["base_balance"] < 1e-7 and case["Cu"]["interface_defect"] < 1e-7
    assert case["Cu"]["eq2"] < case["H1"]["eq2"]


def test_copper_operator_exact_identities_on_coarse_mesh():
    op = v.copper_operator(4, v.COPPER_K / 0.622)
    ones = np.ones((40, 24))
    assert float(np.abs(op(ones, 0 * ones, 0.0) - ones).max()) < 1e-8
    t_load = op(0 * ones, 0 * ones, 1.0)
    assert float(np.ptp(t_load, axis=0).max()) < 1e-8
    _, ds, _ = v.wall_faces(4, four_walls=False)
    assert float(8.0 * t_load.mean(axis=0) @ ds / ds.sum()) == pytest.approx(1.0, abs=1e-8)


def test_mesh_order_withholds_gci_outside_range():
    exact = v.mesh_order([2.0 + 1.0 / n**2 for n in v.MESHES])
    assert exact["order"] == pytest.approx(2.0, abs=1e-8) and exact["in_range"] and exact["gci"] is not None
    high = v.mesh_order([2.0 + 1.0 / n**2.5 for n in v.MESHES])
    assert high["order"] == pytest.approx(2.5, abs=1e-6) and not high["in_range"] and high["gci"] is None
    slow = v.mesh_order([2.0 + 1.0 / n**0.3 for n in v.MESHES])
    assert slow["order"] == pytest.approx(0.3, abs=1e-6) and not slow["in_range"] and slow["gci"] is None


def test_saved_results_match_current_inputs_and_report(capsys):
    saved = json.loads(v.OUT.read_text())
    assert saved["solved_with"] == v.solved_with()
    assert [(c["Re"], c["T_C"]) for c in saved["cases"]] == list(v.CASES)
    assert saved["refinement"]["meshes"] == list(v.MESHES)
    fine = saved["refinement"]["cases"][-1]
    assert abs(fine["known"]["f_re"] / saved["exact"]["f_re"] - 1) < 0.003
    assert abs(fine["known"]["nu_h1"] / saved["exact"]["nu_h1"] - 1) < 0.002
    assert abs(saved["refinement"]["H1"]["steps"][-1]) < 0.003
    assert v.report(saved) == 0
    out = capsys.readouterr().out
    assert "outside 0.5 to 2.1" in out

    stale = {**saved, "solved_with": {**saved["solved_with"], "copper_w_mk": 380.0}}
    assert v.report(stale) == 1
    assert "different inputs" in capsys.readouterr().out
    assert v.report({k: val for k, val in saved.items() if k != "solved_with"}) == 1
