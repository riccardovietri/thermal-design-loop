"""tools.plate: heat from a small source spreading through the copper base into fins, with the coolant warming along its path.

The references are an exact series for spreading, an exact solution for coolant warming with conduction along the flow, and hand
calculations. None of them uses the code under test.
"""
import math

import numpy as np
import pytest
from scipy.linalg import expm

from tools.plate import (PlateProblem, best_within, effective_h, interface_resistance, one_stream, plate_resistance,
                         solve_plate)
from tools.screen_1d import analyze_1d
from tools.types import Design, Fluid, Requirements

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


@pytest.mark.parametrize("change", [{"source_width_m": 0.051}, {"source_length_m": 0.0}, {"h_eff_w_m2k": math.nan},
                                    {"capacity_w_k": -1.0}, {"base_m": 0.0}, {"flow_path": "diagonal"}, {"cell_m": 0.0}])
def test_impossible_inputs_are_refused(change):
    args = dict(h_eff_w_m2k=FILM, capacity_w_k=C15, width_m=W, length_m=L, base_m=BASE, solid_k=COPPER, source_width_m=CHIP,
                source_length_m=CHIP, flow_path="side", cell_m=1.25e-3)
    with pytest.raises(ValueError):
        plate_resistance(**{**args, **change})


# ---------------------------------------------------------------- from the fins to the plate
def test_effective_h_by_hand():
    """1 kW-class plate, 60 x 60 mm, 2 mm copper, 100 W/K of coolant: 14.0 mK/W in total leaves 14.0 - 1.4245 - 5.0 = 7.5755 mK/W
    for the fins, which is 1 / (0.0075755 x 0.0036) = 36,668 W/m2K."""
    assert effective_h(14.0e-3, 0.0036, 2e-3, 390.0, 100.0) == pytest.approx(36668, rel=1e-4)
    with pytest.raises(ValueError):  # nothing left for the fins
        effective_h(6.0e-3, 0.0036, 2e-3, 390.0, 100.0)


def test_one_stream_of_a_split_plate_is_half_a_plate():
    problem = PlateProblem(heat_load_w=1000.0, width_m=0.05, length_m=0.05, base_m=2e-3, solid_k=390.0, coolant="PG25", inlet_temp_c=40.0,
                           flow_lpm=1.5, fin_dp_pa=5e3, other_dp_pa=10e3, interface_k_cm2_w=0.08)
    side, q_side = one_stream(problem, "side")
    split, q_split = one_stream(problem, "split")
    assert (side.heat_load_w, side.footprint_width_m, side.flow_length_m, q_side) == (1000.0, 0.05, 0.05, 1.5)
    assert (split.heat_load_w, split.footprint_width_m, split.flow_length_m, q_split) == (500.0, 0.05, 0.025, 0.75)
    # same fins: a quarter of the pressure drop (half the speed over half the length) and the same film
    fluid = Fluid("test", 40.0, 1000.0, 4000.0, 0.5, 1.0e-3)
    a = analyze_1d(Design(0.2e-3, 0.2e-3, 4e-3, q_side), side, fluid)
    b = analyze_1d(Design(0.2e-3, 0.2e-3, 4e-3, q_split), split, fluid)
    assert b.dp_pa == pytest.approx(a.dp_pa / 4)
    films = [effective_h(r.r_th_k_per_w, 0.05 * q.flow_length_m, 2e-3, 390.0, 1000 * 4000 * f / 6e4)
             for r, q, f in ((a, side, q_side), (b, split, q_split))]
    assert films[0] == pytest.approx(films[1])


def test_h_eff_and_pressure_do_not_change_with_the_size_of_a_square_plate():
    """Why the earlier 60 x 60 mm results carry over: at one total flow, speed rises as the plate narrows and the path shortens."""
    fluid = Fluid("test", 40.0, 1000.0, 4000.0, 0.5, 1.0e-3)
    d = Design(0.25e-3, 0.25e-3, 3e-3, 1.5)
    out = []
    for side in (0.05, 0.06):  # 100 and 120 channels fill both plates exactly
        r = analyze_1d(d, Requirements(1000.0, side, side, 2e-3, 390.0, 40.0, 5e3, "PG25"), fluid)
        out.append((r.dp_pa, effective_h(r.r_th_k_per_w, side * side, 2e-3, 390.0, 100.0)))
    assert out[0] == pytest.approx(out[1])


@pytest.mark.parametrize("flow_path", ["side", "split"])
def test_better_fins_are_better_under_every_heat_source(flow_path):
    """The reason the fins can be chosen without settling the heat source, the interface or the base thickness."""
    for sw, sl in ((W, L), (CHIP, CHIP), (0.026, 0.044)):
        for base in (1e-3, 3e-3):
            r = [plate_resistance(u, C15, W, L, base, COPPER, sw, sl, flow_path, cell_m=2.5e-3) for u in (3e4, 6e4, 1.2e5)]
            for name in ("r_centre_k_per_w", "r_mean_k_per_w", "r_max_k_per_w"):
                v = [getattr(x, name) for x in r]
                assert v[0] > v[1] > v[2]


ROWS = [{"id": "a", "dp_pa": 1000.0, "h_eff_w_m2k": 3e4}, {"id": "b", "dp_pa": 4900.0, "h_eff_w_m2k": 9e4},
        {"id": "c", "dp_pa": 5000.0, "h_eff_w_m2k": 8e4}, {"id": "d", "dp_pa": 5001.0, "h_eff_w_m2k": 2e5}]


def test_the_pick_is_the_best_h_eff_inside_the_pressure_limit():
    assert best_within(ROWS, 5000.0)["id"] == "b"
    assert best_within(ROWS, 5001.0)["id"] == "d"  # the limit itself is allowed
    assert best_within(ROWS, 1000.0)["id"] == "a"
    with pytest.raises(ValueError):
        best_within(ROWS, 999.0)


def test_better_fins_without_more_pressure_never_lose():
    """Adding a design to the list can only improve the pick, unlike the earlier marginal-return walk (issue #22)."""
    more = ROWS + [{"id": "e", "dp_pa": 2000.0, "h_eff_w_m2k": 5e4}]
    assert best_within(more, 5000.0)["id"] == "b"
    assert best_within(more, 3000.0)["id"] == "e"


# ---------------------------------------------------------------- spatially varying h_eff(x) and layers
def test_constant_callable_h_eff_matches_scalar():
    for path in ("side", "split"):
        a = plate_resistance(FILM, C15, W, L, BASE, COPPER, CHIP, CHIP, path)
        b = plate_resistance(lambda lo, hi: FILM, C15, W, L, BASE, COPPER, CHIP, CHIP, path)
        assert b.r_centre_k_per_w == pytest.approx(a.r_centre_k_per_w, rel=1e-12)
        assert b.r_mean_k_per_w == pytest.approx(a.r_mean_k_per_w, rel=1e-12)
        assert b.r_max_k_per_w == pytest.approx(a.r_max_k_per_w, rel=1e-12)
        assert abs(b.heat_balance_error) < 1e-9


def test_piecewise_h_eff_split_flow_matches_exact_ode():
    """Split-flow thin plate with double the film over the first half of the heated stretch (0 < x < source/4),
    compared against an exact matrix-exponential solution on the three constant-coefficient stretches."""
    base, source = 0.5e-3, 0.025
    path, split_x, hi = L / 2, source / 4, source / 2
    half = base / (2 * COPPER)
    u1, u2 = 1 / (1 / (2 * FILM) + half), 1 / (1 / FILM + half)
    cap = C15 / 2

    def step(dx, u, heated):
        q = heated / (W * hi)
        a, b = u / (COPPER * base), u * W / cap
        return expm(dx * np.array([[0, 1, 0, 0], [a, 0, -a, -q / (COPPER * base)], [b, 0, -b, 0], [0, 0, 0, 0]]))

    def at(x):
        m = step(min(x, split_x), u1, 1)
        if x > split_x:
            m = step(min(x, hi) - split_x, u2, 1) @ m
        if x > hi:
            m = step(x - hi, u2, 0) @ m
        return m

    end = at(path)
    start = np.array([-end[1, 3] / end[1, 0], 0, 0, 1])  # T'(0) = 0, Tc(0) = 0, T'(path) = 0
    pts = hi * (np.arange(400) + 0.5) / 400
    exact = np.array([(at(x) @ start)[0] for x in pts]) * 0.5
    through = half / (W * source)

    def h_piecewise(lo, hi_x):
        w1 = max(0.0, min(hi_x, split_x) - lo)
        w2 = max(0.0, hi_x - max(lo, split_x))
        return (2 * FILM * w1 + FILM * w2) / (hi_x - lo)

    r = plate_resistance(h_piecewise, C15, W, L, base, COPPER, W, source, "split", cell_m=0.5e-3, layers=8)
    assert r.r_centre_k_per_w == pytest.approx(start[0] * 0.5 + through, rel=0.01)
    assert r.r_mean_k_per_w == pytest.approx(exact.mean() + through, rel=0.01)
    assert r.r_max_k_per_w == pytest.approx(exact.max() + through, rel=0.01)
    assert abs(r.heat_balance_error) < 1e-9
    # higher h near x = 0 must strictly lower the centre temperature relative to uniform FILM
    r_uniform = plate_resistance(FILM, C15, W, L, base, COPPER, W, source, "split", cell_m=0.5e-3, layers=8)
    assert r.r_centre_k_per_w < r_uniform.r_centre_k_per_w


def test_singular_entrance_h_eff_matches_independent_ode():
    """h(x) = FILM * (1 + c / sqrt(x)), with the same integrable x^(-1/2) entrance behaviour as developing flow,
    compared against an independent scipy.integrate.solve_ivp linear superposition on [0, hi] and [hi, path]."""
    from scipy.integrate import solve_ivp

    base, source = 0.5e-3, 0.025
    path, hi, cap = L / 2, source / 2, C15 / 2
    c_ent = 0.02  # m^(1/2); doubles h at x = 0.4 mm
    half = base / (2 * COPPER)

    def u_local(x):
        if x <= 0.0:
            return 1.0 / half
        h_val = FILM * (1.0 + c_ent / math.sqrt(x))
        return 1.0 / (1.0 / h_val + half)

    def integrate(y0, heated):
        def rhs(x, y, q):
            u = u_local(x)
            return [y[1], (u * (y[0] - y[2]) - q) / (COPPER * base), u * W * (y[0] - y[2]) / cap]

        q1 = (1.0 / (W * hi)) if heated else 0.0
        s1 = solve_ivp(rhs, (0.0, hi), y0, args=(q1,), rtol=1e-9, atol=1e-12, dense_output=True)
        s2 = solve_ivp(rhs, (hi, path), s1.y[:, -1], args=(0.0,), rtol=1e-9, atol=1e-12)
        assert s1.success and s2.success
        return s1, s2.y[:, -1]

    # T'(0) = 0, Tc(0) = 0; choose T(0) = alpha so T'(path) = 0
    s_hom, end_hom = integrate([1.0, 0.0, 0.0], False)
    s_par, end_par = integrate([0.0, 0.0, 0.0], True)
    alpha = -end_par[1] / end_hom[1]
    through = half / (W * source)
    exact_centre = alpha * 0.5 + through
    pts = hi * (np.arange(400) + 0.5) / 400
    exact_mean = float(np.mean(alpha * s_hom.sol(pts)[0] + s_par.sol(pts)[0])) * 0.5 + through

    def h_cell_mean(lo, hi_x):
        return FILM * (1.0 + 2.0 * c_ent * (math.sqrt(hi_x) - math.sqrt(lo)) / (hi_x - lo))

    r = plate_resistance(h_cell_mean, C15, W, L, base, COPPER, W, source, "split", cell_m=0.3125e-3, layers=8)
    assert r.r_centre_k_per_w == pytest.approx(exact_centre, rel=0.01)
    assert r.r_mean_k_per_w == pytest.approx(exact_mean, rel=0.01)
    assert abs(r.heat_balance_error) < 1e-9


@pytest.mark.parametrize("bad_h", [lambda lo, hi: 0.0, lambda lo, hi: -100.0, lambda lo, hi: math.nan, lambda lo, hi: math.inf])
def test_bad_callable_h_eff_and_layers_are_refused(bad_h):
    with pytest.raises(ValueError):
        plate_resistance(bad_h, C15, W, L, BASE, COPPER, CHIP, CHIP, "split")
    for bad_layers in (0, -2, True, 1.5):
        with pytest.raises(ValueError):
            plate_resistance(FILM, C15, W, L, BASE, COPPER, CHIP, CHIP, "split", layers=bad_layers)
