"""The check of the start of the transient pins (investigation 029). No solver here."""
import pytest

from validation import pin_start_check as v

BLOCK = """Region: fluid Courant Number mean: 0.1 max: {co}
deltaT = {dt}
Time = {t}

Solving for fluid region fluid
L3MON bulkT 312 flow 1e-6 sink 1.6 maxUy {uy}
Min/max T:311 {water}

Solving for solid region solid
Min/max T:314 {copper}
"""


def log(*water):
    return "".join(BLOCK.format(co=0.5, dt=0.1, t=(i + 1) / len(water), uy=0.2, water=w, copper=318) for i, w in enumerate(water))


@pytest.mark.parametrize("water, calm", [((317, 330, 319, 317.5, 317.2, 317.1), True), ((317, 317, 317, 317, 319, 317), False)])
def test_hot_water_may_die_out_but_not_stay(water, calm):
    assert v.judge(v.steps(log(*water)), 1)["calm"] is calm


def test_a_crash_is_not_calm():
    assert v.judge(v.steps(log(317, 317, 317)), 2)["calm"] is False and v.judge([], 1)["calm"] is False


def test_the_first_start_that_is_calm_at_both_flows_is_taken():
    def saved(**calm):
        return {f"{s}, {f:g}": {"calm": c} for s, pair in zip(v.STARTS, calm.values()) for f, c in zip(v.FLOWS, pair)}
    assert v.choice(saved(a=(False, False), b=(True, False), c=(True, True))) == "no push"
    assert v.choice(saved(a=(False, False), b=(True, True), c=(True, True))) == "small first step"
    assert v.choice(saved(a=(False, False), b=(False, True), c=(True, False))) == "none"
    assert v.choice({}) == "not all tests are in"
