---
title: Does the turbulence setup carry heat correctly, and not only friction?
question: The k-omega SST setup reproduces the friction of a plain channel. Nobody checked its heat transfer. Is that right for water?
could_change: Every heat number from a solve in which the turbulence model stays on, which today means the wide pins and any faster flow
status: active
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
  - {cmd: uv run python validation/level3_channel_heat.py --run, branch: results/channel-heat, cores: 4, hours: 1}
elsewhere:
  - {job: "Find a published value, write the rule, then check the heat transfer of the plain channel. About 2 to 3 h", where: Claude cloud, branch: results/channel-heat, state: running}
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

## Cloud job
1. Find a published heat transfer value for a turbulent channel at a Prandtl number near 6, from a source that was read. Name it.
2. Write the rule and the plan (`docs/CFD.md`) into this file and commit them before any solve: the limit, the meshes and the y+ at the wall.
3. Add heat to the case of `validation/level3_channel_sst.py`. Solve it with the turbulent Prandtl number as it is now (1.0, never stated) and with 0.85, on at least three meshes.
4. Report the error of both against the published value. Do not pick the better one and call it validated. The wide pins wait for this answer.
