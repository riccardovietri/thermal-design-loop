---
title: Does the wake behind the slim pins move, and is that the miss?
question: Every slim-pin solve so far is steady and mirrors the flow in the middle of each pin. Both keep the wake still. What does the plate read when the wake is free to swing?
could_change: Why the slim pins fail at the highest flow, and how every pin plate has to be solved from now on
status: blocked
needs: The mesh of 024. The branch feat/pin-mesh-sst holds the scripts and results
rule_set: 2026-12-31
rule: >-
  One whole pin, periodic along the flow and to the side, solved in time at 3.85 L/min from the steady flow with a push to one side. k-omega SST decides and a run without a turbulence model is
  the control. Averaging and checks are those of the wide pins (issue 46). Half-size mesh first. The full mesh is solved without a model in any case, because a
  coarse mesh can hold a wake still that would move. If the mean plate resistance is within 1% of the steady cell on the same mesh in all of them, the wake is not the reason. If it moves by more,
  the full mesh is solved with SST as well, and the half-size one again with half the time step. Then the plate has to land within 10% of the measured
  7.60 K/kW, interface included, with both meshes and both time steps within 3% without the interface. A missed check means no verdict.
runs:
  - cmd: uv run python validation/level3_diamond_pins_transient.py --run --mesh 0.5
    branch: feat/slim-pins-unsteady
    cores: 4
    hours: 0.7
    restarts: true
  - cmd: uv run python validation/level3_diamond_pins_transient.py --run --mesh 0.5 --model laminar
    branch: feat/slim-pins-unsteady
    cores: 4
    hours: 0.6
    restarts: true
  - cmd: uv run python validation/level3_diamond_pins_transient.py --run --mesh 1 --model laminar
    branch: feat/slim-pins-unsteady
    cores: 4
    hours: 8
    restarts: true
elsewhere:
  - {job: "One whole pin in time, full mesh, no turbulence model", where: Claude cloud, branch: results/wake-full, state: running}
---

Why this one: the wide pins already show it. With a wake that is free to move, the full mesh goes from +8.7 to +1.9% on the wide copper pins and from +10.9 to +7.0% with wide slots, at the highest flow.
The two first numbers are snapshots of steady solves that never settled, so the size of the step is not to be quoted
(branch results/wide-pins-3d, steady against time-varying). Those plates have no verdict yet because of the mesh. The slim pins were never solved this way.

Why it may not be the reason: the steady slim solve settles to a residual of 1e-8, which the wide ones never do. In rows of diamond pins the wake was seen to swing only when the pins stand at least
two pin widths apart to the side (Rasouli et al. 2018), and these stand closer. That map was not made for pins four times longer than wide.

## Notes
- 2026-12-31: On the half-size mesh the wake does not move, with or without k-omega SST. The push to one side dies out within the first passes and the flow is steady again, with a ripple of 0.02% in resistance.
  Against the steady flow it started from, the resistance changes by 0.1%.
- 2026-12-31, changed after these two runs: the script first said "matters", because it compared with the mirrored cell of 019, which has another mesh and reads 2% lower. The rule asks for the same mesh, so the
  script now compares with the steady start of each run. Both numbers point away from a pass: the whole pin reads 8.23 K/kW without a model and 8.19 with SST, against 7.60 measured.
- 2026-12-31: The full mesh without a model is still to come and decides, because a coarse mesh can hold a wake still.
- 2026-12-31: A full-mesh run without a model was started in the cloud. It uses the mesh that 024 questions, so it can show whether the wake moves there and it cannot decide a pass.
