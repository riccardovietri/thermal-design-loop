"""The whole row of pins: geometry, case files and the judge, without a solver."""
import copy
import json
import math

import pytest

from level3 import pin_row as row
from level3 import pins as lp
from tools.fluids import fluid_props
from validation import level3_diamond_pins as plate
from validation import level3_diamond_row as v


def test_the_pins_fit_on_the_plate_and_leave_the_same_margin_at_both_ends():
    c = row.rows(plate.PINS, 75.0)
    pitch = lp.diamond_pitches(plate.PINS)[1]
    assert len(c) == 24 and all(b - a == pytest.approx(pitch) for a, b in zip(c, c[1:]))
    assert c[0] - 2.0 == pytest.approx(75.0 - c[-1] - 2.0) and 0 <= c[0] - 2.0 < pitch / 2


@pytest.fixture(scope="module")
def cases(tmp_path_factory):
    d = tmp_path_factory.mktemp("row")
    return {t: row.prepare(d / str(t), plate.PINS, plate.cell(3.847), 0.25, (10, 5), turbulence=t) for t in ("kOmegaSST", None)}


def test_the_mesh_has_every_boundary_and_the_right_volume(cases):
    m = json.loads((cases[None] / "setup.json").read_text())["mesh"]
    assert set(m["patches"]) == {raw for region in row.LAYOUT.values() for *_, raw in region}
    assert m["n_rows"] == 24 and m["box"][:2] == [-row.UPSTREAM_MM, 75.0 + row.DOWNSTREAM_MM]


def test_water_enters_and_leaves_and_nothing_is_forced_in_between(cases):
    case, cell = cases["kOmegaSST"], plate.cell(3.847)
    assert not (case / "constant/fluid/fvOptions").exists()
    u = (case / "0.orig/fluid/U").read_text()
    assert f"uniform ({cell.u_superficial!r} 0 0)" in u and "cyclic" not in u
    # the strip carries its share of the plate's flow and heat
    assert cell.u_superficial * cell.height_m * cell.lateral_m * (cell.footprint_w_m / cell.lateral_m) == pytest.approx(cell.flow_m3_s)
    assert cell.heated_flux_w_m2 * cell.footprint_w_m * cell.flow_length_m == pytest.approx(cell.heat_load_w)


def test_the_turbulence_model_reaches_the_wall_and_the_control_has_none(cases):
    sst, laminar = cases["kOmegaSST"], cases[None]
    assert "RASModel kOmegaSST" in (sst / "constant/fluid/turbulenceProperties").read_text()
    assert "omegaWallFunction" in (sst / "0.orig/fluid/omega").read_text() and "WallFunction" not in (sst / "0.orig/fluid/nut").read_text()
    assert "simulationType laminar" in (laminar / "constant/fluid/turbulenceProperties").read_text()
    assert not (laminar / "0.orig/fluid/k").exists() and "omega" not in (laminar / "system/fluid/fvSchemes").read_text()
    k = 1.5 * (row.INTENSITY * plate.cell(3.847).u_superficial) ** 2
    assert repr(k) in (sst / "0.orig/fluid/k").read_text()


def test_the_mean_of_the_heated_face_does_not_count_fine_cells_twice():
    coarse = [(x + 0.5, y + 0.5, 10.0) for x in range(12) for y in range(6)]
    fine = [(x / 10 + 0.05, y / 10 + 6.05, 20.0) for x in range(120) for y in range(60)]
    assert row.bottom_mean(coarse + fine, 0, 12, 12) == pytest.approx(15.0)
    with pytest.raises(ValueError):
        row.bottom_mean(coarse, 20, 30, 12)


def made_up(r_by_flow: dict) -> dict:
    out = {}
    for m in v.MESHES:
        for f, r in r_by_flow.items():
            out[v.key("sst", m, f)] = {"r_th_k_per_w": r - plate.INTERFACE, "residuals": {"Ux_fluid": 1e-8, "k_fluid": 1.0}, "flat_last_10pct": {"r_th": 1e-5, "dp": 1e-5},
                                       "energy_balance_error": 1e-4, "y_plus": {"average": 0.9}, "solved_with": v.solved_with("sst", m, f, row.INTENSITY)}
    return out


def test_the_judge_follows_the_rule():
    good = made_up({f: 1.05e-3 * m for f, m in plate.MEASURED.items()})
    assert v.judge(good)["verdict"] == "pass"
    flows = list(plate.MEASURED)
    assert v.judge(made_up({f: (1.11e-3 if f == flows[-1] else 1e-3) * m for f, m in plate.MEASURED.items()}))["verdict"] == "fail"
    for field, value in (("energy_balance_error", 0.02), ("r_th_k_per_w", math.nan), ("y_plus", {"average": 1.1}), ("residuals", {"Ux_fluid": 1e-5}), ("flat_last_10pct", {"r_th": 0.01}),
                         ("solved_with", {})):
        bad = copy.deepcopy(good)
        bad[v.key("sst", 1, flows[-1])][field] = value
        assert v.judge(bad)["verdict"] == "no verdict", field
    bad = copy.deepcopy(good)
    bad[v.key("sst", 0.5, flows[0])]["r_th_k_per_w"] *= 1.04
    assert v.judge(bad)["verdict"] == "no verdict"


def test_water_that_changes_with_temperature_matches_the_tables():
    fits = row.water_fits(26.0)
    for c in (20, 26, 40, 60, 80):
        f, t = fluid_props("water", c), c - 26.0 + row.T_REF_K
        assert sum(a * t**k for k, a in enumerate(fits["mu"])) == pytest.approx(f.mu, rel=2e-3)
        assert sum(a * t**k for k, a in enumerate(fits["kappa"])) == pytest.approx(f.k, rel=2e-3)


def test_only_viscosity_and_conductivity_change_with_temperature():
    c = plate.cell(3.847)
    text = row.varying_water(c, 26.0)
    assert f"rhoCoeffs<8> ( {c.rho!r} 0.0" in text and f"CpCoeffs<8> ( {c.cp!r} 0.0" in text
    assert text.count("Coeffs<8>") == 4
