"""Heat transfer in copper channels as fine as the ones we picked, against Lee, Garimella and Liu (2005) (investigation 007).

    uv run python validation/fine_channels.py              # compare the saved prediction with the points read off figure 7
    uv run python validation/fine_channels.py --predict    # write the prediction (done and committed before any point was read)

The prediction is the laminar one behind the pick: the developed value for the channel shape, corrected for flow that is still developing (tools/screen_1d.py). Nothing is fitted.
It checks how well heat gets from the wall into the water. It does not check the fins, the base or the interface.
"""
import argparse
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.fluids import fluid_props  # noqa: E402
from tools.screen_1d import effective_nu_factor, nu_h1  # noqa: E402

OUT = Path(__file__).with_suffix(".json")
WIDTH_MM, DEPTH_MM, LENGTH_MM = 0.194, 0.884, 25.4
RE_MAX, MEAN_LIMIT, POINT_LIMIT = 1500, 0.10, 0.17


def nusselt(re: float, width_mm: float = WIDTH_MM, depth_mm: float = DEPTH_MM, mean_water_c: float = 35.0) -> float:
    """Average over the length, on the hydraulic diameter, all four walls heated alike."""
    f = fluid_props("water", mean_water_c)
    w, h = sorted((width_mm, depth_mm))
    dh, root_a, pr = 2 * w * h / (w + h), math.sqrt(w * h), f.cp * f.mu / f.k
    l_star = LENGTH_MM / root_a / (re * root_a / dh * pr)
    developed = nu_h1(w / h)
    return developed * effective_nu_factor(w / h, l_star, pr, nu_fd=developed * root_a / dh)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--predict", action="store_true")
    if ap.parse_args().predict:
        curve = {str(t): [[re, round(nusselt(re, mean_water_c=t), 3)] for re in range(200, 2600, 100)] for t in (25, 35, 45)}
        OUT.write_text(json.dumps({"channel_mm": [WIDTH_MM, DEPTH_MM, LENGTH_MM], "nusselt_by_mean_water_c": curve}, indent=1) + "\n")
        for t, c in curve.items():
            print(t, [p for p in c if p[0] % 500 == 0])
        return 0
    print("no measured points yet")
    return 1


if __name__ == "__main__":
    sys.exit(main())
