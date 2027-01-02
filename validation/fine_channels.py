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

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.fluids import fluid_props  # noqa: E402
from tools.screen_1d import effective_nu_factor, nu_h1  # noqa: E402

OUT, MEASURED = Path(__file__).with_suffix(".json"), Path(__file__).with_name("fine_channels_measured.json")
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


def judge(measured: dict, curves: dict) -> dict:
    """The rule of investigation 007 on the 0.194 mm channel: the two readings agree within 5%, the mean absolute error up to Re 1,500 is at most 10% and no point is off by more than 17%.
    The paper does not give the water temperature, so the saved prediction is judged at each of the three it was made for."""
    points, other = measured["channels"][0]["vector"], measured["channels"][0]["image"]
    apart = max(max(abs(a / b - 1) for a, b in zip(p, q)) for p, q in zip(points, other)) if len(points) == len(other) else math.inf
    out = {"readings_apart": apart, "at_c": {}}
    for t, curve in curves.items():
        re, nu = zip(*curve)
        err = [float(np.interp(r, re, nu)) / n - 1 for r, n in points if r <= RE_MAX]
        out["at_c"][t] = {"points": len(err), "mean_abs": sum(map(abs, err)) / len(err), "mean": sum(err) / len(err), "worst": max(err, key=abs)}
    ok = [v["mean_abs"] <= MEAN_LIMIT and abs(v["worst"]) <= POINT_LIMIT for v in out["at_c"].values()]
    return {**out, "verdict": "no verdict" if apart > 0.05 or len(set(ok)) > 1 else "pass" if ok[0] else "fail"}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--predict", action="store_true")
    if ap.parse_args().predict:
        curve = {str(t): [[re, round(nusselt(re, mean_water_c=t), 3)] for re in range(200, 2600, 100)] for t in (25, 35, 45)}
        OUT.write_text(json.dumps({"channel_mm": [WIDTH_MM, DEPTH_MM, LENGTH_MM], "nusselt_by_mean_water_c": curve}, indent=1) + "\n")
        for t, c in curve.items():
            print(t, [p for p in c if p[0] % 500 == 0])
        return 0
    measured = json.loads(MEASURED.read_text())
    v = judge(measured, json.loads(OUT.read_text())["nusselt_by_mean_water_c"])
    print(f"0.194 mm channels, Re up to {RE_MAX}, {v['at_c']['35']['points']} points. The two readings are at most {100 * v['readings_apart']:.2f}% apart")
    for t, r in v["at_c"].items():
        print(f"  water at {t} C: prediction off by {100 * r['mean']:+.1f}% on average, {100 * r['worst']:+.1f}% at worst (limits {100 * MEAN_LIMIT:.0f}% and {100 * POINT_LIMIT:.0f}%)")
    print(f"Verdict: {v['verdict']}")
    print("Reported only, one reading, water at 35 C:")
    for c in measured["channels"][1:]:
        err = [nusselt(r, c["width_mm"], c["depth_mm"]) / n - 1 for r, n in c["vector"] if r <= RE_MAX]
        print(f"  {c['width_mm']:.3f} mm: {100 * sum(err) / len(err):+.1f}% on average, {100 * max(err, key=abs):+.1f}% at worst, {len(err)} points")
    return 0


if __name__ == "__main__":
    sys.exit(main())
