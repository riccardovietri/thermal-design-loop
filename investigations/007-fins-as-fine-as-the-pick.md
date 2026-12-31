---
title: Does the model hold for fins as fine as the ones we picked?
question: The pick has 0.21 mm gaps. The measured plates have 0.5 mm or more. Is there a test of finer ones that could settle it?
could_change: How much to trust the pick itself
status: blocked
needs: A published test with complete geometry that other simulations already match, or a bench test. None found so far
issue: 11
---

Two tests come close. Neither can settle it.

- Ortega et al. (2022) has 0.2 mm fins, but gives neither base thickness nor heater size. It stays a rough comparison.
- Qu and Mudawar (2002), Int. J. Heat Mass Transfer 45, 2549-2565, has 0.231 mm channels and gives the dimensions of its copper. But simulations of it run too hot, and nobody has shown why. The paper's own curve is up to 8 °C from the measurement, [as read by Shankar](https://github.com/rakesh12shankar/microchannel-heat-sink-benchmark/blob/d74a547afe46f0133d70d68cb721530a21fab1a2/docs/followup_results.md). [Chanduri](https://github.com/KrishnaChanduri06/microchannel-cold-plate-cht/blob/faec5751a37b79f922b5cf0a81f9c87f3596efc6/report/report.tex) finds the same warm bias in a second model, growing with flow. If ours missed too, we could not tell whether the model or the test was the reason.

## Notes
- 2026-12-30: Qu and Mudawar was weighed as a new benchmark and set aside for the reason above. Its pressure reading also includes the plenums, whose size is not given.
