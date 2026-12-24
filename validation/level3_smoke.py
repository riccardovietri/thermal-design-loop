"""Does OpenFOAM work on this machine, and does it still give the committed 3D numbers? About 40 s after the image is pulled.

    uv run python validation/level3_smoke.py

Solves the Level 1 recommended design on the coarse and production meshes and compares R_th and ΔP with
examples/output/level3_straight_validation/results.json. Writes only to a temporary directory. This is a repeatability check:
the accuracy gates (G1 to G4, with the fine mesh) are in validation/level3_straight.py.
"""
import json
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from level3 import straight  # noqa: E402
from tools.fluids import fluid_props  # noqa: E402

TOLERANCE = 1e-4  # relative; the solves converge to residuals below 1e-10, so a larger change is a real one


def main() -> int:
    level1 = json.loads(straight.LEVEL1.read_text())
    committed = json.loads((straight.OUT / "results.json").read_text())
    did = level1["recommended"]
    if did not in committed["designs"]:
        print(f"STALE: no committed 3D result for the Level 1 recommendation {did}")
        return 1
    req = straight.requirements(level1)
    cell = straight.unit_cell(straight.reference(level1, did)[0], req, fluid_props(req.coolant, req.inlet_temp_c))
    ok = True
    with tempfile.TemporaryDirectory(prefix="level3_smoke_") as tmp, ThreadPoolExecutor(2) as pool:
        for res in pool.map(lambda level: straight.run_case(cell, level, Path(tmp)), (0, straight.PRODUCTION)):
            ref = committed["designs"][did]["levels"][str(res["level"])]
            for key in ("r_th_k_per_w", "dp_pa"):
                diff = res[key] / ref[key] - 1
                passed = abs(diff) < TOLERANCE
                ok &= passed
                print(f"level {res['level']} {key}: {res[key]:.6g}, committed {ref[key]:.6g} ({100 * diff:+.4f}%) {'pass' if passed else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
