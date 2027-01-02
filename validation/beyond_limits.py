"""What the limits for making the fins cost: the search of run_plate.py again, with those limits loosened.

    uv run python validation/beyond_limits.py

The pick is as tall as allowed and as slender as allowed, so the search stopped at the limits and not at a best shape of its own. This
asks how much cooler the plate would get past them. Same solver, pressure limit and even 1 kW as the pick. It does not change the pick.
"""
import json
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import run_plate  # noqa: E402
from tools.fluids import fluid_props  # noqa: E402

OUT = Path(__file__).with_suffix(".json")
LOOSER = {"as set": {}, "height only": {"max_height_m": 0.008}, "ratio only": {"max_aspect": 30}, "both": {"max_height_m": 0.008, "max_aspect": 40}}


def main() -> int:
    cfg = run_plate.load(ROOT / "examples/plate_1kw.yaml")
    p = cfg.problem
    fluid, out, solved = fluid_props(p.coolant, p.inlet_temp_c), {}, {}
    with tempfile.TemporaryDirectory() as tmp, ProcessPoolExecutor(4) as pool:
        def solve(rows):
            todo = [r for r in rows if r["design_id"] not in solved]
            for s in pool.map(run_plate._solve, [(r, p, fluid, Path(tmp) / r["design_id"]) for r in todo]):
                solved[s["design_id"]] = s
            return [solved[r["design_id"]] for r in rows]

        for name, change in LOOSER.items():
            limits = {**cfg.limits, **change}
            best = run_plate.search(run_plate.fins(p, limits, fluid), p.fin_dp_pa, solve)
            hottest = p.inlet_temp_c + p.heat_load_w * run_plate.case(cfg, fluid, cfg.sources["even"], "side", best["h_eff_w_m2k"])["hottest"]
            out[name] = {"max_height_mm": 1e3 * limits["max_height_m"], "max_ratio": limits["max_aspect"], "gap_mm": 1e3 * best["gap_m"],
                         "fin_mm": 1e3 * best["fin_m"], "height_mm": 1e3 * best["height_m"], "dp_kpa": best["dp_pa"] / 1e3, "hottest_c": hottest}
            out[name] = {k: round(v, 3) for k, v in out[name].items()}
            print(f"{name:12s}", out[name])
    OUT.write_text(json.dumps(out, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
