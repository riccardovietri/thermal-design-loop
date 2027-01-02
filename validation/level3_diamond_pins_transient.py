"""The slim copper diamond pins of level3_diamond_pins.py with a wake that is free to move (investigation 022).

    uv run python validation/level3_diamond_pins_transient.py                          # judge the saved results (seconds, no solver)
    uv run python validation/level3_diamond_pins_transient.py --run --mesh 0.5         # the highest flow, k-omega SST (Docker, 4 cores)
    uv run python validation/level3_diamond_pins_transient.py --run --mesh 0.5 --model laminar
    uv run python validation/level3_diamond_pins_transient.py --run --mesh 1 --model laminar --aligned   # on the mesh of investigation 024

The steady cell mirrors the flow in the middle of each pin, so the wake cannot swing. Here one whole pin is solved in time with periodic sides, started from the steady flow with a push to
one side. Same solver, averaging and checks as the wide pins (validation/level3_wide_pins_transient.py). The rule is in investigations/022 and was set before the first solve.
"""
import argparse
import json
import math
import re
import sys
from dataclasses import asdict, replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from level3 import foam, pins as lp, pins_study as study  # noqa: E402
from validation import level3_diamond_pins as steady, level3_diamond_pins_sst as sst, level3_pin_aligned as new, level3_wide_pins_transient as wt  # noqa: E402

OUT = Path(__file__).with_suffix(".json")
ROOT = study.RUNS / "slim_transient"
MODELS = {"sst": "kOmegaSST", "laminar": None}
AGREE, PASS = 0.03, 0.10  # the two meshes and the two time steps, and the plate against its measurement
MOVED = 0.01  # the wake matters if the mean plate resistance changes by more than this against the steady cell on the same mesh
WARM = {0.5: 2000, 0.7: 2000, 1: 2500, 1.4: 3500, 2: 5000}
# How a run starts. "push" is the start of 022. The others are from investigation 029, because that one crashed at the lower flows. The means leave out the first half of a run either way.
# "stable" is the small first step with the two changes of stable_heat below.
STARTS = {"push": {}, "small-step": {"dt0": 1e-7}, "no-push": {"kick": 0.0}, "stable": {"dt0": 1e-7, "heat": "stable"}}
# OpenFOAM v2406 works the wall temperature out when it sets up a solve and puts that older value back after it. So the slope correction next to the wall always uses a wall that is one solve old.
# In the thin copper cells at the sharp pin tips that makes noise grow once the time step passes 50 to 70 us (size 0.7, investigation 029). This works the wall out again after every step.
WALLS = {"fluid": "fluid_to_solid", "solid": "solid_to_fluid"}
FRESH_WALL = """
    freshWall_{region}
    {{
        type coded; libs (utilityFunctionObjects); name freshWall_{region}; region {region}; executeControl timeStep; executeInterval 1; writeControl none;
        codeExecute
        #{{
            const label wall = mesh().boundaryMesh().findPatchID("{wall}");
            volScalarField& T = const_cast<volScalarField&>(mesh().lookupObject<volScalarField>("T"));
            volScalarField& h = const_cast<volScalarField&>(mesh().lookupObject<volScalarField>("h"));
            fvPatchScalarField& Tw = T.boundaryFieldRef()[wall];
            fvPatchScalarField& hw = h.boundaryFieldRef()[wall];
            const scalarField old(Tw);
            Tw.evaluate();
            hw == scalarField(hw + {cp!r}*(Tw - old));
        #}};
    }}
"""


def plain_convection(system: Path) -> None:
    """Without the form "bounded", which is meant for steady solves. In time it turns the mass error of the first steps into heat (029)."""
    path = system / "fluid/fvSchemes"
    text = path.read_text()
    if "bounded Gauss" not in text:
        raise ValueError("no bounded scheme to replace")
    path.write_text(text.replace("bounded Gauss", "Gauss"))


def fresh_wall(system: Path, cp_water: float) -> None:
    path = system / "controlDict"
    code = "".join(FRESH_WALL.format(region=r, wall=WALLS[r], cp=cp) for r, cp in (("fluid", cp_water), ("solid", foam.CU_CP)))
    text, n = re.subn(r"\nfunctions\s*\{", lambda m: m[0] + code, path.read_text(), count=1)
    if not n:
        raise ValueError("no functions in controlDict")
    path.write_text(text)


def stable_heat(system: Path, cp_water: float) -> None:
    plain_convection(system)
    fresh_wall(system, cp_water)


def settings(flow_lpm: float, model: str, mesh: float, co: float = 1.0, passes: int = 20, aligned: bool = False, start: str = "push") -> dict:
    cell = replace(steady.cell(flow_lpm), full_pitch=True)
    transit = cell.period_m * cell.porosity / cell.u_superficial
    return {**steady.solved_with(flow_lpm, 1), "plate": f"slim_{model}", "cell": asdict(cell), "pass_s": transit, "mesh": mesh, "iterations": None, "turbulence": MODELS[model],
            "layers": lp.Z_CELLS, "grading": lp.GRADING, "image": foam.IMAGE, "cores": 4, "steady_iter": WARM[mesh], "kick": 0.2, "smoke": False,
            "max_co": co, "dt0": 1e-6, "write_interval": transit, "end_time": passes * transit,
            **({"aligned": new.layers(mesh), "plan": lp.ALIGNED} if aligned else {}), **STARTS[start]}


def name(flow_lpm: float, model: str, mesh: float, co: float, aligned: bool = False, start: str = "push") -> str:
    return f"{'aligned_' if aligned else ''}{model}_q{flow_lpm:g}_mesh{mesh:g}_co{co:g}" + ("" if start == "push" else f"_{start}")


def differs(old, new, where: str = "") -> list[str]:
    """Settings that are not the same. Rounding between machines is, and so is an option added later that is off."""
    if isinstance(old, dict) and isinstance(new, dict):
        return [d for k in sorted({*old, *new}) for d in differs(old.get(k), new.get(k), f"{where}.{k}".lstrip("."))]
    if isinstance(old, list) and isinstance(new, list) and len(old) == len(new):
        return [d for i, (a, b) in enumerate(zip(old, new)) for d in differs(a, b, f"{where}[{i}]")]
    if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in (old, new)):
        return [] if math.isclose(old, new, rel_tol=1e-9) else [where]
    return [] if old == new or (old in (None, False) and new in (None, False)) else [where]


def same_case(case: Path, cfg: dict) -> dict:
    """The setup of a case that is carried on. Its mesh and files are kept, so only the length may change, and only to a longer one."""
    setup = json.loads((case / "setup.json").read_text())
    old = setup["solved_with"]
    if changed := [d for d in differs(old, cfg) if d != "end_time"]:
        raise ValueError(f"{case.name} was built with other settings ({', '.join(changed)}). Move the folder away to solve it again")
    if cfg["end_time"] < old["end_time"] and not math.isclose(cfg["end_time"], old["end_time"]):
        raise ValueError(f"{case.name} already covers {old['end_time']:g} s, more than the {cfg['end_time']:g} s asked for")
    return setup


def solve(flow_lpm: float, model: str, mesh: float, co: float, passes: int, aligned: bool = False, start: str = "push") -> dict:
    cfg = json.loads(json.dumps(settings(flow_lpm, model, mesh, co, passes, aligned, start)))
    case = ROOT / name(flow_lpm, model, mesh, co, aligned, start)
    if (case / "transient.started").exists():  # go on from the last complete checkpoint, or to a longer time
        wt.save(case / "setup.json", {**same_case(case, cfg), "solved_with": cfg})
        wt.clean(case, cfg)
        wt.resume(case, cfg)
    else:
        wt.prepare(case, cfg)
        if not cfg["kick"]:  # a push of zero would still set the speed along the flow in that box
            (case / "system.transient/fluid/setFieldsDict").write_text(lp._header("setFieldsDict") + "\ndefaultFieldValues ();\nregions ();\n")
        if cfg.get("heat") == "stable":
            stable_heat(case / "system.transient", cfg["cell"]["cp"])
        wt.launch(case)
    return {**wt.analyse(case, cfg), "steady_start_k_per_w": steady_start(case, cfg)}


def steady_start(case: Path, cfg: dict) -> float:
    """Resistance of the steady flow this run started from, on this very mesh. The mirrored cell has a mesh of its own and differs by 2% on the half-size one."""
    base = float((case / "postProcessing.steady/solid/baseT/0/surfaceFieldValue.dat").read_text().split()[-1])
    bulk = float(re.findall(r"L3MON bulkT (\S+)", (case / "log.solver.steady").read_text())[-1])
    return lp.r_th_pins(lp.PinCell(**cfg["cell"]), base, bulk)


def verdict(row: dict, flow_lpm: float) -> dict:
    """One run against its measurement, with every check of 022 by name. True means that the check is met."""
    limit, r = wt.wide.LIMITS, 1e3 * (row["r_th_k_per_w"] + steady.INTERFACE)
    checks = {"settled, all checks of 022": wt.settled(row), "drift": max(row["drift"].values()) < limit["flat"], "flat": max(row["flat_last_10pct"].values()) < limit["flat"],
              "heat balance": row["energy_balance_error"] < 0.01, "residual": row["max_final_residual_used"] < 1e-8, "time step": wt.peak_co(row) < 1.5 * row["solved_with"]["max_co"]}
    return {"steady_start_k_per_kw": 1e3 * (row["steady_start_k_per_w"] + steady.INTERFACE), "mean_k_per_kw": r, "measured_k_per_kw": steady.MEASURED[flow_lpm],
            "error": r / steady.MEASURED[flow_lpm] - 1, "checks": checks}


def judge(saved: dict, model: str = "sst", aligned: bool = False) -> dict:
    """The rule of investigation 022 at the highest flow."""
    flow = max(steady.MEASURED)
    if model == "sst":  # each model against its own steady solve
        base = json.loads(sst.OUT.read_text())
    else:
        base = {**json.loads(steady.OUT.read_text()), "2": {f"{flow:g}": json.loads(steady.FINER_OUT.read_text())}}
    out = {}
    for mesh in WARM:
        row = saved.get(name(flow, model, mesh, 1, aligned))
        if not row:
            continue
        ref = row.get("steady_start_k_per_w") or base.get(f"{mesh:g}", {}).get(f"{flow:g}", {}).get("r_th_k_per_w")
        r = row["r_th_k_per_w"] + steady.INTERFACE
        out[f"{mesh:g}"] = {"r_k_per_w": r, "error": r / (1e-3 * steady.MEASURED[flow]) - 1, "against_steady": row["r_th_k_per_w"] / ref - 1 if ref else None,
                            "dp_pa": row["dpdx_pa_per_m"] * steady.SIDE_M, "settled": wt.settled(row)}
    if out:
        rows = list(out.values())  # every mesh counts, because a coarse one can hold a wake still
        out["wake"] = ("not settled" if not all(r["settled"] for r in rows) else "no steady solve to compare" if any(r["against_steady"] is None for r in rows)
                       else "matters" if any(abs(r["against_steady"]) > MOVED for r in rows) else "does not matter")
    return out


def plate_rule(saved: dict, model: str) -> dict:
    """The last part of the rule of 022 on the mesh of 024: sizes 0.7 and 1 and both time steps settled and within 3% of each other without the interface, then within 10% of the measurement with it.
    The rule lets k-omega SST decide. Without a model this is the control."""
    flow = max(steady.MEASURED)
    runs = {"size 1": (1, 1), "size 0.7": (0.7, 1), "size 0.7, half the time step": (0.7, 0.5)}
    rows = {k: saved.get(name(flow, model, mesh, co, True)) for k, (mesh, co) in runs.items()}
    missing = [k for k, r in rows.items() if not r]
    if missing:
        return {"verdict": "no verdict", "not solved": missing}
    fine, coarse, half = (r["r_th_k_per_w"] for r in rows.values())
    out = {"error": (fine + steady.INTERFACE) / (1e-3 * steady.MEASURED[flow]) - 1, "mesh": coarse / fine - 1, "time step": half / coarse - 1, "not settled": [k for k, r in rows.items() if not wt.settled(r)]}
    halved = rows["size 0.7, half the time step"]["mean_dt_s"] <= 0.6 * rows["size 0.7"]["mean_dt_s"]  # as on the wide pins
    close = max(abs(out["mesh"]), abs(out["time step"])) <= AGREE and halved
    return {**out, "verdict": "no verdict" if out["not settled"] or not close else "pass" if abs(out["error"]) <= PASS else "fail"}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--model", choices=MODELS, default="sst")
    ap.add_argument("--mesh", type=float, choices=WARM, default=0.5)
    ap.add_argument("--co", type=float, choices=(0.5, 1), default=1)
    ap.add_argument("--flow", type=float, choices=list(steady.MEASURED), default=max(steady.MEASURED))
    ap.add_argument("--passes", type=int, choices=wt.PASSES, default=20)
    ap.add_argument("--aligned", action="store_true", help="the mesh of investigation 024, sizes 0.7, 1, 1.4 and 2")
    ap.add_argument("--start", choices=STARTS, default="push", help="how the run in time begins, investigation 029")
    a = ap.parse_args()
    if a.aligned and a.mesh not in new.LAYERS:
        ap.error(f"the aligned mesh has sizes {sorted(new.LAYERS)}")
    saved = json.loads(OUT.read_text()) if OUT.exists() else {}
    if a.run:
        row = solve(a.flow, a.model, a.mesh, a.co, a.passes, a.aligned, a.start)
        saved = json.loads(OUT.read_text()) if OUT.exists() else {}
        saved[name(a.flow, a.model, a.mesh, a.co, a.aligned, a.start)] = row
        wt.save(OUT, saved)
    for model in MODELS:
        print(model, json.dumps(judge(saved, model), indent=2))
        print(model, "on the mesh of 024", json.dumps(judge(saved, model, True), indent=2))
        print(model, "rule of 022 for the plate" + ("" if model == "sst" else " (the control)"), json.dumps(plate_rule(saved, model), indent=2))
    if a.run:
        print("this run, with the interface:", json.dumps(verdict(row, a.flow), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
