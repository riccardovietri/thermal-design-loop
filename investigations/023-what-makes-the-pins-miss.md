---
title: Which one makes the pins miss, turbulence, the entrance, water that changes with temperature or a moving wake?
question: The slim pins read 11% high at the highest flow. Four things were left out of that model. How much does each one change the answer when it is switched on alone?
could_change: Which model every pin plate is solved with, and whether 013 is worth running at all
status: active
rule_set: 2026-12-31
rule: >-
  One change at a time, same plate, half-size mesh, 3.85 L/min, interface left out. A cause that moves the plate resistance by less than 1% is out. Those that move it by more are switched on together
  and solved on the full mesh, and that model is judged by the limits of 021. To land on the measured value the plate resistance of the finest laminar solve has to fall by 12%, and by 1.3% to come within
  the 10% limit. If all four together do not bring it down, the model is not the reason, and the inputs come next. Those are the slot width, the interface value and the pressure drop (004, 017, 018).
runs:
  - cmd: uv run python validation/level3_diamond_row.py --run --mesh 0.5 --water varies
    cores: 4
    hours: 1
  - cmd: uv run python validation/level3_diamond_row.py --run --mesh 1 --flow 3.847
    cores: 4
    hours: 3.5
  - cmd: uv run python validation/level3_diamond_row.py --run --mesh 1 --flow 3.847 --model laminar
    cores: 4
    hours: 3.5
  - cmd: uv run python validation/level3_diamond_row.py --run --mesh 1 --flow 3.847 --water varies
    cores: 4
    hours: 3.5
---

| Cause | Compare | With |
|---|---|---|
| Turbulence model | repeating pin or whole row with k-omega SST | the same without it (019, 021) |
| Entrance | whole row from inlet to outlet | one repeating pin, same model and mesh (021) |
| Water | whole row, viscosity and conductivity follow the local temperature | whole row, water at the mean temperature |
| Moving wake | one whole pin solved in time | one pin, steady and mirrored (022) |

Density and heat capacity stay fixed, so mass flow and heat are the same in both water cases. Between 26 and 45 °C they change by less than 1%.

## Notes
- 2026-12-31, before this rule: two of the four had a first answer on the half-size mesh. SST lowers the resistance of the repeating pin by 0.5%. The whole row reads 1.6% higher than the repeating pin.
- 2026-12-31, before this rule: on a mesh four times coarser than the full one, only to test the code, water that changes with temperature lowers the resistance by 0.5% and the pressure drop by 2.9%.
