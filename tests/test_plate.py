"""tools.plate: heat from a small source spreading through the copper base into fins, with the coolant warming along its path.

The references are an exact series for spreading, an exact solution for coolant warming with conduction along the flow, and hand
calculations. None of them uses the code under test.
"""
import math

import numpy as np
import pytest
from scipy.linalg import expm

from tools.plate import interface_resistance, plate_resistance, solve_plate

COPPER = 390.0
W = L = 0.050
BASE = 2e-3
FILM = 5e4  # W/m2K on the base area, typical of 0.3 mm fins
NO_WARMING = 1e12  # W/K, a coolant stream so large that it stays at the inlet temperature
C15 = 100.0  # W/K, close to 1.5 L/min of PG25
CHIP = 0.0353


def series(x, y, width, length, base, k, film, sw, sl, terms=400):
    """Exact underside temperature rise per watt at (x, y) from the centre: centred rectangular source on a finite plate, adiabatic
    edges, uniform film to a uniform coolant. Separation of variables: cosines in the plane, cosh and sinh through the thickness."""
    m = np.arange(terms)
    lam, dlt = 2 * np.pi * m / length, 2 * np.pi * m / width  # even modes only: the source is centred
    q = 1 / (sw * sl)

    def coefficients(a, side, source):
        c = np.empty(terms)
        c[0] = source / side
        c[1:] = 2 * np.sin(a[1:] * source / 2) / (a[1:] * side / 2)
        return c

    beta = np.hypot(lam[:, None], dlt[None, :])
    beta[0, 0] = 1.0
    th = np.tanh(beta * base)
    z = (k * beta + film * th) / (k * beta * (k * beta * th + film))
    z[0, 0] = base / k + 1 / film
    cx, cy = coefficients(lam, length, sl), coefficients(dlt, width, sw)
    return q * (cx * np.cos(lam * x)) @ z @ (cy * np.cos(dlt * y))


@pytest.mark.parametrize("sw, sl", [(CHIP, CHIP), (0.026, 0.044)])
def test_spreading_matches_the_exact_series(sw, sl):
    r = plate_resistance(FILM, NO_WARMING, W, L, BASE, COPPER, sw, sl)
    pts = (np.arange(40) + 0.5) / 40 - 0.5
    mean = np.mean([series(x * sl, y * sw, W, L, BASE, COPPER, FILM, sw, sl, 200) for x in pts for y in pts])
    assert r.r_centre_k_per_w == pytest.approx(series(0, 0, W, L, BASE, COPPER, FILM, sw, sl), rel=5e-3)
    assert r.r_mean_k_per_w == pytest.approx(mean, rel=5e-3)


def thin_plate(film, capacity, width, path, base, k, lo, hi, points):
    """Exact mid-plane temperature at `points` along the path for unit heat, source over the full width between lo and hi.

    With no gradient across or through a thin plate, k t T'' = film (T - Tc) - q in the source and C Tc' = film w (T - Tc), with
    T' = 0 at both ends and Tc = 0 at the inlet. Linear with constant coefficients in each stretch, so matrix exponentials solve it."""
    def step(x, heated):
        q = heated / (width * (hi - lo))
        a = film / (k * base)
        b = film * width / capacity
        return expm(x * np.array([[0, 1, 0, 0], [a, 0, -a, -q / (k * base)], [b, 0, -b, 0], [0, 0, 0, 0]]))

    def at(x):
        m = step(min(x, lo), 0)
        if x > lo:
            m = step(min(x, hi) - lo, 1) @ m
        if x > hi:
            m = step(x - hi, 0) @ m
        return m

    end = at(path)
    start = np.array([-end[1, 3] / end[1, 0], 0, 0, 1])  # the inlet-end temperature that makes T' vanish at the outlet end
    return np.array([(at(x) @ start)[0] for x in points])


@pytest.mark.parametrize("flow_path", ["side", "split"])
def test_coolant_warming_with_conduction_along_the_flow_matches_the_exact_solution(flow_path):
    base, source = 0.5e-3, 0.025
    split = flow_path == "split"
    path, lo, hi = (L / 2, 0.0, source / 2) if split else (L, (L - source) / 2, (L + source) / 2)
    points = lo + (hi - lo) * (np.arange(400) + 0.5) / 400
    half = base / (2 * COPPER)  # the exact solution is for the mid-plane: half the copper lies below it, half between it and the film
    film = 1 / (1 / FILM + half)
    # split flow: half the heat into half the flow over half the length
    exact = thin_plate(film, C15 / 2 if split else C15, W, path, base, COPPER, lo, hi, points) * (0.5 if split else 1)
    through = half / (W * source)
    r = plate_resistance(FILM, C15, W, L, base, COPPER, W, source, flow_path)
    assert r.r_mean_k_per_w == pytest.approx(exact.mean() + through, rel=0.01)
    assert r.r_max_k_per_w == pytest.approx(exact.max() + through, rel=0.01)


def test_even_heating_by_hand():
    """Heat over the whole of a plate too thin to spread it: every point keeps its own heat. Mean = 1/(film A) + base/(k A) + 1/(2 C)
    on both paths, and the outlet is 1/(2 C) hotter. The centre sits at the mean side to side, and with split flow at the inlet
    temperature plus the wall drop, raised by slope x sqrt(k base / film) where conduction rounds off the V in the profile."""
    width, base, c = 0.005, 2e-5, C15 / 10
    area = width * L
    wall = 1 / (FILM * area) + base / (COPPER * area)
    half_rise = 1 / (2 * c)
    side, split = (plate_resistance(FILM, c, width, L, base, COPPER, width, L, p, cell_m=0.25e-3) for p in ("side", "split"))
    rounding = 2 * half_rise / (L / 2) * math.sqrt(COPPER * base / FILM)
    for r in (side, split):
        assert r.r_mean_k_per_w == pytest.approx(wall + half_rise, rel=1e-3)
        assert r.r_max_k_per_w == pytest.approx(wall + 2 * half_rise - rounding, rel=0.01)
    assert side.r_centre_k_per_w == pytest.approx(wall + half_rise, rel=1e-3)
    assert split.r_centre_k_per_w == pytest.approx(wall + rounding, rel=0.01)


@pytest.mark.parametrize("flow_path", ["side", "split"])
def test_all_heat_leaves_with_the_coolant(flow_path):
    assert abs(plate_resistance(FILM, C15, W, L, BASE, COPPER, CHIP, CHIP, flow_path).heat_balance_error) < 1e-9


@pytest.mark.parametrize("flow_path", ["side", "split"])
def test_half_the_cell_size_changes_nothing_that_matters(flow_path):
    a, b = (plate_resistance(FILM, C15, W, L, BASE, COPPER, CHIP, CHIP, flow_path, cell_m=c) for c in (1.25e-3, 0.625e-3))
    for name in ("r_centre_k_per_w", "r_mean_k_per_w", "r_max_k_per_w"):
        assert getattr(a, name) == pytest.approx(getattr(b, name), rel=0.01)


def test_field_covers_the_plate_and_agrees_with_the_summary():
    x, y, r = solve_plate(FILM, C15, W, L, BASE, COPPER, CHIP, CHIP, "side")
    assert r.shape == (x.size, y.size)
    assert x[0] == pytest.approx(-x[-1]) and y[0] == pytest.approx(-y[-1])
    assert r[-1].mean() > r[0].mean()  # coolant enters at negative x
    s = plate_resistance(FILM, C15, W, L, BASE, COPPER, CHIP, CHIP, "side")
    assert r.max() == pytest.approx(s.r_max_k_per_w)
    x, y, r = solve_plate(FILM, C15, W, L, BASE, COPPER, CHIP, CHIP, "split")
    assert r == pytest.approx(r[::-1]) and x[0] == pytest.approx(-L / 2, abs=1e-3)


def test_interface_by_hand():
    # 0.08 K cm2/W over 5 x 5 cm is 3.2 mK/W
    assert interface_resistance(0.08, 0.05, 0.05) == pytest.approx(3.2e-3)


@pytest.mark.parametrize("change", [{"source_width_m": 0.051}, {"source_length_m": 0.0}, {"film_w_m2k": math.nan},
                                    {"capacity_w_k": -1.0}, {"base_m": 0.0}, {"flow_path": "diagonal"}, {"cell_m": 0.0}])
def test_impossible_inputs_are_refused(change):
    args = dict(film_w_m2k=FILM, capacity_w_k=C15, width_m=W, length_m=L, base_m=BASE, solid_k=COPPER, source_width_m=CHIP,
                source_length_m=CHIP, flow_path="side", cell_m=1.25e-3)
    with pytest.raises(ValueError):
        plate_resistance(**{**args, **change})
