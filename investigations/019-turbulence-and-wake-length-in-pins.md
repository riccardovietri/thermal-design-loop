---
title: Do the slim copper pins agree in 3D with a turbulence model?
question: The laminar 3D model reads them 11% high at the highest flow, where the authors of the measurement use k-omega SST. Is the missing turbulence the reason?
could_change: Whether pins can be sized with this model at all, and what is worth solving for the wide pins of 001, 002 and 013
status: active
rule_set: 2026-12-31
rule: >-
  k-omega SST resolved down to the wall, at all three flows, on the same cell, water and interface as 011. Within 10% of the measured resistance at 0.96 and at 3.85 L/min. Residual below 1e-8,
  flat to 0.1%, heat balance within 1%, the two finest meshes within 3% at every flow with the interface left out, and an average y+ below 1. If a check is missed there is no verdict, and the next
  finer mesh decides. No other turbulence model is tried to turn a fail into a pass.
runs:
  - cmd: uv run python validation/level3_diamond_pins_sst.py --run
    cores: 4
    hours: 3
---

The authors solve the full plate with k-omega SST from 0.5 to 12.5 L/min and an average y+ of 1.5. Their own model misses the measured resistance by up to 11.6%, and by 7.4% on average for this
plate (Pinkus et al. 2026, section 4.4 and table 6). The measurement is 7.6 ± 0.6 K/kW at the highest flow. So 10% is a hard limit here, and a fail would not mean that the model is useless.

Left out by us and not by them: the first and last rows, the plenums and the tubes. Two pins in a row are not needed for a steady model and come back only if this one does not settle.

## Notes
- 2026-12-31, before the first solve: the laminar runs point here. The error grows with flow, from -7.0 to +11.2%, and the last two refinements moved the answer by the same amount instead of less. Both fit
  a flow that mixes more than the model allows.
