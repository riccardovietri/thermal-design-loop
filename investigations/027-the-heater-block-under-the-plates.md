---
title: Does the copper block under the measured plates change what we compare with?
question: We assume that heat enters the plates of Pinkus et al. evenly. Their heater is a copper block 104 mm tall, which moves heat sideways. How far does that move the temperature they read, and what is left of our error?
could_change: How good the straight-fin model is said to be, and which cause is left for the pins (023)
status: waiting
needs: A choice. Recommended is to add the block as a second column beside the comparison of the nine plates, marked as worked out after the measurements were seen, and to leave every verdict as it is
---

In the test the middle of the heater is read. With even heat, the plate gets warmer along the flow in a straight line. A thick copper block evens that out. More heat enters where the water is cold, and the middle reads warmer.
The effect is large when the water warms up a lot, so at low flow. Our predictions leave it out, so they read too low there.

| Plate | Our error with even heat, lowest to highest flow | With the block |
|---|---|---|
| Straight, copper | -7.4 to -0.3% | -0.7 to +0.5% |
| Straight, copper-tungsten | -5.1 to +2.9% | -0.1 to +3.4% |
| Slim pins, copper, in 3D | -7.0, +3.2 and +12.1% | +0.3, +5.2 and +13.1% |

**This explains, it does not judge.** It was worked out after the measurements were seen, so no verdict changes. Nothing in it was fitted: the size of the block and the depth of the sensors come from the paper.

What it says about the pins: the straight copper plate now agrees at all 19 flows, on the same heater, with the same sensors and the same interface pad. So an error in those is a poor explanation for the pins, unless it came in when
that one plate was mounted. The error of the pins starts at zero and grows with flow. That points at the flow between the pins.

What it does not say: agreement within 1% is better than the measurement itself, which carries 2 to 8%, so part of it is luck. The two lower flows of the slim pins are still from the old mesh, which reads them too cool.
Left out of the table is conduction along the 2 mm copper base, which adds 0.3 to 0.4% at the lowest flow and less than 0.1% at the highest.

## Notes
- 2026-12-31: The idea came from a list of possible causes by Antigravity. Worked out here with our own 2D solve (`validation/heater_block.py`). It matches the exact answers for a perfect conductor and for one that moves no heat
  sideways, and it conserves heat.
- 2026-12-31: **A second calculation agrees.** Antigravity got the paper and the even-heat values and was not told our results. It built its own 3D solve with the eight heaters, the pad and the copper base. For the block alone the
  two are within 0.03% at all six points (+7.3% and +0.8% for straight copper at the lowest and highest flow, +7.9% and +0.9% for the slim pins). With conduction along the base it is +7.6 and +8.3% at the lowest flow.
  Our predictions have no conduction along the base, so the larger numbers are the right ones to add. Saved in `validation/heater_block_check.json`, and its six points were solved again here. Two of the inputs it first got were wrong
  and were corrected before it finished.
- 2026-12-31: With those numbers the straight copper plate is -0.4, -0.1 and +0.5% off at three flows, and the slim pins in 3D are +0.7, +5.3 and +13.2% off.
- 2026-12-31: What the second calculation found does not matter: where the heaters sit, 5% of heat lost at the sides, and copper between 380 and 400 W/mK. Each moves it by 0.1% or less. What could still matter: the pad was not measured in place
  (twice the resistance gives 6.6 instead of 7.6%), the real film is better near the inlet, and the real plate is 125 mm long with unheated ends.
