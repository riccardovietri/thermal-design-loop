---
title: Why does the split-flow plate miss its measurement?
question: The model reads 4 to 13% high. Developing flow could explain 7 to 11% of it (ASSUMPTIONS C7). Does it?
could_change: Whether split flow can be compared with side-to-side flow at all
status: waiting
needs: >-
  Review of the second-column developing-flow results (`validation/split_flow_developing.json`). At the 0.7 mm table base all five readings land within 10% (-7.0 to -3.1% vs +4.2 to +13.0% developed),
  but the observed mesh order on r_centre is 4.36 to 4.59 (above the 2.1 upper bound of docs/CFD.md and the rule, so "unknown", not a formal pass) because of a 0.002 K/kW turn-around between 0.44 and 0.3125 mm.
  Decide whether to accept the second column, keep the nine-plate verdict unchanged, and whether split flow can be compared with side-to-side flow.
rule_set: 2027-01-01
rule: >-
  Radmard et al. (2023) split-flow copper plate (0.232 mm gaps, 0.076 mm fins, 2.29 mm tall, 0.7 mm base from Table 1, 30.5 x 45.0 mm finned area, 25.4 x 25.4 mm heater, copper k = 385 W/mK, water at 32 C, interface 0.061 K cm2/W)
  at all five measured flows (0.93, 1.02, 1.27, 1.40, 1.46 L/min). Level 1 conjugate cross-section CFD gives the fully developed fin conductance h_eff; along each 22.5 mm half-channel from the central inlet (x = 0), local h_eff(x) is
  scaled by the 1D fin-array effective-conductance ratio using the published simultaneously developing local Nusselt relation of Muzychka & Yovanovich (2002) Part II (Eqs. 48, 50-52, anchored to Shah & London Nu_H1, tools/screen_1d.py),
  with cell-mean h_eff integrated over each streamwise cell of tools/plate.py. Nothing is fitted to the measurement. Numerical checks: heat balance error below 1% on every solve; three uniformly refined 3D base-conduction meshes
  (cell_m, layers) = (1.25 mm, 4), (0.625 mm, 8), (0.3125 mm, 16) giving observed order from actual cell counts between 0.5 and 2.1 and GCI error band (safety factor 1.25) below 1% at every flow. Limit against measurement: same as
  the nine plates, every one of the five readings at base = 0.7 mm within 10% of measured (36.5, 35.6, 33.4, 32.8, 32.6 K/kW). Kept as a second column; the verdict of the nine plates in validation/measured_plates.py does not change here.
  The 0.07 mm base from the paper's text (C6) is solved beside it as a what-if only, never as a result or verdict.
plan:
  decides: Whether published developing-flow heat transfer explains the 4 to 13% overestimate on the split-flow plate at its 0.7 mm base and brings it within 10%, so split flow can be compared with side-to-side flow
  hand: >-
    Developed model reads 38.03 to 36.84 K/kW (+4.2 to +13.0%) against 36.5 to 32.6 K/kW measured; interface is 9.46 K/kW and 1D base conduction ~2.8 K/kW, leaving ~22 K/kW (~60%) in the fins.
    The copper healing length sqrt(k t_b / h_eff) is ~1.9 mm at 0.7 mm base, inside the ~9 to 14 mm thermal entry length (70 to 110% of the 12.7 mm heated half-length). Combined-entry developing flow is expected to lower
    total resistance by ~7 to 11% (ASSUMPTIONS C7), larger than the ~5% measurement uncertainty (C2) and <1% plate grid error.
  flow: >-
    Steady laminar developing flow from x = 0 along each 22.5 mm half-channel. Re_Dh = 81 to 127 across 0.93 to 1.46 L/min (water at 32 C, Pr ~ 5.2), deeply laminar. Hydrodynamic entry ~1 to 3 mm, thermal entry ~9 to 14 mm.
    Modeled with Muzychka & Yovanovich (2002) Part II combined-entry local Nu_sqrtA anchored to Shah & London Nu_H1 (full text read, ASSUMPTIONS P10), converted via 1D fin efficiency and anchored to Level 1 conjugate CFD.
    No 3D fluid solve; central-slot impingement/turning and axial fin conduction are omitted.
  mesh: >-
    No 3D fluid mesh (Level 1 cross-section CFD uses the validated 8-cell half-channel P2 mesh, <0.01% at 2x refinement, ASSUMPTIONS P8; no y+ applies). Three uniformly refined 3D base-conduction meshes in tools/plate.py,
    refined by ~2x in x, y and z: coarse (1.25 mm, 4 layers), medium (0.625 mm, 8 layers), fine (0.3125 mm, 16 layers), with exact quadrature of h_eff(x) over every streamwise cell including [0, dx].
  known: >-
    Level 1 CFD matches an independent finite-volume code and 3D OpenFOAM within 0.3%; Muzychka & Yovanovich (2002) Part II reproduces its worked values in tests/test_entrance.py and agrees within 3.1% with resolved tall-fin
    developing CFD on the recommended straight design (ASSUMPTIONS P10); tools/plate.py matches exact spreading and thin-plate coolant-warming solutions in tests/test_plate.py and agrees within 1.2% with an independent
    reviewer solver on this split-flow plate (tests/test_measured_plates.py).
elsewhere:
  - {job: "Write the rule, then add developing flow to the split-flow model and compare. No 3D solve. About 1 to 2 h", where: Claude or Antigravity cloud, branch: results/split-flow-developing, state: in}
---

The base thickness is in doubt too: the paper's table says 0.7 mm and its text 0.07 mm (ASSUMPTIONS C6).

## Results (`validation/split_flow_developing.py`, `validation/split_flow_developing.json`)

Published relation used (full text read, `docs/literature.md`, ASSUMPTIONS P10): **Muzychka & Yovanovich (2002) Part II**, Eqs. 48 and 50–52 (combined-entry local Nusselt number under uniform wall flux), anchored to Shah & London `Nu_H1` and mapped to local fin-root conductance via 1D fin efficiency anchored to the Level 1 conjugate CFD value (`h_eff_fd = 68,307 W/m²K`). Nothing is fitted. The verdict of the nine plates in `validation/measured_plates.py` is unchanged (`fail`, `+4.2%` to `+13.0%`).

### Primary result: base = 0.7 mm (Table 1 of Radmard et al. 2023)

| Flow (L/min) | Re_Dh | Measured (K/kW) | Developed (K/kW) | Error (developed) | Developing (K/kW) | Error (developing) | Shift vs developed | Observed order (r_centre) | GCI band | ASME V&V 20 u (K/kW) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.93 | 80.8 | 36.50 | 38.032 | +4.2% | 33.934 | -7.0% | -10.8% | 4.36 (unknown) | 0.01% | 1.83 |
| 1.02 | 88.6 | 35.60 | 37.739 | +6.0% | 33.417 | -6.1% | -11.5% | 4.40 (unknown) | 0.01% | 1.78 |
| 1.27 | 110.4 | 33.40 | 37.152 | +11.2% | 32.268 | -3.4% | -13.2% | 4.51 (unknown) | 0.01% | 1.67 |
| 1.40 | 121.7 | 32.80 | 36.932 | +12.6% | 31.786 | -3.1% | -13.9% | 4.57 (unknown) | 0.01% | 1.64 |
| 1.46 | 126.9 | 32.60 | 36.845 | +13.0% | 31.584 | -3.1% | -14.3% | 4.59 (unknown) | 0.01% | 1.63 |

- **Against the 10% limit:** 5 of 5 flows land inside ±10% (**-7.0% to -3.1%**), down from **+4.2% to +13.0%** (2 of 5) fully developed. At the three higher flows (1.27 to 1.46 L/min), the error (-1.13 to -1.01 K/kW) is smaller than the lower-bound ASME V&V 20 comparison uncertainty (1.63 to 1.67 K/kW from ±5% measurement + ±0.1 K/kW digitization + mesh; input uncertainty omitted).
- **Flow trend:** Measured resistance falls 10.7% from 0.93 to 1.46 L/min; fully developed falls 3.1%; developing flow falls 6.9%.
- **Why the residual error is negative (-7.0% to -3.1%, model reading slightly cool):** Consistent with omitted physics already noted in `docs/ASSUMPTIONS.md`: Radmard's copper heater block averages the underside toward the heater mean (`39.01` to `35.46 K/kW`, C8), and axial conduction along the fins warms the split-flow center (N5). Also, the channel-entry correlation puts an $x^{-1/2}$ peak right at $x = 0$, whereas the real plate feeds through a central inlet slot of finite width with 90° turning/impingement.

### Mesh and numerical checks (strict rule — no limit loosened)
- **Heat balance:** `< 3e-13` on every solve (limit 1%) — **pass**.
- **Observed order on `r_centre` (`0.7 mm`):** `4.36` to `4.59`, which is **above** the `2.1` upper limit of `docs/CFD.md` and the committed rule (`level3.card.convergence` returns `ok = None`, "unknown — not a pass"). Because unknown is not a pass, `all_mesh_order_ok` and `all_mesh_band_ok` are recorded as `False`.
- **Diagnosis (five-grid check at `0.93 L/min`, saved in `validation/split_flow_developing.json`):**
  - `1.25 mm` / 4 layers (1,064 cells): `r_centre = 34.0714`, `r_mean = 39.1344 K/kW`
  - `0.88 mm` / 6 layers (2,916 cells): `r_centre = 33.9823`, `r_mean = 39.0841 K/kW`
  - `0.625 mm` / 8 layers (7,696 cells): `r_centre = 33.9413`, `r_mean = 39.0419 K/kW`
  - `0.44 mm` / 11 layers (20,020 cells): `r_centre = 33.9316`, `r_mean = 39.0245 K/kW`
  - `0.3125 mm` / 16 layers (58,400 cells): `r_centre = 33.9339`, `r_mean = 39.0127 K/kW`
  - `r_centre` has a tiny `+0.0023 K/kW` (`+0.007%`) non-monotone turn-around between `0.44` and `0.3125 mm` as opposing sub-0.05% discretization errors cross zero, which drives the 3-mesh order to `4.36`. The entire spread from `0.625` to `0.3125 mm` is `< 0.03%` (`< 0.01 K/kW`), negligible beside the 5% measurement uncertainty, and `r_mean` converges monotonically across the same three meshes with observed order `1.77` (`pass`) and GCI `0.04%`.

### What-if only: base = 0.07 mm (paper's text, ASSUMPTIONS C6 — not a result)

| Flow (L/min) | Measured (K/kW) | Developed (K/kW) | Error (developed) | Developing (K/kW) | Error (developing) | Shift vs developed | Observed order | GCI band |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.93 | 36.50 | 33.564 | -8.0% | 25.889 | -29.1% | -22.9% | 1.25 (pass) | 1.71% |
| 1.02 | 35.60 | 33.465 | -6.0% | 25.514 | -28.3% | -23.8% | 1.25 (pass) | 1.74% |
| 1.27 | 33.40 | 33.266 | -0.4% | 24.649 | -26.2% | -25.9% | 1.23 (pass) | 1.82% |
| 1.40 | 32.80 | 33.190 | +1.2% | 24.276 | -26.0% | -26.9% | 1.22 (pass) | 1.86% |
| 1.46 | 32.60 | 33.160 | +1.7% | 24.118 | -26.0% | -27.3% | 1.22 (pass) | 1.88% |

With developing flow included, the `0.07 mm` text base misses by **-29.1% to -26.0%** (and its GCI is 1.7% to 1.9% > 1% because its ~0.6 mm healing length is barely resolved at 0.3125 mm). Its apparent developed-flow pass (-8.0% to +1.7%) was an error cancellation between missing 0.63 mm of copper base and omitting developing flow.

## Notes
- 2027-01-01: Rule and plan committed (`2a79dea`) on `results/split-flow-developing` before solving. Spatially varying cell-mean `h_eff(x_lo, x_hi)` and configurable `layers` added to `tools/plate.py` and verified against exact piecewise matrix-exponential and singular-$x^{-1/2}$ ODE solutions (`tests/test_plate.py`). Results saved in `validation/split_flow_developing.json`. At `base = 0.7 mm`, developing flow lowers the split-flow center resistance by 10.8% to 14.3% (bringing the error from +4.2% to +13.0% down to -7.0% to -3.1%, 5 of 5 within 10%). Heat balance passes (`< 3e-13`), but the 3-mesh observed order on `r_centre` is 4.36 to 4.59 (`unknown`, above the 2.1 limit; diagnosed via 5-grid check as a 0.002 K/kW turn-around with <0.03% spread below 0.625 mm, while `r_mean` passes at order 1.77, GCI 0.04%). No limit loosened; nine-plate verdict unchanged; waits for Riccardo.

## Cloud job
1. Read C6 and C7 in `docs/ASSUMPTIONS.md` and the `split` function in `validation/measured_plates.py`.
2. Write the rule and the plan (`docs/CFD.md`) into this file and commit them before computing anything. The limit is the one of the nine plates: every reading within 10%. Nothing is fitted to the measurement.
3. Add the better cooling near the inlet with a published relation that was read. Keep it as a second column. The verdict of the nine plates does not change here.
4. Report the error at all five flows, with the base at 0.7 mm. The 0.07 mm of the paper's text goes beside it as a what-if, not as a result.
