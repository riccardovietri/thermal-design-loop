"""Second round of level3_channel_heat.py (investigation 025): does the heat transfer stop rising with the mesh when omega follows its exact wall law next to the wall?

    uv run python validation/level3_channel_heat_omega.py          # judge the saved result with the rule of the first round (seconds, no solver)
    uv run python validation/level3_channel_heat_omega.py --run    # solve again (Docker, four solves at a time on one core each, about 11 min)

Same cases, meshes, schemes and judge. The one change: in every cell whose centre is closer to the wall than ZONE wall units, omega is set to 6 nu / (0.075 y^2). OpenFOAM does that in the
first cell only. The distance is fixed in metres from the published friction, so it is the same on all meshes of a case.

As solved, the laminar case on the middle mesh missed the residual limit: k was still falling after 8000 iterations. `--longer` solves that mesh again with 24000 and saves it in a
file of its own. The first verdict stays in the printout, beside the one with the longer solve.
"""
import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from validation import level3_channel_heat as heat  # noqa: E402
from validation import level3_channel_sst as sst  # noqa: E402

OUT = Path(__file__).with_suffix(".json")
LONGER = OUT.with_name(OUT.stem + "_longer.json")
FOLDER, ZONE, BETA1 = "channel_heat_omega", 2.5, 0.075  # ZONE in wall units


def zone_m(name: str, zone: float = ZONE) -> float:
    """Distance from the wall below which omega is set, in metres."""
    return zone * sst.HALF_M / heat.CASES[name][2]


def wall_law(nu: float, below_m: float) -> str:
    """fvOptions entry. The wall function still sets the first cell afterwards, to the same law plus a part from k that is negligible there."""
    return f"""
omegaWallLaw
{{
    type            scalarCodedSource;
    selectionMode   all;
    fields          (omega);
    name            omegaWallLaw;
    codeInclude
    #{{
        #include "wallDist.H"
    #}};
    codeCorrect
    #{{
        return;  // left empty, OpenFOAM stops with "not implemented"
    #}};
    codeAddSup
    #{{
        return;  // left empty, OpenFOAM stops with "not implemented"
    #}};
    codeAddSupRho
    #{{
        return;  // left empty, OpenFOAM stops with "not implemented"
    #}};
    codeConstrain
    #{{
        const scalarField& y = wallDist::New(mesh_).y().primitiveField();
        DynamicList<label> cells;
        DynamicList<scalar> values;
        forAll(y, i)
        {{
            if (y[i] < {below_m!r}) {{ cells.append(i); values.append({6 * nu / BETA1!r}/sqr(y[i])); }}
        }}
        eqn.setValues(cells, values);
    #}};
}}
"""


def change(case: Path, name: str) -> None:
    f = case / "constant/fluid/fvOptions"
    f.write_text(f.read_text() + wall_law(sst.MU / sst.RHO, zone_m(name)))


def with_longer(saved: dict, longer: dict) -> dict:
    """The saved result with the longer laminar solve in place of the unfinished one."""
    return {**saved, "laminar_pr7": {p: {**rows, "2": longer[p]} for p, rows in saved["laminar_pr7"].items()}}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", action="store_true", help="solve again (Docker)")
    ap.add_argument("--longer", action="store_true", help="solve the laminar case on the middle mesh with 24000 iterations (Docker, about 1 min)")
    a = ap.parse_args()
    if a.longer:
        with ThreadPoolExecutor(2) as pool:
            rows = pool.map(lambda p: heat.solve("laminar_pr7", p, 2, FOLDER + "_longer", change, 24000), heat.PRT)
        LONGER.write_text(json.dumps(dict(zip(heat.PRT, rows)), indent=1) + "\n")
    if a.run:
        heat.run(OUT, list(heat.CASES), heat.MESHES, lambda n, p, m: heat.solve(n, p, m, FOLDER, change))
    saved = json.loads(OUT.read_text())
    heat.report(saved)
    if LONGER.exists():
        print("\nWith the longer solve of the laminar case on the middle mesh:")
        heat.report(with_longer(saved, json.loads(LONGER.read_text())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
