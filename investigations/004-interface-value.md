---
title: How much do the verdicts lean on the interface value?
question: The papers state 1.2 mK/W for the interface and did not measure it in place. Which of the verdicts flip if it is 0.6 higher or lower?
could_change: How firmly the page may say pass or fail
status: answered
rule_set: 2026-12-30
rule: For every plate, the range of interface values that puts all its points within 10%. Nothing is fitted and no verdict changes.
answered: 2026-12-30
answer: Four flip. Straight copper fins fail at 0.6. The slim pins in 3D fail at 1.2 and would pass up to 1.11. Slim copper-tungsten pins pass near 1.65. Split flow passes with 10% less interface
decision: The verdicts stay at the stated value. ASSUMPTIONS C3 lists the ranges, and the page does not lean on them
---

The interface adds the same amount at every flow, so the ranges follow from the saved results without solving: `uv run python validation/measured_plates.py`.

| Plate | Passes if the interface is (mK/W) | Stated |
|---|---|---|
| Straight fins, copper | 0.76 to 2.18 | 1.2 |
| Straight fins, copper-tungsten | 0.28 to 2.03 | 1.2 |
| Slim pins, copper, in 3D | 0.72 to 1.11 | 1.2 |
| Slim pins, copper-tungsten, in 2D | 1.52 to 1.79 | 1.2 |
| Split flow, copper | 4.27 to 8.47 | 9.46 |
| The other five, in 2D | no value | 1.2 |

At 0.6 the copper straight fins miss by 11.0% at one end, and the slim pins in 3D by 10.8%. At 1.8 the slim pins in 3D miss by 19.1%.
No single interface value saves the other five. That does not say what is wrong with them: the model of the fins, the geometry, flow past the tips and uneven flow all remain possible.

Updated on 2026-12-31 with the finer mesh of 003. Before it, the slim pins in 3D passed from 0.72 to 1.29.
