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


def test_only_size_1_4_starts_with_a_smaller_first_step(tmp_path):
    """With 1 us it crashed on step 5, right after the push. The saved solves of the other sizes started with 1 us."""
    assert {m: t.settings(3.847, "laminar", m, aligned=True)["dt0"] for m in (0.7, 1, 1.4, 2)} == {0.7: 1e-6, 1: 1e-6, 1.4: 1e-7, 2: 1e-6}
    assert all(t.settings(3.847, row["solved_with"]["plate"].removeprefix("slim_"), row["solved_with"]["mesh"])["dt0"] == row["solved_with"]["dt0"]
               for name, row in json.loads(t.OUT.read_text()).items() if "mesh1.4" not in name)
    small, usual = (t.settings(3.847, "laminar", m, aligned=True) for m in (1.4, 1))
    assert {k for k in small if small[k] != usual[k]} == {"mesh", "steady_iter", "dt0", "aligned"}  # push, limits and averaging stay
