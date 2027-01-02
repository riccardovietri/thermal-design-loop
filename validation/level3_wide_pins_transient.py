"""Issue #46. High flow only, copper, full lateral pitch. No steady verdict from these cases.

    uv run python validation/level3_wide_pins_transient.py --smoke --gap 0.5
    uv run python validation/level3_wide_pins_transient.py --run --gap 0.5 --mesh 0.5
    uv run python validation/level3_wide_pins_transient.py --run --gap 0.5 --mesh 1
    uv run python validation/level3_wide_pins_transient.py

Rules fixed before production:
* Warm start from SIMPLE on this mesh, kick one side of the wake and switch to backward
  PIMPLE at physical copper heat capacity. Use full copper diffusion correction. Adaptive
  target Co 1, start at 1 us. Check temporal sensitivity at Co 0.5 on the half-size mesh.
  Require peak reported Co below 1.5 times target and a mean step at least 40% shorter.
* Run 20 cell transits (fluid volume / throughput), discard half, integrate in physical
  time. If unsettled, double the duration with --passes 40, 80, then 160. Never pick a window.
  Compare the means of both quarters in the retained half. Also check every running
  mean over the last tenth against its final value. R and dp must both drift <0.1%.
* Worst final linear residual per equation and step <1e-8 in the window (a transient's
  initial residual includes real change). Mean fluid and solid heat rates within 1%
  of applied heat. Half-step and half-size R within 3% of their respective references,
  without the interface (stricter, since 2026-12-30, before any full mesh was judged).
  Compare production R + 1.2 mK/W to the measurement within 10%. Only the high endpoint
  is judged here. A plate needs the independent low endpoint and the middle flow report.
* If the half-size mesh misses the 3%, solve --mesh 2. The full mesh then plays the half-size
  one, with its own Co 0.5 check. The finest complete set is judged, by the same limits.
"""
import argparse
import hashlib
import inspect
import json
import math
import re
import subprocess
import sys
import time
from dataclasses import asdict, replace
from pathlib import Path

import gmsh
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from level3 import foam, pins as lp, pins_study as study  # noqa: E402
from validation import level3_wide_pins as wide  # noqa: E402

OUT = Path(__file__).with_suffix(".json")
ROOT = study.RUNS / "wide_transient"
# The metal changes the conductivity only. Its heat capacity stays that of copper: conduction is linear, so a settled mean does not depend on it.
METALS = {m: {wide.pins(p)["gap"]: p for p in wide.FLOWS if p.endswith(f", {m}")} for m in ("copper", "copper-tungsten")}
PLATES = METALS["copper"]
PASSES = (20, 40, 80, 160)
WARM = {0.5: 2000, 1: 2500, 2: 1500}  # SIMPLE iterations before the switch


def settings(gap, mesh, co=1.0, passes=20, smoke=False, metal="copper"):
    plate = METALS[metal][gap]
    flow = wide.FLOWS[plate][-1]
    cell = replace(wide.cell(plate, flow), full_pitch=True)
    transit = cell.period_m * cell.porosity / cell.u_superficial
    builders = (lp.write_mesh, lp._diamond_plan, lp.write_pin_case, lp._sink, study._transient_allrun, prepare, command, resume)
    source = "".join(map(inspect.getsource, builders))
    return dict(plate=plate, flow_lpm=flow, cell=asdict(cell), pass_s=transit,
                case_sha256=hashlib.sha256(source.encode()).hexdigest(),
                cu_cp=foam.CU_CP, cu_rho=foam.CU_RHO, mesh=mesh, gmsh=gmsh.__version__,
                plan=lp.PLAN, layers=lp.Z_CELLS, grading=lp.GRADING, image=foam.IMAGE,
                solver="chtMultiRegionFoam", version=2, cores=4, smoke=smoke,
                steady_iter=200 if smoke else WARM[mesh], kick=0.2,
                max_co=co, dt0=1e-6, write_interval=0.001 if smoke else transit,
                end_time=0.002 if smoke else passes * transit)


def command(cfg, log):
    limit = "timeout 600 " if cfg["smoke"] else ""
    return f"{limit}mpirun --oversubscribe -np {cfg['cores']} chtMultiRegionFoam -parallel > {log} 2>&1\n"


def faster_solvers(system):
    """The thin cells of 024 stop the usual pressure solver at 1.5e-6 after 1,000 iterations, because its smoother is not symmetric and conjugate gradients need one that is. With a symmetric
    one it needs about 100. It stops at half the residual limit of 1e-8 instead of a hundredth of it. Same equations, and the other meshes keep their settings."""
    for region, old, new in (("fluid", "p_rghFinal { solver PCG; tolerance 1e-10; relTol 0; maxIter 1000;\n        preconditioner { preconditioner GAMG; smoother GaussSeidel;",
                              "p_rghFinal { solver PCG; tolerance 5e-9; relTol 0; maxIter 1000;\n        preconditioner { preconditioner GAMG; smoother symGaussSeidel;"),
                             ("solid", "hFinal { solver GAMG; smoother GaussSeidel; tolerance 1e-12; relTol 0; }", "hFinal { solver PCG; preconditioner DIC; tolerance 1e-12; relTol 0; maxIter 2000; }")):
        file = system / region / "fvSolution"
        text = file.read_text()
        if text.count(old) != 1:
            raise ValueError(f"the {region} solver settings have changed")
        file.write_text(text.replace(old, new))


def prepare(case, cfg):
    cell = lp.PinCell(**cfg["cell"])
    n, cores = cfg["steady_iter"], cfg["cores"]
    mesh = lp.write_mesh(case / "mesh.msh", cell.params_mm, cfg["mesh"], "conjugate", True, layers=cfg.get("aligned"))
    if not (mesh["periodic_nodes_match"] and mesh["lateral_nodes_match"]):
        raise ValueError("non-matching periodic nodes")
    sst = cfg.get("turbulence")
    info = lp.write_pin_case(case, cell, mesh, "conjugate", n, n_procs=cores, turbulence=sst, wall_term="aligned" in cfg)
    tmp = case / "transient"
    lp.write_pin_case(tmp, cell, mesh, "conjugate", 0, transient=cfg, n_procs=cores, turbulence=sst, wall_term="aligned" in cfg)
    system = case / "system.transient"
    (tmp / "system").rename(system)
    schemes = system / "solid/fvSchemes"
    schemes.write_text(schemes.read_text().replace("limited corrected 0.5", "corrected"))
    if "aligned" in cfg:
        faster_solvers(system)
    # Start just downstream of A, before its next periodic image.
    tip, u = cell.y_m / 2, info["ubar_m_s"]
    box = f"({tip} 0 0) ({tip + 0.3 * cell.s_l_m} {cell.d_m / 2} 1)"
    (system / "fluid/setFieldsDict").write_text(lp._header("setFieldsDict") + f"""
defaultFieldValues ();
regions
(
    boxToCell {{ box {box}; fieldValues ( volVectorFieldValue U ({u} {cfg['kick'] * u} 0) ); }}
);
""")
    startup = study._transient_allrun(info["regions"], cores, n).split("touch transient.started")[0]
    (case / "Allrun").write_text(startup.replace(" || true", "") + "touch transient.started\n" + command(cfg, "log.solver"))
    (case / "setup.json").write_text(json.dumps({"solved_with": cfg, "mesh": mesh, "case": info}, indent=2))


def launch(case):
    cmd = lp.docker_cmd(case, json.loads((case / "setup.json").read_text())["solved_with"]["cores"])
    cmd.insert(2, "--pull=never")
    subprocess.run(cmd, check=True)


def average(series, heat):
    """Rows are step end, R, dp/dx, fluid heat, solid heat, bottom heat, residual, Co.
    A step represents its elapsed time. Split steps straddling a window boundary.
    """
    t, r, dp, fluid, solid, bottom, residual, co = series.T
    if (not np.isfinite(series).all() or len(t) < 2 or t[0] <= 0 or np.any(np.diff(t) <= 0)
            or t[0] >= t[-1] / 2 or heat <= 0):
        raise ValueError("invalid transient series")
    start, split, tail = t[-1] * np.array([0.5, 0.75, 0.9])
    # Include the exact 90% boundary even if a step crosses it.
    edges = np.union1d(t[t > start], [start, split, tail])
    idx = np.searchsorted(t, edges[1:])
    dt = np.diff(edges)

    def mean(v):
        return float(np.average(v[idx], weights=dt))

    drift, flat = {}, {}
    for name, v in (("r_th", r), ("dp", dp)):
        integral = np.cumsum(v[idx] * dt)
        running = integral / (edges[1:] - start)
        early = running[np.searchsorted(edges, split) - 1]
        late = (integral[-1] - early * (split - start)) / (t[-1] - split)
        if early <= 0 or running[-1] <= 0:
            raise ValueError("nonpositive resistance or pressure drop")
        drift[name] = float(abs(late / early - 1))
        flat[name] = float(np.max(np.abs(running[edges[1:] >= tail] / running[-1] - 1)))
    rates = dict(fluid=mean(fluid), solid=-mean(solid), bottom=mean(bottom))
    return dict(window_s=[float(start), float(t[-1])], n_steps=len(t), r_th_k_per_w=mean(r),
                dpdx_pa_per_m=mean(dp), drift=drift, flat_last_10pct=flat, heat_w=rates,
                energy_balance_error=max(abs(v / heat - 1) for v in rates.values()),
                max_final_residual_used=float(np.max(abs(residual[idx]))),
                max_co=float(max(co)), mean_dt_s=float((t[-1] - start) / len(np.unique(idx))))


CASES = ((0.5, 1.0), (0.5, 0.5), (1.0, 1.0))
FINER = ((1.0, 1.0), (1.0, 0.5), (2.0, 1.0))


def key(cfg):
    return f"{cfg['plate']}_mesh{cfg['mesh']:g}_co{cfg['max_co']:g}"


def current(saved, cfg):
    row = saved.get(key(cfg))
    return row if row and row.get("solved_with") == cfg else None


ROUGH_START_S = 0.0161  # one pass at 3.85 L/min


def peak_co(row):
    """Largest Courant number that counts. A run whose first pass used a longer step to get past a rough start may leave that pass out, and nothing more, if it is before the mean (Riccardo, 2027-01-01, investigation 022)."""
    late = row.get("max_co_after_start")
    if late and 0 < late["from_s"] <= min(ROUGH_START_S, row["window_s"][0]):
        return late["max_co"]
    return row["max_co"]


def settled(row):
    return (all(0 < row[k] < math.inf for k in ("r_th_k_per_w", "dpdx_pa_per_m", "mean_dt_s"))
            and 0 < peak_co(row) < 1.5 * row["solved_with"]["max_co"]
            and all(abs(row[metric].get(k, math.inf)) < wide.LIMITS["flat"]
                    for metric in ("drift", "flat_last_10pct") for k in ("r_th", "dp"))
            and wide.settled(wide.gates([row])))


def longest(saved, gap, mesh, co, metal="copper"):
    rows = (current(saved, settings(gap, mesh, co, passes, metal=metal)) for passes in reversed(PASSES))
    return next(filter(None, rows), None)


def judge(saved, gap, metal="copper"):
    for cases in (FINER, CASES):
        rows = [longest(saved, gap, mesh, co, metal) for mesh, co in cases]
        if all(rows):
            break
    else:
        return {"verdict": "not solved"}
    # Meshes and time steps are compared on the plate alone: the interface is the same in both and would hide part of the difference.
    coarse, half_dt, fine = [r["r_th_k_per_w"] for r in rows]
    production = fine + wide.INTERFACE
    if not all(math.isfinite(v) and v > 0 for v in (coarse, half_dt, fine)):
        return {"verdict": "no verdict"}
    plate = METALS[metal][gap]
    measured = wide.measured(plate)[wide.FLOWS[plate][-1]] * 1e-3
    error = production / measured - 1
    gates = {**wide.gates(rows), "mesh": abs(coarse / fine - 1)}
    step = abs(coarse / half_dt - 1)
    ok = (all(map(settled, rows)) and wide.settled(gates) and step < wide.LIMITS["mesh"]
          and rows[1]["mean_dt_s"] <= 0.6 * rows[0]["mean_dt_s"])
    return dict(mesh=cases[-1][0], verdict=("pass" if abs(error) <= wide.LIMITS["error"] else "fail") if ok else "no verdict",
                r_k_per_w=production, measured_k_per_w=measured, error=error, gates=gates, time_step=step)


def read_series(case, cfg):
    """Join each solver invocation to its own base-temperature file, stopping at the next restart.
    Use the final pressure corrector and both enthalpy solves, which share the field name h.
    """
    cell = lp.PinCell(**cfg["cell"])
    logs = {"0": case / "log.solver"}
    logs.update({p.name.removeprefix("log.restart."): p for p in case.glob("log.restart.*")})
    starts = sorted(logs, key=float)
    records = []
    seconds = 0
    previous = 0
    for start, end in zip(starts, [*map(float, starts[1:]), cfg["end_time"]]):
        text = logs[start].read_text()
        if start == starts[-1] and not re.search(r"^End\s*$", text, re.M):
            raise ValueError(f"incomplete solve in {logs[start]}")
        base = iter(foam.parse_dat(case / "postProcessing/solid/baseT" / start / "surfaceFieldValue.dat"))
        clock = 0
        for block in re.split(r"^Region: fluid Courant Number mean:", text, flags=re.M)[1:]:
            stamp = re.search(r"^Time = (\S+)", block, re.M)
            if not stamp:
                continue  # initial Courant report before the time loop
            time = float(stamp[1])
            if time > end and not math.isclose(time, end):
                break
            tb, temperature = next(base, (None, None))
            dt = float(re.search(r"deltaT = (\S+)", block)[1])
            if tb != time or not math.isclose(time - previous, dt, abs_tol=1e-9):
                raise ValueError(f"misaligned or missing step at {time}")
            previous = time
            monitor = re.search(r"L3MON bulkT (\S+) flow (\S+) sink (\S+)", block)
            if not (math.isclose(float(monitor[2]), cell.cell_flow_m3_s, rel_tol=1e-6)
                    and math.isclose(float(monitor[3]), cell.cell_heat_w)):
                raise ValueError(f"wrong flow or sink at {time}")
            r = lp.r_th_pins(cell, temperature, float(monitor[1]))
            dp = float(re.findall(r"pressure gradient = (\S+)", block)[-1])
            rates = dict(re.findall(r"min/max/integ\((\w+)\) = \S+, \S+, (\S+)", block))
            fluid, solid = block.split("Solving for solid region solid")
            pattern = r"Solving for (\w+), Initial residual = \S+, Final residual = ([^,]+),"
            final = dict(re.findall(pattern, fluid))
            residuals = [float(final[k]) for k in ("Ux", "Uy", "Uz", "p_rgh", "h", "rho") if k != "rho" or k in final]
            residuals.append(float(dict(re.findall(pattern, solid))["h"]))
            clock = float(re.search(r"ClockTime = (\S+)", block)[1])
            records.append([time, r, dp, float(rates["fluid_to_solid"]), float(rates["solid_to_fluid"]),
                            float(rates["bottom"]), np.max(np.abs(residuals)), float(block.split()[2])])
        if not math.isclose(previous, end):
            raise ValueError(f"missing end of segment at {end}")
        seconds += clock
    return np.asarray(records), seconds


def only_long_cells(log):
    """checkMesh stopped on one item, the aspect ratio. The mesh of 024 has such cells in the copper, where nothing flows, and the three sizes of 024 show what they do to the answer."""
    return "High aspect ratio cells" in log and "Failed 1 mesh checks" in log


def analyse(case, cfg):
    series, seconds = read_series(case, cfg)
    cell = lp.PinCell(**cfg["cell"])
    logs = {r: (case / f"log.checkMesh.{r}").read_text() for r in ("fluid", "solid")}
    quality = {r: foam.parse_check_mesh(log) for r, log in logs.items()}
    if not (quality["fluid"]["mesh_ok"] and (quality["solid"]["mesh_ok"] or ("aligned" in cfg and only_long_cells(logs["solid"])))):
        raise ValueError(f"checkMesh failed: {quality}")
    result = average(series, cell.cell_heat_w)
    return dict(**result, solved_with=cfg, n_cells=int(sum(q["cells"] for q in quality.values())),
                mesh_quality=quality, seconds=seconds, seconds_per_step=seconds / len(series),
                re_d_max=cell.re_d_max, heat_applied_w=cell.cell_heat_w)


def save(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n")
    tmp.replace(path)


def resume(case, cfg):
    """Restart only after decomposition, without reapplying the wake perturbation."""
    times = []
    for rank in range(cfg["cores"]):
        dirs = (case / f"processor{rank}").iterdir()
        times.append(max((p.name for p in dirs if p.is_dir() and p.name[0].isdigit()), key=float))
    if len(set(times)) != 1:
        raise ValueError(f"inconsistent MPI checkpoints: {times}")
    start = times[0]
    if math.isclose(float(start), cfg["end_time"]):
        return  # solver finished but the driver was interrupted before saving
    control = case / "system/controlDict"
    control.write_text(re.sub(r"^endTime\s+[^;]+;", f"endTime {cfg['end_time']};", control.read_text(), flags=re.M))
    log = f"log.restart.{start}" if float(start) else "log.solver"
    # OpenFOAM keeps an old series and writes the new one beside it under another name.
    stale = case / "postProcessing/solid/baseT" / start
    if stale.exists():
        stale.rename(case / f"baseT.stale.{start}.{time.time_ns()}")
    # v2406 writes the forcing gradient in the region but looks in the time directory on restart.
    script = "set -e\ncd /case\n"
    if float(start):
        script += f'for d in processor*/{start}; do cp "$d/fluid/uniform/meanFlowProperties" "$d/uniform/"; done\n'
    (case / "Allrun").write_text(script + command(cfg, log))
    launch(case)


def clean(case, cfg):
    """Before a restart, go back to the last checkpoint that every rank wrote completely, and set aside what came after it.
    The solver prints ExecutionTime only after it has written a step, so a step with that line is whole. The last one also needs the End line.
    Not part of `builders`: it picks where to go on, not what is solved.
    """
    logs = {"0": case / "log.solver", **{p.name.removeprefix("log.restart."): p for p in case.glob("log.restart.*")}}
    whole, ended = {"0"}, False
    starts = sorted(logs, key=float)
    # A log speaks for its own stretch only: what it wrote after the next restart has been written again since.
    for path, until in zip((logs[s] for s in starts), [*map(float, starts[1:]), math.inf]):
        text = path.read_text() if path.exists() else ""
        for block in re.split(r"^Time = ", text, flags=re.M)[1:]:
            if re.search(r"^ExecutionTime = .*ClockTime", block, re.M) and (float(block.split(maxsplit=1)[0]) <= until):
                whole.add(block.split(maxsplit=1)[0])
        ended = bool(re.search(r"^End\s*$", text, re.M))  # of the last log: an End before an extension says nothing
    if not ended:
        whole = {t for t in whole if not math.isclose(float(t), cfg["end_time"])}
    ranks = [case / f"processor{r}" for r in range(cfg["cores"])]
    times = [{d.name for d in rank.iterdir() if d.is_dir() and d.name[0].isdigit()} for rank in ranks]
    good = set.intersection(whole, *times)
    if not good:
        raise ValueError(f"no complete checkpoint in {case}")
    start = max(good, key=float)
    aside = case / f"aside.{time.time_ns()}"
    old = [rank / t for rank, found in zip(ranks, times) for t in found if float(t) > float(start)]
    old += [path for s, path in logs.items() if float(s) > float(start) and path.exists()]
    old += [d for d in (case / "postProcessing/solid/baseT").glob("*") if float(d.name) > float(start)]
    for path in old:
        to = aside / path.relative_to(case)
        to.parent.mkdir(parents=True, exist_ok=True)
        path.rename(to)
    if (case / "system.transient/controlDict").exists():  # an interrupted edit may have left half a file
        (case / "system/controlDict").write_text((case / "system.transient/controlDict").read_text())
    return start


def solve(cfg):
    name = key(cfg)
    saved = json.loads(OUT.read_text()) if OUT.exists() else {}
    if not cfg["smoke"]:
        for passes in PASSES:
            other = {**cfg, "end_time": cfg["pass_s"] * passes}
            if other["end_time"] >= cfg["end_time"] and current(saved, other):
                print(f"{name}: already saved ({passes} passes)", flush=True)
                return
    case = ROOT / ("smoke" if cfg["smoke"] else "") / name.replace(", ", "_").replace(" ", "-")
    print(f"{case}, {cfg['end_time']:.6g} s", flush=True)
    setup = case / "setup.json"
    try:
        old = json.loads(setup.read_text())["solved_with"]
    except (FileNotFoundError, ValueError):
        old = {}
    if (case / "transient.started").exists() and {**old, "end_time": cfg["end_time"]} == cfg:
        cfg = {**cfg, "end_time": max(old["end_time"], cfg["end_time"])}
        save(setup, {**json.loads(setup.read_text()), "solved_with": cfg})
        clean(case, cfg)
        resume(case, cfg)
    else:
        if case.exists():
            case.rename(case.with_name(f"{case.name}.previous-{time.time_ns()}"))
        prepare(case, cfg)
        launch(case)
    row = analyse(case, cfg)
    save(case / "results.json", row)
    if not cfg["smoke"]:
        saved = json.loads(OUT.read_text()) if OUT.exists() else {}  # another slot width may have finished meanwhile
        saved[name] = row
        save(OUT, saved)
    report(row)


def report(row):
    cfg = row["solved_with"]
    status = "smoke only" if cfg["smoke"] else ("settled" if settled(row) else "NOT settled")
    print(f"{key(cfg)}: {status}, {row['n_steps']} steps, {row.get('seconds_per_step', 0):.3g} s/step, "
          f"mean R with interface {1000 * (row['r_th_k_per_w'] + wide.INTERFACE):.4g} mK/W, "
          f"drift {row['drift']}, gates {wide.gates([row])}, peak Co {row['max_co']:.3g}", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    action = ap.add_mutually_exclusive_group()
    action.add_argument("--run", action="store_true", help="run serially, four MPI ranks per case")
    action.add_argument("--smoke", action="store_true", help="2 ms only, excluded from the comparison")
    ap.add_argument("--gap", type=float, choices=PLATES, help="slot width in mm, default both")
    ap.add_argument("--metal", choices=METALS, default="copper")
    ap.add_argument("--mesh", type=float, choices=WARM, help="default 0.5 and 1, half-size only for smoke")
    ap.add_argument("--co", type=float, choices=(0.5, 1), help="default every target the mesh needs")
    ap.add_argument("--passes", type=int, choices=PASSES, default=20)
    args = ap.parse_args()
    gaps = PLATES if args.gap is None else [args.gap]
    if args.run or args.smoke:
        pool = CASES if args.mesh is None else sorted({*CASES, *FINER}, key=lambda x: (x[0], -x[1]))
        cases = [(m, c) for m, c in pool if args.mesh in (None, m) and args.co in (None, c)
                 and (not args.smoke or (m, c) == CASES[0])]
        if not cases:
            ap.error("unsupported mesh and Courant target")
        for m, co in cases:
            for gap in gaps:
                solve(settings(gap, m, co, args.passes, args.smoke, args.metal))
    if not args.smoke:
        saved = json.loads(OUT.read_text()) if OUT.exists() else {}
        for gap in gaps:
            if not args.run:
                for mesh, co in sorted({*CASES, *FINER}):
                    if row := longest(saved, gap, mesh, co, args.metal):
                        report(row)
            print(f"{METALS[args.metal][gap]}, high flow only: {judge(saved, gap, args.metal)}")


if __name__ == "__main__":
    main()
