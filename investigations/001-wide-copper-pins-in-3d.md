---
title: Do the wide copper pins agree with their measurement once they are solved in 3D?
question: The 2D pin model misses these two plates by up to 39%. How much of that is the 2D model?
could_change: What the page says about pins, and whether the 3D model can be trusted on them. Not the straight-fin pick
status: active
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
  - cmd: uv run python validation/level3_wide_pins_transient.py --run --mesh 0.5 --co 1 --gap 0.5 --passes 80
    branch: feat/wide-pins-3d
    cores: 4
    hours: 1
    restarts: true
    done: 2026-12-30
  - cmd: uv run python validation/level3_wide_pins_transient.py --run --mesh 0.5 --co 0.5 --gap 0.5 --passes 80
    branch: feat/wide-pins-3d
    cores: 4
    hours: 1.5
    restarts: true
  - cmd: uv run python validation/level3_wide_pins_transient.py --run --mesh 1 --co 1 --gap 0.5 --passes 40
    branch: feat/wide-pins-3d
    cores: 4
    hours: 10
    restarts: true
---

The rule was written in issue #46 before the first solve. Scripts: `validation/level3_wide_pins.py` (steady) and
`validation/level3_wide_pins_transient.py` (time-varying), on `feat/wide-pins-3d` until that branch is merged.

## Notes
- 2026-12-30: Steady solves settle on the full mesh only at the lowest flow. 1.0 mm slots: 19.87 against 20.03 K/kW measured (-0.8%). At the middle and
  highest flow the wake keeps moving, so those numbers are snapshots and are not quoted.
- 2026-12-30: 1.0 mm slots, highest flow, half-size mesh, time-varying: 11.3 against 8.90. The wake dies out on that mesh, so it is too coarse. If the full mesh
  differs from it by more than 3%, a mesh twice as fine takes over as the production mesh (`--mesh 2`) and the limits stay.
- 2026-12-30: 0.5 mm slots, highest flow, half-size mesh, 40 passes: 7.50 against 6.92 (+8.4%). It still drifts by 0.36%, so 80 passes are queued.
- 2026-12-30: Lowest flow, full mesh, steady and settled: 14.05 against 15.06 with 0.5 mm slots (-6.7%), 19.87 against 20.03 with 1.0 mm slots (-0.8%).
- 2026-12-30: 0.5 mm slots, highest flow, half-size mesh, 80 passes, settled: 7.50 against 6.92 (+8.4%). Next: smaller time steps, then the full mesh.
- 2026-12-30: 1.0 mm slots, highest flow, full mesh, 40 passes: 9.52 against 8.90 (+7.0%). The resistance is steady to 0.04%, but the pressure drop still drifts by 0.36%, so it is not
  settled. The half-size mesh gave 11.31, which is 19% away with a limit of 3%, so there can be no verdict from this pair. It needs the mesh twice as fine, and a timing run before that is queued.
