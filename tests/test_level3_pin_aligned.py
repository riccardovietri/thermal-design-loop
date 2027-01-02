"""The mesh whose rows follow the slots, the heat of the sloping walls and the rules of investigation 024, step 2. No solver runs here."""
import math
import re

import pytest

from level3 import pins as lp
from validation import level3_pin_aligned as v

A, B, GAP = v.p.PINS["y"] / 2, v.p.PINS["x"] / 2, v.p.PINS["gap"]


@pytest.mark.parametrize("mode, whole", [("p0", False), ("conjugate", False), ("conjugate", True)])
def test_the_aligned_mesh_has_the_shape_of_the_pins(tmp_path, mode, whole):
    m = lp.write_mesh(tmp_path / "m.msh", v.p.PINS, 1, mode, whole, layers={"n_fluid_z": 4, "n_base": 1, "plan": {}})
    pins = 2 if whole else 1  # whole pins' worth of copper in the cell
    s_t, s_l = lp.diamond_pitches({**v.p.PINS})
    assert m["pin_area_mm2"] == pytest.approx(pins * 2 * A * B)
    assert m["fluid_area_mm2"] == pytest.approx(pins * (s_t * s_l - 2 * A * B))
    assert m["pin_perimeter_mm"] == pytest.approx(pins * 4 * math.hypot(A, B))
    assert m["plan_element_types"] == ["Quadrilateral 4"] and m["periodic_nodes_match"] and m.get("lateral_nodes_match", True)
    assert m["patches"] == sorted(["frontRaw", "backRaw", "loRaw", "hiRaw", "coverRaw"] + (["floorRaw", "pinsRaw"] if mode == "p0" else ["bottomRaw", "pinTopRaw"]))


def test_a_finer_mesh_has_the_same_shape_of_cells():
    for length, first, growth in ((0.258, 0.010, 1.12), (0.515, 0.015, 1.2)):
        (n1, g1), (n2, g2) = (lp.graded(length, first, growth, f) for f in (1, 2))
        assert n2 == 2 * n1 and g2 == pytest.approx(math.sqrt(g1), rel=5e-3)
        for n, g, f in ((n1, g1, 1), (n2, g2, 2)):
            assert first / f * (g**n - 1) / (g - 1) == pytest.approx(length)


def test_first_cells_at_all_walls_are_within_a_factor_of_two():
    for size, layers in v.LAYERS.items():
        floor = v.p.PINS["h_fin"] * lp.layer_heights(layers["n_fluid_z"], 25.0, symmetric=True)[0]
        assert 0.5 < floor / (lp.ALIGNED["wall"] / size) < 2


def test_the_wall_term_is_written_only_when_asked_for(tmp_path):
    cell = v.cell(3.847, False)
    mesh = lp.write_mesh(tmp_path / "m.msh", v.p.PINS, 1, "conjugate", layers={"n_fluid_z": 4, "n_base": 1, "plan": {}})
    lp.write_pin_case(tmp_path / "off", cell, mesh, "conjugate", 1)
    lp.write_pin_case(tmp_path / "on", cell, mesh, "conjugate", 1, wall_term=True)
    assert not (tmp_path / "off/constant/solid/fvOptions").exists()
    text = (tmp_path / "on/constant/solid/fvOptions").read_text()
    jump = float(re.search(r"\+= (\S+)\*wall\.Sf", text)[1])
    # (copper - water) times the rise of the water along the plate. 4.6 kW/m2 on a side that leans 14 degrees, as the review found
    assert jump == pytest.approx((380 - cell.k_fluid) * cell.coolant_rise_k / 0.075) and jump / math.sqrt(17) == pytest.approx(4595, rel=2e-3)
    assert text.count("{") == text.count("}") and "L3MON" not in text


def rows(values, y_plus=0.5, residual=1e-9, iterations=400):
    ok = {"max_final_residual_used": residual, "flat_last_10pct": {"r_th": 1e-6, "dp": 1e-6}, "energy_balance_error": 1e-6, "y_plus": {"cover": y_plus / 2, "fluid_to_solid": y_plus},
          "iterations": iterations, "solved_with": {"iterations": [300, 100]}}
    return {f"{s:g}": {"r_th_k_per_w": r, "dpdx_pa_per_m": r, "n_cells": 1e5 * s**3, **ok} for s, r in zip(v.SIZES, values)}


@pytest.mark.parametrize("values, kw, verdict", [
    ((1.02, 1.01, 1.0045), {}, "good enough"), ((1.0, 1.02, 1.04), {}, "not good enough"), ((1.0, 1.02, 1.01), {}, "not good enough"),
    ((1.02, 1.01, 1.0045), {"y_plus": 1.2}, "no answer"), ((1.02, 1.01, 1.0045), {"residual": 1e-5}, "no answer"),
    ((1.02, 1.01, 1.0045), {"iterations": 300}, "no answer")])
def test_rule(values, kw, verdict):
    assert v.judge(rows(values, **kw))["verdict"] == verdict


def test_no_cap_changes_only_the_water_and_nothing_else_is_touched(tmp_path, monkeypatch):
    """Investigation 030: the same case with and without the cap, written by the same code, without a solve."""
    monkeypatch.setattr(v, "RUNS", tmp_path)
    monkeypatch.setattr(v, "run", lambda case, cores: (_ for _ in ()).throw(InterruptedError))
    files = {}
    for model in ("laminar", "no_cap"):
        with pytest.raises(InterruptedError):
            v.solve(model, 0.962, 1)
        case = tmp_path / "aligned" / f"{model}_q0.962_1"
        files[model] = {str(f.relative_to(case)): f.read_text() for f in case.rglob("*") if f.is_file() and f.suffix not in (".msh", ".json")}
    changed = [k for k in files["laminar"] if files["laminar"][k] != files["no_cap"][k]]
    assert files["laminar"].keys() == files["no_cap"].keys() and changed == ["system/fluid/fvSchemes"]
    assert "limited" not in files["no_cap"]["system/fluid/fvSchemes"].split("laplacianSchemes")[1]
    assert v.inputs("laminar", 0.962, 1) == {k: x for k, x in v.inputs("no_cap", 0.962, 1).items() if k != "no_cap"}
