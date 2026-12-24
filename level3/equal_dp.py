"""Straight fins in 3D at each pin design's pressure drop (docs/work-plan.md piece 9).

    uv run python -m level3.equal_dp --select       # choose the straight design for each pin design (Level 1 CFD, about 1 min)
    uv run python -m level3.equal_dp --run          # solve the chosen designs in 3D at three mesh levels (Docker)
    uv run python -m level3.equal_dp                # rewrite results.json, summary.md and the figure from the saved runs

The published pin comparison (examples/output/level3_pins_vs_straight/) reads the straight fins off a line between Level 1 grid
designs. Here each pin design meets one straight design, chosen to be the best that uses no more pressure and solved in the same
3D model. The pin results are read from the published file and not solved again.

Selection: every width and thickness on a 1 µm grid and every height on a 50 µm grid within the Level 1 limits (feature and gap at
least 0.15 mm, height at most 4 mm and 10x the gap and the fin), with the fins filling the 60 mm width. The 1D screen ranks them;
those within SHORTLIST of the best are solved with the Level 1 CFD, and the lowest R_th with ΔP no higher than the pins' is taken.
"""
import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path

from tools import plotstyle as ps
from tools.mesh import mesh
from tools.run_cfd import run_cfd
from tools.screen_1d import analyze_1d
from tools.types import Design, Fluid, Requirements, check_unique_ids

from .geometry import MESH_LEVELS, unit_cell
from .pins_study import LEVEL1, OUT as PINS_OUT, setup
from .straight import FINE, PRODUCTION, RUNS, gates, run_case

OUT = Path("examples/output/level3_straight_equal_dp")
PINS = PINS_OUT / "results.json"
SELECTION = "selection.json"
FLOW_LPM = 1.5
MIN_FEATURE_UM, MAX_HEIGHT_UM, MAX_ASPECT = 150, 4000, 10
HEIGHTS_UM = range(2500, MAX_HEIGHT_UM + 1, 50)
SHORTLIST = 0.01  # Level 1 CFD is run on designs within this of the best 1D R_th


def candidates(req: Requirements, fluid: Fluid, dp_limit_pa: float, heights_um=HEIGHTS_UM) -> list[Design]:
    """Best 1D design for each channel count and height with ΔP within the limit, best first."""
    width = round(req.footprint_width_m * 1e6)
    rows = []
    for h in heights_um:
        least = max(MIN_FEATURE_UM, -(-h // MAX_ASPECT))
        for n in range(20, width // (2 * least) + 1):
            pitch = width // n  # the fin takes whatever the channel leaves: no unused width
            if width // pitch != n:
                continue
            r = [analyze_1d(Design(w * 1e-6, (pitch - w) * 1e-6, h * 1e-6, FLOW_LPM), req, fluid)
                 for w in range(least, pitch - least + 1)]
            r = [x for x in r if x.dp_pa <= dp_limit_pa]
            if r:
                rows.append(min(r, key=lambda x: x.r_th_k_per_w))
    return [r.design for r in sorted(rows, key=lambda x: x.r_th_k_per_w)]


def pick(rows: list[dict], dp_limit_pa: float) -> dict:
    """Lowest R_th with ΔP at or below the limit."""
    ok = [r for r in rows if r["dp_pa"] <= dp_limit_pa]
    if not ok:
        raise ValueError(f"no design has ΔP at or below {dp_limit_pa:g} Pa")
    return min(ok, key=lambda r: r["r_th_k_per_w"])


def compare(pin: dict, straight: dict) -> dict:
    return {"pins_vs_straight_pct": 100 * (pin["r_th_k_per_w"] / straight["r_th_k_per_w"] - 1),
            "straight_dp_vs_pins_pct": 100 * (straight["dp_pa"] / pin["dp_pa"] - 1)}


def level1_cfd(design: Design) -> dict:
    _, req, fluid = setup()
    run = RUNS / "equal_dp_level1" / design.design_id
    mesh(design, req.base_thickness_m, run)
    r = run_cfd(design, req, fluid, run / "mesh.npz", run)
    return {"design": asdict(design), **{k: getattr(r, k) for k in ("design_id", "r_th_k_per_w", "dp_pa", "f_re_fanning", "reynolds",
                                                                    "n_channels")}}


def pins() -> dict[str, dict]:
    return {e["design_id"]: e["level3"] for e in json.loads(PINS.read_text())["pins"]}


def select(jobs: int) -> dict:
    _, req, fluid = setup()
    short = {}
    for pid, p in pins().items():
        cands = candidates(req, fluid, p["dp_pa"])
        best = analyze_1d(cands[0], req, fluid).r_th_k_per_w
        short[pid] = [d for d in cands if analyze_1d(d, req, fluid).r_th_k_per_w <= best * (1 + SHORTLIST)]
    unique = list({d.design_id: d for ds in short.values() for d in ds}.values())
    check_unique_ids([d for ds in short.values() for d in ds])
    with ProcessPoolExecutor(jobs) as pool:
        solved = {r["design_id"]: r for r in pool.map(level1_cfd, unique)}
    out = {}
    for pid, p in pins().items():
        rows = [solved[d.design_id] for d in short[pid]]
        within = sorted((r for r in rows if r["dp_pa"] <= p["dp_pa"]), key=lambda r: r["r_th_k_per_w"])
        out[pid] = {"dp_limit_pa": p["dp_pa"], "n_level1_cfd": len(rows), "chosen": pick(rows, p["dp_pa"]), "runners_up": within[1:5]}
    return out


def collect(selection: dict) -> dict:
    out = {"pins": str(PINS), "level1": str(LEVEL1), "mesh_levels": MESH_LEVELS, "selection": selection, "straight": {},
           "comparisons": []}
    for pid, p in pins().items():
        ref = selection[pid]["chosen"]
        sid = ref["design_id"]
        levels = {lv: json.loads(f.read_text()) for lv in MESH_LEVELS if (f := RUNS / sid / f"level{lv}" / "results.json").exists()}
        if PRODUCTION not in levels:
            continue
        entry = {"design": ref["design"], "level1_cfd": {k: v for k, v in ref.items() if k != "design"},
                 "levels": {str(k): v for k, v in levels.items()}}
        if FINE in levels:
            entry["gates"] = gates(levels, ref)
        out["straight"][sid] = entry
        out["comparisons"].append({"pin_id": pid, "pin": {k: p[k] for k in ("r_th_k_per_w", "dp_pa")}, "straight_id": sid,
                                   "result": compare(p, levels[PRODUCTION])})
    return out


def _mm(design: dict) -> str:
    return " / ".join(f"{1e3 * design[k]:.3f}" for k in ("w_ch_m", "t_fin_m", "h_fin_m"))


def _pin_label(pid: str) -> str:
    p = dict(zip(("s_t", "s_l"), (int(x) / 1000 for x in (pid.split("_s_t")[1][:4], pid.split("_s_l")[1][:4]))))
    return f"{p['s_t']:.1f} × {p['s_l']:.1f} mm"


def plot(data: dict, out: Path) -> Path:
    published = json.loads(PINS.read_text())["straight_front_3d_reference"]
    fig, ax = ps.figure(4.4)
    ax.plot([v / 1e3 for v in published["dp_pa"]], [1e3 * v for v in published["r_th_k_per_w"]], "--", color=ps.MUTED, lw=1.2,
            label="Straight fins, published reference line")
    st = sorted((e["levels"]["1"]["dp_pa"] / 1e3, 1e3 * e["levels"]["1"]["r_th_k_per_w"]) for e in data["straight"].values())
    ax.plot(*zip(*st), "s", color=ps.BLUE, ms=8, mec="white", label="Straight fins, solved in 3D at the pins' ΔP")
    for i, c in enumerate(data["comparisons"]):
        x, y = c["pin"]["dp_pa"] / 1e3, 1e3 * c["pin"]["r_th_k_per_w"]
        ax.plot(x, y, "o", color=ps.ACCENT, ms=8, mec="white", label="Circular pins, 3D" if i == 0 else None)
        ax.annotate(f"{_pin_label(c['pin_id'])}  {c['result']['pins_vs_straight_pct']:+.1f}%", (x, y), xytext=(8, -13),
                    textcoords="offset points", fontsize=ps.SMALL)
    ax.set_xlim(1.35, 2.2)
    ax.set_ylim(13.0, 15.6)
    ax.set_xlabel("Pressure drop ΔP (kPa)")
    ax.set_ylabel("Thermal resistance R_th (mK/W)")
    ax.set_title("Pins against the best straight fins at the same ΔP")
    ax.legend(loc="lower left", fontsize=ps.SMALL)
    ps.save(fig, out)
    return out


def write_summary(data: dict, out: Path) -> Path:
    published = {e["design_id"]: e["vs_straight_3d_pct"] for e in json.loads(PINS.read_text())["pins"]}
    diffs = [c["result"]["pins_vs_straight_pct"] for c in data["comparisons"]]
    pub = json.loads(PINS.read_text())
    pick_run = next(e["level3"] for e in pub["pins"] if e["is_pick"])
    pin_mesh = 100 * (pick_run["r_th_k_per_w"] / pub["long_jobs"]["mesh_gate"]["result"]["r_th_k_per_w"] - 1)
    st_mesh = [100 * (e["levels"]["1"]["r_th_k_per_w"] / e["levels"]["2"]["r_th_k_per_w"] - 1) for e in data["straight"].values()
               if "2" in e["levels"]]
    verdict = ("None of the three pin designs beats straight fins at the same pressure drop" if min(diffs) > 0 else
               "At least one pin design beats straight fins at the same pressure drop")
    a = ["# Level 3: straight fins in 3D at each pin design's pressure drop\n",
         f"**{verdict}: their R_th is {min(diffs):+.1f}% to {max(diffs):+.1f}% against it.** The published comparison "
         "(`examples/output/level3_pins_vs_straight/`) read the straight fins off a line between Level 1 grid designs and could not "
         "separate the two near 2 kPa. Here each pin design meets one straight design solved in the same 3D model. The pin results are "
         "the published ones, not solved again.\n",
         "| Pin pitch (0.4 mm diameter, 4 mm tall) | Pins ΔP (kPa) | Pins R_th (mK/W) | Straight channel / fin / height (mm) | Straight ΔP (kPa) | "
         "Straight R_th (mK/W) | Pins against straight | Published |", "|---|---|---|---|---|---|---|---|"]
    for c in data["comparisons"]:
        e = data["straight"][c["straight_id"]]
        s = e["levels"]["1"]
        a.append(f"| {_pin_label(c['pin_id'])} | {c['pin']['dp_pa'] / 1e3:.3f} | {1e3 * c['pin']['r_th_k_per_w']:.2f} | {_mm(e['design'])} | "
                 f"{s['dp_pa'] / 1e3:.3f} | {1e3 * s['r_th_k_per_w']:.2f} | {c['result']['pins_vs_straight_pct']:+.1f}% | "
                 f"{published[c['pin_id']]:+.1f}% |")
    if st_mesh:
        a.append(f"\nThe smallest difference, {min(diffs, key=abs):+.1f}%, is larger than the mesh error: refining the mesh 2x changes R_th by "
                 f"{max(st_mesh, key=abs):.2f}% on the straight fins and {pin_mesh:.2f}% on the one pin design refined (0.8 × 0.9 mm). It is "
                 "still small enough that a slightly different pin or height limit could reverse it.")
    a += ["\n![Pins against straight fins](equal_dp.png)\n",
          "Channel-core ΔP and R_th at 1.5 LPM, PG25 at 40 °C, 1 kW over 60 × 60 mm, copper, 2 mm base, fully developed flow. Labels: pin "
          "pitch across × along the flow, and pin R_th relative to the straight fins at the same ΔP. Dashed: the reference line used in the "
          "published comparison.\n",
          "## How the straight designs were chosen\n",
          "The rule is the lowest Level 1 CFD R_th with ΔP no higher than the pin design's, within the Level 1 limits: channel and fin at least "
          "0.15 mm, height at most 4 mm and at most 10 times the channel and the fin. The search covers widths on a 1 µm grid and heights in "
          "0.05 mm steps, with the fins filling the 60 mm width. The 1D screen ranks every design, those within "
          f"{100 * SHORTLIST:g}% of the best are solved with the Level 1 CFD, and the winner goes to 3D. Several designs come within about "
          "0.1% of each winner, so the sizes themselves are not special.\n",
          "| Straight design | Mesh | Cells | R_th (mK/W) | ΔP (Pa) | Residual | Energy balance |", "|---|---|---|---|---|---|---|"]
    names = {"0": "coarse", "1": "production", "2": "fine"}
    for sid, e in data["straight"].items():
        a.append(f"| `{sid}` | Level 1 CFD (2D) | | {1e3 * e['level1_cfd']['r_th_k_per_w']:.3f} | {e['level1_cfd']['dp_pa']:.1f} | | |")
        for k, r in sorted(e["levels"].items()):
            res = max(v for n, v in r["final_residuals"].items() if n != "p_rgh")
            a.append(f"| | {names[k]} | {r['grid']['n_cells_fluid'] + r['grid']['n_cells_solid']:,} | {1e3 * r['r_th_k_per_w']:.3f} | "
                     f"{r['dp_pa']:.1f} | {res:.1e} | {100 * r['energy_balance_error']:+.1e}% |")
    a += ["\n| Straight design | Gate (docs/work-plan.md, issue #10) | Value | Limit | Result |", "|---|---|---|---|---|"]
    for sid, e in data["straight"].items():
        a += [f"| `{sid}` | {k} | {g['value']} | {g['limit']} | {'pass' if g['pass'] else 'FAIL'} |" for k, g in e.get("gates", {}).items()]
    a += ["\n## What this does and does not show\n",
          "- It is a comparison of two geometries in one model, with the same assumptions as the published one: fully developed flow, constant "
          "properties, uniform flux, no manifolds. Nothing here is compared with a measurement.",
          "- The straight fins were optimised for each pressure drop. The pins were picked by the plan-view model, which misjudges them, so a "
          "pin design chosen in 3D could do better. Shorter and thicker pins have not been run.",
          "- The straight designs use slightly less pressure than the pins, which counts against the straight fins.",
          "- Sizes such as 0.394 mm are search results, not tolerances anyone would specify."]
    out.write_text("\n".join(a) + "\n")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--select", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--levels", type=int, nargs="+", default=list(MESH_LEVELS))
    ap.add_argument("--jobs", type=int, default=3, help="solves at once, one CPU each")
    a = ap.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    sel = OUT / SELECTION
    if a.select:
        s = select(a.jobs)
        sel.write_text(json.dumps(s, indent=2))
        for pid, e in s.items():
            print(f"{pid}: ΔP limit {e['dp_limit_pa']:.1f} Pa, {e['n_level1_cfd']} designs solved")
            for r in [e["chosen"], *e["runners_up"]]:
                print(f"   {r['design_id']} n {r['n_channels']}: {1e3 * r['r_th_k_per_w']:.3f} mK/W, {r['dp_pa']:.1f} Pa")
        return 0
    selection = json.loads(sel.read_text())
    if a.run:
        _, req, fluid = setup()
        cells = [unit_cell(Design(**e["chosen"]["design"]), req, fluid) for e in selection.values()]
        with ThreadPoolExecutor(a.jobs) as pool:
            list(pool.map(lambda j: run_case(*j, RUNS), [(c, lv) for lv in a.levels for c in {c.design_id: c for c in cells}.values()]))
    data = collect(selection)
    (OUT / "results.json").write_text(json.dumps(data, indent=2))
    if len(data["comparisons"]) == len(pins()):
        plot(data, OUT / "equal_dp.png")
        write_summary(data, OUT / "summary.md")
    failed = [f"{sid}: {k}" for sid, e in data["straight"].items() for k, g in e.get("gates", {}).items() if not g["pass"]]
    for c in data["comparisons"]:
        s = data["straight"][c["straight_id"]]["levels"]["1"]
        print(f"{c['pin_id']} {1e3 * c['pin']['r_th_k_per_w']:.3f} mK/W, {c['pin']['dp_pa']:.0f} Pa | {c['straight_id']} "
              f"{1e3 * s['r_th_k_per_w']:.3f} mK/W, {s['dp_pa']:.0f} Pa | pins {c['result']['pins_vs_straight_pct']:+.2f}%")
    if failed:
        print("GATE FAILED: " + "; ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
