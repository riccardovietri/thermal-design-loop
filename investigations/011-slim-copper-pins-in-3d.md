---
title: Do the slim copper pins agree in 3D?
question: The 2D model misses them by up to 15%. Does 3D bring them within 10% at the lowest and the highest flow?
could_change: Whether pins may enter the design space
status: answered
rule_set: 2026-12-24
rule: Within 10% at 0.96 and at 3.85 L/min, with the solver gates of issue 46.
answered: 2026-12-31
answer: No. -7.0, +3.2 and +11.2% at three flows. It passed narrowly with +8.8% until the finer mesh of 003
decision: Pins stay out of the pick. They looked level with the best straight fins on the 1 kW plate, but on a mesh that makes pins look better than they are, so that is withdrawn (026)
---

`validation/level3_diamond_pins.py`. First answered on 2026-12-25 as a narrow pass. The finer mesh of 003 turned it into a fail.
