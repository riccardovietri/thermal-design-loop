---
title: Does the model hold for fins as fine as the ones we picked?
question: The pick has 0.21 mm gaps. The measured plates have 0.5 mm or more. Does the model match a test of channels that fine?
could_change: How much to trust the pick itself
status: answered
rule_set: 2026-12-31
rule: >-
  Average Nusselt number of the 0.194 mm channels, laminar points up to a Reynolds number of 1,500 (hydraulic diameter). Our prediction is the laminar one used for the pick with the correction for developing
  flow, water at the mean temperature, nothing fitted, saved before the measured points are opened. Pass if the mean absolute error is at most 10% and no point is off by more than 17%, the largest
  uncertainty the paper states. The two readings of the figure have to agree within 5%. The other four channel widths are reported and do not decide.
answered: 2026-12-31
answer: Not within 10%. Our prediction of the heat transfer is 16% too low on average, so the real channels cooled better than we said. A full 3D solve of the same channel is still 13% low
decision: The pick stays. The miss is to the safe side, and most of it is not our quick formula
issue: 11
---

**Best candidate:** Lee, Garimella and Liu (2005), Int. J. Heat Mass Transfer 48, 1688-1704, [open copy](https://docs.lib.purdue.edu/coolingpubs/7).
Ten copper channels, 0.194 mm wide, 0.884 mm deep and 25.4 mm long, with water. There is no interface to guess, because the sensors sit in the copper 3.18 mm below the channels.
The authors' own laminar models came within 5.2% on average over five channel sizes, and 6.5% for this one.

**What it cannot settle:** the channels are 0.9 mm deep and ours are 4 mm. The flow is faster than in the pick. The heat transfer has a stated uncertainty of 6 to 17% and is only plotted.

## Looked at and set aside
- Ortega et al. (2022) is the closest plate to the pick: 0.2 mm gaps and fins, 4 mm tall, 25% glycol, 1 kW. It does not give the base thickness. With 2 to 3 mm assumed, the 1D model reads 6 to 16% low from 1 L/min up (issue 11). It stays a rough check until the authors give the dimension.
- Qu and Mudawar (2002) has 0.231 mm channels and gives the dimensions of its copper, but simulations of it run too hot and nobody has shown why. The paper's own curve is up to 8 °C from the measurement, [as read by Shankar](https://github.com/rakesh12shankar/microchannel-heat-sink-benchmark/blob/d74a547afe46f0133d70d68cb721530a21fab1a2/docs/followup_results.md). [Chanduri](https://github.com/KrishnaChanduri06/microchannel-cold-plate-cht/blob/faec5751a37b79f922b5cf0a81f9c87f3596efc6/report/report.tex) finds a warm bias too, growing with flow. Riccardo's own separate 3D simulation, which is not in this repository, also ran 5 to 7 °C too hot at 200 W/cm². The cause is not known.

## Notes
- 2026-12-31: Lee et al. was read in full and the two others were moved to the list above. Nothing has been compared yet.
- 2026-12-31: Rule written before any point was read off the figure. This checks how well heat gets from the channel wall into the water. It does not check the fins or the base.
- 2026-12-31: **It fails.** Two readers with different methods, who saw neither each other's points nor the prediction, agree within 0.06% on all 51 points. Up to a Reynolds number of 1,500 the prediction is 16% low on
  average and 22% at worst with the water at 35 °C. The paper does not give the water temperature. At 25 °C it is 12% low, at 45 °C 20%, and the rule fails at all three. The other four widths are 10 to 19% low.
  The miss is to the safe side: the test cooled better than we predicted. The verdict stays, whatever explains it.
- 2026-12-31: Where the miss comes from, asked after the points were seen, so this explains and does not judge. Codex solved the same channel in 3D with its own solver. Developed friction is within 0.3% and developed heat
  transfer within 0.2% of the known series, the last mesh step below 0.3%. With the test's own definition, water at 35 °C and a developed inlet, the 3D answer is 8.02 to 8.20 at a Reynolds number of 1,100. Our quick formula
  gives 7.90, and the two nearest points are 9.51 and 9.75. Over all 23 points the 3D answer is 13% low where the formula is 16% low. **So the formula is a small part of the miss.** Most of it is shared by a full
  solution of the flow. What is left is about the size of the uncertainty the paper states, 6 to 17%, and the paper leaves out the water temperature, the fin width and how its own model takes the average along the
  channel. Two curves in the paper for the same model differ by 7%. The developed-inlet solver and saved results are in validation/fine_channel_3d.py and validation/fine_channel_3d.json, without the OpenFOAM uniform-inlet cases or the extra isothermal, probe and paper-curve checks.
- 2026-12-31: Antigravity moved Codex's solver into the repository. It runs in under a minute on one core and gives the same numbers, 13% low on average over the 23 points. It is the same method again, so this shows that the
  result can be repeated and not that a second method agrees. What checks the method are the known series, 0.2% off for friction and heat transfer on the finest mesh.
- 2026-12-31: More from the same 3D solves, kept here because it bears on the miss. With the plain average of the local heat transfer along the channel the 3D answer is 5.5% low and not 13%. The paper's own definition is the
  one that gives 13%. Conduction in the copper makes the miss larger, 8.02 against 8.20, so it is not the reason. Two of the paper's figures read together imply water near 20 °C by one property and near 34 °C by another,
  which no single temperature gives. The observed order of the mesh study is 2.3, above the 2.1 we accept, so no error band is claimed.
