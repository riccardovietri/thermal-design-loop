---
title: Does the turbulence setup carry heat correctly, and not only friction?
question: The k-omega SST setup reproduces the friction of a plain channel. Nobody checked its heat transfer. Is that right for water?
could_change: Every heat number from a solve in which the turbulence model stays on, which today means the wide pins and any faster flow
status: waiting
needs: Riccardo decides whether the longer laminar solve counts, and whether the pins get the same omega near the wall. Until then no heat number from a turbulent solve is quoted
rule_set: 2027-01-02
rule: >-
  The k-omega SST setup of the pins, in a channel with even heat flux on both walls, against the direct simulation of Alcántara-Ávila and Hoyas (2021) at Prandtl 7: Nu 132.04 at a Reynolds number of 9,044 and 265.82 at 20,395
  (mean speed, half the gap). Solved twice, with the turbulent Prandtl number left unstated (1.0) and with 0.85. Each of the two passes on its own if Nu on the finest mesh is within 5% at both Reynolds numbers, and within 1% of 70/17 at
  Reynolds 170, where the flow is laminar. Prandtl 4 (103.88 at 9,045) is solved too and reported, and does not decide. Five meshes, a factor of about 1.4 apart. The three finest are judged. A number counts only if, on those three, the
  observed order is between 0.5 and 2.1 for Nu and for friction, the last step is at most 1% for both, the largest y+ at the wall is below 1, residuals of speed, heat, k and omega are below 1e-6, Nu and friction are flat to 0.1%
  over the last tenth, heat in equals heat out within 1%, and checkMesh passes. On the finest, Nu agrees within 1% with a direct integration of the heat equation over the solved speed and eddy viscosity. If one is missed there is no verdict.
  Neither value is called validated, and the better one is not picked here.
plan:
  decides: Whether a heat number from a solve with the turbulence model on can be quoted at all (T16), and with what error. The wide pins wait for it
  hand: Integrating the heat equation over Cess's textbook eddy viscosity gives 131.9 and 263.6 with 1.0, and 141.0 and 282.6 with 0.85. So the two should differ by 7%. The limit of 5% is smaller than that and larger than the mesh
    error allowed. Two groups' direct simulations differ by about 1% at Prandtl 4 and Reynolds 20,000 (205.6 here, 207.9 in Pirozzoli and Modesti 2024, whose heating differs slightly)
  flow: Reynolds 9,044 and 20,395, fully turbulent, and 170, laminar. Endless channel, steady, k-omega SST down to the wall because this is the model under test
  mesh: 31 to 124 cells from wall to center at 9,044 and about 20% more at 20,395. First cell 1 wall unit thick on the coarsest and about a quarter on the finest, so y+ 0.5 to 0.12. The layer where heat only conducts is 3 wall units thick at Prandtl 7
  known: The same case reproduces published friction within 1.2% at 10,000 and the laminar answer at 170 (validation/level3_channel_sst.py)
runs:
  - {cmd: uv run python validation/level3_channel_heat.py --run, branch: results/channel-heat, cores: 4, hours: 0.2, done: 2027-01-02}
  - {cmd: uv run python validation/level3_channel_heat_omega.py --run, branch: results/channel-heat-2, cores: 4, hours: 0.2, done: 2027-01-02}
elsewhere:
  - {job: "Find a published value, write the rule, then check the heat transfer of the plain channel. About 2 to 3 h", where: Claude cloud, branch: results/channel-heat, state: in}
  - {job: "Second round: does the heat transfer stop rising when omega is set by its exact wall law in every cell next to the wall? About 2 h", where: Claude cloud, branch: results/channel-heat-2, state: in,
     inputs: [validation/level3_channel_heat.py, validation/level3_channel_heat.json, validation/level3_channel_sst.py]}
---

Why it matters: OpenFOAM uses a turbulent Prandtl number of 1.0 when none is given, and we give none. The usual value is 0.85. In a test by Antigravity that alone raises the heat transfer by 6 to 7% at Reynolds numbers of 2,857 and 10,000.

Two more points from the same review. Heat in water needs thinner cells than friction does: going from a y+ of 0.46 to 0.24 still moved the heat transfer by 4.6% in the turbulent channel. And the equations of a repeating
pin miss a term once the turbulence model changes the conductivity of the water along the flow.

On the slim pins none of this counts, because the model switches itself off there. To be settled before a turbulent solve is quoted.

## Notes
- 2026-12-31: Opened after a review by Antigravity. Its channel numbers were not repeated here.

- 2027-01-02: The published value. F. Alcántara-Ávila and S. Hoyas, Direct numerical simulation of thermal channel flow for medium-high Prandtl numbers up to Re_tau = 2000, Int. J. Heat Mass Transfer 176 (2021) 121412. Read: the authors'
  data files (https://personales.upv.es/serhocal/turbdata/poiseuille, `heatMBC_21pi_500P7.txt`, `_500P4` and `_1000P7`) and the matching chapter of Alcántara-Ávila's thesis (https://riunet.upv.es/handle/10251/180122). Not read: the journal
  article itself. The Nu in the file header for Prandtl 7 at friction Reynolds 497 is 132.039. Integrating the speed and temperature in the same file gives 132.039 too, which settles the definition: whole gap, mixed temperature.
  The header says Re 10,200. Its own speed profile gives 9,044, and that is what is solved.
  No file exists at the Prandtl number of our water, 5.7. 7 and 4 lie on either side of it.
- 2027-01-02: Rule, plan and script committed before the first solve. The hour is a guess from the friction case, which takes minutes.

- 2027-01-02: **No verdict, for 1.0 and for 0.85.** All 40 solves ended and settled (11 minutes on four cores). One check was missed in all turbulent cases: the last mesh step in Nu is 1.2 to 1.5%, with a limit of 1%. The limit stays, and no
  finer mesh was added. Error of Nu against the direct simulation, from the coarsest mesh to the finest (`validation/level3_channel_heat.json`):

  | Case | Turbulent Prandtl number | Error on the five meshes, % | Observed order | Error band |
  |---|---|---|---|---|
  | Re 9,044, Pr 7 | 1.0, unstated | -8.7, -6.5, -4.3, -2.7, -1.3 | 0.60 | 7.3% |
  | Re 9,044, Pr 7 | 0.85 | -3.1, -0.7, +1.7, +3.4, +4.9 | 0.59 | 7.8% |
  | Re 20,395, Pr 7 | 1.0, unstated | -8.5, -6.3, -4.4, -2.9, -1.7 | 0.56 | 7.1% |
  | Re 20,395, Pr 7 | 0.85 | -2.6, -0.2, +1.9, +3.5, +4.9 | 0.54 | 7.7% |
  | Re 9,045, Pr 4, reported only | 1.0, unstated | -7.1, -5.0, -3.0, -1.6, -0.4 | 0.66 | 5.7% |
  | Re 9,045, Pr 4, reported only | 0.85 | -0.7, +1.6, +3.9, +5.5, +6.8 | 0.65 | 6.1% |
  | Re 170, laminar | both | -0.56, -0.30, -0.14, -0.07, -0.03 | 2.0 | 0.04% |

  The finest meshes are within 5% for both values, but that is no pass. The numbers are still rising, and the error band is wider than the limit. It also means that 1.0 looking closer on the finest mesh says nothing about which value is right.
  0.85 gives 6.3 to 7.2% more heat transfer than 1.0 on the finest mesh, as the hand calculation said (7%).
- 2027-01-02: What the other checks say. The largest y+ on the three judged meshes is 0.25, 0.18 and 0.13 at Re 9,044, so a y+ below 1 is far from enough here. Integrating the heat equation over the solved speed and eddy viscosity agrees with OpenFOAM
  within 0.2%, and the laminar case converges at order 2 to the exact value. So the heat equation, the heated wall and the way 0.85 is passed on are right. The heat balance closes, but the solve imposes both sides, so it proves little.
- 2027-01-02: Where the drift comes from, read from the saved fields without a new solve. At a distance of 3 wall units the eddy viscosity rises from 0.0070 to 0.0081 of the water's own in the last refinement, and by 2.2 times from the coarsest mesh to
  the finest. Taking only the region inside 30 wall units from the finest mesh gives almost all of the last step in Nu (130.05 of 130.09, from 128.59). Friction drifts with it, from -3.3 to +1.6%, at order 0.76. The friction check of
  `validation/level3_channel_sst.py` passes while its numbers still rise in the same way. Suspect, not tested: omega is fixed in the first cell at the textbook value, and the second cell already sits at 1.5 times that value on every mesh.
- 2027-01-02: Not covered: Reynolds numbers near those of the wide pins (about 1,400), where a channel is not turbulent, and the missing term for repeating pins named at the top.
- 2027-01-01: Merged from `results/channel-heat`. **Riccardo gave the go-ahead to look for the cause.** The steps are below. The rule above and its limits stay.

## Cloud job
The first round is done and saved. This one tests one suspect. Inputs are listed at the top, all in the repository.
1. The suspect: omega follows 6 ν / (0.075 y²) close to a wall. It falls so steeply that a second-order scheme gets the cells next to the wall wrong on every mesh. OpenFOAM sets only the first cell, and the second one already sits at 1.5 times that law.
   Check first, from a saved or repeated solve, how far omega in the first ten cells is from the law on each mesh.
2. Before any new solve, write into this file how omega will be set: the exact law in every cell with its centre below a fixed distance, about 2.5 wall units, the same distance on all meshes. Write down what you expect for Nu and friction. Commit that.
3. Solve the cases of `validation/level3_channel_heat.py` again with it, same meshes, both turbulent Prandtl numbers, under a name of its own. Overwrite nothing. The laminar case has to stay exact.
4. Judge with the same rule and the same code. Report the last mesh step, the order, the band and the error for both Prandtl numbers, next to the first round.
5. If the drift stays, say so and name what the saved fields point to next. Try at most one more idea, and write it down before solving.
6. Change nothing in `level3/pins.py` that alters the pin cases. Whether the pins get this wall treatment is for Riccardo. Do not pick the better Prandtl number.
7. Tests, commit, push to `results/channel-heat-2`.
- 2027-01-02: Riccardo gave the go-ahead for the second round, and it started in the cloud.
- 2027-01-02, second round, step 1: **The suspect holds.** The first-round cases at Re 9,044 and 20,395 were solved again with 1.0 (ten solves, Nu identical to the last digit) and omega was read next to the wall, over the law 6 ν / (0.075 y²).
  The first cell is at 1.00. The second is 50 to 57% too high on every mesh. On the finest mesh at Re 9,044 the first ten cells, out to 2.8 wall units, are at 1.00, 1.53, 1.45, 1.36, 1.29, 1.24, 1.21, 1.19, 1.17, 1.17.
  At 2.5 wall units the excess is 52, 44, 33, 25 and 17% from the coarsest mesh to the finest (50, 39, 30, 22 and 15% at Re 20,395). Refining moves the error closer to the wall but does not make it smaller in the second cell.
- 2027-01-02, step 2, **written before any solve with the change:**
  - How: an extra entry in `fvOptions` sets omega to 6 ν / (0.075 y²) in every cell whose centre is closer to the wall than 2.5 wall units. The distance is 2.5 × 0.25 mm / the published friction Reynolds number (497.05, 1,018.8, 498.13; 22.6 for the laminar
    case), so it is the same length on all meshes of a case. OpenFOAM sets the first cell afterwards, to the same law. Script `validation/level3_channel_heat_omega.py`, results under the same name, nothing else differs from the first round.
  - Expected: a one-dimensional version of the same model without OpenFOAM (`validation/channel_sst_1d.py`, seconds) repeats the first round within 0.02% in Nu. With the change it gives, from the coarsest mesh to the finest:

    | Case | Nu with 1.0, % | Nu with 0.85, % | Last step | Order | Friction, % |
    |---|---|---|---|---|---|
    | Re 9,044, Pr 7 | -2.3, +0.2, +1.0, +1.8, +2.2 | +4.1, +6.8, +7.6, +8.5, +9.0 | 0.4% | 1.7 | +0.2, +2.0, +2.7, +3.2, +3.5 |
    | Re 20,395, Pr 7 | -0.2, -0.7, +0.8, +1.2, +1.4 | +6.8, +6.1, +7.7, +8.1, +8.4 | 0.2% | 1.4 | +1.5, +1.6, +2.6, +2.9, +3.1 |

    So the drift should mostly go, and by the rule 1.0 would pass and 0.85 would fail. The laminar case should not change.
  - Warning, also written before: the order is partly luck. The edge of the zone falls between different cells on each mesh, and one cell more or less moves Nu by 0.2 to 1%. In the one-dimensional code a zone of 2.4 or 2.6 wall units instead of 2.5
    gives an order of 5 or a swing at one of the two Reynolds numbers, which would be no verdict. 2.5 was taken from the job text before this was looked at, and it stays. The zone itself also moves the answer: at Re 9,044 and 1.0, Nu on the finest mesh is
    1.4% high with 1.5 wall units, 2.2% with 2.5, 2.7% with 3 and 6.3% with 4.
- 2027-01-02, steps 3 and 4: **The drift is gone, so the suspect was the cause. By the rule there is still no verdict, because of one laminar solve that had not finished settling.** 40 solves, 10.5 minutes (`validation/level3_channel_heat_omega.json`).
  Same rule, same code, Nu against the direct simulation on the finest mesh:

  | Case | Turbulent Prandtl number | Error, first round | Error, now | Last step, first round | now | Order, first round | now | Band, first round | now | This case alone |
  |---|---|---|---|---|---|---|---|---|---|---|
  | Re 9,044, Pr 7 | 1.0, unstated | -1.3% | +2.2% | 1.4% | 0.44% | 0.60 | 1.68 | 7.3% | 0.68% | pass |
  | Re 9,044, Pr 7 | 0.85 | +4.9% | +9.0% | 1.4% | 0.45% | 0.59 | 1.67 | 7.8% | 0.69% | fail |
  | Re 20,395, Pr 7 | 1.0, unstated | -1.7% | +1.4% | 1.3% | 0.25% | 0.56 | 1.43 | 7.1% | 0.48% | pass |
  | Re 20,395, Pr 7 | 0.85 | +4.9% | +8.4% | 1.3% | 0.25% | 0.54 | 1.41 | 7.7% | 0.49% | fail |
  | Re 9,045, Pr 4 | 1.0, unstated | -0.4% | +2.7% | 1.2% | 0.41% | 0.66 | 1.71 | 5.7% | 0.61% | reported only |
  | Re 9,045, Pr 4 | 0.85 | +6.8% | +10.2% | 1.2% | 0.42% | 0.65 | 1.70 | 6.1% | 0.63% | reported only |
  | Re 170, laminar | both | -0.03% | -0.03% | 0.03% | 0.03% | 2.0 | 1.8 | 0.04% | 0.05% | no verdict, one mesh not settled |

  Friction moves by 0.30 and 0.19% in the last step, at order 1.8 and 1.6, and ends 3.5 and 3.1% above the direct simulation (+1.6 and +1.5% in the first round, still rising). All turbulent solves pass every check.
  Everything came out as written before the solve: the one-dimensional code and OpenFOAM differ by at most 0.002% in Nu, in both rounds.
- 2027-01-02: The missed check. In the laminar case on the middle mesh the residual of k was 2.5e-6 after 8,000 iterations, with a limit of 1e-6. It was still falling steadily. The limit stays. That one mesh was solved again with 24,000 iterations, **after the result was seen**,
  and saved apart (`validation/level3_channel_heat_omega_longer.json`): residual 3e-13, Nu changed by 0.003%. With it every check is met, and the same code says **pass for 1.0 and fail for 0.85**. Whether the longer solve counts is for Riccardo. The script prints both.
- 2027-01-02: What this does and does not say.
  - 1.0 meets the 5% here and 0.85 does not. That is the whole setup in a plain channel, at Reynolds numbers of 9,000 and up. Friction is 3% high as well, so two errors may be partly canceling. No value is picked and nothing is called validated.
  - The first round read the other way for 0.85 (4.9% on the finest mesh) only because its numbers had not stopped rising.
  - The order is partly luck, as written before the solve: with the zone edge at 2.4 or 2.6 wall units the one-dimensional code gives no usable order at one of the two Reynolds numbers, though the last step stays below 0.5%.
  - The zone adds a little of its own. On meshes two and four times finer than any run here, at Re 9,044, the one-dimensional code gives Nu with 1.0 at +0.3 and +1.1% without the zone (still rising), +1.8 and +1.9% with 1.5 wall units and +2.3 and +2.4% with 2.5. With 0.85 it is +6.7 and +7.6%, +8.5 and +8.6%,
    +9.0 and +9.1%. So this model's own answer there is near +2% and +8.5% (+1% and +8% at Re 20,395), and the zone of 2.5 adds about half a percent.
- 2027-01-02, step 5: The drift did not stay, so no second idea was tried. Step 6: `level3/pins.py` is unchanged. The pins still run with OpenFOAM's omega, so their turbulent heat numbers would carry the first round's mesh error.
  If they get the wall law, 1.5 wall units or a zone edge at the same cell faces on all meshes should disturb less than 2.5. That is a guess from the one-dimensional code, not tested in OpenFOAM.
- 2027-01-02, 01:50: Merged. The case for counting the longer solve: it changes Nu by 0.003%. The case against: it was made after the result was seen. Nothing is waiting for either choice, because the pin runs stop after 022 and 020, and the turbulence model switches itself off in those.
