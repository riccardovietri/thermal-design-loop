---
title: Does the turbulence setup carry heat correctly, and not only friction?
question: The k-omega SST setup reproduces the friction of a plain channel. Nobody checked its heat transfer. Is that right for water?
could_change: Every heat number from a solve in which the turbulence model stays on, which today means the wide pins and any faster flow
status: idea
needs: A published heat transfer value for a turbulent channel at a Prandtl number near 6 that was read, then a rule. The solves take minutes on the mesh of validation/level3_channel_sst.py
---

Why it matters: OpenFOAM uses a turbulent Prandtl number of 1.0 when none is given, and we give none. The usual value is 0.85. In a test by Antigravity that alone raises the heat transfer by 6 to 7% at Reynolds numbers of 2,857 and 10,000.

Two more points from the same review. Heat in water needs thinner cells than friction does: going from a y+ of 0.46 to 0.24 still moved the heat transfer by 4.6% in the turbulent channel. And the equations of a repeating
pin miss a term once the turbulence model changes the conductivity of the water along the flow.

On the slim pins none of this counts, because the model switches itself off there. To be settled before a turbulent solve is quoted.

## Notes
- 2026-12-31: Opened after a review by Antigravity. Its channel numbers were not repeated here.
