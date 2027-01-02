"""The points read off the thesis of Siu-Ho (2007), for investigation 020."""
import json
from pathlib import Path

D = json.loads((Path(__file__).parents[1] / "validation/square_pins_data.json").read_text())


def test_the_same_readings_agree_between_the_two_figures():
    at = D["base_by_position_inlet_30_g_420"]
    for i, (q, t) in enumerate(at["5.0"]):
        q2, t2 = D["first_position_inlet_30"]["420"][i]
        q3, mean = D["w_ave_inlet_30"]["420"][i]
        assert abs(t - t2) < 0.5 and max(abs(q - q2), abs(q - q3)) < 0.6
        assert abs(sum(at[z][i][1] for z in at) / 3 - mean) < 0.5


def test_the_copper_is_hotter_than_the_water_at_every_sensor():
    """Heat balance with the mass flow of the thesis. A wrong axis or a mixed-up marker would break it."""
    length, width, cp = D["geometry_mm"]["base"][1], D["geometry_mm"]["base"][0], 4.18
    for z, rows in D["base_by_position_inlet_30_g_420"].items():
        for q, t in rows:
            rise = q * width * float(z) / 100 / (420 * D["flow_area_mm2"] * 1e-3 * cp)
            assert 2 < t - 30 - rise < 25
    for inlet in (30, 60):
        for series in D[f"w_ave_inlet_{inlet}"].values():
            temps = [t for _, t in series]
            assert temps == sorted(temps) and temps[0] > inlet
    assert length == 33.8
