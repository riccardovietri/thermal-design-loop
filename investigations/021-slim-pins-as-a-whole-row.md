---
title: Do the slim copper pins agree when a whole row is solved from inlet to outlet?
question: Every pin model so far repeats one pin, as if the plate were endless. At the highest flow the water needs about 150 mm to settle into that pattern, and the sensor sits at 37.5 mm. Is that the miss?
could_change: Whether pins can be sized with this model, and how 001, 002 and 013 should be solved
status: answered
answered: 2027-01-02
answer: Not known, no verdict. On the half-size old mesh the whole row reads -5.4, +2.1 and +7.4%, and only 1.6% above one repeating pin. So the entrance does not explain the miss. The full mesh crashed
decision: Not solved again. The moving wake explains most of the miss (022), and no new pin runs start
rule_set: 2026-12-31
rule: >-
  One row of 24 pins with symmetry on both sides, uniform inlet, k-omega SST down to the wall, 5% turbulence at the inlet, at all three flows. The resistance is the mean temperature of the heated
  face over two rows around 37.5 mm, less the inlet, plus the stated interface of 1.2 K/kW. Within 10% of the measurement at 0.96 and at 3.85 L/min. Residuals of velocity, pressure and temperature
  below 1e-6, flat to 0.1%, heat balance within 1%, half-size mesh within 3% at every flow with the interface left out, average y+ below 1. A missed check means no verdict, and the next finer
  mesh decides. The same row without a turbulence model is a control. It is reported and does not decide.
runs:
  - cmd: uv run python validation/level3_diamond_row.py --run
    branch: feat/slim-pins-unsteady
    cores: 4
    hours: 10
    restarts: true
  - cmd: uv run python validation/level3_diamond_row.py --run --model laminar --mesh 0.5
    branch: feat/slim-pins-unsteady
    cores: 4
    hours: 1
---

Why this is a fair second try and not a search for a pass: the reason can be worked out without the measurement. Laminar flow needs about 0.05 Re Pr D to develop its temperature field. For this
plate that is 38, 97 and 152 mm at the three flows. The straight fins were corrected for it (C7) and the pins were not, which makes the pins read too hot, and more so as the flow rises. The
authors solve whole rows and whole plates for the same reason (Pinkus et al. 2026, section 2.2).

Still left out: the plenums, the tubes, uneven flow between rows and any gap above the pins.

The residual limit is 1e-6 and not the 1e-8 of issue 46. A row with an open outlet and a turbulence model rarely gets lower, and the answer itself still has to stand still to 0.1%.

## Notes
- 2026-12-31: On the half-size mesh with k-omega SST the row reads 15.19, 9.71 and 8.16 K/kW against 16.06, 9.51 and 7.60 measured (-5.4, +2.1, +7.4%). No verdict. The residual limit is missed, the average
  y+ is 1.8 at the highest flow, and there is no second mesh. At the same mesh the row reads 1.6% higher than one repeating pin, so the entrance does not explain the miss.
- 2026-12-31: Without a turbulence model the highest flow does not settle (residuals up to 0.03). The flow still moves only behind the last pins, by 11 to 17% of the mean speed between iterations 4,000 and 5,000. Between
  the pins it changes by less than 0.02%. The resistance is flat to 0.001% at 8.20 K/kW. A wake that sheds behind the last row does not reach the sensor in the middle of the plate.
- 2026-12-31: Stopped before the full mesh. The pin mesh itself has no error band (024).
- 2026-12-31: **The full-mesh row in the cloud failed and gives no result.** After 6,000 of 7,500 iterations the solver switches the copper to the full correction for slanted cells. The copper temperature then ran away and the solver stopped at
  iteration 6,349. The old mesh has copper cells 66 degrees off square, where this correction is known to blow up. The last state before the switch read 8.21 K/kW against 7.60 measured, with the copper still a thousand times
  above the residual limit, so it is not a result. It is within 1% of one repeating pin on a mesh of that size (8.27), as on the half-size mesh. Nothing was pushed and the state is only on that machine.
- 2026-12-31: It is not restarted. If a row is still needed after 022, it is solved on the mesh of 024, where the copper cells are at most 21 degrees off square.
- 2027-01-01: The record of the crashed full-mesh row is now pushed (branch `results/row-full`, `records/2026-12-31-row-full/`). It says the same as the note above: the copper diverged at iteration 6,349 of 7,500 and there is no result.
- 2027-01-02: Closed with the stop of new pin runs. The full-mesh row would have to start over on the mesh of 024.
