"""run_plate: the representative 1 kW plate (SPEC Amendment 5). Requirements in; fins, temperatures, sensitivities and report out.

    uv run python run_plate.py examples/plate_1kw.yaml --out examples/output/plate_1kw

1. Fins. The 1D screen ranks every gap, fin thickness and height the limits allow, and the Level 1 CFD solves them best first until no
   unsolved design can win. The pick is the lowest resistance that fits the pressure limit; there is no other rule.
2. Plate. `tools.plate` puts those fins under each heat source, side to side and with split flow. One solve per fin geometry serves
   every case, because in developed laminar flow h_eff depends on nothing else and its pressure drop scales with
   speed and length.
"""
import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, replace
from pathlib import Path

import yaml

from tools.check_confidence import LIMITS, mesh_independence, run_failures
from tools.fluids import fluid_props
from tools.mesh import mesh
from tools.plate import CELL_M, PlateProblem, effective_h, interface_resistance, one_stream, plate_resistance
from tools.run_cfd import run_cfd
from tools.screen_1d import analyze_1d
from tools.types import Design, Fluid, check_unique_ids

EARLIER = Path("examples/output/gpu_coldplate/results.json")  # the 60 x 60 mm study this one replaces
DP_SLACK = 1.01  # the 1D and CFD pressure drops differ by far less; the CFD value decides
H_MARGIN = 0.10  # how far the CFD h_eff may exceed the 1D h_eff; largest found 8.5%, short wide fins (ASSUMPTIONS N14)


@dataclass(frozen=True)
class Config:
    name: str
    problem: PlateProblem
    sources: dict  # name -> (across, along) in m
    targets: dict  # must, want in K/W; allowance
    limits: dict  # fins, in m
    shown_at: dict


def load(path) -> Config:
    c = yaml.safe_load(Path(path).read_text())
    p, t, f = c["problem"], c["targets"], c["fins"]
    problem = PlateProblem(float(p["heat_load_w"]), p["width_mm"] / 1e3, p["length_mm"] / 1e3, p["base_mm"] / 1e3, p["solid_k_w_mk"],
                           p["coolant"], p["inlet_temp_c"], p["flow_lpm"], p["fin_dp_kpa"] * 1e3, p["other_dp_kpa"] * 1e3,
                           p["interface_k_cm2_w"])
    return Config(c["name"], problem, {k: (v[0] / 1e3, v[1] / 1e3) for k, v in c["sources_mm"].items()},
                  {"must": t["must_mk_w"] / 1e3, "want": t["want_mk_w"] / 1e3, "allowance": t["plate_allowance"]},
                  {k.replace("_mm", "_m"): v / 1e3 if k.endswith("_mm") else v for k, v in f.items()}, c["shown_at"])


def capacity(problem: PlateProblem, fluid: Fluid) -> float:
    return fluid.rho * fluid.cp * problem.flow_lpm / 60e3


def _h_eff(r_th: float, design: Design, problem: PlateProblem, fluid: Fluid) -> float:
    area = design.n_channels(problem.width_m) * (design.w_ch_m + design.t_fin_m) * problem.length_m
    return effective_h(r_th, area, problem.base_m, problem.solid_k, capacity(problem, fluid))


def fins(problem: PlateProblem, limits: dict, fluid: Fluid) -> list[dict]:
    """Every fin geometry the limits allow, with its 1D h_eff and its side-to-side pressure drop at the rated flow."""
    req, flow = one_stream(problem, "side")
    um = lambda lo, hi, step: range(round(lo * 1e6), round(hi * 1e6) + 1, round(step * 1e6))
    least, step = limits["min_feature_m"], limits["height_step_m"]
    out = []
    for gap in um(least, limits["max_gap_m"], limits["gap_step_m"]):
        for fin in um(least, limits["max_fin_m"], limits["fin_step_m"]):
            tallest = min(limits["max_height_m"] * 1e6, limits["max_aspect"] * min(gap, fin))
            for height in um(step, tallest / 1e6, step):
                if height > tallest:
                    continue
                d = Design(gap / 1e6, fin / 1e6, height / 1e6, flow)
                r = analyze_1d(d, req, fluid)
                out.append({"design_id": d.design_id, "gap_m": d.w_ch_m, "fin_m": d.t_fin_m, "height_m": d.h_fin_m,
                            "h_eff_1d": _h_eff(r.r_th_k_per_w, d, problem, fluid), "dp_side_1d": r.dp_pa})
    return out


def fin_dp(dp_side_pa: float, flow_path: str, problem: PlateProblem, rated_lpm: float | None = None) -> float:
    """Fin pressure drop from the side-to-side value at the rated flow. Split flow: half the speed over half the length."""
    return dp_side_pa * problem.flow_lpm / (rated_lpm or problem.flow_lpm) / (4 if flow_path == "split" else 1)


def search(rows: list[dict], dp_limit_pa: float, solve, batch: int = 16) -> dict:
    """Highest CFD h_eff with a side-to-side pressure drop inside the limit, without solving every design. The 1D value never
    reads more than H_MARGIN low, so once a design's 1D value plus that margin is below the best CFD value found, neither it nor any
    later one can win. Raises if a solved design breaks that premise."""
    fit = sorted((r for r in rows if r["dp_side_1d"] <= DP_SLACK * dp_limit_pa), key=lambda r: -r["h_eff_1d"])
    best = None
    while fit and (best is None or fit[0]["h_eff_1d"] * (1 + H_MARGIN) > best["h_eff_w_m2k"]):
        now, fit = fit[:batch], fit[batch:]
        for asked, s in zip(now, solve(now)):
            if s["h_eff_w_m2k"] > asked["h_eff_1d"] * (1 + H_MARGIN):
                raise ValueError(f"{asked['design_id']}: the 1D h_eff reads low ({asked['h_eff_1d']:.0f} against {s['h_eff_w_m2k']:.0f} "
                                 f"W/m2K from CFD, margin {H_MARGIN:.0%}), so the search cannot rule designs out")
            if s["dp_pa"] <= dp_limit_pa and (best is None or s["h_eff_w_m2k"] > best["h_eff_w_m2k"]):
                best = s
    if best is None:
        raise ValueError(f"no design has a side-to-side fin pressure drop at or below {dp_limit_pa:g} Pa")
    return best


def judged(plate_k_per_w: float, interface_k_per_w: float, allowance: float) -> float:
    """What is compared with the targets: the plate marked up for what the model leaves out, plus the interface as measured."""
    return plate_k_per_w / allowance + interface_k_per_w


def case(cfg: Config, fluid: Fluid, source: tuple[float, float], flow_path: str, h_eff_w_m2k: float) -> dict:
    """One set of fins under one heat source: plate alone, interface, and both together (K/W)."""
    p = cfg.problem
    r = plate_resistance(h_eff_w_m2k, capacity(p, fluid), p.width_m, p.length_m, p.base_m, p.solid_k, *source, flow_path)
    i = interface_resistance(p.interface_k_cm2_w, *source)
    return {"plate_centre": r.r_centre_k_per_w, "plate_mean": r.r_mean_k_per_w, "plate_hottest": r.r_max_k_per_w, "interface": i,
            "centre": r.r_centre_k_per_w + i, "hottest": r.r_max_k_per_w + i,
            "judged": judged(r.r_centre_k_per_w, i, cfg.targets["allowance"]), "heat_balance_error": r.heat_balance_error}


def plate_changes(cfg: Config, fluid: Fluid, h_eff_w_m2k: float) -> list[dict]:
    """The centre reading with one assumption changed at a time from the design case (even heating, side to side), same fins."""
    even = cfg.sources["even"]
    base = case(cfg, fluid, even, "side", h_eff_w_m2k)["centre"]
    rows = []

    def add(key, value, **change):
        c = replace(cfg, problem=replace(cfg.problem, **change.pop("problem", {})))
        r = case(c, fluid, change.pop("source", even), change.pop("flow_path", "side"), h_eff_w_m2k)["centre"]
        rows.append({"key": key, "value": value, "centre": r, "change": r - base})

    for name, source in cfg.sources.items():
        if name != "even":
            add("source", name, source=source)
    add("flow_path", "split", flow_path="split")
    for v in cfg.shown_at["flow_lpm"]:
        add("flow_lpm", v, problem={"flow_lpm": v})
    for v in cfg.shown_at["interface_k_cm2_w"]:
        add("interface_k_cm2_w", v, problem={"interface_k_cm2_w": v})
    for v in cfg.shown_at["base_mm"]:
        add("base_mm", v, problem={"base_m": v / 1e3})
    for v in cfg.shown_at["finned_side_mm"]:
        if v / 1e3 >= max(even):  # the source has to fit on the fins
            add("finned_side_mm", v, problem={"width_m": v / 1e3, "length_m": v / 1e3})
    return rows


def _design(row: dict, flow_lpm: float) -> Design:
    return Design(row["gap_m"], row["fin_m"], row["height_m"], flow_lpm)


def _solve(job: tuple) -> dict:
    """Level 1 CFD on one fin geometry, side to side at the rated flow. A run that fails a check stops the study."""
    row, problem, fluid, run = job
    req, flow = one_stream(problem, "side")
    d = _design(row, flow)
    info = mesh(d, req.base_thickness_m, run)
    c = run_cfd(d, req, fluid, info.path, run)
    if failed := run_failures(c, info.min_quality_sicn):
        raise ValueError(f"{d.design_id} failed: " + "; ".join(failed))
    return {**row, "h_eff_w_m2k": _h_eff(c.r_th_k_per_w, d, problem, fluid), "dp_pa": c.dp_pa, "reynolds": c.reynolds,
            "n_channels": c.n_channels}


def earlier_pick(problem: PlateProblem, fluid: Fluid) -> dict:
    """The fins recommended by the 60 x 60 mm study."""
    e = json.loads(EARLIER.read_text())
    d = Design(**next(x["one_d"]["design"] for x in e["designs"] if x["cfd"]["design_id"] == e["recommended"]))
    r = analyze_1d(d, one_stream(problem, "side")[0], fluid)
    return {"design_id": d.design_id, "gap_m": d.w_ch_m, "fin_m": d.t_fin_m, "height_m": d.h_fin_m,
            "h_eff_1d": _h_eff(r.r_th_k_per_w, d, problem, fluid), "dp_side_1d": r.dp_pa}


def choose_fins(cfg: Config, fluid: Fluid, solve) -> dict:
    """The pick for each flow path, and the pick again under each changed pressure limit or fin limit."""
    def pick(path, problem=cfg.problem, limits=cfg.limits):
        return search(fins(problem, limits, fluid), problem.fin_dp_pa / fin_dp(1.0, path, problem), solve)

    out = {}
    for path in ("side", "split"):
        out[path] = {"pick": pick(path), "again": []}
        for kpa in cfg.shown_at["fin_dp_kpa"]:
            out[path]["again"].append({"key": "fin_dp_kpa", "value": kpa, "pick": pick(path, replace(cfg.problem, fin_dp_pa=1e3 * kpa))})
        for key in ("max_aspect", "min_feature_mm"):
            for v in cfg.shown_at[key]:
                change = {"min_feature_m": v / 1e3} if key == "min_feature_mm" else {key: v}
                out[path]["again"].append({"key": key, "value": v, "pick": pick(path, limits={**cfg.limits, **change})})
    return out


def checks(cfg: Config, fluid: Fluid, chosen: dict, solved: dict, runs: Path) -> list[dict]:
    """Mesh of the fin solve and of the plate solve, heat balance, and the premise the search rests on."""
    req, flow = one_stream(cfg.problem, "side")
    out = []

    def add(name, value, limit, ok):
        out.append({"check": name, "value": value, "limit": limit, "pass": bool(ok)})

    for row in {c["pick"]["design_id"]: c["pick"] for c in chosen.values()}.values():
        m = mesh_independence(_design(row, flow), req, fluid, runs / "mesh_check" / row["design_id"])
        worst = max(m["r_th_change_pct"], m["dp_change_pct"])
        add(f"Fin mesh, {row['design_id']}: production against 2x finer", f"{worst:.3f}%", f"< {LIMITS['mesh_r_th_change_pct']}%",
            worst < LIMITS["mesh_r_th_change_pct"])
    p, worst, balance = cfg.problem, 0.0, 0.0
    for path, c in chosen.items():
        for source in cfg.sources.values():
            a, b = (plate_resistance(c["pick"]["h_eff_w_m2k"], capacity(p, fluid), p.width_m, p.length_m, p.base_m, p.solid_k, *source, path,
                                     cell) for cell in (CELL_M, CELL_M / 2))
            worst = max(worst, *(abs(getattr(a, k) / getattr(b, k) - 1) for k in ("r_centre_k_per_w", "r_mean_k_per_w", "r_max_k_per_w")))
            balance = max(balance, abs(a.heat_balance_error))
    add("Plate mesh: production against 2x finer, worst of centre, mean and hottest", f"{100 * worst:.2f}%", "< 1%", worst < 0.01)
    add("Plate heat balance, worst case", f"{balance:.0e}", "< 1e-9", balance < 1e-9)
    high = [100 * (s["h_eff_1d"] / s["h_eff_w_m2k"] - 1) for s in solved.values()]
    add(f"1D h_eff against the CFD h_eff on the {len(high)} fins solved", f"{min(high):+.1f} to {max(high):+.1f}%",
        f"> {-100 * H_MARGIN:.0f}%", min(high) > -100 * H_MARGIN)
    add("Highest Reynolds number", f"{max(s['reynolds'] for s in solved.values()):.0f}", f"< {LIMITS['max_reynolds']:.0f}",
        max(s["reynolds"] for s in solved.values()) < LIMITS["max_reynolds"])
    return out


def run_study(config: Path, runs_dir: Path | None = None, jobs: int = 4) -> dict:
    cfg = load(config)
    fluid = fluid_props(cfg.problem.coolant, cfg.problem.inlet_temp_c)
    runs, solved = Path(runs_dir or Path("runs") / cfg.name), {}
    with ProcessPoolExecutor(jobs) as pool:
        def solve(rows):
            todo = [r for r in rows if r["design_id"] not in solved]
            for s in pool.map(_solve, [(r, cfg.problem, fluid, runs / r["design_id"]) for r in todo]):
                solved[s["design_id"]] = s
            return [solved[r["design_id"]] for r in rows]

        check_unique_ids(_design(r, cfg.problem.flow_lpm) for r in fins(cfg.problem, cfg.limits, fluid))
        chosen = choose_fins(cfg, fluid, solve)
        earlier = solve([earlier_pick(cfg.problem, fluid)])[0]
    side, split = chosen["side"]["pick"], chosen["split"]["pick"]
    plates = []
    for name, row, path in (("Earlier fins, side to side", earlier, "side"), ("Side to side", side, "side"),
                            ("Same fins, split flow", side, "split"), ("Split flow", split, "split")):
        plates.append({"name": name, "flow_path": path, "fins": row, "fin_dp_pa": fin_dp(row["dp_pa"], path, cfg.problem),
                       "cases": {k: case(cfg, fluid, s, path, row["h_eff_w_m2k"]) for k, s in cfg.sources.items()}})
    return {"name": cfg.name, "problem": asdict(cfg.problem), "sources_m": cfg.sources, "targets": cfg.targets, "limits": cfg.limits,
            "plates": plates, "chosen_again": {k: v["again"] for k, v in chosen.items()},
            "changes": plate_changes(cfg, fluid, side["h_eff_w_m2k"]), "n_screened": len(fins(cfg.problem, cfg.limits, fluid)),
            "n_solved": len(solved), "checks": checks(cfg, fluid, chosen, solved, runs)}
