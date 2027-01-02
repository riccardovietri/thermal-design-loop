"""The plain channel of level3_channel_heat.py once more, without OpenFOAM: k-omega SST from wall to centre in one dimension.

    uv run python validation/channel_sst_1d.py                  # both turbulent cases on the five meshes, with OpenFOAM's omega and with the wall law in a zone (about 15 s)
    uv run python validation/channel_sst_1d.py --zone 0 1.5 --mesh 8 16    # other zones, in wall units (0: first cell only, as OpenFOAM does), and finer meshes than OpenFOAM was run on

Written from the model equations as OpenFOAM 2406 codes them (kOmegaSSTBase.C, omegaWallFunction with its default blending), with the same cells and central differences. It says what to
expect from a change before OpenFOAM is run. It shares the model with OpenFOAM, so agreement says nothing about the model.
"""
import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.linalg import solve_banded

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from validation import level3_channel_heat as heat  # noqa: E402
from validation import level3_channel_sst as sst  # noqa: E402

BETA_STAR, A1, C1, KAPPA, CMU25 = 0.09, 0.31, 10.0, 0.41, 0.09**0.25
K_DIFF, W_DIFF, GAMMA, BETA = (0.85, 1.0), (0.5, 0.856), (5 / 9, 0.44), (0.075, 0.0828)  # inner and outer value
RELAX, TOL, MAX_ITER = 0.7, 1e-9, 60000


def solve(name: str, mesh: float, zone: float = 0.0) -> dict:
    """Lengths in wall units, speeds over the friction speed, viscosity 1. zone: omega follows its wall law in every cell whose centre is closer to the wall than this, in wall units of the
    published friction. Returns Nu at both turbulent Prandtl numbers, the friction Reynolds number and the profiles."""
    re, pr, re_known, _, _ = heat.CASES[name]
    n, last_over_first = sst.cells(re, mesh, re_known)
    faces = np.concatenate([[0.0], np.cumsum(last_over_first ** (np.arange(n) / (n - 1)))])
    faces /= faces[-1]
    centres = (faces[1:] + faces[:-1]) / 2
    fixed = centres * re_known < zone
    fixed[0] = True
    to_right = (faces[1:-1] - centres[:-1]) / np.diff(centres)
    re_tau, k, change = re_known, None, 1.0

    def face(q):
        return q[:-1] * (1 - to_right) + q[1:] * to_right

    for it in range(MAX_ITER):
        y, width, step = centres * re_tau, np.diff(faces) * re_tau, np.diff(centres) * re_tau
        law = 6 / (BETA[0] * y**2)
        if k is None:
            k = np.minimum(0.05 * y**2, 3.0)
            w = law + np.sqrt(k) / (CMU25 * KAPPA * y)
            nut = k / w
        # speed from the known shear stress
        u = y[0] * (1 - y[0] / 2 / re_tau) + np.concatenate([[0.0], np.cumsum((1 - faces[1:-1]) / (1 + face(nut)) * step)])
        off = re / (u * width).sum() - 1
        if abs(off) < TOL and change < TOL:
            break

        def grad(q, wall):
            return np.diff(np.concatenate([[wall], face(q), [q[-1]]])) / width

        shear = np.abs(grad(u, 0.0))
        cross = 2 * W_DIFF[1] * grad(k, 0.0) * grad(w, w[0]) / w
        a, b = np.sqrt(k) / (BETA_STAR * w * y), 500 / (y**2 * w)
        f1 = np.tanh(np.minimum(np.minimum(np.maximum(a, b), 4 * W_DIFF[1] * k / (np.maximum(cross, 1e-10) * y**2)), 10) ** 4)
        f2 = np.tanh(np.minimum(np.maximum(2 * a, b), 100) ** 2)
        made = nut * shear**2
        made[0] = u[0] / y[0] * CMU25 * np.sqrt(k[0]) / (KAPPA * y[0])  # the wall function sets this too
        made_w = np.minimum(shear**2, C1 / A1 * BETA_STAR * w * np.maximum(A1 * w, f2 * shear))

        def system(q, diff, source, sink, wall):
            across = face(1 + (f1 * diff[0] + (1 - f1) * diff[1]) * nut) / step
            up, lo = np.append(-across, 0.0), np.insert(-across, 0, 0.0)
            di = -up - lo + sink * width
            di[0] += wall / y[0]
            return lo, di / RELAX, up, source * width + di * (1 - RELAX) / RELAX * q

        def banded(lo, di, up, rhs):
            return solve_banded((1, 1), np.array([np.insert(up[:-1], 0, 0.0), di, np.append(lo[1:], 0.0)]), rhs)

        lo, di, up, rhs = system(w, W_DIFF, (f1 * GAMMA[0] + (1 - f1) * GAMMA[1]) * made_w + np.maximum((1 - f1) * cross, 0),
                                 (f1 * BETA[0] + (1 - f1) * BETA[1]) * w + np.maximum((f1 - 1) * cross, 0) / w, 0.0)
        lo[fixed], up[fixed], di[fixed], rhs[fixed] = 0.0, 0.0, 1.0, law[fixed]
        rhs[0] = np.hypot(law[0], np.sqrt(k[0]) / (CMU25 * KAPPA * y[0]))
        w_new = banded(lo, di, up, rhs)
        k_new = np.maximum(banded(*system(k, K_DIFF, np.minimum(made, C1 * BETA_STAR * k * w_new), BETA_STAR * w_new, 1.0)), 1e-15)
        change = max(np.abs(w_new / w - 1).max(), np.abs(k_new - k).max() / k_new.max())
        k, w = k_new, w_new
        nut = A1 * k / np.maximum(A1 * w, f2 * shear)
        if it % 10 == 0 and it > 200:
            re_tau *= (1 + off) ** 0.3
    else:
        raise RuntimeError(f"{name}, mesh {mesh}: not settled")
    flow = u * width
    nu = {}
    for key, prt in heat.PRT.items():
        t = y[0] * pr + np.concatenate([[0.0], np.cumsum((1 - np.cumsum(flow)[:-1] / flow.sum()) / (1 / pr + face(nut) / (prt or 1.0)) * step)])
        nu[key] = float(2 * re_tau * pr * flow.sum() / (flow * t).sum())
    return {"nu": nu, "re_tau": float(re_tau), "n_across": n, "y_plus": y, "k": k, "eddy": nut, "omega_over_law": w / law}


def _job(a):
    return solve(*a)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--zone", type=float, nargs="+", default=[0.0, 2.5])
    ap.add_argument("--mesh", type=float, nargs="+", default=heat.MESHES, help="the order needs three")
    a = ap.parse_args()
    names = ("re9044_pr7", "re20395_pr7")
    jobs = [(n, m, z) for n in names for z in a.zone for m in a.mesh]
    with ProcessPoolExecutor(2) as pool:
        out = dict(zip(jobs, pool.map(_job, jobs)))
    for n in names:
        known, re_known = heat.CASES[n][3], heat.CASES[n][2]
        for z in a.zone:
            rows = [out[n, m, z] for m in a.mesh]
            print(f"{n}, wall law below {z:g} wall units: friction off by {', '.join(f'{100 * ((r['re_tau'] / re_known) ** 2 - 1):+.2f}' for r in rows)}%")
            for p in heat.PRT:
                nu = [r["nu"][p] for r in rows]
                text = f"  turbulent Prandtl number {p}: Nu off by {', '.join(f'{100 * (x / known - 1):+.2f}' for x in nu)}%"
                if len(rows) >= 3:
                    across = [r["n_across"] for r in rows[-3:]]
                    c = heat.convergence(nu[-3:], (across[1] / across[0], across[2] / across[1]))
                    text += f", last step {100 * c['steps'][1]:+.2f}%, " + ("swings" if c["order"] is None else f"order {c['order']:.2f}")
                print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
