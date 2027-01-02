"""Second round of the heat in the plain channel (investigation 025): where omega is set, and the one-dimensional code against OpenFOAM's saved numbers. No OpenFOAM here."""
import json
import re

import pytest

from validation import channel_sst_1d as one_d
from validation import level3_channel_heat as first
from validation import level3_channel_heat_omega as v


def test_the_law_and_the_distance_by_hand():
    """Water of 1e-6 m2/s, 1 micrometre from the wall: 6 * 1e-6 / (0.075 * 1e-12) = 8e7 per second. And 2.5 of 497.05 parts of 0.25 mm are 1.2574 micrometres."""
    text = v.wall_law(1e-6, 1.2574e-6)
    factor = float(re.search(r"append\(([\d.e-]+)/sqr", text)[1])
    assert factor / 1e-6**2 == pytest.approx(8e7)
    assert "y[i] < 1.2574e-06" in text
    assert v.zone_m("re9044_pr7") == pytest.approx(1.2574e-6, rel=1e-4)


def test_the_change_adds_to_the_case_and_keeps_what_was_there(tmp_path):
    f = tmp_path / "constant/fluid/fvOptions"
    f.parent.mkdir(parents=True)
    f.write_text("meanFlow {}\n")
    v.change(tmp_path, "re9044_pr7")
    assert f.read_text().startswith("meanFlow {}\n") and f.read_text().count("scalarCodedSource") == 1


@pytest.mark.parametrize("mesh", [1, 2])
def test_one_dimensional_code_repeats_openfoam(mesh):
    """The saved first round was solved by OpenFOAM, before this code existed."""
    saved = json.loads(first.OUT.read_text())["re9044_pr7"]
    out = one_d.solve("re9044_pr7", mesh)
    assert out["re_tau"] == pytest.approx(saved["unset"][f"{mesh}"]["re_tau"], rel=1e-4)
    for p in first.PRT:
        assert out["nu"][p] == pytest.approx(saved[p][f"{mesh}"]["nu"], rel=5e-4)


def test_the_saved_result_as_solved_and_with_the_longer_laminar_solve():
    """The numbers quoted in investigation 025, second round."""
    saved = json.loads(v.OUT.read_text())
    out = first.judge(saved)
    assert out["unset"] == out["0.85"] == "no verdict"
    missed = {n: [k for k, ok in c["checks"].items() if not ok] for n, by in out["cases"].items() for c in by.values()}
    assert missed == {"re9044_pr7": [], "re20395_pr7": [], "re9045_pr4": [], "laminar_pr7": ["settled"]}
    errors = {(n, p): 100 * c["errors"][-1] for n, by in out["cases"].items() for p, c in by.items()}
    assert errors["re9044_pr7", "unset"] == pytest.approx(2.24, abs=0.01) and errors["re9044_pr7", "0.85"] == pytest.approx(8.96, abs=0.01)
    assert errors["re20395_pr7", "unset"] == pytest.approx(1.43, abs=0.01) and errors["re20395_pr7", "0.85"] == pytest.approx(8.42, abs=0.01)
    longer = json.loads(v.LONGER.read_text())
    for p, row in longer.items():
        assert row["nu"] == pytest.approx(saved["laminar_pr7"][p]["2"]["nu"], rel=4e-5)
    out = first.judge(v.with_longer(saved, longer))
    assert (out["unset"], out["0.85"]) == ("pass", "fail")
