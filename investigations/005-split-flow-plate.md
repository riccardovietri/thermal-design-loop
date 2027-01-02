---
title: Why does the split-flow plate miss its measurement?
question: The model reads 4 to 13% high. Developing flow could explain 7 to 11% of it (ASSUMPTIONS C7). Does it?
could_change: Whether split flow can be compared with side-to-side flow at all
status: idea
needs: A model with developing flow for this plate, and a rule before it is solved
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
  - {job: "Write the rule, then add developing flow to the split-flow model and compare. No 3D solve. About 1 to 2 h", where: Claude or Antigravity cloud, branch: results/split-flow-developing, state: running}
---

The base thickness is in doubt too: the paper's table says 0.7 mm and its text 0.07 mm (ASSUMPTIONS C6).

## Cloud job
1. Read C6 and C7 in `docs/ASSUMPTIONS.md` and the `split` function in `validation/measured_plates.py`.
2. Write the rule and the plan (`docs/CFD.md`) into this file and commit them before computing anything. The limit is the one of the nine plates: every reading within 10%. Nothing is fitted to the measurement.
3. Add the better cooling near the inlet with a published relation that was read. Keep it as a second column. The verdict of the nine plates does not change here.
4. Report the error at all five flows, with the base at 0.7 mm. The 0.07 mm of the paper's text goes beside it as a what-if, not as a result.
