---
title: Do the slim copper pins still pass on a finer mesh?
question: They read +8.8% at the highest flow, with a limit of 10%, and the last refinement added about 2 points. Where does a mesh twice as fine end?
could_change: The only pin plate that passes. Past 10% it no longer does, and the page has to say so
status: answered
rule_set: 2026-12-30
rule: >-
  At 3.85 L/min the finer mesh is within 10% of the measured 7.60 K/kW and within 3% of the full mesh with the interface left out, with residual below 1e-8, flat to 0.1% and
  heat balance within 1%. Then the pass stands. Past 10% it becomes a fail. If a solver check is missed there is no verdict, and the page says the finer mesh is open.
runs:
  - cmd: uv run python validation/level3_diamond_pins.py --run --finer
    cores: 4
    hours: 5
    done: 2026-12-31
answered: 2026-12-31
answer: No. 8.45 against 7.60 K/kW (+11.2%), with every solver check met. The slim pins fail
decision: The page and the README say so. No finer laminar mesh. The next step is a turbulence model and a flow that can change in time (019)
elsewhere:
  - {job: "Mesh twice as fine", where: Claude cloud, branch: results/slim-finer, state: in}
---

Known since 2026-12-25 and written down in the old work plan, but never queued.

## Notes
- 2026-12-30, before the solve: two reviews pointed out that the fixed interface hides part of the difference between meshes. Leaving it out makes the check stricter. The last
  refinement added 0.18 mK/W and only 0.09 is left before the plate fails, so until this is solved the pass of 011 is provisional.
- 2026-12-30: Timed on 1.58 million cells, next to another solve: 1 to 3 seconds per iteration, 6,500 iterations. The script now runs on four cores. On the half-size
  mesh that gives the same resistance as the saved single-core solve, 6.8836 against 6.8837 K/kW.
- 2026-12-31: Solved in a cloud session, 6,500 iterations on 1.58 million cells in 1.7 hours. Residual 7.5e-9 (limit 1e-8), flat to 5e-7, heat balance within 1e-6, 2.5% from the full
  mesh with the interface left out (limit 3%). Only the highest flow was solved again. The other two stay on the full mesh.
- 2026-12-31: The miss is still small next to what is unknown. The authors give about 7% on the measurement, and the plate would pass with an interface of 1.11 instead of 1.2 mK/W. The rule was
  set before the solve, so it is a fail.
- 2026-12-31: The two refinements moved the resistance by the same amount, +0.184 and +0.183 K/kW. A solution that converges moves less each time. So the 3% check is met, but the laminar answer has not
  reached its end value.
