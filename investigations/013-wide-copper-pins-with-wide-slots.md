---
title: Do the wide copper pins with 1.0 mm slots agree in 3D?
question: This is the plate the 2D model misses by up to 39%. The full mesh is still too coarse for it. What does a mesh twice as fine say?
could_change: Whether 3D holds for the worst plate of the nine
status: blocked
needs: The answer to 019. The Reynolds number is about 1,400 and these runs have no turbulence model, so 45 more hours would likely repeat the problem of 001
issue: 46
rule_set: 2026-12-30
rule: >-
  Within 10% of the measured resistance at the lowest and the highest flow, plate by plate. Residual below 1e-8, resistance and pressure drop
  flat to 0.1%, heat balance within 1%, half-size mesh within 3% at the highest flow. No verdict from a solve that does not settle.
runs:
  - cmd: uv run python validation/level3_wide_pins_transient.py --run --mesh 1 --co 1 --gap 1 --passes 40
    branch: feat/wide-pins-3d
    cores: 4
    hours: 2.5
    restarts: true
    done: 2026-12-30
  - cmd: uv run python validation/level3_wide_pins_transient.py --run --mesh 1 --co 1 --gap 1 --passes 80
    branch: feat/wide-pins-3d
    cores: 4
    hours: 2
    restarts: true
  - cmd: uv run python validation/level3_wide_pins_transient.py --run --mesh 1 --co 0.5 --gap 1 --passes 80
    branch: feat/wide-pins-3d
    cores: 4
    hours: 7
    restarts: true
  - cmd: uv run python validation/level3_wide_pins_transient.py --run --mesh 2 --co 1 --gap 1 --passes 40
    branch: feat/wide-pins-3d
    cores: 4
    hours: 36
    restarts: true
---

Same rule and scripts as 001. The full mesh now plays the half-size one.
The 36 hours are scaled from the full mesh: 1.77 million cells instead of 228,000, and steps half as long. That is five nights or more, so it runs last.

## Notes
- 2026-12-30: 1.0 mm slots, highest flow, half-size mesh, time-varying: 11.3 against 8.90. The wake dies out on that mesh, so it is too coarse. If the full mesh
  differs from it by more than 3%, a mesh twice as fine takes over as the production mesh (`--mesh 2`) and the limits stay.
- 2026-12-30: 1.0 mm slots, highest flow, full mesh, 40 passes: 9.52 against 8.90 (+7.0%). The resistance is steady to 0.04%, but the pressure drop still drifts by 0.36%, so it is not
  settled. The half-size mesh gave 11.31, which is 21.5% away without the interface, with a limit of 3%, so there can be no verdict from this pair. It needs the mesh twice as fine, and a timing run before that is queued.
- 2026-12-30: Neither of those two solves had settled, and the half-size one is an earlier run of 20 passes. The 19% shows that a finer mesh is needed. It does not measure the mesh error.
