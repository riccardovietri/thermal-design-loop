---
title: Is one pin and no turbulence model enough at high flow?
question: The 3D pins are solved for one repeating pin without a turbulence model. Do two pins in a row, or a turbulence model, give another resistance?
could_change: Whether the results of 001, 002 and 013 can be trusted at the highest flow
status: idea
needs: The runs on the branches feat/pins-turbulence and feat/slim-pins-unsteady. Each has its rule, written before its first solve
---

It checks the method. It does not replace the pass rule of 001.

Since 2026-12-31 this is the main open question about pins. Three things are being tested apart from each other: a turbulence model, a whole row from inlet to outlet instead of one repeating pin, and
a wake that is free to move in time.
