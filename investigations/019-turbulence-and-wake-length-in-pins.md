---
title: Is one pin and no turbulence model enough at high flow?
question: The 3D pins are solved for one repeating pin without a turbulence model. Do two pins in a row, or a turbulence model, give another resistance?
could_change: Whether the results of 001, 002 and 013 can be trusted at the highest flow
status: idea
needs: The mesh of 024 first, then 021, 022 and 023, which test one cause each
---

It checks the method. It does not replace the pass rule of 001.

Since 2026-12-31 this is the main open question about pins. Three things are being tested apart from each other: a turbulence model, a whole row from inlet to outlet instead of one repeating pin, and
a wake that is free to move in time.

## Notes
- 2026-12-31: k-omega SST on one repeating pin of the slim plate, half-size mesh, highest flow: 0.4% lower than laminar. That is no evidence against turbulence. The model's eddy viscosity between the pins is 4% of the
  water's own, so it had switched itself off. The rule of 10% of the measurement and the results are on feat/slim-pins-unsteady.
