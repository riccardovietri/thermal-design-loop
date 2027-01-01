---
title: Do the wide copper pins with 0.5 mm slots agree with their measurement in 3D?
question: The 2D pin model misses the wide copper pins by up to 39%. How much of that is the 2D model?
could_change: What the page says about pins, and whether the 3D model can be trusted on them. Not the straight-fin pick
status: answered
issue: 46
rule_set: 2026-12-30
rule: >-
  Within 10% of the measured resistance at the lowest and the highest flow, plate by plate. Residual below 1e-8, resistance and pressure drop
  flat to 0.1%, heat balance within 1%, half-size mesh within 3% at the highest flow. No verdict from a solve that does not settle.
runs:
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
    done: 2026-12-30
  - cmd: uv run python validation/level3_wide_pins_transient.py --run --mesh 1 --co 1 --gap 0.5 --passes 40
    branch: feat/wide-pins-3d
    cores: 4
    hours: 10
    restarts: true
    done: 2026-12-31
answered: 2026-12-31
answer: No verdict. The full mesh reads 7.05 against 6.92 K/kW at the highest flow, but it is 7.6% away from the half-size one, with a limit of 3%
decision: Stop here. The Reynolds number is about 2,300, where the authors use a turbulence model and we have none. 019 looks at that. A finer laminar mesh would cost about 100 hours for this plate
elsewhere:
  - {job: "Wide pins in time, all saved solves", where: Mac, branch: results/wide-pins-3d, state: in}
---

The rule was written in issue #46 before the first solve. Scripts: `validation/level3_wide_pins.py` (steady) and
`validation/level3_wide_pins_transient.py` (time-varying), on `feat/wide-pins-3d` until that branch is merged. The plate with 1.0 mm slots is 013.

## Notes
- 2026-12-30: Steady solves settle on the full mesh only at the lowest flow. 1.0 mm slots: 19.87 against 20.03 K/kW measured (-0.8%). At the middle and
  highest flow the wake keeps moving, so those numbers are snapshots and are not quoted.
- 2026-12-30: 0.5 mm slots, highest flow, half-size mesh, 40 passes: 7.50 against 6.92 (+8.4%). It still drifts by 0.36%, so 80 passes are queued.
- 2026-12-30: Lowest flow, full mesh, steady and settled: 14.05 against 15.06 with 0.5 mm slots (-6.7%), 19.87 against 20.03 with 1.0 mm slots (-0.8%).
- 2026-12-30: 0.5 mm slots, highest flow, half-size mesh, 80 passes, settled: 7.50 against 6.92 (+8.4%). Next: smaller time steps, then the full mesh.
- 2026-12-30: The same with time steps half as long, settled: 7.50 again. The time step does not matter here. Only the full mesh is left.
- 2026-12-30, before the full mesh finished: the mesh and time-step checks now leave the interface out, which makes them stricter. Both limits stay at 3%.
- 2026-12-30: A review asked whether the copper has time to settle, because it takes 0.4 to 0.6 s to warm up and the run lasts 0.4 to 0.8 s. The runs start from a steady solution, so little is
  left. In the two settled runs the drift that remains is worth at most about 0.1%, and heat in and out agree within 0.1%.
- 2026-12-30: The solver has no turbulence model at a pin Reynolds number of about 2,300 (corrected on 2026-12-31, it said 1,400, which is the plate of 013). Only the mesh check says whether the wake is resolved, so a miss there means no verdict.
- 2026-12-31: Highest flow, full mesh, 40 passes: 7.05 against 6.92 (+1.9%). It looks good and does not count. The pressure drop still drifts by 0.23% (limit 0.1%), and the half-size mesh is 7.6% away.
- 2026-12-31: The results are on the branch results/wide-pins-3d only. The pin mesh code has changed since, so the judge of today calls them "not solved". They are to be read with the code of that branch. They used the old mesh
  layout that 024 retired, so they will be solved again and not carried over.
