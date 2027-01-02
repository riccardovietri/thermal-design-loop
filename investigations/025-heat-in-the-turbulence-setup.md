---
title: Does the turbulence setup carry heat correctly, and not only friction?
question: The k-omega SST setup reproduces the friction of a plain channel. Nobody checked its heat transfer. Is that right for water?
could_change: Every heat number from a solve in which the turbulence model stays on, which today means the wide pins and any faster flow
status: idea
needs: A published heat transfer value for a turbulent channel at a Prandtl number near 6 that was read, then a rule. The solves take minutes on the mesh of validation/level3_channel_sst.py
elsewhere:
  - {job: "Find a published value, write the rule, then check the heat transfer of the plain channel. About 2 to 3 h", where: Claude cloud, branch: results/channel-heat, state: in}
---

Why it matters: OpenFOAM uses a turbulent Prandtl number of 1.0 when none is given, and we give none. The usual value is 0.85. In a test by Antigravity that alone raises the heat transfer by 6 to 7% at Reynolds numbers of 2,857 and 10,000.

Two more points from the same review. Heat in water needs thinner cells than friction does: going from a y+ of 0.46 to 0.24 still moved the heat transfer by 4.6% in the turbulent channel. And the equations of a repeating
pin miss a term once the turbulence model changes the conductivity of the water along the flow.

On the slim pins none of this counts, because the model switches itself off there. To be settled before a turbulent solve is quoted.

## Notes
- 2026-12-31: Opened after a review by Antigravity. Its channel numbers were not repeated here.

## Cloud job
1. Find a published heat transfer value for a turbulent channel at a Prandtl number near 6, from a source that was read. Name it.
2. Write the rule and the plan (`docs/CFD.md`) into this file and commit them before any solve: the limit, the meshes and the y+ at the wall.
3. Add heat to the case of `validation/level3_channel_sst.py`. Solve it with the turbulent Prandtl number as it is now (1.0, never stated) and with 0.85, on at least three meshes.
4. Report the error of both against the published value. Do not pick the better one and call it validated. The wide pins wait for this answer.

- 2027-01-01: **The result is in on its branch, `results/channel-heat`, and not merged yet: no verdict.** The heat transfer still rises by 1.2 to 1.5% on the last mesh step, with a limit of 1%. The finest meshes are within 5% of the published value with either turbulent Prandtl number. No heat number from a solve with the turbulence model on is quoted until this is settled.
