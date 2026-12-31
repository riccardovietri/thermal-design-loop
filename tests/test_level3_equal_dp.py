"""Straight fins in 3D at each pin design's ΔP (docs/notes/history/work-plan.md piece 9): search, selection rule, comparison, saved results."""
import json
import shutil
from pathlib import Path

import pytest

from level3 import equal_dp as eq
from level3.pins_study import setup
from tools.screen_1d import analyze_1d
from tools.types import Design

RESULTS = eq.OUT / "results.json"


def um(d):
    return tuple(round(v * 1e6) for v in (d.w_ch_m, d.t_fin_m, d.h_fin_m))


@pytest.fixture(scope="module")
def found():
    _, req, fluid = setup()
    return req, fluid, eq.candidates(req, fluid, 1800.0, range(2800, 4001, 100))


def test_candidates_respect_the_limits_and_the_pressure_drop(found):
    req, fluid, cands = found
    assert cands
    for d in cands:
        w, t, h = um(d)
        assert min(w, t) >= 150 and h <= 4000 and h <= 10 * min(w, t)
        assert analyze_1d(d, req, fluid).dp_pa <= 1800.0


def test_fins_fill_the_footprint(found):
    """One more micrometre of fin would cost a channel: no width is wasted, so straight fins are not handicapped."""
    for d in found[2]:
        w, t, _ = um(d)
        n = 60000 // (w + t)
        assert 60000 // (w + t + 1) < n


def test_a_tighter_aspect_limit_is_respected(found):
    req, fluid, _ = found
    for d in eq.candidates(req, fluid, 1800.0, range(3300, 3501, 100), max_aspect=9.5):
        w, t, h = um(d)
        assert h <= 9.5 * min(w, t)


def test_search_is_at_least_as_good_as_a_plain_grid(found):
    req, fluid, cands = found
    grid = [Design(w * 1e-6, t * 1e-6, h * 1e-6, 1.5) for h in range(2800, 4001, 100)
            for w in range(h // 10, h // 10 + 100, 6) for t in range(h // 10, h // 10 + 100, 6)]
    best = min(r.r_th_k_per_w for r in (analyze_1d(d, req, fluid) for d in grid) if r.dp_pa <= 1800.0)
    assert min(analyze_1d(d, req, fluid).r_th_k_per_w for d in cands) <= best


def test_pick_is_lowest_resistance_within_the_pressure_drop():
    rows = [{"id": "a", "dp_pa": 1500.0, "r_th_k_per_w": 0.0140}, {"id": "b", "dp_pa": 1499.0, "r_th_k_per_w": 0.0142},
            {"id": "c", "dp_pa": 1501.0, "r_th_k_per_w": 0.0130}]
    assert eq.pick(rows, 1500.0)["id"] == "a"  # c is better but over the limit; exactly at the limit counts
    with pytest.raises(ValueError, match="1400"):
        eq.pick(rows, 1400.0)


def test_comparison_by_hand():
    c = eq.compare({"r_th_k_per_w": 0.0147, "dp_pa": 1500.0}, {"r_th_k_per_w": 0.0140, "dp_pa": 1485.0})
    assert c["pins_vs_straight_pct"] == pytest.approx(5.0)  # 14.7 / 14.0
    assert c["straight_dp_vs_pins_pct"] == pytest.approx(-1.0)


@pytest.mark.skipif(not RESULTS.exists(), reason="no committed equal-ΔP results")
def test_committed_results_pass_their_gates_and_match_their_sources():
    data = json.loads(RESULTS.read_text())
    pins = {e["design_id"]: e["level3"] for e in json.loads(Path("examples/output/level3_pins_vs_straight/results.json").read_text())["pins"]}
    assert {c["pin_id"] for c in data["comparisons"]} == set(pins)
    for c in data["comparisons"]:
        for k in ("r_th_k_per_w", "dp_pa"):
            assert c["pin"][k] == pytest.approx(pins[c["pin_id"]][k], rel=1e-12)
        s = data["straight"][c["straight_id"]]
        assert all(g["pass"] for g in eq.gates({int(k): v for k, v in s["levels"].items()}, s["level1_cfd"]).values())
        assert s["levels"]["1"]["dp_pa"] <= c["pin"]["dp_pa"]
        assert c["result"] == pytest.approx(eq.compare(c["pin"], s["levels"]["1"]))


@pytest.fixture
def saved(tmp_path, monkeypatch):
    """The committed runs in a temporary run folder, with an empty output folder that holds only the selection."""
    runs, out = tmp_path / "runs", tmp_path / "out"
    out.mkdir()
    shutil.copy(eq.OUT / eq.SELECTION, out)
    for sid, e in json.loads(RESULTS.read_text())["straight"].items():
        for lv, r in e["levels"].items():
            d = runs / sid / f"level{lv}"
            d.mkdir(parents=True)
            (d / "results.json").write_text(json.dumps(r))
    monkeypatch.setattr(eq, "OUT", out)
    monkeypatch.setattr(eq, "RUNS", runs)
    return runs, out


def written(out):
    return {p.name for p in out.iterdir()} - {eq.SELECTION}


def test_complete_passing_runs_write_the_ranking(saved):
    assert eq.main([]) == 0
    assert written(saved[1]) == {"results.json", "summary.md", "equal_dp.png"}


def test_no_ranking_without_the_fine_mesh(saved, capsys):
    runs, out = saved
    sid = sorted(p.name for p in runs.iterdir())[0]
    shutil.rmtree(runs / sid / "level2")  # what --run --levels 0 1 leaves: a production result with no mesh gate
    assert eq.main([]) == 1
    assert written(out) == set()
    assert sid in capsys.readouterr().err


def test_no_ranking_when_a_design_has_no_run(saved, capsys):
    runs, out = saved
    sid = sorted(p.name for p in runs.iterdir())[0]
    shutil.rmtree(runs / sid)
    assert eq.main([]) == 1
    assert written(out) == set()
    assert sid in capsys.readouterr().err


def test_no_ranking_when_a_gate_fails(saved, capsys):
    runs, out = saved
    sid = sorted(p.name for p in runs.iterdir())[0]
    f = runs / sid / "level2" / "results.json"
    r = json.loads(f.read_text())
    f.write_text(json.dumps({**r, "r_th_k_per_w": 1.2 * r["r_th_k_per_w"]}))  # 20% apart is far outside any mesh gate
    assert eq.main([]) == 1
    assert written(out) == set()
    assert sid in capsys.readouterr().err
