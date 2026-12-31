---
title: Do the slim copper pins still pass on a finer mesh?
question: They read +8.8% at the highest flow, with a limit of 10%, and the last refinement added about 2 points. Where does a mesh twice as fine end?
could_change: The only pin plate that passes. Past 10% it no longer does, and the page has to say so
status: active
rule_set: 2026-12-30
rule: >-
  At 3.85 L/min the finer mesh is within 10% of the measured 7.60 K/kW and within 3% of the full mesh with the interface left out, with residual below 1e-8, flat to 0.1% and
  heat balance within 1%. Then the pass stands. Past 10% it becomes a fail. If a solver check is missed there is no verdict, and the page says the finer mesh is open.
runs:
  - cmd: uv run python validation/level3_diamond_pins.py --run --finer
    cores: 4
    hours: 5
---

Known since 2026-12-25 and written down in the old work plan, but never queued.

## Notes
- 2026-12-30, before the solve: two reviews pointed out that the fixed interface hides part of the difference between meshes. Leaving it out makes the check stricter. The last
  refinement added 0.18 mK/W and only 0.09 is left before the plate fails, so until this is solved the pass of 011 is provisional.
- 2026-12-30: Timed on 1.58 million cells, next to another solve: 1 to 3 seconds per iteration, 6,500 iterations. The script now runs on four cores. On the half-size
  mesh that gives the same resistance as the saved single-core solve, 6.8836 against 6.8837 K/kW.
