"""plate_report: figures and summary for run_plate. Every number comes from the study's results; only units change here."""
import json
from pathlib import Path

from . import plotstyle as ps

MK = 1e3
PATHS = {"side": "side to side", "split": "split flow"}
COLOUR = {"side": ps.BLUE, "split": ps.ACCENT}


def fins_text(row: dict) -> str:
    return f"{MK * row['gap_m']:.2f} / {MK * row['fin_m']:.2f} / {MK * row['height_m']:.2f}"


def source_text(study: dict, name: str) -> str:
    w, l = study["sources_m"][name]
    return f"{MK * w:g} × {MK * l:g} mm"


def flat_range(front: list[dict], centre: float, within: float) -> tuple[float, float]:
    """The lowest and highest pressure limits whose best fins read within the given fraction of `centre` on the design case."""
    ok = [r["limit_kpa"] for r in front if abs(r["side"]["cases"]["even"]["centre"] / centre - 1) <= within + 1e-12]
    return min(ok), max(ok)


def plot_front(study: dict, out: Path) -> None:
    """Best fins at each pressure limit under both heat sources: hottest point (solid) and centre (dashed), both flow paths."""
    fig, axes = ps.figure(4.9, 1, 2, sharey=True)
    old = study["plates"]["earlier"]
    for ax, name in zip(axes, study["sources_m"]):
        for path, c in COLOUR.items():
            x = [r[path]["fin_dp_pa"] / 1e3 for r in study["front"]]
            for key, ls in (("hottest", "-"), ("centre", "--")):
                ax.plot(x, [MK * r[path]["cases"][name][key] for r in study["front"]], color=c, ls=ls,
                        label=f"{PATHS[path].capitalize()}, {'hottest point' if key == 'hottest' else 'centre'}")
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
        w, l = study["sources_m"][name]
        ax.set_title(f"1 kW over {source_text(study, name)}")
        ax.set_xlabel("Pressure drop in the fins (kPa)")
    axes[0].set_ylabel("Heated face to inlet (mK/W)")
    axes[0].set_ylim(0, None)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="outside lower center", ncols=2)
    ps.save(fig, out)


def change_rows(study: dict) -> list[dict]:
    """What moves the centre reading of the design case. earlier_work: what most of the 60 × 60 mm effort went into."""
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
        row("Split flow, at the centre", [(even["flow_path", "split"], "split")]),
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
    ax.set_xlabel(f"Change in the centre reading, from {base:.1f} (mK/W)")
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


def summary(study: dict) -> str:
    p, t, m, plates = study["problem"], study["targets"], study["model"], study["plates"]
    side, split, same, old = plates["side"], plates["split"], plates["side_fins_split"], plates["earlier"]
    get = lambda q, src, key: MK * q["cases"][src][key]
    verdict = lambda v: "meets want" if v <= t["want"] else ("meets must" if v <= t["must"] else "misses must")
    lo, hi = flat_range(study["front"], side["cases"]["even"]["centre"], 0.10)
    flat = [r["side"]["fins"] for r in study["front"] if lo <= r["limit_kpa"] <= hi]
    gaps, thick = [f["gap_m"] for f in flat], [f["fin_m"] for f in flat]
    names = {"earlier": "Earlier fins, side to side", "side": "**New fins, side to side**", "side_fins_split": "**Same new fins, split flow**",
             "split": "Fins chosen for split flow"}
    L = ["# The representative 1 kW plate", "",
         f"Problem: SPEC Amendment 5. Every input has a source and an objection in [ASSUMPTIONS](../../../docs/ASSUMPTIONS.md), rows N1 to N16. "
         f"{study['n_screened']:,} fin shapes screened in 1D, {study['n_solved']} solved with the Level 1 CFD. **Model results. Nothing here is a "
         "measurement, and ports, manifolds and uneven flow are not modelled.**", "",
         f"**Pick: {fins_text(side['fins'])} mm (gap / fin / height), straight skived copper fins.** Side to side at {p['flow_lpm']:g} L/min it reads "
         f"{get(side, 'even', 'centre'):.1f} mK/W at the centre of a 50 × 50 mm heater, interface included, for {side['fin_dp_pa'] / 1e3:.1f} kPa in the "
         f"fins. The earlier pick reads {get(old, 'even', 'centre'):.1f}.", "", "## Plates", ""]
    for name, title in (("even", "Design case"), ("chip", "Chip-size source, indicative")):
        L += [f"**{title}: 1 kW over {source_text(study, name)}** (mK/W, heated face to inlet, interface included)", "",
              "| Plate | Gap / fin / height (mm) | Fins only (kPa) | Centre | Mean | Hottest | Plate + interface at the centre |"
              + (" Judged |" if name == "even" else ""), "|---|---|---:|---:|---:|---:|---|" + ("---|" if name == "even" else "")]
        for key, q in plates.items():
            c = q["cases"][name]
            L.append(f"| {names[key]} | {fins_text(q['fins'])} | {q['fin_dp_pa'] / 1e3:.2f} | {MK * c['centre']:.1f} | "
                     f"{MK * (c['plate_mean'] + c['interface']):.1f} | {MK * c['hottest']:.1f} | {MK * c['plate_centre']:.1f} + {MK * c['interface']:.1f} |"
                     + (f" {MK * c['judged']:.1f}, {verdict(c['judged'])} |" if name == "even" else ""))
        L.append("")
    L += [f"- Judged: the plate part divided by {t['allowance']:g} for model error, plus the interface, against must {MK * t['must']:g} and want "
          f"{MK * t['want']:g} mK/W.",
          f"- Yardstick for the chip-size source: {MK * t['yardstick']:g} mK/W at the centre is 75 °C with 45 °C coolant. Side to side, the new fins read "
          f"{get(side, 'chip', 'centre'):.1f} as calculated and {get(side, 'chip', 'judged'):.1f} with the same allowance for model error, so this case is "
          "**not settled** by the model.",
          "- The centre flatters split flow: the coldest coolant enters right under the sensor, and conduction along the fins, left out here, would add up to "
          "0.9 mK/W (N5). At the hottest point the two flow paths are within "
          f"{100 * (1 - get(same, 'even', 'hottest') / get(side, 'even', 'hottest')):.0f}% and {100 * (1 - get(same, 'chip', 'hottest') / get(side, 'chip', 'hottest')):.0f}%, "
          "closer than the models can separate.", "",
          "![Best fins at each pressure limit](front.png)", "",
          "The best fins at every pressure limit from 1 to 20 kPa side to side, and the same fins with split flow. Circles: the new fins. Dotted "
          "line: the 5 kPa allocation.", "",
          f"**From {lo:g} to {hi:g} kPa the best fins read within 10% of the pick, which is less than the models can separate (N15).** So the choice is a range, "
          f"gaps of {MK * min(gaps):.2f} to {MK * max(gaps):.2f} mm with fins {MK * min(thick):.2f} to {MK * max(thick):.2f} mm thick, and the wider gaps are "
          "the easier ones to make and keep clean.", "", "| Limit, side to side (kPa) | Gap / fin / height (mm) | Centre, design case | Hottest, chip-size source |",
          "|---:|---|---:|---:|"]
    L += [f"| {r['limit_kpa']:g} | {fins_text(r['side']['fins'])} | {get(r['side'], 'even', 'centre'):.1f} | {get(r['side'], 'chip', 'hottest'):.1f} |"
          for r in study["front"]]
    label = {"source": "Heat source", "flow_path": "Flow path", "flow_lpm": "Flow (L/min)", "interface_k_cm2_w": "Interface (K·cm²/W)",
             "base_mm": "Base (mm)", "finned_side_mm": "Finned square (mm)", "fin_dp_kpa": "Pressure for the fins (kPa)",
             "max_aspect": "Height limit (× gap or fin)", "min_feature_mm": "Smallest gap and fin (mm)"}
    L += ["", "## What moves the answer", "", "![What moves the answer](changes.png)", "",
          "One assumption changed at a time from the design case, same fins unless a limit changed. Orange: what much of the 60 × 60 mm work went into.",
          "", "| Changed | To | Design case, centre / hottest | Chip-size source, centre / hottest |", "|---|---|---:|---:|"]
    ch = {s: {(r["key"], r["value"]): r for r in rows} for s, rows in study["changes"].items()}
    cell = lambda r: f"{MK * r['change']:+.1f} / {MK * r['hottest_change']:+.1f}" if r else "—"
    for key in dict.fromkeys([*ch["even"], *ch["chip"]]):
        if key[0] != "source":
            L.append(f"| {label[key[0]]} | {PATHS.get(key[1], key[1])} | {cell(ch['even'].get(key))} | {cell(ch['chip'].get(key))} |")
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
    old_limit, new_limit = sorted(pins[0]["straight"], key=int)
    worse = {a: [100 * (q["r_th_k_per_w"] / q["straight"][a] - 1) for q in pins] for a in (old_limit, new_limit)}
    span = lambda v: f"{min(v):+.0f} to {max(v):+.0f}%"
    return ["| Earlier finding | Now | Why |", "|---|---|---|",
            f"| Best fins {fins_text(old['fins'])} mm | **Changes** to {fins_text(side['fins'])} mm, {lower:.0f}% lower at the centre | The height limit of "
            f"{old_limit}:1 and the marginal-return rule kept the fins coarse |",
            f"| 14.05 mK/W meets the 15 mK/W objective | **Dropped** | Heat over the whole 60 × 60 mm plate, no interface. The same fins read "
            f"{get(old, 'even', 'centre'):.1f} here and {get(old, 'chip', 'centre'):.1f} under a chip-size source |",
            f"| 1D, 2D and 3D models agree for straight fins | **Stands** | 1D instead of CFD moves the new answer {MK * m['screen_instead_of_cfd']:+.1f} mK/W |",
            f"| Developing flow is a small correction | **Stands** | {MK * m['developing_flow']:+.1f} mK/W |",
            f"| Round pins lose to straight fins at equal pressure drop | **Stands for those three pin layouts only** | {span(worse[old_limit])} in resistance "
            f"with straight fins held to {old_limit}:1, {span(worse[new_limit])} at {new_limit}:1. Slim diamond pins, which beat straight fins in published "
            "tests, were never tried |",
            "| Slot jets do not compete | **Stands** at these gaps | Best jet h_eff "
            f"{study['earlier_shapes']['slot_jet']['h_eff_w_m2k'] / 1e3:.0f} against {side['fins']['h_eff_w_m2k'] / 1e3:.0f} kW/m²K for the new fins |",
            f"| Flow path was never tested | **New** | Same fins, split flow: a quarter of the fin pressure drop, centre "
            f"{get(same, 'even', 'centre') - get(side, 'even', 'centre'):+.1f}, hottest point {get(same, 'even', 'hottest') - get(side, 'even', 'hottest'):+.1f} mK/W |"]


def write(study: dict, maps: dict, out: Path) -> None:
    plot_front(study, out / "front.png")
    plot_changes(study, out / "changes.png")
    plot_maps(study, maps, out / "maps.png")
    (out / "summary.md").write_text(summary(study))


def read(path: Path) -> dict:
    return json.loads(Path(path).read_text())
