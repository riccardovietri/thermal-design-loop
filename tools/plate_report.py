"""plate_report: figures and summary for run_plate. Every number comes from the study's results; only units change here."""
import json
from pathlib import Path

from . import plotstyle as ps

MK = 1e3
PATHS = {"side": "side to side", "split": "split flow"}
COLOUR = {"side": ps.BLUE, "split": ps.ACCENT}
IN_3D = Path("validation/level3_plate.json")  # written by validation/level3_plate.py --run


def fins_text(row: dict) -> str:
    return f"{MK * row['gap_m']:.2f} / {MK * row['fin_m']:.2f} / {MK * row['height_m']:.2f}"


def source_text(study: dict, name: str) -> str:
    w, l = study["sources_m"][name]
    return f"{MK * w:g} × {MK * l:g} mm"


def flat_range(front: list[dict], pick: dict, within: float) -> tuple[float, float]:
    """The lowest and highest pressure limits whose best fins read within the given fraction of the pick's cases: center and hottest point,
    under every heater."""
    ok = [r["limit_kpa"] for r in front if all(abs(r["side"]["cases"][s][k] / pick[s][k] - 1) <= within + 1e-12
                                               for s in pick for k in ("centre", "hottest"))]
    return min(ok), max(ok)


def in_3d(design_id: str, saved: Path = IN_3D) -> str:
    """What OpenFOAM says about these fins, or that it has not been asked."""
    data = json.loads(saved.read_text()) if saved.exists() else {}
    if data.get("design_id") != design_id:
        return "The new fins have not been solved in 3D"
    r, dp = (100 * (data["levels"]["1"][k] / data["level1"][k] - 1) for k in ("r_th_k_per_w", "dp_pa"))
    return f"3D gives {r:+.1f}% in resistance and {dp:+.1f}% in pressure drop on the new fins"


def flow_note(study: dict, flow_lpm: float) -> str:
    """Said beside a flow at which the new fins need more pressure than the limit they were chosen for."""
    dp = study["plates"]["side"]["fin_dp_pa"] * flow_lpm / study["problem"]["flow_lpm"]
    return f", which takes {dp / 1e3:.1f} kPa in the fins" if dp > study["problem"]["fin_dp_pa"] else ""


def plot_front(study: dict, out: Path) -> None:
    """Best fins at each pressure limit under both heat sources: hottest point (solid) and center (dashed), both flow paths."""
    fig, axes = ps.figure(4.9, 1, 2, sharey=True)
    old = study["plates"]["earlier"]
    for ax, name in zip(axes, study["sources_m"]):
        for path, c in COLOUR.items():
            x = [r[path]["fin_dp_pa"] / 1e3 for r in study["front"]]
            for key, ls in (("hottest", "-"), ("centre", "--")):
                ax.plot(x, [MK * r[path]["cases"][name][key] for r in study["front"]], color=c, ls=ls,
                        label=f"{PATHS[path].capitalize()}, {'hottest point' if key == 'hottest' else 'center'}")
        for key, m in (("side", "side"), ("side_fins_split", "split")):
            p = study["plates"][key]
            ax.plot([p["fin_dp_pa"] / 1e3] * 2, [MK * p["cases"][name][k] for k in ("hottest", "centre")], "o", color=COLOUR[m], ms=8, mec="white",
                    mew=1.5, zorder=5)
        ax.plot([old["fin_dp_pa"] / 1e3] * 2, [MK * old["cases"][name][k] for k in ("hottest", "centre")], "s", color=ps.MUTED, ms=8, mec="white",
                mew=1.5, zorder=5, label="Earlier fins, side to side")
        ax.axvline(study["problem"]["fin_dp_pa"] / 1e3, color=ps.INK, lw=1, ls=":")
        ax.set_xscale("log")
        lo, hi = 0.2, 24
        ax.set_xlim(lo, hi)
        ps.plain_log_ticks(ax, lo, hi, ticks=(0.2, 0.5, 1, 2, 5, 10, 20))
        ax.set_title(f"1 kW over {source_text(study, name)}")
        ax.set_xlabel("Pressure drop in the fins (kPa)")
    axes[0].set_ylabel("Heated face to inlet (mK/W)")
    axes[0].set_ylim(0, None)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="outside lower center", ncols=2)
    ps.save(fig, out)


def change_rows(study: dict) -> list[dict]:
    """What moves the center reading of the design case. earlier_work: what most of the 60 × 60 mm effort went into."""
    p, m = study["problem"], study["model"]
    even = {(r["key"], r["value"]): MK * r["change"] for r in study["changes"]["even"]}
    base = MK * study["plates"]["side"]["cases"]["even"]["centre"]
    again = {(r["key"], r["value"]): MK * r["cases"]["even"]["centre"] - base for r in study["chosen_again"]["side"]}

    def row(name, items, earlier=False):
        items = sorted(items)
        lo, hi = items[0], items[-1]
        return {"name": name, "low": min(lo[0], 0.0), "high": max(hi[0], 0.0), "low_label": lo[1] if lo[0] < 0 else "",
                "high_label": hi[1] if hi[0] > 0 else "", "earlier_work": earlier}

    pair = lambda src, key, fmt: [(v, fmt.format(k[1])) for k, v in src.items() if k[0] == key]
    rows = [
        row("Heat over the chip only", [(even["source", "chip"], source_text(study, "chip"))]),
        row(f"Interface, {p['interface_k_cm2_w']:g} K·cm²/W", pair(even, "interface_k_cm2_w", "{:g}")),
        row("Split flow, at the center", [(even["flow_path", "split"], "split")]),
        row("Allowance for model error", [(MK * m["allowance"], "plate ÷ 0.8")]),
        row(f"Flow, {p['flow_lpm']:g} L/min", pair(even, "flow_lpm", "{:g}")),
        row(f"Base, {MK * p['base_m']:g} mm", pair(even, "base_mm", "{:g}")),
        row("Fins 60 × 60 mm", pair(even, "finned_side_mm", "{:g} mm")),
        row(f"Pressure for the fins, {p['fin_dp_pa'] / 1e3:g} kPa", pair(again, "fin_dp_kpa", "{:g}")),
        row("Fin height limit, 20:1", pair(again, "max_aspect", "{:g}:1")),
        row("1D instead of CFD", [(MK * m["screen_instead_of_cfd"], "1D")], True),
        row("Developing flow", [(MK * m["developing_flow"], "included")], True),
    ]
    return sorted(rows, key=lambda r: max(abs(r["low"]), abs(r["high"])))


def plot_changes(study: dict, out: Path) -> None:
    rows = change_rows(study)
    fig, ax = ps.figure(0.42 * len(rows) + 1.5)
    for y, r in enumerate(rows):
        ax.barh(y, r["high"] - r["low"], left=r["low"], height=0.56, color=ps.ACCENT if r["earlier_work"] else ps.BLUE)
        for key, dx, ha in (("low", -5, "right"), ("high", 5, "left")):
            if r[f"{key}_label"]:
                ax.annotate(f"{r[f'{key}_label']} ({r[key]:+.1f})", (r[key], y), xytext=(dx, 0), textcoords="offset points", ha=ha, va="center",
                            fontsize=ps.SMALL)
    ax.axvline(0, color=ps.INK, lw=1)
    ax.set_yticks(range(len(rows)), [r["name"] for r in rows])
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="y", visible=False)
    lo, hi = min(r["low"] for r in rows), max(r["high"] for r in rows)
    ax.set_xlim(lo - 0.25 * (hi - lo), hi + 0.42 * (hi - lo))
    base = MK * study["plates"]["side"]["cases"]["even"]["centre"]
    ax.set_xlabel(f"Change in the center reading, from {base:.1f} (mK/W)")
    ax.set_title("What moves the answer")
    ps.save(fig, out)


def plot_maps(study: dict, maps: dict, out: Path) -> None:
    names = list(study["sources_m"])
    fig, axes = ps.figure(7.2, len(names), 2, sharex=True, sharey=True)
    top = max(m["t"].max() for m in maps.values())
    for i, name in enumerate(names):
        for j, path in enumerate(PATHS):
            ax, m = axes[i][j], maps[name, path]
            c = ax.contourf(MK * m["x"], MK * m["y"], m["t"].T, levels=ps.field_levels(0, top), cmap="inferno")
            w, l = m["source_m"]
            ax.add_patch(ps.plt.Rectangle((-MK * l / 2, -MK * w / 2), MK * l, MK * w, fill=False, ec="white", lw=1.2, ls="--"))
            ax.set_aspect("equal")
            ax.set_xlim(MK * m["x"][0], MK * m["x"][-1])
            ax.set_ylim(MK * m["y"][0], MK * m["y"][-1])
            ax.set_title(f"{source_text(study, name)}, {PATHS[path]}")
            if i == len(names) - 1:
                ax.set_xlabel("Along the channels (mm)")
            if j == 0:
                ax.set_ylabel("Across (mm)")
    ps.no_grid(*axes.ravel())
    ps.colorbar(fig, c, axes, "Copper above the inlet (K)", 0, top, shrink=0.8)
    ps.save(fig, out)


def _section(ax, fins: dict, title: str, note: str, strong: bool) -> None:
    """Fins of one design seen along the flow, 2 mm wide and to scale: copper, with coolant between."""
    from matplotlib.patches import Rectangle
    gap, fin, height, wide, base = (*(fins[k] * 1e3 for k in ("gap_m", "fin_m", "height_m")), 2.0, 0.5)
    ax.add_patch(Rectangle((0, base), wide, height, color="#bfdbfe", lw=0))
    ax.add_patch(Rectangle((0, 0), wide, base, color=ps.COPPER, lw=0))
    x = gap / 2
    while x < wide:
        ax.add_patch(Rectangle((x, base), min(fin, wide - x), height, color=ps.COPPER, lw=0))
        x += gap + fin
    ax.set(xlim=(0, wide), ylim=(0, 4.5), aspect="equal", xticks=[], yticks=[])
    ax.set_title(title, fontsize=11.5, fontweight="bold" if strong else "normal", color=ps.BLUE if strong else ps.INK)
    ax.set_xlabel(note, fontsize=ps.SMALL, color=ps.INK, linespacing=1.5)
    ps.no_grid(ax)
    for spine in ax.spines.values():
        spine.set_visible(False)


def plot_choice(study: dict, screened: tuple, out: Path) -> None:
    """Every fin shape tried, the best at each pressure limit, the pick, and what three of the best look like."""
    inlet, watts, budget = study["problem"]["inlet_temp_c"], study["problem"]["heat_load_w"], study["problem"]["fin_dp_pa"] / 1e3
    ps.apply()
    fig = ps.plt.figure(figsize=(ps.WIDTH_IN, 4.7), constrained_layout=True)
    grid = fig.add_gridspec(1, 4, width_ratios=[3.7, 1, 1, 1])
    a = fig.add_subplot(grid[0])
    dp, r = screened
    a.axvspan(budget, 100, color="#f3f4f6", zorder=0)
    a.plot(dp / 1e3, inlet + watts * r, ".", ms=2.6, color="#9ca3af", mew=0, alpha=0.75, zorder=1, rasterized=True)
    best = [q["side"] for q in study["front"]]
    temp = lambda q: inlet + watts * q["cases"]["even"]["hottest"]
    a.plot([q["fin_dp_pa"] / 1e3 for q in best], [temp(q) for q in best], "-", color=ps.BLUE, lw=2.6, zorder=3)
    pick = study["plates"]["side"]
    x, y = pick["fin_dp_pa"] / 1e3, temp(pick)
    a.plot(x, y, "o", color=ps.BLUE, ms=12, mec="white", mew=2, zorder=5)
    a.set_xscale("log")
    a.set(xlim=(0.4, 100), ylim=(50, 100), xlabel="Pressure drop in the fins (kPa)", ylabel="Hottest point at 1 kW (°C)")
    ps.plain_log_ticks(a, 0.4, 100, ticks=(1, 2, 5, 10, 20, 50))
    a.text(budget * 1.12, 98, "over the 5 kPa\nallowed", va="top", fontsize=ps.SMALL, color=ps.MUTED)
    a.annotate(f"the pick, {y:.1f} °C", (x, y), (x, 53.2), ha="left", color=ps.BLUE, fontsize=12, fontweight="bold",
               arrowprops={"arrowstyle": "-", "color": ps.BLUE, "lw": 1.2, "shrinkB": 6})
    a.annotate("best fins at\neach pressure", (best[0]["fin_dp_pa"] / 1e3, temp(best[0])), (0.46, 54.5), color=ps.BLUE, fontsize=ps.SMALL,
               arrowprops={"arrowstyle": "-", "color": ps.BLUE, "lw": 1.2})
    a.text(0.46, 98, f"{study['n_screened']:,} fin shapes,\none dot each", va="top", color=ps.INK, fontsize=ps.SMALL)
    at = {q["limit_kpa"]: q["side"] for q in study["front"]}
    for k, (limit, strong) in enumerate(((1, False), (5, True), (20, False))):
        q = at[limit]
        f = q["fins"]
        _section(fig.add_subplot(grid[k + 1]), f, "The pick" if strong else f"At {limit} kPa",
                 f"{temp(q):.1f} °C\n{MK * f['gap_m']:.2f} mm gaps\n{MK * f['fin_m']:.2f} mm fins\n{MK * f['height_m']:.2f} mm tall", strong)
    ps.save(fig, out, trim=True)


def summary(study: dict) -> str:
    p, t, plates = study["problem"], study["targets"], study["plates"]
    side, same, old = plates["side"], plates["side_fins_split"], plates["earlier"]
    get = lambda q, src, key: MK * q["cases"][src][key]
    failed = [c["check"] for c in study["checks"] if not c["pass"]]
    verdict = lambda v: "no verdict" if failed else "meets want" if v <= t["want"] else ("meets must" if v <= t["must"] else "misses must")
    lo, hi = flat_range(study["front"], side["cases"], 0.10)
    flat = [r["side"]["fins"] for r in study["front"] if lo <= r["limit_kpa"] <= hi]
    gaps = [f["gap_m"] for f in flat]
    names = {"earlier": "Earlier fins, side to side", "side": "**New fins, side to side**", "side_fins_split": "**Same new fins, split flow**",
             "split": "Fins chosen for split flow"}
    L = ["# The representative 1 kW plate", "",
         f"Problem: SPEC Amendment 5. Every input has a source and an objection in [ASSUMPTIONS](../../../docs/ASSUMPTIONS.md), rows N1 to N16. "
         f"{study['n_screened']:,} fin shapes screened in 1D, {study['n_solved']} solved with the Level 1 CFD. **Model results. Nothing here is a "
         "measurement, and ports, manifolds and uneven flow are not modeled.**", "",
         *([f"**Checks failed: {'; '.join(failed)}. This study makes no recommendation.** The fins below are what the rule would pick; they are provisional.",
            ""] if failed else []),
         f"**{'Provisional, not recommended' if failed else 'Pick'}: {fins_text(side['fins'])} mm (gap / fin / height), straight skived copper fins.** Side to side at {p['flow_lpm']:g} L/min it reads "
         f"{get(side, 'even', 'centre'):.1f} mK/W at the center of a 50 × 50 mm heater, interface included, for {side['fin_dp_pa'] / 1e3:.1f} kPa in the "
         f"fins. The earlier pick reads {get(old, 'even', 'centre'):.1f} for {old['fin_dp_pa'] / 1e3:.1f} kPa.", "", "## Plates", ""]
    for name, title in (("even", "Design case"), ("chip", "Chip-size source, indicative")):
        L += [f"**{title}: 1 kW over {source_text(study, name)}** (mK/W, heated face to inlet, interface included)", "",
              "| Plate | Gap / fin / height (mm) | Fins only (kPa) | Center | Mean | Hottest | Plate + interface at the center |"
              + (" Judged |" if name == "even" else ""), "|---|---|---:|---:|---:|---:|---|" + ("---|" if name == "even" else "")]
        for key, q in plates.items():
            c = q["cases"][name]
            L.append(f"| {names[key]} | {fins_text(q['fins'])} | {q['fin_dp_pa'] / 1e3:.2f} | {MK * c['centre']:.1f} | "
                     f"{MK * (c['plate_mean'] + c['interface']):.1f} | {MK * c['hottest']:.1f} | {MK * c['plate_centre']:.1f} + {MK * c['interface']:.1f} |"
                     + (f" {MK * c['judged']:.1f}, {verdict(c['judged'])} |" if name == "even" else ""))
        L.append("")
    L += [f"- Judged: the plate part divided by {t['allowance']:g} for model error, plus the interface, against must {MK * t['must']:g} and want "
          f"{MK * t['want']:g} mK/W.",
          f"- Yardstick for the chip-size source: {MK * t['yardstick']:g} mK/W at the center is 75 °C with 45 °C coolant. The 75 °C is OCP's advice for the lid of its test "
          "heater, and this source has no lid. Side to side, the new fins read "
          f"{get(side, 'chip', 'centre'):.1f} as calculated and {get(side, 'chip', 'judged'):.1f} with the same allowance for model error, so this case is "
          "**not settled** by the model.",
          "- The center flatters split flow: the coldest coolant enters right under the sensor, and conduction along the fins, left out here, would add up to "
          "0.9 mK/W (N5). At the hottest point the two flow paths are within "
          f"{100 * (1 - get(same, 'even', 'hottest') / get(side, 'even', 'hottest')):.0f}% and {100 * (1 - get(same, 'chip', 'hottest') / get(side, 'chip', 'hottest')):.0f}%, "
          "closer than the models can separate.", "",
          "![Best fins at each pressure limit](front.png)", "",
          "The best fins at every pressure limit from 1 to 20 kPa side to side, and the same fins with split flow. Circles: the new fins. Dotted "
          "line: the 5 kPa allocation. From 15 kPa side to side the best fins sit at the smallest gap and fin allowed, so the curve ends there.", "",
          f"**From {lo:g} to {hi:g} kPa the best fins read within 10% of the pick under both heaters, which is less than the models can separate (N15).** The "
          f"gaps there run from {MK * min(gaps):.2f} to {MK * max(gaps):.2f} mm.", "", "| Limit, side to side (kPa) | Gap / fin / height (mm) | Center, design case | Hottest, chip-size source |",
          "|---:|---|---:|---:|"]
    L += [f"| {r['limit_kpa']:g} | {fins_text(r['side']['fins'])} | {get(r['side'], 'even', 'centre'):.1f} | {get(r['side'], 'chip', 'hottest'):.1f} |"
          for r in study["front"]]
    L += ["", f"**Thicker fins cost little.** The best fins inside {p['fin_dp_pa'] / 1e3:g} kPa at each thickness. A fabricator calls 0.25 to 0.40 mm comfortable in "
          "copper and 0.15 to 0.20 mm the practical minimum (N12).", "", "| Fin (mm) | Gap / fin / height (mm) | Fins only (kPa) | Center, design case | Hottest, chip-size source |",
          "|---:|---|---:|---:|---:|"]
    L += [f"| {MK * r['fins']['fin_m']:.2f} | {fins_text(r['fins'])} | {r['fin_dp_pa'] / 1e3:.2f} | {get(r, 'even', 'centre'):.1f} ({100 * (get(r, 'even', 'centre') / get(side, 'even', 'centre') - 1):+.0f}%) | "
          f"{get(r, 'chip', 'hottest'):.1f} |" for r in study["thickness"]]
    label = {"source": "Heat source", "flow_path": "Flow path", "flow_lpm": "Flow (L/min)", "interface_k_cm2_w": "Interface (K·cm²/W)",
             "base_mm": "Base (mm)", "finned_side_mm": "Finned square (mm)", "fin_dp_kpa": "Pressure for the fins (kPa)",
             "max_aspect": "Height limit (× gap or fin)", "min_feature_mm": "Smallest gap and fin (mm)"}
    L += ["", "## What moves the answer", "", "![What moves the answer](changes.png)", "",
          "One assumption changed at a time from the design case, same fins unless a limit changed. Orange: what much of the 60 × 60 mm work went into.",
          "", "| Changed | To | Design case, center / hottest | Chip-size source, center / hottest |", "|---|---|---:|---:|"]
    ch = {s: {(r["key"], r["value"]): r for r in rows} for s, rows in study["changes"].items()}
    cell = lambda r: f"{MK * r['change']:+.1f} / {MK * r['hottest_change']:+.1f}" if r else "—"
    for key in dict.fromkeys([*ch["even"], *ch["chip"]]):
        if key[0] != "source":
            note = flow_note(study, key[1]) if key[0] == "flow_lpm" else ""
            L.append(f"| {label[key[0]]} | {PATHS.get(key[1], key[1])}{note} | {cell(ch['even'].get(key))} | {cell(ch['chip'].get(key))} |")
    for r in study["chosen_again"]["side"]:
        d = [f"{MK * (r['cases'][s]['centre'] - side['cases'][s]['centre']):+.1f} / {MK * (r['cases'][s]['hottest'] - side['cases'][s]['hottest']):+.1f}"
             for s in ("even", "chip")]
        L.append(f"| {label[r['key']]} | {r['value']:g}: {fins_text(r['fins'])} | {d[0]} | {d[1]} |")
    L += ["", "![Temperatures](maps.png)", "", "Copper on the heated side above the coolant inlet, new fins, interface not included. Dashed: the heater.", "",
          "## Earlier findings under the new assumptions", ""] + scoreboard(study) + ["", "## Checks", "", "| Check | Value | Limit | Result |",
          "|---|---|---|---|"]
    L += [f"| {c['check']} | {c['value']} | {c['limit']} | {'pass' if c['pass'] else '**fail**'} |" for c in study["checks"]]
    return "\n".join(L) + "\n"


def scoreboard(study: dict) -> list[str]:
    m, plates = study["model"], study["plates"]
    side, old, same = plates["side"], plates["earlier"], plates["side_fins_split"]
    get = lambda q, src, key: MK * q["cases"][src][key]
    lower = 100 * (1 - get(side, "even", "centre") / get(old, "even", "centre"))
    pins = study["earlier_shapes"]["pins"]
    old_limit = min(pins[0]["straight"], key=int)
    worse = [100 * (q["r_th_k_per_w"] / q["straight"][old_limit] - 1) for q in pins]
    high = lambda q: 100 * (q["fins"]["h_eff_1d"] / q["fins"]["h_eff_w_m2k"] - 1)
    same_dp, jet = study["same_pressure"], study["earlier_shapes"]["slot_jet"]
    span = lambda v: f"{min(v):+.0f} to {max(v):+.0f}%"
    return ["| Earlier finding | Now | Why |", "|---|---|---|",
            f"| Best fins {fins_text(old['fins'])} mm | **Changes** to {fins_text(side['fins'])} mm, {lower:.0f}% lower at the center for "
            f"{side['fin_dp_pa'] / old['fin_dp_pa']:.0f} times the fin pressure drop | The marginal-return rule stopped early, and the height limit of {old_limit}:1 kept the "
            f"fins coarse. At the earlier fins' own pressure drop the new limits give {get(same_dp['earlier'], 'even', 'centre'):.1f}, "
            f"{100 * (1 - get(same_dp['earlier'], 'even', 'centre') / get(old, 'even', 'centre')):.0f}% lower |",
            f"| 14.05 mK/W meets the 15 mK/W objective | **Dropped** | Heat over the whole 60 × 60 mm plate, no interface. The same fins read "
            f"{get(old, 'even', 'centre'):.1f} here and {get(old, 'chip', 'centre'):.1f} under a chip-size source |",
            f"| 1D, 2D and 3D models agree for straight fins | **Narrowed**: 2D and 3D, not 1D | The 1D fin conductance reads {high(side):.0f}% high on the new fins against "
            f"{high(old):.0f}% on the earlier ones. In place of CFD it moves the center by {MK * m['screen_instead_of_cfd']:+.1f} mK/W, or "
            f"{MK * m['screen_instead_of_cfd_chip']:+.1f} under the chip-size source. {in_3d(side['fins']['design_id'])} |",
            f"| Developing flow is a small correction | **Stands** | {MK * m['developing_flow']:+.1f} mK/W side to side, averaged along the channel. Not worked out for the center "
            "with split flow, where it would lower the reading more |",
            f"| Round pins lose to straight fins at equal pressure drop | **Not resolved** | The three pin layouts solved in 3D read {span(worse)} in resistance against straight fins with the "
            f"same {old_limit}:1 limit, less than the models can separate. Pins were not chosen again for the new limits, and slim diamond pins, which beat straight "
            "fins in published tests, were never tried |",
            f"| Slot jets do not compete | **Stands** for jets onto a flat face, as tried | At the best jet's own {jet['dp_pa'] / 1e3:.1f} kPa, "
            f"{jet['h_eff_w_m2k'] / 1e3:.0f} against {same_dp['slot_jet']['fins']['h_eff_w_m2k'] / 1e3:.0f} kW/m²K for straight fins |",
            f"| Flow path was never tested | **New** | Same fins, split flow: a quarter of the fin pressure drop, center "
            f"{get(same, 'even', 'centre') - get(side, 'even', 'centre'):+.1f}, hottest point {get(same, 'even', 'hottest') - get(side, 'even', 'hottest'):+.1f} mK/W |"]


def write(study: dict, maps: dict, screened: tuple, out: Path) -> None:
    plot_front(study, out / "front.png")
    plot_changes(study, out / "changes.png")
    plot_maps(study, maps, out / "maps.png")
    plot_choice(study, screened, out / "choice.png")
    (out / "summary.md").write_text(summary(study))


def read(path: Path) -> dict:
    return json.loads(Path(path).read_text())
