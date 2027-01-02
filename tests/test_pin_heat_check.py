"""The heat test of the transient pins (investigation 029, second round). No solver here."""
import pytest

from validation import pin_heat_check as v

BLOCK = """Region: fluid Courant Number mean: 0.1 max: 1
deltaT = 0.1
Time = {t}

Solving for fluid region fluid
L3MON bulkT 312 flow 1e-6 sink 1.6 maxUy 0.05
Min/max T:311 317
time step continuity errors (fluid): sum local = 1e-07, global = 1e-9, cumulative = 1e-9
time step continuity errors (fluid): sum local = 1e-12, global = 1e-16, cumulative = 1e-9

Solving for solid region solid
Min/max T:314 318
JITTER fluid {w} 0 0 0.002
JITTER solid {c} 0.001 0 0.003
"""


def test_growth_is_the_share_per_step():
    assert v.growth([1e-9 * 1.005**i for i in range(200)]) == pytest.approx(0.005)
    assert v.growth([1e-9] * 10) is None


def test_a_log_gives_jitter_place_and_the_mass_error_after_the_last_pressure_solve():
    row = v.read("".join(BLOCK.format(t=(i + 1) / 100, w=1e-9, c=1e-9 * 1.01**i) for i in range(100)), 1.0)
    assert row["ended"] and row["steps"] == 100 and row["last_mass_error"] == 1e-12
    assert row["solid"]["growth_per_step"] == pytest.approx(0.01) and row["solid"]["where_mm"] == [1, 0, 3]
    assert abs(row["fluid"]["growth_per_step"]) < 1e-9


def test_every_change_still_finds_its_text(tmp_path):
    """The edits are text replacements in the files that pins.py writes, so they break without a sound if those change."""
    import json
    cfg = json.loads(json.dumps({**v.pins.settings(0.962, "laminar", 0.7, 1.0, 4, True)}))
    cell = v.lp.PinCell(**cfg["cell"])
    for change in [*v.CHANGES, *v.MORE]:
        case = tmp_path / change.replace(" ", "_")
        v.lp.write_pin_case(case, cell, {"fluid_area_mm2": 1.0}, "conjugate", 0, transient=cfg, n_procs=4, wall_term=True)
        plain = (case / "system/controlDict").read_text()
        schemes = case / "system/solid/fvSchemes"
        schemes.write_text(schemes.read_text().replace("limited corrected 0.5", "corrected"))  # as level3_wide_pins_transient.prepare does
        v.edit(case, change, cfg["cell"]["cp"])
        control, water = (case / "system/controlDict").read_text(), (case / "system/fluid/fvSchemes").read_text()
        assert control.count("type coded") - plain.count("type coded") == (2 if change in v.MORE else 0) and control.count("{") == control.count("}")
        assert ("bounded" not in water) == (change in ("plain", "stable"))


def test_groups_name_known_changes_and_start_with_the_method_as_it_is():
    assert all(set(g[3]) <= {*v.CHANGES, *v.MORE} and g[3][0] in ("as now", "stable") for g in v.GROUPS.values())
    assert v.pins.STARTS["stable"] == {**v.pins.STARTS["small-step"], "heat": "stable"}
