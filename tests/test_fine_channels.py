"""Rule of investigation 007 and the state of the saved comparison."""
import json

import pytest

from validation import fine_channels as v


def measured(factor, apart=1.0):
    pts = [[re, 5 + re / 500] for re in range(500, 2600, 100)]
    return {"channels": [{"vector": [[r, n * factor] for r, n in pts], "image": [[r, n * factor * apart] for r, n in pts]}]}


CURVE = {"35": [[re, 5 + re / 500] for re in range(200, 2600, 100)]}


@pytest.mark.parametrize("factor, apart, verdict", [(1.0, 1.0, "pass"), (1.08, 1.0, "pass"), (1.12, 1.0, "fail"), (1.0, 1.06, "no verdict")])
def test_rule(factor, apart, verdict):
    assert v.judge(measured(factor, apart), CURVE)["verdict"] == verdict


def test_the_saved_prediction_is_what_the_formula_gives():
    saved = json.loads(v.OUT.read_text())["nusselt_by_mean_water_c"]
    assert all(v.nusselt(re, mean_water_c=float(t)) == pytest.approx(nu, abs=1e-3) for t, c in saved.items() for re, nu in c)


def test_the_result():
    r = v.judge(json.loads(v.MEASURED.read_text()), json.loads(v.OUT.read_text())["nusselt_by_mean_water_c"])
    assert r["verdict"] == "fail" and r["readings_apart"] < 0.001
    assert r["at_c"]["35"]["mean"] == pytest.approx(-0.164, abs=1e-3) and r["at_c"]["35"]["points"] == 23
