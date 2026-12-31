---
title: Is one pin and no turbulence model enough at high flow?
question: The 3D pins are solved for one repeating pin without a turbulence model. Do two pins in a row, or a turbulence model, give another resistance?
could_change: Whether the results of 001, 002 and 013 can be trusted at the highest flow
status: idea
needs: A rule and a script. Both are on the branch feat/pins-turbulence, written before the first solve
---

It checks the method. It does not replace the pass rule of 001.

Since 2026-12-31 this is the main open question about pins. The water needs longer than the 75 mm plate to settle into a repeating pattern at the highest flow, so a whole row has to be solved, with a turbulence model.
