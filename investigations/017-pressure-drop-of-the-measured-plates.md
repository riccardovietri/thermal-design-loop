---
title: Does the model get the pressure drop of the measured plates right?
question: Only the temperatures are compared. The choice of fins trades temperature against pressure, so half of it is unchecked. How far off is the pressure?
could_change: How much to trust the pressure limit, and with it the fins that were picked
status: waiting
needs: The measured data from the authors of Pinkus et al. (2026), who offer it on request.
---

Pinkus et al. subtract the couplings and hoses, but their number still holds the plenums and bends. Their own CFD reads 14, 31 and 37% low on the three pin layouts (table 6).
Our model covers the fins only, so a miss could not be blamed on the fins.

## Notes
- 2026-12-31: The same rig can be used against itself, without solving anything. The straight copper plate reads 3.54 kPa at 3.89 L/min (figure 12B). The fins explain 1.58 by hand calculation and the ends 0.06, which
  leaves 1.90 kPa. On the slim pins the 3D model leaves 2.02 kPa at 3.85 L/min. Divided by the flow squared that is 114 to 128 Pa/(L/min)² for the straight fins at ten flows, and 129 and 136 for the pins at the two higher
  flows. So nearly all the pressure that the pins do not explain is lost in the plenums and bends. About 0.15 kPa is left, which slots 0.01 mm narrower would explain. Read off a plot, so not exact.
