"""Pictures of the flow: the picked straight fins, and the slim pins from their saved 3D fields.

    uv run --with pyvista python validation/flow_pictures.py --cases ~/.thermal-night/fields

The straight fins are solved again here with the 2D model, in seconds. Nothing is solved for the pins. Their case folders are too large for git. They come from `level3_pin_aligned.py --run laminar --size 1 --flow 3.847` (steady) and
`level3_diamond_pins_transient.py` on the same mesh (over time, 80 passes). Both are one pin that repeats, so the pictures repeat it too.
"""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pyvista as pv
from matplotlib.tri import Triangulation
from scipy.ndimage import distance_transform_edt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.mesh import mesh  # noqa: E402
from tools.run_cfd import run_cfd  # noqa: E402
from tools.types import Design, Fluid, Requirements  # noqa: E402

OUT = ROOT / "docs" / "img"
STEADY, TRANSIENT = "aligned/laminar_q3.847_1", "slim_transient/aligned_laminar_q3.847_mesh1_co1"
PITCH_X, PITCH_Y = 6.0615528, 1.5153883  # mm, the repeating cell: one whole pin and the quarters of its neighbors
HALF_LENGTH, HALF_WIDTH, BASE, TOP = 2.0, 0.5, 2.0, 6.0  # mm, the pin, the plate under it and the lid
INK, MUTED, COPPER = "#0f172a", "#475569", "#d2956a"


def load(case: Path):
    """Water and copper at the last saved time, in mm, with values at the points."""
    with tempfile.TemporaryDirectory() as tmp:  # the reader wants a .foam file beside the case, and the saved cases stay as they are
        link = Path(tmp) / "case"
        link.mkdir()
        for p in case.iterdir():
            (link / p.name).symlink_to(p)
        (link / "c.foam").touch()
        reader = pv.POpenFOAMReader(str(link / "c.foam"))
        reader.case_type = "decomposed"
        reader.set_active_time_value(reader.time_values[-1])
        mesh = reader.read()
        parts = []
        for region, names in (("fluid", ("T", "U")), ("solid", ("T",))):
            m = mesh[region]["internalMesh"]
            for data in (m.cell_data, m.point_data):
                for n in [n for n in data.keys() if n not in names]:
                    del data[n]
            m.points = m.points * 1e3
            parts.append(m)
    return parts


def bulk(water) -> float:
    """Mean temperature of the water, weighted with the flow, in K."""
    v, u = water.compute_cell_sizes(length=False, area=False)["Volume"], water.cell_data["U"][:, 0]
    return float((water.cell_data["T"] * u * v).sum() / (u * v).sum())


def plan(part, z: float):
    """Points, triangles and values of a horizontal cut."""
    cut = part.cell_data_to_point_data().slice(normal="z", origin=(0, 0, z)).triangulate()
    return cut.points[:, :2], cut.faces.reshape(-1, 4)[:, 1:], cut


def mid_height(cases: Path, out: Path) -> dict:
    fig, axes = plt.subplots(2, 2, figsize=(10, 5.1), layout="constrained")
    fig.get_layout_engine().set(h_pad=0.02, hspace=0)
    said = {}
    for col, (name, title, sub) in enumerate((
            (STEADY, "Steady solve: the flow is held still", "Reads 12% too warm"),
            (TRANSIENT, "Solved over time: the wakes swing", "Reads 1% too warm"))):
        water, copper = load(cases / name)
        mean = bulk(water)
        said[name] = {"copper_above_water_K": round(float(copper.cell_data["T"].max() - mean), 3)}
        mirror = water.bounds[2] > -1e-6  # the steady solve is half a pin
        for row in (0, 1):
            ax = axes[row, col]
            for part in (water, copper):
                xy, tri, cut = plan(part, (BASE + TOP) / 2)
                if row == 0:
                    if part is copper:
                        continue
                    value, cmap, lo, hi = np.linalg.norm(cut["U"], axis=1), "Blues_r", 0, 0.8
                else:
                    value, cmap, lo, hi = cut["T"] - mean, "inferno", -1.2, 3.5
                for flip in ((1, -1) if mirror else (1,)):
                    for i in range(-1, 3):
                        for j in range(-2, 3):
                            im = ax.tripcolor(xy[:, 0] + i * PITCH_X, flip * xy[:, 1] + j * PITCH_Y, tri, value, shading="gouraud",
                                              cmap=cmap, vmin=lo, vmax=hi, rasterized=True)
            ax.set(xlim=(-2.6, 9.6), ylim=(-2.27, 2.27), aspect="equal", xticks=[], yticks=[])
            ax.set_facecolor(COPPER)
            for s in ax.spines.values():
                s.set_visible(False)
            if row == 0:
                ax.set_title(title, loc="left", fontsize=14, fontweight="bold", color=INK, pad=24)
                ax.text(0, 1.03, sub + " against the measurement", transform=ax.transAxes, fontsize=11.5, color=MUTED)
            if col == 1:
                _bar(fig, im, axes[row, :], ("Water speed (m/s)", "Warmer or colder than\nthe water on average (°C)")[row], shrink=0.9, aspect=16)
    axes[1, 0].annotate("", (-0.1, -2.62), (-2.6, -2.62), arrowprops={"arrowstyle": "->", "color": MUTED}, annotation_clip=False)
    axes[1, 0].text(0.1, -2.62, "Flow", fontsize=10.5, color=MUTED, va="center")
    axes[1, 0].plot([7.6, 9.6], [-2.62, -2.62], color=MUTED, lw=2, clip_on=False)
    axes[1, 0].text(7.4, -2.62, "2 mm", fontsize=10.5, color=MUTED, va="center", ha="right")
    fig.savefig(out / "pin_flow.png", dpi=190, facecolor="white", bbox_inches="tight", pad_inches=0.08)
    plt.close(fig)
    return said


def pick(out: Path) -> dict:
    """Speed and temperature across the picked fins, halfway along the plate, with even heat."""
    saved = json.loads((ROOT / "examples/output/plate_1kw/results.json").read_text())
    pr, fins = saved["problem"], saved["plates"]["side"]["fins"]
    design = Design(fins["gap_m"], fins["fin_m"], fins["height_m"], pr["flow_lpm"])
    req = Requirements(pr["heat_load_w"], pr["width_m"], pr["length_m"], pr["base_m"], pr["solid_k"], pr["inlet_temp_c"], pr["fin_dp_pa"], pr["coolant"])
    with tempfile.TemporaryDirectory() as tmp:
        info = mesh(design, req.base_thickness_m, Path(tmp))
        res = run_cfd(design, req, Fluid(**saved["fluid"]), info.path, Path(tmp))
        m, f = np.load(info.path), np.load(Path(tmp) / "fields.npz")
        p, tri, wet = m["p"] * 1e3, m["t"].T, m["fluid"]
        speed, temp = f["u"][:p.shape[1]], f["temp"][:p.shape[1]] + req.inlet_temp_c + res.coolant_rise_k / 2
    if abs(res.dp_pa / fins["dp_pa"] - 1) > 1e-6:
        raise ValueError("these are not the saved fins: the pressure drop differs")
    pitch, shown = (design.w_ch_m + design.t_fin_m) * 1e3, 14
    fig, axes = plt.subplots(1, 2, figsize=(10, 5.1), layout="constrained")
    for ax, value, cmap, mask, label, title, lo, hi in (
            (axes[0], speed, "Blues_r", ~wet, "Coolant speed (m/s)", "Coolant speed", 0, speed.max()),
            (axes[1], temp, "inferno", None, "Temperature (°C)", "Temperature, halfway along the plate", np.floor(temp.min()), np.ceil(temp.max()))):
        for k in range(shown):
            for sign in (-1, 1):
                im = ax.tripcolor(Triangulation(k * pitch + pitch / 2 + sign * (pitch / 2 - p[0]), p[1], tri, mask=mask), value, shading="gouraud",
                                  cmap=cmap, vmin=lo, vmax=hi, rasterized=True)
        ax.set(xlim=(0, shown * pitch), ylim=(0, p[1].max()), aspect="equal", xticks=[], yticks=[])
        ax.set_facecolor(COPPER)
        for s in ax.spines.values():
            s.set_visible(False)
        ax.set_title(title, loc="left", fontsize=14, fontweight="bold", color=INK, pad=10)
        _bar(fig, im, ax, label, shrink=0.9)
        ax.plot([0, 1], [-0.16, -0.16], color=MUTED, lw=2, clip_on=False)
        ax.text(1.1, -0.16, "1 mm", fontsize=10.5, color=MUTED, va="center")
    fig.savefig(out / "pick_flow.png", dpi=190, facecolor="white", bbox_inches="tight", pad_inches=0.08)
    plt.close(fig)
    return {"fastest_m_s": round(float(speed.max()), 3), "base_C": round(res.base_avg_temp_c, 2), "coldest_C": round(float(temp.min()), 2)}


def _bar(fig, im, ax, label: str, **where):
    bar = fig.colorbar(im, ax=ax, pad=0.015, **where)
    bar.outline.set_visible(False)
    bar.ax.tick_params(length=0, labelsize=10, labelcolor=MUTED)
    bar.set_label(label, fontsize=11, color=INK)


def movie(case: Path, out: Path, fps: int = 16, shortest: int = 45, loops: int = 4) -> dict:
    """The water at mid height, moving. `case` is the transient case carried on for one pass, with cuts saved every 0.2 ms under postProcessing (movieWater).
    The swing is about 1 °C at most, so the lower panel takes the average of each spot away to show it."""
    times = sorted((d.name for d in (case / "postProcessing/movieWater").iterdir()), key=float)
    water = [pv.read(case / "postProcessing/movieWater" / k / "mid.vtp").triangulate() for k in times]
    xy, tri = water[0].points[:, :2] * 1e3, water[0].faces.reshape(-1, 4)[:, 1:]
    mean = bulk(load(case)[0])
    temp = np.array([w["T"] for w in water]) - mean
    wrong = np.flatnonzero((np.abs(temp) > 20).any(axis=0))  # the cut leaves a point at a corner of the cell without a real value
    if len(wrong) > 2:
        raise ValueError(f"{len(wrong)} points of the cut have no real temperature")
    for k in wrong:
        far = np.linalg.norm(xy - xy[k], axis=1)
        far[wrong] = np.inf
        temp[:, k] = temp[:, far.argmin()]
    # The swing does not repeat exactly, so the clip starts and ends where the two pictures are most alike.
    pairs = [(np.abs(temp[i] - temp[j]).mean(), i, j) for i in range(len(times)) for j in range(i + min(shortest, len(times) - 1), len(times))]
    jump, first, last = min(pairs)
    temp = temp[first:last]
    change = temp - temp.mean(axis=0)
    fig, axes = plt.subplots(2, 1, figsize=(10, 9.6), layout="constrained")
    fig.get_layout_engine().set(h_pad=0.06, hspace=0.02)
    drawn = []
    for ax, values, title, label, cmap, lo, hi in (
            (axes[0], temp, "Water temperature", "Warmer or colder than\nthe water on average (°C)", "inferno", -1.0, 1.25),
            (axes[1], change, "What the swing changes", "Warmer or colder than\nusual at that spot (°C)", "RdBu_r", -0.5, 0.5)):
        for i in range(-1, 3):
            for j in range(-2, 3):
                im = ax.tripcolor(xy[:, 0] + i * PITCH_X, xy[:, 1] + j * PITCH_Y, tri, values[0], shading="gouraud", cmap=cmap, vmin=lo, vmax=hi, rasterized=True)
                drawn.append((im, values))
        ax.set(xlim=(0.6, 7.6), ylim=(-1.52, 1.52), aspect="equal", xticks=[], yticks=[])
        ax.set_facecolor(COPPER)
        for side in ax.spines.values():
            side.set_visible(False)
        ax.set_title(title, loc="left", fontsize=16, fontweight="bold", color=INK, pad=8)
        bar = fig.colorbar(im, ax=ax, pad=0.015, shrink=0.95, extend="both")
        bar.outline.set_visible(False)
        bar.ax.tick_params(length=0, labelsize=11, labelcolor=MUTED)
        bar.set_label(label, fontsize=12, color=INK)
    axes[1].annotate("", (1.9, -1.68), (0.6, -1.68), arrowprops={"arrowstyle": "->", "color": MUTED}, annotation_clip=False)
    axes[1].text(2.0, -1.68, "Flow", fontsize=12, color=MUTED, va="center")
    clock = axes[0].text(1, 1.03, "", transform=axes[0].transAxes, ha="right", fontsize=13, color=MUTED)
    step = float(times[1]) - float(times[0])
    with tempfile.TemporaryDirectory() as tmp:
        for n in range(last - first):
            for im, values in drawn:
                im.set_array(values[n])
            clock.set_text(f"{1e3 * n * step:.1f} ms")
            fig.savefig(Path(tmp) / f"{n:03d}.png", dpi=128, facecolor="white")
        source = ["ffmpeg", "-v", "error", "-y", "-stream_loop", str(loops - 1), "-framerate", str(fps), "-i", f"{tmp}/%03d.png"]
        subprocess.run([*source, "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", "-c:v", "libx264",
                        "-pix_fmt", "yuv420p", "-crf", "20", "-movflags", "+faststart", str(out / "pin_flow.mp4")], check=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(fps), "-i", f"{tmp}/%03d.png", "-vf",
                        "scale=800:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=160[p];[b][p]paletteuse=dither=bayer:bayer_scale=4", str(out / "pin_flow.gif")], check=True)
    plt.close(fig)
    usual = float(np.abs(np.diff(temp, axis=0)).mean())
    return {"frames": last - first, "loops": loops, "covers_ms": round(1e3 * (last - first) * step, 2), "slowed": round(1 / (step * fps)),
            "jump_at_the_seam_K": round(float(jump), 3), "change_between_pictures_K": round(usual, 3), "largest_swing_K": round(float(np.ptp(temp, axis=0).max()), 2)}


def stepped_cut(cases: Path, out: Path) -> None:
    """The pins and the water in 3D, cut open just above the floor in front and above mid height behind."""
    water, _ = load(cases / TRANSIENT)
    mean = bulk(water)
    n = (304, 76, 160)
    sp = (PITCH_X / n[0], PITCH_Y / n[1], (TOP - BASE) / n[2])
    o = (water.bounds[0] + sp[0] / 2, water.bounds[2] + sp[1] / 2, BASE + sp[2] / 2)
    cell = pv.ImageData(dimensions=n, spacing=sp, origin=o).sample(water.cell_data_to_point_data())
    wet = np.tile(cell["vtkValidPointMask"].astype(bool).reshape(n, order="F"), (4, 7, 1))
    temp = np.tile((cell["T"] - mean).reshape(n, order="F"), (4, 7, 1))
    temp = temp[tuple(distance_transform_edt(~wet, return_distances=False, return_indices=True))]  # the copper is drawn over it, so that edges are sharp
    g = pv.ImageData(dimensions=temp.shape, spacing=sp, origin=o)
    g["T"] = temp.ravel(order="F")
    x0, x1 = o[0] + PITCH_X * 0.25, o[0] + PITCH_X * 3.1
    y0, y1 = o[1] + PITCH_Y * 0.25, o[1] + PITCH_Y * 6
    step, low, high, e = y0 + PITCH_Y * 2.75, 2.5, 4.6, 0.004

    def pins(z: float, ya: float, yb: float):
        parts = []
        for i in range(-1, 6):
            for j in range(-1, 16):
                cx, cy = i * PITCH_X + (j % 2) * PITCH_X / 2, j * PITCH_Y / 2
                if cx + HALF_LENGTH < x0 or cx - HALF_LENGTH > x1 or cy + HALF_WIDTH < ya or cy - HALF_WIDTH > yb:
                    continue
                foot = np.array([[cx - HALF_LENGTH, cy, 1.9], [cx, cy - HALF_WIDTH, 1.9], [cx + HALF_LENGTH, cy, 1.9], [cx, cy + HALF_WIDTH, 1.9]])
                pin = pv.PolyData(foot, faces=[4, 0, 1, 2, 3]).extrude((0, 0, z - 1.9), capping=True).triangulate()
                for normal, origin in (("x", (x0 - e, 0, 0)), ("-x", (x1 + e, 0, 0)), ("y", (0, ya, 0)), ("-y", (0, yb, 0))):
                    pin = pin.clip_closed_surface(normal, origin=origin) if pin.n_cells else pin
                if pin.n_cells:
                    parts.append(pin)
        return pv.merge(parts)

    scene = pv.Plotter(off_screen=True, window_size=(2600, 1500), lighting="none")
    scene.set_background("white")
    copper = {"color": COPPER, "ambient": 0.35, "diffuse": 0.7, "specular": 0.1}
    scene.add_mesh(pv.Box((x0 - e, x1 + e, y0 - e, y1 + e, 0.4, BASE)), **copper)
    scene.add_mesh(pins(low + e, y0 - e, step + 0.01), **copper)
    scene.add_mesh(pins(high + e, step - e, y1 + e), **copper)
    faces = [("z", (0, 0, high), (x0, x1, step, y1, 0, 9)), ("z", (0, 0, low), (x0, x1, y0, step, 0, 9)),
             ("y", (0, step, 0), (x0, x1, step - 1, step + 1, low, high)), ("y", (0, y0, 0), (x0, x1, y0 - 1, y0 + 1, BASE, low)),
             ("x", (x0, 0, 0), (x0 - 1, x0 + 1, step, y1, BASE, high)), ("x", (x0, 0, 0), (x0 - 1, x0 + 1, y0, step, BASE, low))]
    for normal, origin, box in faces:
        scene.add_mesh(g.slice(normal, origin=origin).clip_box(box, invert=False), scalars="T", cmap="inferno", clim=(-1.2, 3.5),
                       show_scalar_bar=False, ambient=0.7, diffuse=0.35)
    mid = np.array([(x0 + x1) / 2, (y0 + y1) / 2, 2.3])
    for at, how in (((-10, -20, 40), 0.8), ((-30, -12, 15), 0.3), ((10, -40, 12), 0.35)):
        scene.add_light(pv.Light(position=mid + np.array(at), focal_point=mid, intensity=how))
    scene.camera_position = [mid + np.array((-9, -17, 15.5)), mid, (0, 0, 1)]
    scene.camera.parallel_projection = True
    scene.camera.parallel_scale = 7.6
    scene.enable_anti_aliasing("ssaa")
    img = scene.screenshot(return_img=True)
    rows, cols = np.where((img < 250).any(axis=2).any(axis=1))[0], np.where((img < 250).any(axis=2).any(axis=0))[0]
    img = img[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1]
    h, w = img.shape[:2]
    fig, ax = plt.subplots(figsize=(10, 10 * h / w * 0.92), layout="constrained")
    ax.imshow(img, interpolation="antialiased")
    ax.axis("off")
    _bar(fig, matplotlib.cm.ScalarMappable(matplotlib.colors.Normalize(-1.2, 3.5), "inferno"), ax,
         "Warmer or colder than the water on average (°C)", shrink=0.62, aspect=26)
    for x, y, ha, text in ((0.01, 0.97, "left", "Behind: cut above mid height.\nCold water, stirred by the wakes"), (0.99, 0.03, "right", "In front: cut 0.5 mm above the floor.\nWarm water along every pin")):
        ax.text(x, y, text, transform=ax.transAxes, fontsize=12.5, color=INK, ha=ha, va="top" if y > 0.5 else "bottom", linespacing=1.4)
    ax.annotate("", (0.60, 0.155), (0.47, 0.085), xycoords="axes fraction", arrowprops={"arrowstyle": "->", "color": MUTED, "lw": 1.6})
    ax.text(0.46, 0.075, "Flow", transform=ax.transAxes, fontsize=12.5, color=MUTED, ha="right", va="center")
    fig.savefig(out / "pin_flow_3d.png", dpi=190, facecolor="white", bbox_inches="tight", pad_inches=0.08)
    plt.close(fig)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cases", type=Path, help="folder that holds aligned/ and slim_transient/. Without it only the straight fins are drawn")
    ap.add_argument("--movie", type=Path, help="the transient case carried on for one pass with cuts saved on the way, for the moving picture")
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args()
    print(pick(a.out))
    if a.cases:
        print(mid_height(a.cases.expanduser(), a.out))
        stepped_cut(a.cases.expanduser(), a.out)
    if a.movie:
        print(movie(a.movie.expanduser(), a.out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
