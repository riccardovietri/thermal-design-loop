---
title: Is one pin and no turbulence model enough at high flow?
question: The 3D pins are solved for one repeating pin without a turbulence model. Do two pins in a row, or a turbulence model, give another resistance?
could_change: Whether the results of 001, 002 and 013 can be trusted at the highest flow
status: answered
answered: 2027-01-02
answer: One pin is enough, a steady solve is not. A whole row moves the plate by 1.6%. A turbulence model changes nothing because it switches itself off. Letting the wake swing takes the miss from +12% to between +0.7 and +2.0%
decision: Answered through 021, 022 and 023
---

It checks the method. It does not replace the pass rule of 001.

Since 2026-12-31 this is the main open question about pins. Three things are being tested apart from each other: a turbulence model, a whole row from inlet to outlet instead of one repeating pin, and
a wake that is free to move in time.

## Notes
- 2026-12-31: k-omega SST on one repeating pin of the slim plate, half-size mesh, highest flow: 0.4% lower than laminar. That is no evidence against turbulence. The model's eddy viscosity between the pins is 4% of the
  water's own, so it had switched itself off. The rule of 10% of the measurement and the results are on feat/slim-pins-unsteady.
- 2027-01-02: Answered through 021, 022 and 023. The results of 001 and 002 at the highest flow already come from solves over time, on the old mesh.
