"""Slim copper diamond pins on a mesh whose rows follow the slots, laminar and k-omega SST on the same three sizes (investigation 024, step 2).

    uv run python validation/level3_pin_aligned.py                                  # what the saved solves say (seconds, no solver)
    uv run python validation/level3_pin_aligned.py --run laminar sst --size 1 1.4   # solve what is missing (Docker, 4 cores)

The old mesh filled the slots with cells in no order. On a thin slice of water it read the heat transfer 13% too high at size 1, where rows that follow the walls are
1% below a finite-element solve (--slice shows it). First cells: 8 µm at the pins, 12 µm at the floor and the lid, at size 1. A size of 2 has twice as many cells
in every direction and halves them all.
`no_wall_term` leaves out the heat that the copper carries along the flow at the sloping walls (level3.pins._wall_term), as all earlier pin solves did.
`sst_strong` starts from strong turbulence instead of a weak one, to see whether SST has a second answer. `whole` solves a whole pin, free to swing sideways.
`no_cap` is laminar with the full slope correction in the water, which all other pin solves cap (investigation 030).
"""
import argparse
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from level3 import card  # noqa: E402
from level3 import pins as lp  # noqa: E402
from level3.pins_study import RUNS, prepare, run  # noqa: E402
from tools.types import Requirements  # noqa: E402
from validation import level3_diamond_pins as p  # noqa: E402

OUT = Path(__file__).with_suffix(".json")
FLOWS = (max(p.MEASURED), min(p.MEASURED))
SIZES = (1, 1.4, 2)
LAYERS = {0.7: {"n_fluid_z": 31, "n_base": 3}, 1: {"n_fluid_z": 44, "n_base": 4}, 1.4: {"n_fluid_z": 62, "n_base": 6}, 2: {"n_fluid_z": 88, "n_base": 8}}  # largest over smallest 25 on all. 0.7 is only for solves in time (022)
N_ITER = {1: (2000, 2000), 1.4: (2500, 3000), 2: (3500, 4500)}  # the second stage settles more slowly: a factor of ten in about 270 iterations on size 1
SST = {"wall_term": True, "turbulence": "kOmegaSST"}
MODELS = {"laminar": {"wall_term": True}, "sst": SST, "sst_strong": {**SST, "start": (0.2, 50.0)}, "whole": {"wall_term": True, "full_pitch": True},
          "whole_sst": {**SST, "full_pitch": True}, "no_wall_term": {}, "no_cap": {"wall_term": True, "no_cap": True}}
CORES, Y_PLUS, BAND = 4, 1.0, 0.03
LIMITS = {**p.LIMITS, "residual_sst": 1e-6}
# A thin slice of water between the pins, even heat flux on their walls, highest flow. The two meshes against the finite elements of level2.planview.
SLICE_SIZES, SLICE_CELLS = (0.5, 1, 1.4, 2), (4, 6, 9, 13)
SLICE = Path(__file__).with_name("level3_pin_slice.json")


def slice_study() -> dict:
    """Solved cases in runs/ are read again, the rest is solved (about 20 minutes on one core)."""
    from level2.planforms import pin_long_diamond
    from level2.planview import run_design
    from validation import measured_plates as mp
    flow = max(p.MEASURED)
    out = {"flow_lpm": flow, "finite_elements": {}, "old": {}, "aligned": {}}
    req = mp._req(p.COPPER, p.SIDE_M, p.SIDE_M, p.BASE_M, p.INLET_C)
    for c in SLICE_CELLS:
        r = run_design(pin_long_diamond(p.PINS["x"], p.PINS["y"], p.PINS["gap"], h_fin=p.PINS["h_fin"]), req, mp.water(flow), flow, cells=c)
        out["finite_elements"][f"{c}"] = {"dpdx_pa_per_m": r.dpdx_pa_per_m, "h_w_m2k": r.h_w_m2k}
    for name, kw in (("old", {}), ("aligned", {"layers": {"plan": {}}})):
        for size in SLICE_SIZES:
            case = RUNS / "p0" / f"{'al_' if kw else ''}q{flow:g}_f{size:g}"
            if not (case / "results.json").exists():
                run(prepare(p.PINS, "p0", size, 6000 if size < 2 else 12000, case=case, cell=p.cell(flow), **kw))
            r = json.loads((case / "results.json").read_text())
            out[name][f"{size:g}"] = {k: r[k] for k in ("dpdx_pa_per_m", "h_w_m2k", "n_cells", "max_final_residual_used", "flat_last_10pct")}
    return out


def show_slice(s: dict) -> None:
    best = s["finite_elements"][f"{SLICE_CELLS[-1]}"]
    print(f"Thin slice of water, {s['flow_lpm']:g} L/min, off from finite elements ({best['h_w_m2k']:.0f} W/m2K, {best['dpdx_pa_per_m']:.0f} Pa/m):")
    for name in ("old", "aligned"):
        for size, r in s[name].items():
            print(f"  {name:8s} size {size:3s} {r['n_cells']:6d} cells: heat transfer {100 * (r['h_w_m2k'] / best['h_w_m2k'] - 1):+.1f}%, pressure gradient {100 * (r['dpdx_pa_per_m'] / best['dpdx_pa_per_m'] - 1):+.1f}%")


def layers(size: float) -> dict:
    return {**LAYERS[size], "fluid_z": 25.0, "plan": {}}


def inputs(model: str, flow: float, size: float) -> dict:
    return {**p.solved_with(flow, 1), "mesh": {"size": size, **layers(size), "plan": lp.ALIGNED}, "iterations": list(N_ITER[size]),
            **{k: list(v) if isinstance(v, tuple) else v for k, v in MODELS[model].items()}}


def cell(flow: float, whole: bool) -> lp.PinCell:
    req = Requirements(p.HEAT_W, p.SIDE_M, p.SIDE_M, p.BASE_M, p.COPPER, p.INLET_C, 1e6, "water")
    return lp.pin_cell(p.PINS, req, p.water(flow), flow, full_pitch=whole)


def wall_rows(case: Path) -> dict:
    """Largest y+ on every wall of the water at the end."""
    out = {}
    for f in sorted((case / "postProcessing/fluid/yPlus").glob("*/yPlus.dat"), key=lambda f: float(f.parent.name)):
        for line in f.read_text().splitlines():
            if line.strip() and not line.startswith("#"):
                _, patch, _, largest, _ = line.split()[:5]
                out[patch] = float(largest)
    return out


def last(case: Path, name: str) -> float | None:
    files = sorted((case / f"postProcessing/fluid/{name}").glob("*/volFieldValue.dat"), key=lambda f: float(f.parent.name))
    return float(files[-1].read_text().split()[-1]) if files else None


def solve(model: str, flow: float, size: float) -> dict:
    kw = dict(MODELS[model])
    whole, no_cap = kw.pop("full_pitch", False), kw.pop("no_cap", False)
    case = prepare(p.PINS, "conjugate", size, N_ITER[size][0], n_procs=CORES, full_pitch=whole, case=RUNS / "aligned" / f"{model}_q{flow:g}_{size:g}", cell=cell(flow, whole),
                   finish=N_ITER[size][1], layers=layers(size), **kw)
    if no_cap:
        from validation.level3_wide_pins_aligned import full_correction
        full_correction(case / "system")
    r = run(case, CORES)
    row = {**{k: r[k] for k in (*p.KEEP, "mesh_quality")}, "residuals": {k: r["final_residuals"][k] for k in r["residuals_used"]}, "solved_with": inputs(model, flow, size)}
    if "turbulence" in kw:
        nu = cell(flow, whole).mu / cell(flow, whole).rho
        row |= {"y_plus": wall_rows(case), "eddy_ratio": {k: last(case, f"nut{k}") / nu for k in ("Mean", "Max")}}
        row["max_final_residual_used"] = max(v for k, v in row["residuals"].items() if not k.startswith(("k", "omega")))  # noise where the turbulence dies out
    return row


def checks(row: dict) -> dict:
    """The gates of one solve: name -> (value, limit)."""
    g = p.gates([row])
    out = {k: (g[k], LIMITS["residual_sst" if k == "residual" and "y_plus" in row else k]) for k in g}
    out["iterations missing"] = (sum(row["solved_with"]["iterations"]) - row["iterations"], 1)  # a last stage that crashed would leave the answer of the one before
    if "y_plus" in row:
        out["y+"] = (max(row["y_plus"].values()), Y_PLUS)
    return out


def judge(rows: dict) -> dict:
    """Three sizes of one model at one flow. The rule of 024: order between 0.5 and 2.1 and a band below 3% for resistance and pressure drop, every solver check met."""
    sizes = [rows[f"{s:g}"] for s in SIZES]
    n = [r["n_cells"] for r in sizes]  # whole numbers of cells, so the two steps are not both 1.4
    c = {k: card.convergence([r[k] for r in sizes], ((n[1] / n[0]) ** (1 / 3), (n[2] / n[1]) ** (1 / 3))) for k in ("r_th_k_per_w", "dpdx_pa_per_m")}
    settled = all(v < limit for r in sizes for v, limit in checks(r).values())
    good = all(v["ok"] and v["band"] is not None and v["band"] < BAND for v in c.values())
    return {"convergence": c, "settled": settled, "verdict": "no answer" if not settled else "good enough" if good else "not good enough"}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", nargs="+", choices=MODELS, default=(), help="solve what is missing for these")
    ap.add_argument("--size", type=float, nargs="+", default=SIZES)
    ap.add_argument("--flow", type=float, nargs="+", default=FLOWS)
    ap.add_argument("--slice", action="store_true", help="solve the thin slice again on both meshes")
    a = ap.parse_args()
    if a.slice:
        SLICE.write_text(json.dumps(slice_study(), indent=1) + "\n")
    if SLICE.exists():
        show_slice(json.loads(SLICE.read_text()))
    saved = json.loads(OUT.read_text()) if OUT.exists() else {}
    for size in a.size:
        size = int(size) if size == int(size) else size
        for flow in a.flow:
            for model in a.run:
                here = saved.setdefault(model, {}).setdefault(f"{flow:g}", {})
                if here.get(f"{size:g}", {}).get("solved_with") != inputs(model, flow, size):
                    here[f"{size:g}"] = solve(model, flow, size)
                    OUT.write_text(json.dumps(saved, indent=1) + "\n")
    for model, flows in saved.items():
        for flow, rows in flows.items():
            rows = {s: r for s, r in rows.items() if r["solved_with"] == inputs(model, float(flow), float(s) if "." in s else int(s))}
            for s, r in rows.items():
                missed = [f"{k} {v:.2g} (limit {limit:g})" for k, (v, limit) in checks(r).items() if not v < limit]
                total, measured = 1e3 * (r["r_th_k_per_w"] + p.INTERFACE), p.MEASURED[float(flow)]
                print(f"{model:10s} {flow} L/min, size {s:3s}: plate {1e3 * r['r_th_k_per_w']:.3f} K/kW, with interface {total:.2f} against {measured:.2f} measured ({100 * (total / measured - 1):+.1f}%), "
                      f"{r['dpdx_pa_per_m']:.0f} Pa/m, {r['n_cells']} cells" + (f", largest y+ {max(r['y_plus'].values()):.2f}, eddy viscosity {r['eddy_ratio']['Mean']:.2g} times the water's"
                         + (" (switched itself off, so this says nothing about turbulence)" if r["eddy_ratio"]["Mean"] < card.EDDY_ON else "") if "y_plus" in r else "")
                      + (", missed: " + ", ".join(missed) if missed else ""))
            if set(rows) == {f"{s:g}" for s in SIZES}:
                v = judge(rows)
                print(f"{'':10s} " + "; ".join(f"{n}: order {c['order'] if c['order'] is None else round(c['order'], 2)}, band {'none' if c['band'] is None else format(c['band'], '.1%')}" for n, c in
                                               (("resistance", v["convergence"]["r_th_k_per_w"]), ("pressure", v["convergence"]["dpdx_pa_per_m"]))) + f": {v['verdict']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
