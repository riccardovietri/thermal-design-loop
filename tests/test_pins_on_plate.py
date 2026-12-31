"""Diamond pins on the 1 kW plate: the conversion from a solved cell, and the straight fins they are set beside. The pin solve itself is not repeated here."""
import json

import pytest

from level3 import pins_on_plate as pp


def fake_solve(rows):
    return [{**r, "h_eff_w_m2k": r["h_eff_1d"], "dp_pa": r["dp_side_1d"]} for r in rows]


SOLVED = {"r_th_k_per_w": 0.0184, "dpdx_pa_per_m": 20_000.0}


def test_the_pins_become_a_row_of_the_plate_study():
    cfg, fluid = pp.problem()
    row = pp.pin_row(SOLVED, cfg, fluid)
    assert row["dp_pa"] == pytest.approx(1000)  # 20 kPa/m over 50 mm
    # by hand: base 0.002/(390 x 0.0025) = 2.051 mK/W; coolant 1/(2 x rho cp Q); what is left is the fins, over 25 cm2
    left = 0.0184 - 0.002051 - 1 / (2 * fluid.rho * fluid.cp * 1.5 / 60e3)
    assert row["h_eff_w_m2k"] == pytest.approx(1 / (left * 0.0025), rel=1e-3)


def test_straight_fins_stay_inside_the_pins_pressure_drop_and_slot():
    cfg, fluid = pp.problem()
    out = pp.compare(SOLVED, cfg, fluid, fake_solve)
    assert out["any"]["fin_dp_pa"] <= 1000 and out["same_slot"]["fin_dp_pa"] <= 1000
    assert out["same_slot"]["fins"]["gap_m"] >= 0.0005 - 1e-12 and out["same_slot"]["fins"]["fin_m"] >= 0.0005 - 1e-12
    assert out["any"]["fins"]["h_eff_w_m2k"] > out["same_slot"]["fins"]["h_eff_w_m2k"]
    assert set(out["pins"]["cases"]) == {"even", "chip"}


GOOD = {**SOLVED, "max_final_residual_used": 1e-9, "flat_last_10pct": {"r_th": 1e-6, "dp": 1e-6}, "energy_balance_error": 1e-6}


def test_pins_that_did_not_settle_never_reach_the_plate():
    pp.check(GOOD)
    for bad in ({"max_final_residual_used": 2e-8}, {"flat_last_10pct": {"r_th": 2e-3, "dp": 0.0}}, {"energy_balance_error": 0.02}, {"r_th_k_per_w": float("nan")}):
        with pytest.raises(RuntimeError, match="settle"):
            pp.check({**GOOD, **bad})


def test_the_run_itself_applies_the_gates(monkeypatch):
    monkeypatch.setattr(pp, "prepare", lambda *a, **k: None)
    monkeypatch.setattr(pp, "run", lambda case: {**dict.fromkeys(pp.KEEP), **GOOD, "energy_balance_error": 0.02})
    with pytest.raises(RuntimeError, match="settle"):
        pp.solve_pins(*pp.problem())


def test_the_run_needs_the_pins_to_have_passed_against_the_measurement(monkeypatch):
    monkeypatch.setattr(pp, "solve_pins", lambda *a: pytest.fail("a solve was started"))  # the committed results fail on the finer mesh
    monkeypatch.setattr(pp, "solve_pins", lambda *a: pytest.fail("solved although the rule of piece 10 was not met"))
    with pytest.raises(SystemExit, match="fail"):
        pp.solve()


def test_the_committed_result_is_a_tie_with_thin_fins_and_a_lead_over_equal_gaps():
    data = json.loads(pp.OUT.read_text())
    pp.check(data["solved"])
    cfg, _ = pp.problem()
    assert data["problem"] == json.loads(json.dumps(pp.asdict(cfg.problem))) and data["pins_mm"] == pp.PINS
    for case in ("even", "chip"):
        r = {k: d["cases"][case]["centre"] for k, d in data["plates"].items()}
        assert abs(r["pins"] / r["any"] - 1) < 0.10  # too close to rank
        assert r["pins"] / r["same_slot"] - 1 < -0.10
    dp = {k: d["fin_dp_pa"] for k, d in data["plates"].items()}
    assert max(dp["any"], dp["same_slot"]) <= dp["pins"] < 1.05 * min(dp["any"], dp["same_slot"])
