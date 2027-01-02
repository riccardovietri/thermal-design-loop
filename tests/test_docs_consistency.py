"""Published text (README.md, docs/notes/first-study.md, docs/index.html, the heated-width row of docs/ASSUMPTIONS.md) against the committed results.

Every expected number is derived from the committed results files (or, for the screen counts, from re-running the analytic
1D screen on the committed requirements file, as `run_study.py --plot-only` does). Nothing the study produces is hard-coded
here except the short list of superseded values that must not reappear.

How a check works: a claim is a regex for one published sentence, table row or cell, with every number in it captured as a
complete numeric token (no digit or decimal point directly before or after). Each claim must occur at least a set number of
times, and in every occurrence each captured number must equal the value from the results rounded to the precision the text
prints (rounded up, for error bounds). Two generic checks cover every "R mK/W at P kPa" pair and every table row that names a
straight-fin geometry. `failures(texts)` takes the text as an argument, so the mutation tests at the end corrupt an in-memory
copy and show that each corruption is caught.
"""
import json
import math
import re
from html.parser import HTMLParser
from functools import lru_cache
from pathlib import Path

import pytest

from validation import fine_channels, hotspots, level3_diamond_pins, level3_square_pins, measured_plates, square_pins_block
from validation import level3_diamond_pins_transient as pins_in_time
from validation.level1_conjugate import GATE_PCT

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "examples" / "output"
TEXT = {"README.md": ROOT / "README.md", "docs/notes/first-study.md": ROOT / "docs" / "notes" / "first-study.md", "docs/index.html": ROOT / "docs" / "index.html",
        "docs/ASSUMPTIONS.md": ROOT / "docs" / "ASSUMPTIONS.md"}
PUBLISHED = ("README.md", "docs/notes/first-study.md", "docs/index.html")
FIRST_STUDY = ("docs/notes/first-study.md",)  # the page about the 60 x 60 mm study; the other two are about the representative plate
OTHER_BASE_MM = 0.07  # Radmard et al. give the split-flow base as 0.7 mm in a table (used) and 0.07 mm in the text (docs/ASSUMPTIONS.md)
SUPERSEDED = ("14.93", "672", "258")  # values of earlier studies that must not reappear in the published text

# A complete numeric token (4,485 or 0.39 or 18 or -1.0 / \u22121.0 with its sign), never part of a longer number or a
# name such as 1D or PG25.
N = r"(?<![\w.,\-\u2212])([-\u2212]?(?:\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?))(?![\d])(?!\.\d)(?![A-Za-z])"


def _json(path: Path):
    return json.loads(path.read_text())


@lru_cache(maxsize=None)
def ctx() -> dict:
    from run_study import load
    from tools.fluids import fluid_props
    from tools.screen_1d import screen_1d

    l1 = _json(OUT / "gpu_coldplate" / "results.json")
    pv = _json(OUT / "level2_planview" / "results.json")
    _, req, space, _ = load(ROOT / "examples" / "gpu_coldplate.yaml")
    sweep = screen_1d(req, fluid_props(req.coolant, req.inlet_temp_c), space)
    return {"plate": _json(OUT / "plate_1kw" / "results.json"), "plate_3d": _json(ROOT / "validation" / "level3_plate.json"),
            "measured": {r["id"]: r for r in measured_plates.compare(_json(measured_plates.OUT))}, "measured_order": measured_plates.order(_json(measured_plates.OUT)),
            "measured_saved": _json(measured_plates.OUT), "hot": _json(hotspots.OUT), "pins_3d": level3_diamond_pins.latest(_json(level3_diamond_pins.OUT)),
            "pins_on_plate": _json(OUT / "level3_pins_on_plate" / "results.json")["plates"],
            "l1": l1, "pv": pv, "en": _json(OUT / "entrance_effects" / "results.json"),
            "jets": _json(OUT / "level2_slot_jet" / "results.json"),
            "fields": _json(OUT / "level2_planview" / "fields.json"),
            "g3": _json(ROOT / "validation" / "level2_planview_straight.json"),
            "duct": _json(ROOT / "validation" / "duct_fully_developed.json"),
            "l2_entrance": _json(ROOT / "validation" / "level2_thermal_entrance.json"),
            "l3": _json(OUT / "level3_pins_vs_straight" / "results.json"),
            "l3s": _json(OUT / "level3_straight_validation" / "results.json"),
            "l3h": _json(OUT / "level3_pins_vs_straight" / "height_profiles.json"),
            "req": req, "n_sweep": len(sweep), "n_feasible": sum(s.feasible for s in sweep),
            "by_id": {d["cfd"]["design_id"]: d for d in l1["designs"]},
            "pv_by_id": {d["design_id"]: d for d in pv["designs"] if d.get("status") == "converged"}}


# ---------------------------------------------------------------- derived quantities
def rec(c):
    return c["by_id"][c["l1"]["recommended"]]


def geom(d):
    g = d["one_d"]["design"]
    return [g["w_ch_m"] * 1e3, g["t_fin_m"] * 1e3, g["h_fin_m"] * 1e3]


def rp(d):
    return [d["cfd"]["r_th_k_per_w"] * 1e3, d["cfd"]["dp_pa"] / 1e3]


def margin(c, r_k_per_w):
    return 100 * (1 - r_k_per_w / c["l1"]["r_th_objective_k_per_w"])


def objective_mk(c):
    return c["l1"]["r_th_objective_k_per_w"] * 1e3


def flow(c, q):
    return next(x for x in c["l1"]["flow_sensitivity"] if abs(x["flow_lpm"] - q) < 1e-9)


def n_cfd(c):
    return len(c["l1"]["designs"])


def wetted_ratios(c):
    """Heated wetted area (channel floor plus both fin sides) over the modelled heated footprint (n x pitch x length)."""
    out = {}
    for i, d in c["by_id"].items():
        g = d["one_d"]["design"]
        out[i] = (g["w_ch_m"] + 2 * g["h_fin_m"]) / (g["w_ch_m"] + g["t_fin_m"])
    return out


def heated_width_mm(c):
    g, n = rec(c)["one_d"]["design"], rec(c)["one_d"]["n_channels"]
    return n * (g["w_ch_m"] + g["t_fin_m"]) * 1e3


def entrance_rec(c):
    en = c["en"]
    return next(r for r in en["one_d"] if r["design_id"] == en["level1_recommended"])["cfd_anchored"]


def entrance_resolved(c, k):
    """k = 0: the widest channel (first resolved design); 'rec': the recommended design."""
    res = c["en"]["resolved"]
    return next(r for r in res if r["design_id"] == c["en"]["level1_recommended"]) if k == "rec" else res[k]


def step_return(steps, frm, to):
    st = next(s for s in steps if s["from"] == frm)
    return next(e["return"] for e in st["returns"] if e["to"] == to)


def walk_return(c, design_id):
    """Return shown for a walk-table row: to the design moved to, or the best return to any further design at the stop."""
    st = next(s for s in c["l1"]["selection_steps"] if s["from"] == design_id)
    if st["to"] is None:
        return max(e["return"] for e in st["returns"])
    return next(e["return"] for e in st["returns"] if e["to"] == st["to"])


def last_step_returns(c):
    """Return of the last step into the pick, fully developed and on entrance-corrected values."""
    pick = c["l1"]["recommended"]
    frm = next(st["from"] for st in c["l1"]["selection_steps"] if st["to"] == pick)
    return [step_return(c["l1"]["selection_steps"], frm, pick), step_return(c["en"]["selection_core"]["steps"], frm, pick)]


def cutoff_groups(c):
    rows, (lo, hi) = c["l1"]["cutoff_sensitivity"], c["l1"]["cutoff_stable_range"]
    above = [r for r in rows if r["cutoff"] > hi + 1e-9]
    assert len({r["recommended"] for r in above}) == 1, "cut-offs above the stable range no longer pick one design"
    below, seen = [], []
    for r in sorted((r for r in rows if r["cutoff"] < lo - 1e-9), key=lambda r: -r["cutoff"]):
        if r["recommended"] not in seen:
            seen.append(r["recommended"])
            below.append(r)
    return lo, hi, above, below


def pv_sel(c, topology=None):
    s = c["pv"]["summary"]
    return s["recommended"] if topology is None else s["per_topology"][topology]["recommended"]


def pv_params(c, topology=None):
    return c["pv_by_id"][pv_sel(c, topology)["design_id"]]["params_mm"]


def pv_rp(c, design_id):
    r = c["pv_by_id"][design_id]["result"]
    return [r["r_th_k_per_w"] * 1e3, r["dp_pa"] / 1e3]


def pv_pick_rp(c, topology=None):
    return pv_rp(c, pv_sel(c, topology)["design_id"])


def vs_straight(c, *topologies):
    rows = [v for v in c["pv"]["summary"]["vs_straight_front"] if v["topology"] in topologies]
    diffs = [abs(v["difference_pct"]) for v in rows]
    return [min(diffs), max(diffs), min(v["dp_pa"] for v in rows) / 1e3, max(v["dp_pa"] for v in rows) / 1e3]


def best_jet(c):
    b = min(c["jets"], key=lambda x: x["result"]["r_th_k_per_w"])["result"]
    return [b["r_th_k_per_w"] * 1e3, b["dp_pa"] / 1e3]


def duct_max_pct(c):
    finest = {}
    for r in c["duct"]:
        if r["alpha"] not in finest or r["h"] < finest[r["alpha"]]["h"]:
            finest[r["alpha"]] = r
    return max(max(abs(r["f_re_err_pct"]), abs(r["nu_err_pct"])) for r in finest.values())


def ns_energy_max_pct(c):
    return 100 * max(abs(c["pv"]["summary"]["max_energy_balance_error"]), abs(c["l2_entrance"]["energy_balance_error"]))


def bias(c):
    """Plan view below the Level 1 CFD on the recommended straight design, in % (R_th, ΔP)."""
    return [-100 * c["g3"]["g3_r_th_k_per_w"]["difference"], -100 * c["g3"]["g3_dp_pa"]["difference"]]


def l3_straight(c):
    """3D production mesh against the Level 1 CFD, in % (R_th, ΔP), per straight design, recommended design first."""
    ds = c["l3s"]["designs"]
    prod = str(next(k for k, v in c["l3s"]["mesh_levels"].items() if v == 2))
    order = [c["l3s"]["recommended"]] + [k for k in ds if k != c["l3s"]["recommended"]]
    return [[100 * (ds[k]["levels"][prod][q] / ds[k]["level1_cfd"][q] - 1) for q in ("r_th_k_per_w", "dp_pa")] for k in order]


def l3_straight_bounds(c):
    return [up(max(abs(d[0]) for d in l3_straight(c))), up(max(abs(d[1]) for d in l3_straight(c)))]


def l3_plate_bounds(c):
    """3D production mesh against the Level 1 CFD for the fins of the representative plate, in % (R_th, ΔP)."""
    p, ref = c["plate_3d"]["levels"]["1"], c["plate_3d"]["level1"]
    return [up(100 * abs(p[k] / ref[k] - 1)) for k in ("r_th_k_per_w", "dp_pa")]


def l3_pins(c):
    """Pins against straight fins at equal ΔP in 3D, in %, in the order the text gives them: worse, worst, better."""
    d = sorted(p["vs_straight_3d_pct"] for p in c["l3"]["pins"])
    assert d[0] < 0 < d[1] < d[2], "the published sentence (two designs worse, one better) no longer fits the 3D results"
    return [d[1], d[2], -d[0]]


def l3_floor(c):
    f3 = [100 * p["heat_split"]["floor_fraction"] for p in c["l3"]["pins"]]
    fp = [100 * p["planview"]["floor_fraction"] for p in c["l3"]["pins"]]
    return [min(fp), max(fp), min(f3), max(f3)]


def l3_profile(c):
    """Coolant next to the floor above its mean (pins), and the fin wall's fall from root to tip (pins, straight), in K."""
    pin = c["l3h"][c["l3"]["pick"]]
    st = next(v for k, v in c["l3h"].items() if k != c["l3"]["pick"])
    return [pin["t_coolant_k"][0], pin["t_wall_k"][0] - pin["t_wall_k"][-1], st["t_wall_k"][0] - st["t_wall_k"][-1]]


def l3_pin_size(c):
    assert len({(p["params_mm"]["h_fin"], p["params_mm"]["d"]) for p in c["l3"]["pins"]}) == 1
    return [c["l3"]["pins"][0]["params_mm"]["h_fin"], c["l3"]["pins"][0]["params_mm"]["d"]]


def rise_k(c):
    return c["req"].r_th_threshold_k_per_w * c["req"].heat_load_w


def up(v):
    """An error bound: compared after rounding up to the printed precision."""
    return ("ceil", v)


def _by_geometry(c, g):
    """Level 1 CFD design whose geometry equals the captured (w, t, h) strings at their printed precision."""
    hits = [d for d in c["by_id"].values() if all(agrees(s, v) for s, v in zip(g, geom(d)))]
    return hits[0] if len(hits) == 1 else None


def _flow_row(c, g):
    f = flow(c, float(g[0]))
    return [f["flow_lpm"], f["dp_pa"] / 1e3, f["r_th_k_per_w"] * 1e3, f["base_avg_temp_c"], f["base_max_temp_c"]]






def _cutoff_readme(c, g):
    lo, hi, above, _ = cutoff_groups(c)
    d = c["by_id"][above[0]["recommended"]]
    return [lo, hi, above[0]["cutoff"], geom(d)[0], rp(d)[1]]


def _cutoff_index(c, g):
    lo, hi, above, below = cutoff_groups(c)
    d = c["by_id"][above[0]["recommended"]]
    return ([rp(rec(c))[1], lo, hi, rp(d)[1], geom(d)[0], rp(d)[0], above[0]["cutoff"], above[-1]["cutoff"], lo]
            + [r["dp_pa"] / 1e3 for r in below])


def _walk_start(c, g):
    s = c["l1"]["selection_steps"]
    first, second = c["by_id"][s[0]["from"]], c["by_id"][s[1]["from"]]
    return [geom(first)[0]] + rp(first) + [geom(second)[0], step_return(s, s[0]["from"], s[0]["to"]),
                                           step_return(s, s[1]["from"], s[1]["to"])]


def _offset_first(c):
    return pv_rp(c, pv_sel(c, "offset_strip")["walk_stop"])


def _entrance_values(c):
    e = entrance_rec(c)
    return [e["r_th_fd"] * 1e3, e["r_th_combined"] * 1e3, e["dp_fd"] / 1e3, e["dp_combined_core"] / 1e3]


def _resolved_rec(c, *keys):
    return [abs(100 * entrance_resolved(c, "rec")["comparison"][k]) for k in keys]


def _walk_row(c, g):
    d = _by_geometry(c, g[:3])
    if d is None:
        return None
    stop = d["cfd"]["design_id"] == c["l1"]["walk_stop"]
    return geom(d) + rp(d) + [walk_return(c, d["cfd"]["design_id"]), "Stop here" if stop else "Keep going"]


def _reference(key):
    limit = {"lowest_dp_meeting_objective": objective_mk,
             "lowest_dp_meeting_threshold": lambda c: c["l1"]["r_th_threshold_k_per_w"] * 1e3,
             "lowest_r_th_within_budget": lambda c: c["l1"]["dp_budget_pa"] / 1e3}[key]

    def build(c, g):
        d = c["by_id"][c["l1"]["references"][key]]
        return [limit(c)] + geom(d) + rp(d)
    return build


def _walk_summary(c, g):
    steps = [st for st in c["l1"]["selection_steps"] if st["to"] is not None]
    last = c["by_id"][steps[-1]["from"]]
    r0, r1 = rp(last), rp(rec(c))
    return ([geom(c["by_id"][steps[0]["from"]])[0]] + [walk_return(c, st["from"]) for st in steps]
            + [geom(last)[0], geom(rec(c))[0], 100 * (1 - r1[0] / r0[0]), r1[1] / r0[1], walk_return(c, c["l1"]["recommended"])])


def _pin_field(c):
    return c["fields"]["pin_circle"]["params_mm"]


def production_tolerances() -> dict:
    """rel= tolerances of the production-solver tests in tests/test_run_cfd.py, keyed by the asserted attribute."""
    import ast
    tree = ast.parse((ROOT / "tests" / "test_run_cfd.py").read_text())
    out = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare) and isinstance(node.left, ast.Attribute) and len(node.comparators) == 1:
            call = node.comparators[0]
            if isinstance(call, ast.Call) and getattr(call.func, "attr", None) == "approx":
                for kw in call.keywords:
                    if kw.arg == "rel":
                        out[node.left.attr] = ast.literal_eval(kw.value)
    return out


def capacity_direction(c) -> str:
    """'falls' if capacity per kPa falls strictly with ΔP along every front in the study, 'rises' if it rises, else 'mixed'."""
    fronts = [[(d["cfd"]["dp_pa"], d["ratios"]["capacity_kw_per_kpa"]) for d in c["by_id"].values()]]
    s = c["pv"]["summary"]
    for sel in [s["recommended"]] + [p["recommended"] for p in s["per_topology"].values()]:
        if sel:
            fronts.append([(c["pv_by_id"][i]["result"]["dp_pa"], s["ratios"][i]["capacity_kw_per_kpa"]) for i in sel["front"]])
    series = [[x for _, x in sorted(f)] for f in fronts]
    if all(all(b < a for a, b in zip(v, v[1:])) for v in series):
        return "falls"
    if all(all(b > a for a, b in zip(v, v[1:])) for v in series):
        return "rises"
    return "mixed"


# ---------------------------------------------------------------- the representative plate (README.md, docs/index.html)
def plate(c, name, source, key):
    return c["plate"]["plates"][name]["cases"][source][key] * 1e3


def plate_fins(c, name):
    f = c["plate"]["plates"][name]["fins"]
    return [f["gap_m"] * 1e3, f["fin_m"] * 1e3, f["height_m"] * 1e3]


def plate_row(name):
    """Fins, fin pressure drop, then centre and hottest point under each heater, as one row of the page's table."""
    return lambda c, g: (plate_fins(c, name) + [c["plate"]["plates"][name]["fin_dp_pa"] / 1e3]
                         + [plate(c, name, s, k) for s in ("even", "chip") for k in ("centre", "hottest")])


def plate_change(c, key, value, what="change", source="even"):
    return next(r[what] for r in c["plate"]["changes"][source] if r["key"] == key and r["value"] == value) * 1e3


def plate_flat(c):
    """The pressure limits whose best fins read within 10% of the pick, then the gaps they cover."""
    from tools.plate_report import flat_range
    front = c["plate"]["front"]
    lo, hi = flat_range(front, c["plate"]["plates"]["side"]["cases"], 0.10)
    gaps = [r["side"]["fins"]["gap_m"] * 1e3 for r in front if lo <= r["limit_kpa"] <= hi]
    return [lo, hi], [min(gaps), max(gaps)]


def thicker(c, fin_mm):
    return next(r["cases"]["even"]["centre"] for r in c["plate"]["thickness"] if agrees(fin_mm, r["fins"]["fin_m"] * 1e3)) * 1e3


def plate_check(c, words, unit=100):
    return float(next(r["value"] for r in c["plate"]["checks"] if words in r["check"]).rstrip("%"))


def worst(c, shape):
    """The largest error in percent over the plates whose name starts with `shape`, rounded up."""
    return "ceil", max(100 * abs(e) for name, r in c["measured"].items() if name.startswith(shape) for e in r["errors"])


def ranges(c, shape, metals=("copper", "copper-tungsten")):
    return [100 * c["measured"][f"{shape}, {m}"][k] for m in metals for k in ("low", "high")]


def shape_of(name):
    return next(p["geometry_mm"] for p in measured_plates.DATA["plates"] if p["id"] == name)


def fins_own(c, name, flow):
    """Error in percent on the part of one reading that belongs to the fins."""
    p = next(p for p in measured_plates.DATA["plates"] if p["id"] == name)
    curve = {float(q): v for q, v in c["measured_saved"]["predicted_k_per_kw"][name].items()}
    return 100 * measured_plates.fins_error(p, curve, [p["measured_lpm_mk_per_w"][flow]])[0]


def share_not_fins(name):
    p = next(p for p in measured_plates.DATA["plates"] if p["id"] == name)
    return [measured_plates.given(p, q) / r for q, r in p["measured_lpm_mk_per_w"]]


def without_correction(c):
    """Errors of both straight-fin plates in percent, without the correction for developing flow."""
    out = []
    for name, curve in c["measured_saved"]["without_developing_flow_k_per_kw"].items():
        points = next(p for p in measured_plates.DATA["plates"] if p["id"] == name)["measured_lpm_mk_per_w"]
        out += [100 * e for e in measured_plates.errors({float(q): v for q, v in curve.items()}, points)]
    return out


@lru_cache(maxsize=None)
def split_other_base():
    """Errors of the split-flow plate, solved again with the base thickness its paper gives in the text."""
    p = next(p for p in measured_plates.DATA["plates"] if p["id"] == "split flow, copper")
    q = dict(p, geometry_mm=dict(p["geometry_mm"], base=OTHER_BASE_MM))
    return [measured_plates.split(q, flow) / r - 1 for flow, r in p["measured_lpm_mk_per_w"]]


def best_at(c, limit_kpa):
    """Hottest point in deg C of the best fins inside one pressure limit, even heat."""
    row = next(r for r in c["plate"]["front"] if r["limit_kpa"] == limit_kpa)
    return c["plate"]["problem"]["inlet_temp_c"] + c["plate"]["problem"]["heat_load_w"] * row["side"]["cases"]["even"]["hottest"]


def hot(c, load, direction="forward"):
    return c["hot"][load][direction]["hottest_c"]


@lru_cache(maxsize=None)
def slim(flow=3.847) -> dict:
    """The slim pins solved over time on the new mesh, without a turbulence model: run -> error in percent, steady start, checks."""
    rows = {k: r for k, r in _json(pins_in_time.OUT).items() if k.startswith(f"aligned_laminar_q{flow}_")}
    out = {k: (r, pins_in_time.verdict(r, flow)) for k, r in rows.items()}
    return {k: {"error": 100 * v["error"], "steady": 100 * (v["steady_start_k_per_kw"] / v["measured_k_per_kw"] - 1), "settled": all(v["checks"].values()),
                "drift": 100 * max(r["drift"].values()), "end_s": r["window_s"][-1]} for k, (r, v) in out.items()}


@lru_cache(maxsize=None)
def square() -> dict:
    """The square pins of the second lab, by mass velocity: the rule of 020."""
    return {f: level3_square_pins.judge(f, {f"{s:g}": level3_square_pins.solved(f, s) for s in level3_square_pins.SIZES}) for f in level3_square_pins.FLUXES}


@lru_cache(maxsize=None)
def with_block() -> list:
    """What is left of the miss on the square pins with the copper block worked out, in percent too cool."""
    left = [-100 * e for f in level3_square_pins.FLUXES for k in square_pins_block.SLOTS_M for e in square_pins_block.compare(f)[k]]
    return [min(left), max(left)]


RANGE = r" \| [+]?{N} to [+]?{N}%"
ROW = r" \| {N} / {N} / {N} \| {N} \| \**{N} / {N}\** \| \**{N} / {N}\**$"
I = "docs/index.html"
BUILT_MM = [0.2, 0.2, 4]  # Ortega et al. (2022), InterPACK2022-97421: fin, channel and height of a skived copper plate (docs/literature.md)
MOVIE = {"step_s": 2e-4, "fps": 16, "frames": 50}  # validation/flow_pictures.py, movie: a cut every 0.2 ms, 16 pictures a second, 50 to a swing


def beyond(name: str) -> dict:
    """The best fins with the limits for making them loosened (validation/beyond_limits.py)."""
    return _json(ROOT / "validation" / "beyond_limits.json")[name]


PINKUS_TURBULENT = 600  # Pinkus et al. (2026), section 2.2: "an early transition to turbulence at Re > 600", with the pin-fin equivalent diameter
PLATE_CLAIMS = [
    ("plate table, first study's fins", {I: 1}, r"^First study's fins, side to side" + ROW, plate_row("earlier")),
    ("plate table, the pick", {I: 1}, r"^\**The pick, side to side\**" + ROW, plate_row("side")),
    ("plate, flat range", {I: 1}, r"From {N} to {N} kPa the best fins read within {N}% of the pick under both heaters",
     lambda c, g: plate_flat(c)[0] + [10]),
    ("plate, fins in the flat range", {I: 1}, r"Those gaps run from {N} to {N} mm", lambda c, g: plate_flat(c)[1]),
    ("plate, thicker fins", {I: 1}, r"at {N} mm, which is easier to make, the best fins inside {N} kPa read {N} mK/W instead of {N}\.", lambda c, g: [
        g[0], c["plate"]["problem"]["fin_dp_pa"] / 1e3, thicker(c, g[0]), plate(c, "side", "even", "centre")]),
    ("plate, at the limits for making it", {I: 1, "README.md": 1}, r"(?:The fins are|fins) {N} times as tall as they are thick", lambda c, g: [
        plate_fins(c, "side")[2] / plate_fins(c, "side")[1]]),
    ("plate, one that was built", {I: 1}, r"A copper plate with {N} mm fins, {N} mm gaps and {N} mm height has been built", lambda c, g: BUILT_MM),
    ("plate, what easier fins cost", {I: 1, "README.md": 1}, r"Fins of {N} mm are easier to make(?:, and the best plate with them runs| and run) about {N} °C hotter", lambda c, g: [
        g[0], c["plate"]["problem"]["heat_load_w"] * (next(t for t in c["plate"]["thickness"] if abs(t["fins"]["fin_m"] * 1e3 - 0.30) < 1e-9)["cases"]["even"]["hottest"]
                                                      - c["plate"]["plates"]["side"]["cases"]["even"]["hottest"])]),
    ("plate, with the limits doubled", {I: 1, "README.md": 1}, r"both limits doubled(?:\. The|, the) best fins are (?:then )?{N} mm tall(?:, inside the looser limits,)? and run only about {N} °C cooler",
     lambda c, g: [beyond("both")["height_mm"], beyond("as set")["hottest_c"] - beyond("both")["hottest_c"]]),
    ("plate, judged on the design case", {I: 1}, r"With the allowance the pick reads {N} mK/W against {N} and {N}\.",
     lambda c, g: [plate(c, "side", "even", "judged")] + [c["plate"]["targets"][k] * 1e3 for k in ("must", "want")]),
    ("plate, chip-size heater", {I: 1}, r"it reads {N} as calculated and {N} with the allowance\. The yardstick there is {N},",
     lambda c, g: [plate(c, "side", "chip", "centre"), plate(c, "side", "chip", "judged"), c["plate"]["targets"]["yardstick"] * 1e3]),
    ("plate, targets", {I: 1}, r"heater is {N} mK/W at most and {N} mK/W if possible",
     lambda c, g: [c["plate"]["targets"][k] * 1e3 for k in ("must", "want")]),
    ("plate, allowance", {I: 1}, r"is divided by {N} to allow for model error", lambda c, g: [c["plate"]["targets"]["allowance"]]),
    ("plate, heater and interface", {I: 1}, r"to chip size adds {N} mK/W\. A poorer interface adds {N}\.",
     lambda c, g: [plate_change(c, "source", "chip"), plate_change(c, "interface_k_cm2_w", 0.2)]),
    ("plate, modelling detail", {I: 1}, r"in place of CFD changes the answer by {N}, and allowing for developing flow by {N}\.",
     lambda c, g: [abs(c["plate"]["model"][k]) * 1e3 for k in ("screen_instead_of_cfd", "developing_flow")]),
    ("first study, plate size", {I: 1}, r"a {N} × {N} mm plate", lambda c, g: [c["req"].footprint_width_m * 1e3, c["req"].flow_length_m * 1e3]),
    ("plate, designs screened and solved", {I: 1}, r"rates {N} fin shapes .{{0,160}} could win \({N} solved\)",
     lambda c, g: [c["plate"]["n_screened"], c["plate"]["n_solved"]]),
    ("solver agreement", {I: 1}, r"finite-volume code to within {N}%, and a 3D OpenFOAM model, on the new fins and on two of the first study's "
     r"designs, to within {N}% on resistance and {N}% on pressure drop", lambda c, g: [GATE_PCT] + [max(b) for b in zip(l3_straight_bounds(c), l3_plate_bounds(c))]),
    ("the pick", {"README.md": 1, I: 1}, r"straight fins: {N} mm gaps, {N} mm fins, {N} mm tall", lambda c, g: plate_fins(c, "side")),
    ("first study's pick, in the case study", {I: 1}, r"It picked {N} mm gaps", lambda c, g: geom(rec(c))[:1]),
    ("first study's fins on the new problem", {I: 1}, r"those fins read {N} mK/W\. The new pick is {N}% lower, for {N} times the fin pressure drop", lambda c, g: [
        plate(c, "earlier", "even", "centre"), 100 * (1 - plate(c, "side", "even", "centre") / plate(c, "earlier", "even", "centre")),
        c["plate"]["plates"]["side"]["fin_dp_pa"] / c["plate"]["plates"]["earlier"]["fin_dp_pa"]]),
    ("the new fins in 1D", {I: 1}, r"its fin conductance reads {N}% high", lambda c, g: [
        100 * (c["plate"]["plates"]["side"]["fins"]["h_eff_1d"] / c["plate"]["plates"]["side"]["fins"]["h_eff_w_m2k"] - 1)]),
    # the nine measured plates (validation/measured_plates.py)
    ("measured, straight fins", {"README.md": 1, I: 1}, r"(?:Straight fins came out within {N}%|the prediction landed within {N}% of the measurement at every flow)",
     lambda c, g: [worst(c, "straight") if x else None for x in g]),
    ("measured, the largest miss", {"README.md": 1, I: 1}, r"missed by up to {N}%", lambda c, g: [worst(c, "")]),
    ("measured, the limit", {I: 1}, r"every measured point within {N}%", lambda c, g: [100 * measured_plates.DATA["limit"]]),
    ("measured, how they differ from the pick", {"README.md": 1, I: 1}, r"(?:straight fins that passed have|gaps of) {N} mm (?:gaps and ran on water\. The pick has|instead of) {N}\b",
     lambda c, g: [shape_of("straight, copper")["gap"], plate_fins(c, "side")[0]]),
    ("measured, lowest flow", {I: 1}, r"Points below about {N} L/min were left out", lambda c, g: [measured_plates.DATA["lowest_flow_lpm"]]),
    ("measured, wrong order", {I: 1}, r"the wide pins measured better than straight fins at {N}, {N} and {N} L/min, and the model says the opposite each time",
     lambda c, g: [r["flow_lpm"] for r in c["measured_order"] if r["metal"] == "copper" and ("straight", "wide pins") in r["wrong_pairs"]]),
    ("measured, lead of the slim pins", {I: 1}, r"At {N} L/min the slim pins measured {N}% better than straight fins, and the model gives {N}%", lambda c, g: next(
        [r["flow_lpm"], -100 * r["lead_measured"], -100 * r["lead_predicted"]] for r in c["measured_order"] if r["metal"] == "copper" and r["flow_lpm"] == 3.5)),
    ("measured, slim copper pins", {I: 1}, r"misses the slim copper pins by more than {N}% at {N} of {N} flows", lambda c, g: [100 * measured_plates.DATA["limit"]] + [
        c["measured"]["slim pins, copper"]["points"] - c["measured"]["slim pins, copper"]["inside"], c["measured"]["slim pins, copper"]["points"]]),
    ("measured, split flow and the base thickness", {I: 1}, r"gives the base as {N} mm in a table and {N} mm in the text\. The table value is used here, because {N} mm could not carry these fins\. With {N} mm every point would land inside {N}%",
     lambda c, g: [shape_of("split flow, copper")["base"], OTHER_BASE_MM, OTHER_BASE_MM, OTHER_BASE_MM, 100 * measured_plates.DATA["limit"]]),
    ("measured, the limit in the main text", {I: 1}, r"a plate had to be within {N}% at every flow", lambda c, g: [100 * measured_plates.DATA["limit"]]),
    ("results strip, errors", {I: 1}, r"Within {N}% of measured", lambda c, g: [worst(c, "straight")]),
    # every fin shape and the curve, in deg C (examples/output/plate_1kw)
    ("fins screened", {"README.md": 1, I: 3}, r"(?:screened )?{N} fin(?:s, one pick| shapes)", lambda c, g: [c["plate"]["n_screened"]]),
    ("the pick in the figure", {"README.md": 1, I: 1}, r"[Tt]he pick (?:sits )?at {N} °C", lambda c, g: [best_at(c, 5)]),
    ("curve, limits drawn to scale", {I: 1}, r"the best fins at {N} kPa, at the pick and at {N} kPa", lambda c, g: [c["plate"]["front"][k]["limit_kpa"] for k in (0, -1)]),
    ("curve, what more pressure buys", {I: 1}, r"Going from {N} to {N} kPa buys about {N} °C\. Going on to {N} kPa buys only about {N} °C more", lambda c, g: [
        1, 5, best_at(c, 1) - best_at(c, 5), 20, best_at(c, 5) - best_at(c, 20)]),
    # one plate, four heat layouts (validation/hotspots.py)
    ("layouts, the range", {I: 1}, r"{N} to {N} °C Same 1 kW", lambda c, g: [hot(c, "even"), hot(c, "pair", "reverse")]),
    ("layouts, the range in the README", {"README.md": 1}, r"the hottest point goes from {N} to {N} °C", lambda c, g: [hot(c, "even"), hot(c, "memory")]),
    ("layouts, each one", {I: 1}, r"evenly reaches {N} °C, one 35 mm chip {N} °C, two chips {N} °C, and a processor with four memory blocks {N} °C",
     lambda c, g: [hot(c, k) for k in ("even", "chip", "pair", "memory")]),
    ("layouts, the same number twice", {I: 1}, r"The {N} °C on the left is the blue dot in the figure above", lambda c, g: [hot(c, "even")]),
    ("layouts, the cost", {I: 1}, r"Concentrating the heat costs up to {N} °C", lambda c, g: [hot(c, "memory") - hot(c, "even")]),
    ("layouts, color scale", {I: 1}, r"{N} °C {N} °C The picked plate", lambda c, g: list(hotspots.SCALE)),
    ("reversal, the change", {I: 1}, r"makes the hottest point about {N} °C hotter and the center sensor about {N} °C cooler", lambda c, g: [
        c["hot"]["pair"]["reverse"]["hottest_c"] - c["hot"]["pair"]["forward"]["hottest_c"], c["hot"]["pair"]["forward"]["sensor_c"] - c["hot"]["pair"]["reverse"]["sensor_c"]]),
    ("reversal, the four readings", {I: 1}, r"meets the {N} W chip first the hottest point is {N} °C and the center sensor reads {N} °C\. Reversed, the hottest point is {N} °C and the "
     r"sensor reads {N} °C", lambda c, g: [hotspots.LOADS["pair"][0][4]] + [c["hot"]["pair"][d][k] for d in ("forward", "reverse") for k in ("hottest_c", "sensor_c")]),
    ("reversal, even heat", {I: 1}, r"reversing changes nothing: the hottest point is {N} °C both ways", lambda c, g: [c["hot"]["even"][d]["hottest_c"] for d in ("reverse",)]),
    ("measured, split flow in the introduction", {I: 1}, r"split flow read {N} to {N}% high", lambda c, g: ranges(c, "split flow", ("copper",))),
    ("measured, the fins' own part", {I: 1}, r"the model reads {N}% low on the copper plate at the lowest flow and within {N}% at the highest",
     lambda c, g: [-fins_own(c, "straight, copper", 0), ("ceil", abs(fins_own(c, "straight, copper", -1)))]),
    ("measured, without the correction", {I: 1}, r"Without it they read {N} to [+]{N}% and still pass", lambda c, g: [
        min(without_correction(c)), max(without_correction(c))]),
    ("channels as fine as the pick", {"README.md": 1, I: 1}, r"channels {N} mm wide(?:\]\([^)]*\))?, the predicted heat transfer was {N}% too low on average", lambda c, g: [
        fine_channels.WIDTH_MM, -100 * fine_channels.judge(_json(fine_channels.MEASURED), _json(fine_channels.OUT)["nusselt_by_mean_water_c"])["at_c"]["35"]["mean"]]),
    ("slim pins, the plate in the picture", {I: 1}, r"slim copper pins, {N} mm long and {N} mm wide, at the highest flow tested, {N} L/min", lambda c, g: [
        shape_of("slim pins, copper")["y"], shape_of("slim pins, copper")["x"], max(level3_diamond_pins.MEASURED)]),
    ("slim pins, the time solved", {I: 1}, r"one moment of a solve that covers {N} seconds of flow", lambda c, g: [slim()["aligned_laminar_q3.847_mesh1_co1"]["end_s"]]),
    ("slim pins, steady and over time", {I: 1}, r"reads {N}% too hot\. Solved over time, the same pins read {N} to {N}% too hot", lambda c, g: [
        slim()["aligned_laminar_q3.847_mesh1_co1"]["steady"], min(r["error"] for r in slim().values()), max(r["error"] for r in slim().values())]),
    ("slim pins, the moving picture", {I: 1, "README.md": 1}, r"slowed down about {N} times", lambda c, g: [round(1 / (MOVIE["step_s"] * MOVIE["fps"]), -2)]),
    ("slim pins, one swing", {I: 1}, r"One swing takes about {N} ms", lambda c, g: [1e3 * MOVIE["step_s"] * MOVIE["frames"]]),
    ("slim pins, steady in the README", {"README.md": 1}, r"A steady solve freezes this swing and reads {N}% too hot", lambda c, g: [slim()["aligned_laminar_q3.847_mesh1_co1"]["steady"]]),
    ("slim pins, the two lower flows", {I: 2}, r"{N}% too cool and {N}% too hot", lambda c, g: [-max(slim(0.962).values(), key=lambda r: abs(r["error"]))["error"],
                                                                                              max(slim(2.446).values(), key=lambda r: abs(r["error"]))["error"]]),
    ("slim pins, the settled solves", {I: 1}, r"two settled solves on two meshes read {N} and {N}% too hot", lambda c, g: sorted(r["error"] for r in slim().values() if r["settled"])),
    ("slim pins, the drift", {I: 1}, r"A third solve still drifted by {N}%, and I allow {N}%", lambda c, g: [
        r["drift"] for r in slim().values() if not r["settled"]] + [100 * level3_diamond_pins.LIMITS["flat"]]),
    ("slim pins, all three flows", {"README.md": 1}, r"comes within {N}% on one pin plate, at the three flows", lambda c, g: [
        ("ceil", max(abs(r["error"]) for q in level3_diamond_pins.MEASURED for r in slim(q).values()))]),
    ("square pins, the range", {"README.md": 1, I: 1}, r"reads {N} to {N}% too cool", lambda c, g: [f(-100 * s["error"] for s in square().values()) for f in (min, max)]),
    ("square pins, each flow", {I: 1}, r"The model reads {N}, {N} and {N}% too cool at three flows", lambda c, g: [-100 * square()[f]["error"] for f in (420, 264, 183)]),
    ("square pins with the block", {I: 1}, r"explains most of the gap and leaves {N} to {N}%", lambda c, g: with_block()),
    ("slim pins in 3D, Reynolds number", {I: 1}, r"The highest flow has a Reynolds number of {N} by pin width, and the authors of the measurement use a turbulence model because pins like these can turn turbulent above about {N}", lambda c, g: [
        _json(level3_diamond_pins.FINER_OUT)["re_d_max"], PINKUS_TURBULENT]),
    ("pins in 3D, the mesh limit", {I: 1}, r"changes with the mesh by more than the {N}% allowed", lambda c, g: [100 * level3_diamond_pins.LIMITS["mesh"]]),
    ("measured, uncertainty", {I: 1}, r"The measurements carry about {N}% of their own", lambda c, g: [100 * measured_plates.PINKUS["uncertainty"]]),
    ("measured table, straight", {I: 1}, r"^Straight fins, {N} mm gaps" + RANGE + RANGE + "$", lambda c, g: [shape_of("straight, copper")["gap"]] + ranges(c, "straight")),
] + [(f"measured table, {name}", {I: 1}, rf"^{words}, {{N}} × {{N}} mm, ({gap}) mm slots" + RANGE + RANGE + "$",
      lambda c, g, name=name: [shape_of(name + ", copper")[k] for k in ("x", "y", "gap")] + ranges(c, name))
     for name, words, gap in (("slim pins", "Slim pins", "0.5"), ("wide pins", "Wide pins", "0.5"), ("wide pins, wide slots", "Wide pins", "1.0"))] + [
    ("measured table, split flow", {I: 1}, r"^Split flow, {N} mm gaps, {N} mm fins" + RANGE + r" \| $",
     lambda c, g: [shape_of("split flow, copper")[k] for k in ("gap", "fin")] + ranges(c, "split flow", ("copper",))),
    ("plate, meshes", {I: 1}, r"change the fins by {N}% and the plate by {N}%\.",
     lambda c, g: [plate_check(c, "Fin mesh, " + c["plate"]["plates"]["side"]["fins"]["design_id"]), plate_check(c, "Plate mesh")]),
]


# ---------------------------------------------------------------- claims
R, F, I, A = "README.md", "docs/notes/first-study.md", "docs/index.html", "docs/ASSUMPTIONS.md"
TXT = r"([A-Za-z][A-Za-z ]*[A-Za-z])"  # a word or phrase captured for comparison, e.g. a walk-table action

# (label, {file: exact number of occurrences}, pattern, builder(c, captured) -> expected values).
# Patterns run on the document model of each file (prose on one line, then one line per table row, cells joined by " | "),
# with re.M, so ^ and $ anchor a table row. {N} is a complete, possibly signed, numeric token; units are part of the pattern.
CLAIMS = [
    # Level 1 recommendation
    # headline table: one row of numbers under the four column heads, one row saying what each number is
    ("headline table, numbers", {F: 1},
     r"^\*\*{N}\*\* \| \*\*{N} mK/W at {N} kPa\*\* \| \*\*{N}%\*\* average, \*\*{N}%\*\* worst \| "
     r"\*\*{N}% worse, {N}% worse, {N}% better\*\*$",
     lambda c, g: [c["n_sweep"]] + rp(rec(c)) + [c["l1"]["parity"]["mean_abs_pct"], c["l1"]["parity"]["max_abs_pct"]] + l3_pins(c)),
    ("headline table, what the numbers are", {F: 1},
     r"^1D model; the {N} on the Pareto front checked with CFD \| straight copper fins: {N} mm channels, {N} mm fins, {N} mm tall \| "
     r"difference in thermal resistance over the {N} CFD designs \| three pin designs against straight fins at equal pressure drop; "
     r"a 2D plan-view model had pins {N}–{N}% ahead$",
     lambda c, g: [n_cfd(c)] + geom(rec(c)) + [n_cfd(c)] + vs_straight(c, "pin_circle")[:2]),
    ("headline table, column heads", {F: 1}, r"^Designs screened \| Recommended design \| 1D screen vs CFD \| Circular pins in 3D$",
     lambda c, g: []),
    ("recommended design, results table", {F: 1},
     r"^Recommended \(marginal return, meets the {N} mK/W objective\) \| {N} / {N} / {N} mm \| {N} mK/W \| {N} kPa$",
     lambda c, g: [objective_mk(c)] + geom(rec(c)) + rp(rec(c))),
    ("capacity of the recommended design", {F: 1}, r"carry at a {N} K rise \({N} kW for the recommended one\)",
     lambda c, g: [rise_k(c), rec(c)["ratios"]["capacity_kw"]]),
    # flow sensitivity
    ("flow sensitivity", {F: 1}, r"averages {N} °C at the chip interface; at {N} LPM it rises to {N} mK/W \({N} °C\), at {N} LPM it falls "
     r"to {N} mK/W \({N} °C\)",
     lambda c, g: [flow(c, 1.5)["base_avg_temp_c"], 1.0, flow(c, 1.0)["r_th_k_per_w"] * 1e3, flow(c, 1.0)["base_avg_temp_c"],
                   2.0, flow(c, 2.0)["r_th_k_per_w"] * 1e3, flow(c, 2.0)["base_avg_temp_c"]]),
    # counts
    ("designs screened and solved", {F: 1}, r"screens {N} fin geometries, a conjugate CFD model checks all {N} on the Pareto front",
     lambda c, g: [c["n_sweep"], n_cfd(c)]),
    ("designs screened, flowchart", {F: 1}, r"1D screen<br/>{N} designs", lambda c, g: [c["n_sweep"]]),
    ("designs solved, method", {F: 1}, r"within the budget \({N} here\)", lambda c, g: [n_cfd(c)]),
    ("designs solved, parity caption", {F: 1}, r"1D screen against conjugate CFD for the {N} designs on the front", lambda c, g: [n_cfd(c)]),
    # parity: each occurrence anchored separately
    ("1D vs CFD, results section", {F: 1}, r"The 1D screen and the CFD agree on thermal resistance to {N}% on average and {N}% at worst\.",
     lambda c, g: [c["l1"]["parity"]["mean_abs_pct"], c["l1"]["parity"]["max_abs_pct"]]),
    # reference designs, each row tied to its label
    ("reference: lowest ΔP meeting the objective", {F: 1},
     r"^Lowest ΔP meeting the {N} mK/W objective \| {N} / {N} / {N} mm \| {N} mK/W \| {N} kPa$", _reference("lowest_dp_meeting_objective")),
    ("reference: lowest ΔP meeting the threshold", {F: 1},
     r"^Lowest ΔP meeting the {N} mK/W threshold \| {N} / {N} / {N} mm \| {N} mK/W \| {N} kPa$", _reference("lowest_dp_meeting_threshold")),
    ("reference: lowest resistance within budget", {F: 1},
     r"^Lowest resistance within {N} kPa \| {N} / {N} / {N} mm \| {N} mK/W \| {N} kPa$", _reference("lowest_r_th_within_budget")),
    # selection walk and cut-off sensitivity
    ("cut-off sensitivity", {F: 1}, r"the pick holds from {N} to {N}; from {N} up it is the {N} mm design at {N} kPa, below {N} it moves "
     r"to higher pressure drop", lambda c, g: _cutoff_readme(c, g) + [c["l1"]["cutoff_stable_range"][0]]),
    ("walk summary", {F: 1}, r"The rule walks the front from {N} mm channels in four steps, with returns of {N}, {N}, {N} and finally {N} "
     r"from {N} mm to {N} mm channels \({N}% lower resistance for {N}× the pressure drop\); every further design returns {N} or less",
     _walk_summary),
    # entrance effects
    ("entrance-corrected design, summary table", {F: 1},
     r"entrance effects are quantified separately \({N} mK/W at {N} kPa, objective margin {N}%",
     lambda c, g: [_entrance_values(c)[1], _entrance_values(c)[3], margin(c, entrance_rec(c)["r_th_combined"])]),
    ("entrance-corrected design", {F: 1}, r"lowers R_th from {N} to {N} mK/W and raises the channel-core ΔP from {N} to {N} kPa, so the "
     r"objective margin grows from {N}% to {N}%",
     lambda c, g: _entrance_values(c) + [margin(c, entrance_rec(c)["r_th_fd"]), margin(c, entrance_rec(c)["r_th_combined"])]),
    # straight fins against a flat base; heated width; base
    ("heated width", {A: 1}, r"slightly under the {N} mm footprint: {N} mm \({N} × {N} mm\)",
     lambda c, g: [c["req"].footprint_width_m * 1e3, heated_width_mm(c), rec(c)["one_d"]["n_channels"],
                   heated_width_mm(c) / rec(c)["one_d"]["n_channels"]]),
    # slot jets
    ("best slot-jet array", {F: 1}, r"the best reaches {N} mK/W at {N} kPa", lambda c, g: best_jet(c)),
    ("slot-jet arrays", {F: 1}, r"\[comparison\]\([^)]*\): {N} slot-jet arrays", lambda c, g: [len(c["jets"])]),
    # plan view
    ("plan-view designs solved", {F: 1}, r"\({N} plan-view designs solved", lambda c, g: [len(c["pv_by_id"])]),
    ("plan-view designs excluded", {F: 1}, r"The {N} designs whose fins are taller", lambda c, g: [len(c["pv"]["summary"]["excluded"])]),
    ("cross-topology pick", {F: 1}, r"pins of {N} mm diameter at {N} × {N} mm pitch \({N} mK/W at {N} kPa\) across all topologies",
     lambda c, g: [pv_params(c)[k] for k in ("d", "s_t", "s_l")] + pv_pick_rp(c)),
    ("straight-fin plan-view pick", {F: 1}, r"and {N} mm straight fins and channels \({N} mK/W at {N} kPa\) among straight fins",
     lambda c, g: [pv_params(c, "straight")["w"]] + pv_pick_rp(c, "straight")),
    ("offset-strip walk stop", {F: 1}, r"walk stops at its first point \({N} mK/W\)", lambda c, g: _offset_first(c)[:1]),
    ("offset-strip pick", {F: 1}, r"meets {N} mK/W \({N} mK/W at {N} kPa\)", lambda c, g: [objective_mk(c)] + pv_pick_rp(c, "offset_strip")),
    ("pin field figure caption", {F: 1}, r"Staggered circular pins in plan view \({N} mm diameter, {N} × {N} mm pitch, {N} LPM\)",
     lambda c, g: [_pin_field(c)[k] for k in ("d", "s_t", "s_l")] + [c["pv"]["settings"]["flow_lpm"]]),
    ("pin lead", {F: 1}, r"only by {N}–{N}% at equal pressure drop", lambda c, g: vs_straight(c, "pin_circle")[:2]),
    ("plan-view tall-fin bias", {F: 1}, r"reads ΔP {N}% and R_th {N}% below", lambda c, g: [bias(c)[1], bias(c)[0]]),
    ("plan-view tall-fin bias, headline", {F: 1}, r"inside the {N}% this model reads low", lambda c, g: [bias(c)[0]]),
    # Level 3: straight fins against Level 1, pins against straight fins, height profiles
    ("3D against cross-section, bounds", {F: 1}, r"within {N}% on thermal resistance and {N}% on pressure drop",
     lambda c, g: l3_straight_bounds(c)),
    ("3D against cross-section, both designs", {F: 1}, r"agrees with it to \+{N}% and \+{N}% on thermal resistance and {N}% and {N}% on "
     r"pressure drop", lambda c, g: [l3_straight(c)[0][0], l3_straight(c)[1][0], l3_straight(c)[0][1], l3_straight(c)[1][1]]),
    ("pins against straight fins in 3D", {F: 1}, r"three pin designs(?: checked)? are {N}% worse, {N}% worse and {N}% better than straight fins",
     lambda c, g: l3_pins(c)),
    ("pins against straight fins, plan view", {F: 1}, r"where the plan view had them {N} to {N}% better", lambda c, g: vs_straight(c, "pin_circle")[:2]),
    ("pins near the low and high ΔP ends", {F: 1}, r"Near {N} kPa pins are about {N}% worse\. Near {N} kPa the two are level[^.]*? a {N}% difference "
     r"is not resolved", lambda c, g: [min(p["level3"]["dp_pa"] for p in c["l3"]["pins"]) / 1e3, l3_pins(c)[0],
                                        max(p["level3"]["dp_pa"] for p in c["l3"]["pins"]) / 1e3, l3_pins(c)[2]]),
    ("floor heat share, plan view and 3D", {F: 1}, r"credits with {N} to {N}% of the heat, carries {N} to {N}%", lambda c, g: l3_floor(c)),
    ("coolant next to the floor", {F: 1}, r"[Nn]ext to the floor it runs {N} K warmer than the mean", lambda c, g: l3_profile(c)[:1]),
    ("fin wall fall, root to tip", {F: 1}, r"the pin wall falls {N} K from root to tip, the straight fin {N} K", lambda c, g: l3_profile(c)[1:]),
    ("pin size in 3D", {F: 1}, r"all {N} mm tall and {N} mm across", lambda c, g: l3_pin_size(c)),
    # validation; "within" figures are error bounds, rounded up
    ("duct toolchain error bound", {F: 1}, r"f·Re and Nu to within {N}%\.", lambda c, g: [up(duct_max_pct(c))]),
    ("production-solver test tolerances", {F: 1}, r"older tests are looser \({N}% on f·Re, {N}% on a limiting Nusselt number\)",
     lambda c, g: [100 * production_tolerances()["f_re_fanning"], 100 * production_tolerances()["nu_eff"]]),
    ("independent finite-volume solution, test gate", {F: 1}, r"on three cases, to within {N}% on thermal resistance and pressure drop",
     lambda c, g: [GATE_PCT]),
]


# ---------------------------------------------------------------- document model
class _HtmlDoc(HTMLParser):
    """Visible prose (with image alt text) and table rows as lists of cell texts; tags and attributes are dropped."""
    BLOCK = {"p", "li", "h1", "h2", "h3", "figcaption", "figure", "div", "ol", "ul", "br", "hr", "article", "title"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.prose, self.rows, self.row, self.cell, self.skip, self.table = [], [], None, None, 0, 0

    def handle_starttag(self, tag, attrs):
        if tag in ("style", "script", "head"):
            self.skip += 1
        elif tag == "table":
            self.table += 1
        elif tag == "tr":
            self.row = []
        elif tag in ("td", "th"):
            self.cell = []
        elif tag == "img":
            self.prose.append(" " + (dict(attrs).get("alt") or "") + " ")
        if tag in self.BLOCK:
            (self.cell if self.cell is not None else self.prose).append(" ")

    def handle_endtag(self, tag):
        if tag in ("style", "script", "head"):
            self.skip -= 1
        elif tag == "table":
            self.table -= 1
        elif tag in ("td", "th") and self.cell is not None:
            self.row.append(" ".join("".join(self.cell).split()))
            self.cell = None
        elif tag == "tr" and self.row is not None:
            self.rows.append(self.row)
            self.row = None
        if tag in self.BLOCK and self.cell is None:
            self.prose.append(" ")

    def handle_data(self, data):
        if self.skip:
            return
        if self.cell is not None:
            self.cell.append(data)
        elif not self.table:
            self.prose.append(data)


def _markdown_doc(text: str) -> tuple[str, list[list[str]]]:
    prose, rows = [], []
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("|") and s.endswith("|") and len(s) > 1:
            cells = [x.strip() for x in s[1:-1].split("|")]
            if not all(re.fullmatch(r":?-{3,}:?", x) for x in cells):
                rows.append(cells)
        else:
            prose.append(line)
    return " ".join(" ".join(prose).split()), rows


def document(name: str, text: str) -> str:
    """Prose on the first line, then one line per table row with its cells joined by ' | '."""
    if name.endswith(".html"):
        p = _HtmlDoc()
        p.feed(text)
        prose, rows = " ".join("".join(p.prose).split()), p.rows
    else:
        prose, rows = _markdown_doc(text)
    return "\n".join([prose] + [" | ".join(r) for r in rows])


# ---------------------------------------------------------------- comparison and checks
def agrees(s: str, v) -> bool:
    """True when the printed token s equals v at the precision s is printed with (v = ("ceil", x) rounds x up; a str is
    compared as text). A signed token only agrees with a negative value."""
    if isinstance(v, str):
        return s == v
    mode, v = v if isinstance(v, tuple) else ("round", v)
    if mode == "tens":  # "about 90": the value rounded to the nearest ten
        return s == f"{round(v / 10) * 10:.0f}"
    s = s.replace("−", "-")
    if s.startswith("-") and (mode == "ceil" or v >= 0):
        return False
    if "," in s:
        return mode == "round" and f"{round(v):,}" == s
    d = len(s.split(".")[1]) if "." in s else 0
    if mode == "ceil":
        v = math.ceil(v * 10**d - 1e-9) / 10**d
    out = f"{v:.{d}f}"
    return out == s or (out == f"-{s}" and float(out) == 0)


def _claim_failures(docs: dict, c, covered: dict) -> list[str]:
    out = []
    for label, counts, pattern, build in CLAIMS + PLATE_CLAIMS:
        rx = re.compile(pattern.format(N=N), flags=re.M)
        for name, count in counts.items():
            matches = list(rx.finditer(docs[name]))
            covered[name] += [m.span(k) for m in matches for k in range(1, len(m.groups()) + 1)]
            if len(matches) != count:
                out.append(f"{name}: {label}: expected exactly {count} occurrence(s) of /{pattern}/, found {len(matches)} "
                           "(a number, its unit or the sentence around it changed, or the claim was deleted or repeated)")
            for m in matches:
                expected = build(c, m.groups())
                if expected is None:
                    out.append(f"{name}: {label}: '{m.group(0)}' names no design in the results")
                    continue
                if len(expected) != len(m.groups()):
                    out.append(f"{name}: {label}: checker built {len(expected)} values for {len(m.groups())} numbers")
                for k, (s, v) in enumerate(zip(m.groups(), expected), 1):
                    if s is None and v is None:  # the branch of the pattern that this file does not use
                        continue
                    if not agrees(s, v):
                        modes = {"ceil": "rounded up to the printed precision", "tens": "rounded to the nearest ten"}
                        how, shown = ((modes[v[0]], v[1]) if isinstance(v, tuple) else ("as text", v) if isinstance(v, str)
                                      else ("rounded to the printed precision", v))
                        shown = shown if isinstance(shown, str) else f"{shown:.6g}"
                        out.append(f"{name}: {label}: item {k} reads {s} in '{m.group(0)}'; expected {shown} from the "
                                   f"results ({how})")
    return out


def _known_pairs(c) -> list[tuple[float, float]]:
    """(R_th in mK/W, ΔP in kPa) of every computed design or operating point the text may quote."""
    pairs = [tuple(rp(d)) for d in c["by_id"].values()]
    pairs += [(f["r_th_k_per_w"] * 1e3, f["dp_pa"] / 1e3) for f in c["l1"]["flow_sensitivity"]]
    pairs += [(r["cfd_anchored"]["r_th_combined"] * 1e3, r["cfd_anchored"]["dp_combined_core"] / 1e3) for r in c["en"]["one_d"]]
    pairs += [tuple(pv_rp(c, i)) for i in c["pv_by_id"]]
    pairs += [(p["cases"][s][k] * 1e3, p["fin_dp_pa"] / 1e3) for p in c["plate"]["plates"].values() for s in p["cases"] for k in ("centre", "hottest")]
    pairs += [(d["cases"]["even"]["centre"] * 1e3, d["fin_dp_pa"] / 1e3) for d in c["pins_on_plate"].values()]
    pairs += [(j["result"]["r_th_k_per_w"] * 1e3, j["result"]["dp_pa"] / 1e3) for j in c["jets"]]
    return pairs


def _pair_failures(docs: dict, c) -> list[str]:
    """Every 'R mK/W at P kPa' pair, in prose or adjacent table cells, must be one computed design or operating point."""
    out, known = [], _known_pairs(c)
    for name in PUBLISHED:
        for m in re.finditer(r"{N} mK/W(?: at | and | \| ){N} kPa".format(N=N), docs[name]):
            r, dp = m.groups()
            if not any(agrees(r, kr) and agrees(dp, kp) for kr, kp in known):
                out.append(f"{name}: '{m.group(0)}' matches no computed design or operating point in the results")
    return out


def _geometry_row_failures(docs: dict, c) -> list[str]:
    """Every table row naming a straight-fin geometry 'w / t / h mm' carries that design's CFD R_th and ΔP."""
    out = []
    for name in FIRST_STUDY:
        for row in docs[name].split("\n")[1:]:
            g = re.search(r"{N} / {N} / {N} mm".format(N=N), row)
            if not g:
                continue
            d = _by_geometry(c, g.groups())
            if d is None:
                out.append(f"{name}: row '{row}' names a geometry that is not a CFD-verified design")
                continue
            for unit, v in (("mK/W", rp(d)[0]), ("kPa", rp(d)[1])):
                m = re.search(f"{N} {re.escape(unit)}", row[g.end():])
                if m is None or not agrees(m.group(1), v):
                    out.append(f"{name}: row '{row}': {unit} should be {v:.6g} for {d['cfd']['design_id']}")
    return out


# Numbers in the published text that are not study results: requirement inputs are matched against the requirements
# file (value and unit); the rest are listed here with the reason they are not checked. Each entry is a regex for the
# context; every numeric token inside a match is accepted.
NOT_RESULTS = [
    (r"1D|2D|3D", "model names"),
    (r"(?<=[ .])[123]\. (?=Which fins keep|Where does it get|Does the model match)|### [123]\. (?=It )", "section numbers"),
    (r"cropped at 100 °C and 100 kPa", "the figure's axes"),
    (r"one 35 mm chip", "name of the 35.3 mm layout"),
    (r"1 mK/W is 1 °C at 1 kW", "meaning of the unit, arithmetic"),
    (r"found 22 visible markers", "count of a past correction (docs/notes/build-log.md, 2026-12-25)"),
    (r"\[\d+(?:, \d+)*\]", "citation numbers"),
    (r"issues? #?\d+|#\d+", "issue numbers"),
    (r"\b(?:19|20)\d\d\b", "years"),
    (r"128080|021001|Transfer 256|Packag\. 145|Packag\. 146, 041118", "article numbers"),
    (r"PG\d+|\d+% propylene glycol", "coolant name"),
    (r"15 ms|under 20 milliseconds|about five seconds|about 70 minutes", "timings, machine dependent"),
    (r"most of the 60 mm plate", "plate length (requirements file), in a scope statement"),
    (r"slots and gaps of 0\.1 mm or more|of at least 0\.1 mm", "slot-jet feature limit (ASSUMPTIONS L8)"),
    (r"a doubling of pressure drop must buy at least about 16% lower resistance", "meaning of the cut-off, arithmetic"),
    (r"less than 10% further in pressure drop", "selection guard (requirements file min_dp_ratio)"),
    (r"for cut-offs from 0\.05 to 0\.60|re-runs the rule from 0\.05 to 0\.60|cut-off from 0\.05 to 0\.60|from 0\.05 to 0\.60",
     "cut-off sweep range"),
    (r"a cut-off of 0\.20 picks a denser pin array and 0\.30 a sparser one|at 0\.20 and at 0\.30", "cut-off sensitivity, plan view"),
    (r"\b\d\. \*\*[A-Z]", "list numbering"),
    (r"Level \d", "fidelity level names"),
    (r"Scientific Reports \d+:\d+|arXiv:\d+\.\d+", "bibliographic numbers"),
    (r"about 0\.7 at 0\.2 kPa, 0\.28–0\.41 from 0\.7 to 1\.6 kPa, mostly below 0\.2 beyond", "local-return figure description"),
    (r"stopped at 1\.29 kPa because it had no design between 1\.29 and 2\.28 kPa", "earlier coarser grid, historical"),
    (r"\b5% band|±5%", "parity figure band"),
    (r"six fin shapes|Six fin shapes|across all six|five designs|Five small panels", "counts in words"),
    (r"0\.15 mm pin or wavy features|the 0\.15 mm gap between strip rows", "manufacturing limit"),
    (r"returns at least 0\.25 in log-log terms", "cut-off in use"),
]


def _requirement_tokens(c) -> set:
    """(value, unit) pairs the requirements file sets; a token with that unit and value at its precision is accepted."""
    q = c["req"]
    vals = {("kW", q.heat_load_w / 1e3), ("W", q.heat_load_w), ("mm", q.footprint_width_m * 1e3), ("mm", q.flow_length_m * 1e3),
            ("×", q.footprint_width_m * 1e3), ("°C", q.inlet_temp_c), ("LPM", flow(c, 1.5)["flow_lpm"]), ("kPa", q.dp_budget_pa / 1e3),
            ("mK/W", q.r_th_threshold_k_per_w * 1e3), ("mK/W", q.r_th_objective_k_per_w * 1e3), ("mm", q.base_thickness_m * 1e3),
            ("", q.marginal_return_cutoff), ("cut-off", q.marginal_return_cutoff)}
    vals |= {("LPM", f["flow_lpm"]) for f in c["l1"]["flow_sensitivity"]}
    import yaml
    cfg = yaml.safe_load((ROOT / "examples" / "gpu_coldplate.yaml").read_text())["constraints"]
    vals |= {("mm", cfg["min_feature_mm"]), ("×", cfg["max_aspect_ratio"]), ("times", cfg["max_aspect_ratio"])}
    return vals


def _plate_tokens(c) -> set:
    """The same for README.md and docs/index.html, from the requirements of the representative plate."""
    p, s, t = c["plate"]["problem"], c["plate"]["sources_m"], c["plate"]["limits"]
    vals = {("kW", p["heat_load_w"] / 1e3), ("°C", p["inlet_temp_c"]), ("L/min", p["flow_lpm"]), ("mm", p["base_m"] * 1e3), ("kPa", p["fin_dp_pa"] / 1e3),
            ("kPa", (p["fin_dp_pa"] + p["other_dp_pa"]) / 1e3), ("mm", t["min_feature_m"] * 1e3), ("mm", t["max_height_m"] * 1e3), ("times", t["max_aspect"])}
    return vals | {(u, v * 1e3) for v in s["even"] + s["chip"] for u in ("mm", "×")}


UNIT = r"\s?(mK/W|kPa|kW|W|LPM|L/min|°C|mm|K|%|×|times|cut-off)?"


def _coverage_failures(docs: dict, c, covered: dict) -> list[str]:
    """Every number in the published prose and tables is checked by a claim, is a requirement input, or is listed in
    NOT_RESULTS with a reason. A new or reworded number therefore fails until a check covers it."""
    out = []
    for name in PUBLISHED:
        reqs = _requirement_tokens(c) if name in FIRST_STUDY else _plate_tokens(c)
        doc = docs[name]
        masked = re.sub(r"```.*?```|`[^`]*`|\]\([^)]*\)|https?://\S+", lambda m: " " * len(m.group(0)), doc, flags=re.S)
        allowed = [m.span() for p, _ in NOT_RESULTS for m in re.finditer(p, masked)]
        spans = covered[name] + allowed
        for m in re.finditer(N + UNIT, masked):
            a, b = m.span(1)
            if any(x <= a and b <= y for x, y in spans):
                continue
            unit = m.group(2) or ""
            if any(u == unit and agrees(m.group(1), v) for u, v in reqs):
                continue
            ctx_text = doc[max(0, a - 60):b + 40].replace("\n", " / ")
            out.append(f"{name}: number {m.group(1)}{(' ' + unit) if unit else ''} is not checked against the results: '…{ctx_text}…'")
    return out


def _passed(c) -> set:
    return {name for name, r in c["measured"].items() if r["verdict"] == "pass"}


def _wrong(c, metal) -> bool:
    return any(r["wrong_pairs"] for r in c["measured_order"] if r["metal"] == metal)


# Verdicts given in words: the sentence has to be there, and the results have to say the same.
VERDICTS = [
    (I, "both that ratio and the height are at my limits", lambda c: (f := c["plate"]["plates"]["side"]["fins"])["height_m"] == c["plate"]["limits"]["max_height_m"] and abs(
        f["height_m"] / min(f["fin_m"], f["gap_m"]) - c["plate"]["limits"]["max_aspect"]) < 1e-9),
    (I, "with both limits doubled", lambda c: (b := beyond("both"))["max_height_mm"] == 2e3 * c["plate"]["limits"]["max_height_m"] and b["max_ratio"] == 2 * c["plate"]["limits"]["max_aspect"]),
    (I, "inside the looser limits", lambda c: (b := beyond("both"))["height_mm"] < b["max_height_mm"] and b["height_mm"] / min(b["fin_mm"], b["gap_mm"]) < b["max_ratio"] and (
        abs(beyond("as set")["hottest_c"] - c["plate"]["problem"]["inlet_temp_c"] - c["plate"]["problem"]["heat_load_w"] * c["plate"]["plates"]["side"]["cases"]["even"]["hottest"]) < 0.01)),
    (I, "It was not a blind test.", lambda c: True),
    (I, "Two of the nine passed.", lambda c: len(c["measured"]) == 9 and _passed(c) == {"straight, copper", "straight, copper-tungsten"}),
    (I, "The same shapes in copper-tungsten gave the same verdicts, and a ninth plate with split flow missed too.", lambda c: "split flow, copper" not in _passed(c) and all(
        (n in _passed(c)) == (n + "-tungsten" in _passed(c)) for n in c["measured"] if n.endswith(", copper") and n != "split flow, copper")),
    (I, "Pins missed by up to 40%, mostly by reading too hot.", lambda c: sum(e > 0 for n, q in c["measured"].items() if "pins" in n for e in q["errors"] if abs(e) > 0.10) > (
        0.8 * sum(abs(e) > 0.10 for n, q in c["measured"].items() if "pins" in n for e in q["errors"]))),
    (I, "and it is one that failed", lambda c: c["measured"]["split flow, copper"]["verdict"] == "fail"),
    (I, "to put the fin shapes in the measured order. That failed.", lambda c: _wrong(c, "copper") and _wrong(c, "copper-tungsten")),
    (I, "every point would land inside 10%, and three of the nine plates would pass", lambda c: len(_passed(c)) == 2 and measured_plates.verdict(split_other_base()) == "pass"),
    (I, "With even heat over the whole plate, reversing changes nothing", lambda c: c["hot"]["even"]["forward"] == c["hot"]["even"]["reverse"]),
    (I, "Anyone choosing the direction from that sensor would choose the wrong one.", lambda c: (c["hot"]["pair"]["reverse"]["sensor_c"] < c["hot"]["pair"]["forward"]["sensor_c"]) and (
        c["hot"]["pair"]["reverse"]["hottest_c"] > c["hot"]["pair"]["forward"]["hottest_c"])),
    (I, "About half of each reading is not the fins at all.", lambda c: all(0.40 < x < 0.60 for m in ("copper", "copper-tungsten") for x in share_not_fins(f"straight, {m}"))),
    (I, "By my own rule this is not a pass yet.", lambda c: pins_in_time.plate_rule(_json(pins_in_time.OUT), "laminar")["verdict"] == "no verdict" and len(slim()) == 3),
    (I, "The runs with a turbulence model, which the rule asks for, have not settled either.", lambda c: not any(
        pins_in_time.wt.settled(r) for k, r in _json(pins_in_time.OUT).items() if k.startswith("aligned_sst_q3.847"))),
    (I, "switches itself off between the pins and changes almost nothing", lambda c: abs(
        (a := _json(ROOT / "validation" / "level3_pin_aligned.json"))["sst"]["3.847"]["1"]["r_th_k_per_w"] / a["laminar"]["3.847"]["1"]["r_th_k_per_w"] - 1) < 0.001),
    (I, "The first is a miss by the rule. The other two have no formal answer", lambda c: [square()[f]["verdict"] for f in (420, 264, 183)] == ["miss", "no answer", "no answer"]),
    (I, "<b>pins are not settled</b>", lambda c: square()[420]["verdict"] == "miss"),
    ("README.md", "**Pins are not settled.**", lambda c: square()[420]["verdict"] == "miss"),
    ("README.md", "Two of the nine pass, both with straight fins", lambda c: len(c["measured"]) == 9 and _passed(c) == {"straight, copper", "straight, copper-tungsten"}),
]


def _verdict_failures(texts: dict, c) -> list[str]:
    out = []
    for name, words, holds in VERDICTS:
        if words not in re.sub(r"\s+", " ", texts[name]):
            out.append(f"{name}: the verdict '{words}' is missing or reworded")
        elif not holds(c):
            out.append(f"{name}: the results no longer support '{words}'")
    return out


def failures(texts: dict) -> list[str]:
    """Every disagreement between the published text (file name -> raw text) and the committed results."""
    c = ctx()
    docs = {name: document(name, t) for name, t in texts.items()}
    covered = {name: [] for name in docs}
    out = _claim_failures(docs, c, covered) + _pair_failures(docs, c) + _geometry_row_failures(docs, c) + _verdict_failures(texts, c)
    out += _coverage_failures(docs, c, covered)
    for name in PUBLISHED:
        for value in SUPERSEDED:
            if re.search(rf"(?<![\d.]){re.escape(value)}(?![\d])", docs[name]):
                out.append(f"{name}: superseded value '{value}' from an earlier study still appears")
    bad = [i + 1 for i, line in enumerate(texts["docs/index.html"].splitlines()) if "—" in line or "–" in line]
    if bad:
        out.append(f"docs/index.html: em or en dash on lines {bad}; expected none (write ranges as 'a to b')")
    return out


def load_texts() -> dict:
    return {name: path.read_text() for name, path in TEXT.items()}


def test_published_text_matches_results():
    found = failures(load_texts())
    assert not found, "\n".join(found)


def test_number_tokens_are_complete():
    assert re.findall(N, "114.0 and 14.0, 88.9% and 8.9%, 4,485, -1.0 and −1.0, PG25, 1D") == [
        "114.0", "14.0", "88.9", "8.9", "4,485", "-1.0", "−1.0"]
    assert agrees("14.0", 14.0487) and not agrees("114.0", 14.0487) and agrees("14.05", 14.0487) and not agrees("14.04", 14.0487)
    assert agrees("0.008", ("ceil", 0.00735)) and not agrees("0.007", ("ceil", 0.00735))
    assert not agrees("-1.0", 1.03) and not agrees("−1.0", 1.03) and agrees("-1.0", -1.03)


def test_production_tolerances_are_parsed():
    tol = production_tolerances()
    assert 0 < tol["nu_eff"] < 1 and 0 < tol["f_re_fanning"] < 1


def test_document_model_reads_cells_not_markup():
    d = document("x.html", '<table><tr><td class="n a" style="x">1.0 <b>kPa</b></td><td>b</td></tr></table><p>p <img alt="q"></p>')
    assert d.split("\n") == ["p q", "1.0 kPa | b"]
    assert document("x.md", "a\n\n|  x | y |\n|---|---|\n| 1 |  2 |\n").split("\n") == ["a", "x | y", "1 | 2"]


# Corruptions of the published text that the checks must catch: (id, file, exact old text, new text).
MUTATIONS = [
    ("case study, straight-fin error", "docs/index.html", "landed within 8% of", "landed within 4% of"),
    ("case study, largest miss", "docs/index.html", "missed by up to 40%", "missed by up to 30%"),
    ("case study, slim pins over time", "docs/index.html", "the same pins read 1 to 2% too hot", "the same pins read 0 to 2% too hot"),
    ("case study, slim pins steady", "docs/index.html", "reads 12% too hot", "reads 2% too hot"),
    ("case study, the settled solves", "docs/index.html", "read 0.7 and 1.2% too hot", "read 0.7 and 0.9% too hot"),
    ("case study, the drift", "docs/index.html", "drifted by 0.45%", "drifted by 0.05%"),
    ("case study, each flow of the second lab", "docs/index.html", "reads 32, 50 and 64% too cool", "reads 32, 40 and 64% too cool"),
    ("case study, the copper block", "docs/index.html", "leaves 7 to 28%", "leaves 7 to 18%"),
    ("case study, the verdict on the second lab", "docs/index.html", "The first is a miss by the rule", "The first is a match by the rule"),
    ("README, slim pins in 3D", "README.md", "comes within 7% on one", "comes within 5% on one"),
    ("README, the second lab", "README.md", "reads 32 to 64% too cool", "reads 12 to 64% too cool"),
    ("case study, slim pins row", "docs/index.html", "-9.3 to +14.7%", "-9.3 to +9.7%"),
    ("case study, a sign lost", "docs/index.html", "-4.1 to +30.0%", "+4.1 to +30.0%"),
    ("case study, two rows swapped", "docs/index.html", "+20.7 to +39.4%", "-1.4 to +38.9%"),
    ("case study, how many passed", "docs/index.html", "Two of the nine passed", "Three of the nine passed"),
    ("case study, the order test", "docs/index.html", "That failed. In copper", "That passed. In copper"),
    ("case study, the closest plate", "docs/index.html", "it is one that failed", "it is one that passed"),
    ("case study, the fins' own error", "docs/index.html", "the model reads 17% low", "the model reads 7% low"),
    ("case study, without the correction", "docs/index.html", "-7.2 to +5.9%", "-7.2 to +3.2%"),
    ("README, channels as fine as the pick", "README.md", "was 16% too low", "was 6% too low"),
    ("README, how many pass", "README.md", "Two of the nine pass", "Three of the nine pass"),
    ("README, straight-fin error", "README.md", "came out within 8%", "came out within 4%"),
    ("case study, slots of the wide pins", "docs/index.html", "Wide pins, 2 × 4 mm, 1.0 mm slots", "Wide pins, 2 × 4 mm, 1.5 mm slots"),
    ("case study, the pick's gap", "docs/index.html", "fins: 0.21 mm gaps", "fins: 0.31 mm gaps"),
    ("case study, the pick's row", "docs/index.html", "27.6 / 30.8", "26.6 / 30.8"),
    ("case study, 1D error", "docs/index.html", "conductance reads 17% high", "conductance reads 7% high"),
    ("case study, the limit moved", "docs/index.html", "every measured point within 10%", "every measured point within 15%"),
    ("case study, the failed order", "docs/index.html", "better than straight fins at 1.5, 2.5 and 3.5", "better than straight fins at 1.5, 2.0 and 3.5"),
    ("case study, lead of the slim pins", "docs/index.html", "the model gives 8%", "the model gives 18%"),
    ("README, layouts", "README.md", "from 59.7 to 76.9 °C", "from 59.7 to 79.6 °C"),
    ("case study, layouts", "docs/index.html", "two chips 72.3 °C", "two chips 77.3 °C"),
    ("case study, cost of concentrating", "docs/index.html", "costs up to 17 °C", "costs up to 27 °C"),
    ("case study, more pressure", "docs/index.html", "buys only about 1 °C more", "buys only about 3 °C more"),
    ("case study, results strip", "docs/index.html", "Within 8% of measured", "Within 4% of measured"),
    ("case study, reversal", "docs/index.html", "about 3 °C cooler", "about 3 °C hotter"),
    ("case study, sensor reading", "docs/index.html", "the sensor reads 52.6 °C", "the sensor reads 56.2 °C"),
    ("case study, the other base thickness", "docs/index.html", "With 0.07 mm every", "With 0.7 mm every"),
    ("case study, solved designs", "docs/index.html", "(474 solved)", "(447 solved)"),
    ("first study hero R_th gains a leading digit", "docs/notes/first-study.md", "**14.0 mK/W at 1.60 kPa**", "**114.0 mK/W at 1.60 kPa**"),
    ("first study entrance margin 88.9%", "docs/notes/first-study.md", "objective margin 8.9%", "objective margin 88.9%"),
    ("first study second parity claim disagrees", "docs/notes/first-study.md", "to 1.0% on average and 2.9% at worst", "to 1.0% on average and 3.9% at worst"),
    ("first study entrance dP 1.627 kPa", "docs/notes/first-study.md", "from 1.600 to 1.617 kPa", "from 1.600 to 1.627 kPa"),
    ("first study entrance R_th 13.56 at two decimals", "docs/notes/first-study.md", "from 14.05 to 13.66 mK/W", "from 14.05 to 13.56 mK/W"),
    ("first study pin pitch 0.8 x 1.0 mm", "docs/notes/first-study.md", "at 0.8 × 0.9 mm pitch", "at 0.8 × 1.0 mm pitch"),
    ("first study screened count", "docs/notes/first-study.md", "screens 4,485 fin geometries", "screens 4,486 fin geometries"),
    ("first study hero screened count", "docs/notes/first-study.md", "| **4,485** |", "| **4,486** |"),
    ("first study hero parity worst", "docs/notes/first-study.md", "**2.9%** worst", "**3.9%** worst"),
    ("first study hero pin result", "docs/notes/first-study.md", "**4.1% worse, 8.2% worse, 1.6% better**", "**4.1% worse, 6.2% worse, 1.6% better**"),
    ("first study hero plan-view lead", "docs/notes/first-study.md", "had pins 3–6% ahead", "had pins 3–7% ahead"),
    ("first study hero columns swapped", "docs/notes/first-study.md", "| Designs screened | Recommended design |", "| Recommended design | Designs screened |"),
    ("first study CFD count in hero table", "docs/notes/first-study.md", "over the 18 CFD designs", "over the 19 CFD designs"),
    ("first study duct bound below the saved error", "docs/notes/first-study.md", "Nu to within 0.008%", "Nu to within 0.007%"),
    ("first study reference row R_th", "docs/notes/first-study.md", "| 0.42 / 0.39 / 3.75 mm | 14.9 mK/W | 1.29 kPa |",
     "| 0.42 / 0.39 / 3.75 mm | 13.9 mK/W | 1.29 kPa |"),
    ("first study 2.0 LPM flow sensitivity", "docs/notes/first-study.md", "falls to 12.8 mK/W (52.8 °C)", "falls to 12.3 mK/W (52.8 °C)"),
    ("first study plan-view straight pick", "docs/notes/first-study.md", "(13.4 mK/W at 1.31 kPa)", "(13.4 mK/W at 1.21 kPa)"),
    ("first study 3D pin difference", "docs/notes/first-study.md", "4.1% worse, 8.2% worse and 1.6% better than straight fins,", "4.1% worse, 6.2% worse and 1.6% better than straight fins,"),
    ("first study 3D straight agreement", "docs/notes/first-study.md", "−0.54% and −0.49% on pressure drop", "−0.54% and −0.39% on pressure drop"),
    ("ASSUMPTIONS heated width", "docs/ASSUMPTIONS.md", "59.64 mm (77 × 0.775 mm)", "59.84 mm (77 × 0.775 mm)"),
    # second review round (Codex, 2026-11-18): its ten probes, then more of the same classes
    ("probe: second parity maximum 9.9%", "docs/notes/first-study.md", "to 1.0% on average and 2.9% at worst.", "to 1.0% on average and 9.9% at worst."),
    ("probe: second parity unit K", "docs/notes/first-study.md", "to 1.0% on average and 2.9% at worst.", "to 1.0% on average and 2.9 K at worst."),
    ("probe: delete second parity sentence", "docs/notes/first-study.md",
     "The 1D screen and the CFD agree on thermal resistance to 1.0% on average and 2.9% at worst.\n", ""),
    ("probe: duct bound unit K", "docs/notes/first-study.md", "Nu to within 0.008%", "Nu to within 0.008 K"),
    ("probe: pin caption pitch", "docs/notes/first-study.md", "0.4 mm diameter, 0.7 × 0.6 mm pitch", "0.4 mm diameter, 0.8 × 0.6 mm pitch"),
    ("probe: solver tolerance in the first study", "docs/notes/first-study.md", "5% on a limiting Nusselt number", "2% on a limiting Nusselt number"),
    ("probe: parity average −1.0%", "docs/notes/first-study.md", "to 1.0% on average and 2.9% at worst.", "to −1.0% on average and 2.9% at worst."),
    ("finite-volume gate in the first study", "docs/notes/first-study.md", "three cases, to within 0.1% on", "three cases, to within 0.01% on"),
    ("f·Re tolerance in the first study", "docs/notes/first-study.md", "(0.2% on f·Re,", "(0.1% on f·Re,"),
    ("first study reference table row deleted", "docs/notes/first-study.md", "| Lowest resistance within 5 kPa | 0.27 / 0.26 / 2.5 mm | 11.9 mK/W | 4.66 kPa |\n", ""),
    ("first study new unchecked number", "docs/notes/first-study.md", "Straight fins remain the recommendation.", "Straight fins remain the recommendation at 17.3 mK/W."),
    # the representative plate
    ("case study, centre and hottest swapped", "docs/index.html", "15.4 / 19.7", "19.7 / 15.4"),
    ("case study, flat range", "docs/index.html", "From 3 to 10 kPa the best fins", "From 3 to 20 kPa the best fins"),
    ("case study, thicker fins", "docs/index.html", "read 15.9 mK/W instead of 15.4", "read 15.6 mK/W instead of 15.4"),
    ("case study, judged value", "docs/index.html", "the pick reads 18.5 mK/W", "the pick reads 15.4 mK/W"),
    ("case study, target", "docs/index.html", "heater is 22 mK/W at most", "heater is 25 mK/W at most"),
    ("case study, heater change", "docs/index.html", "adds 12.2 mK/W", "adds 11.2 mK/W"),
    ("case study, the fins against the limit", "docs/index.html", "fins are 20 times as tall", "fins are 10 times as tall"),
    ("case study, what easier fins cost", "docs/index.html", "runs about 0.5 °C hotter", "runs about 0.1 °C hotter"),
    ("case study, past the limits", "docs/index.html", "run only about 0.2 °C cooler", "run only about 1.2 °C cooler"),
    ("README, the pick", "README.md", "0.20 mm fins, 4.00 mm tall", "0.25 mm fins, 4.00 mm tall"),
    ("README new unchecked number", "README.md", "has not been built or measured.", "has not been built or measured at 23.8 mK/W."),
]


@pytest.mark.parametrize("name, old, new", [m[1:] for m in MUTATIONS], ids=[m[0] for m in MUTATIONS])
def test_checks_catch_mutation(name, old, new):
    texts = load_texts()
    assert texts[name].count(old) == 1, f"mutation target not found exactly once in {name}: {old!r}"
    texts[name] = texts[name].replace(old, new)
    assert failures(texts), f"{name}: corrupting {old!r} to {new!r} was not caught"


PRESENTATION_ONLY = [
    ("first study table cells padded", "docs/notes/first-study.md", "| 0.42 / 0.39 / 3.75 mm | 14.9 mK/W | 1.29 kPa |", "|  0.42 / 0.39 / 3.75 mm  |  14.9 mK/W |   1.29 kPa  |"),
]


@pytest.mark.parametrize("name, old, new", [m[1:] for m in PRESENTATION_ONLY], ids=[m[0] for m in PRESENTATION_ONLY])
def test_presentation_changes_do_not_fail(name, old, new):
    texts = load_texts()
    assert texts[name].count(old) == 1, f"target not found exactly once in {name}: {old!r}"
    texts[name] = texts[name].replace(old, new)
    found = failures(texts)
    assert not found, "\n".join(found)


SOURCES = {"plate_choice.png": "examples/output/plate_1kw/choice.png", "plate_changes.png": "examples/output/plate_1kw/changes.png"}


def test_index_images_are_current():
    """The page is served from docs/, so it holds copies; a study that is run again must not leave an old picture there."""
    old = [name for name, src in SOURCES.items() if (ROOT / "docs/img" / name).read_bytes() != (ROOT / src).read_bytes()]
    assert not old, f"copy these again into docs/img: {old}"


def test_index_images_exist():
    index = TEXT["docs/index.html"]
    refs = re.findall(r'src="(img/[^"]+)"', index.read_text())
    assert refs, "docs/index.html: no img/ references found"
    missing = [r for r in refs if not (index.parent / r).exists()]
    assert not missing, f"docs/index.html: referenced images missing from docs/: {missing}"


@pytest.mark.parametrize("name", ["README.md", "docs/notes/first-study.md"])
def test_links_inside_the_repository_exist(name):
    refs = re.findall(r"\]\((?!https?://|#)([^)#]+)[^)]*\)", TEXT[name].read_text())
    missing = [r for r in refs if not (TEXT[name].parent / r).exists()]
    assert refs and not missing, f"{name}: broken links: {missing}"
