---
title: Do the wide copper-tungsten pins with 0.5 mm slots agree in 3D as well?
question: Same pins as 001 in a metal that conducts half as well. Does the 3D model get the conduction inside the pin right?
could_change: Whether 3D works for a second metal, or only for copper
status: answered
issue: 46
rule_set: 2026-12-30
rule: >-
  Within 10% of the measured resistance at the lowest and the highest flow, plate by plate. Residual below 1e-8, resistance and pressure drop
  flat to 0.1%, heat balance within 1%, half-size mesh within 3% at the highest flow. No verdict from a solve that does not settle.
runs:
  - cmd: uv run python validation/level3_wide_pins_transient.py --run --metal copper-tungsten --mesh 0.5 --co 1 --gap 0.5 --passes 80
    branch: feat/wide-pins-3d
    cores: 4
    hours: 1
    restarts: true
    done: 2026-12-31
  - cmd: uv run python validation/level3_wide_pins_transient.py --run --metal copper-tungsten --mesh 0.5 --co 0.5 --gap 0.5 --passes 80
    branch: feat/wide-pins-3d
    cores: 4
    hours: 1.5
    restarts: true
    done: 2026-12-31
  - cmd: uv run python validation/level3_wide_pins_transient.py --run --metal copper-tungsten --mesh 1 --co 1 --gap 0.5 --passes 40
    branch: feat/wide-pins-3d
    cores: 4
    hours: 10
    restarts: true
    done: 2026-12-31
answered: 2026-12-31
answer: No verdict. The full mesh reads 9.41 against 9.00 K/kW at the highest flow, but it is 6.6% away from the half-size one, with a limit of 3%
decision: Stop here. The Reynolds number is about 2,200, where the authors use a turbulence model and we have none. 019 looks at that. A finer laminar mesh would cost about 100 hours for this plate
elsewhere:
  - {job: "Half-size mesh", where: Claude cloud, branch: results/tungsten-half, state: in}
  - {job: "Full mesh", where: Claude cloud, branch: results/tungsten-full, state: in}
---

Same rule and script as 001, and the hours are those of the copper plate. Only the conductivity changes, 174 instead of 380 W/m·K. The heat capacity stays that of
copper: it sets how fast the metal warms up, not the average it settles to. The plate with 1.0 mm slots needs the finer mesh of 013 and waits for its result.

## Notes
- 2026-12-30: Lowest flow, full mesh, steady and settled: 16.53 against 17.56 K/kW measured with 0.5 mm slots (-5.9%), 22.79 against 21.68 with 1.0 mm slots (+5.1%). Both
  within 10%. No verdict yet: the highest flow decides, and it needs time-varying runs like the copper ones.
- 2026-12-31: Highest flow. Full mesh, 40 passes, solved in a cloud session: 9.41 against 9.00 (+4.6%), and the resistance still drifts by 0.19%. Half-size mesh with time steps half as long:
  9.98 and settled on the Mac, 10.01 and not quite settled in the cloud. The two machines agree within 0.4%.
- 2026-12-31: More passes on the full mesh would not help. They can remove the drift, but not the distance to the half-size mesh. The saved numbers are on the branch `results/wide-pins-3d`.
