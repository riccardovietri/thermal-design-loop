---
title: Do the slim copper pins agree in 3D?
question: The 2D model misses them by up to 15%. Does 3D bring them within 10% at the lowest and the highest flow?
could_change: Whether pins may enter the design space
status: answered
rule_set: 2026-12-24
rule: Within 10% at 0.96 and at 3.85 L/min, with the solver gates of issue 46.
answered: 2026-12-25
answer: Yes, narrowly. -7.0, +3.2 and +8.8% at three flows
decision: Pins stay out of the pick. On the 1 kW plate they tie with the best straight fins at the same pressure drop
---

`validation/level3_diamond_pins.py`. The narrow margin is followed up in 003.
