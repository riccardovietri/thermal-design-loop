---
title: Do cutting tolerances or a few blocked channels change the pick?
question: The picked gaps are 0.21 mm. What do gaps a little off, fins that do not reach the lid, or blocked channels do to temperature and pressure?
could_change: The tolerance to ask a shop for, and whether wider gaps are the safer pick
status: idea
needs: Typical tolerances for skived or cut fins from a source that was read, and a rule. Minutes of computing with the models in the repo
elsewhere:
  - {job: "Find real tolerances for cut fins, write the rule, then compute what they do to the picked plate. About 1 to 2 h", where: Claude or Antigravity cloud, branch: results/cutting-tolerances, state: in}
---

Uneven flow between channels belongs here too. Both reviews of 2026-12-30 ranked this or uneven flow among the most useful next steps.

- 2026-12-31: Narrower slots were considered as the reason for the pin miss and not run. The pressure drop leaves room for about 0.01 mm (017).

## Cloud job
1. Find tolerances for skived or cut copper fins near 0.2 mm in a source that was read. Name it. If there is none, say so and use a stated range as an assumption.
2. Write the rule and the plan into this file and commit them before computing: how much hotter, or how much more pressure, would make a wider gap the safer pick.
3. With the models in the repo, on the picked plate: gaps a little wider and narrower, a small opening under the lid, and one, two and five percent of the channels blocked, where the other channels take the flow at the same pressure.
4. Report temperature and pressure for each, and the tolerance to ask a shop for.

- 2027-01-01: **The result is in on its branch, `results/cutting-tolerances`, and not reviewed or merged yet.** With gaps 0.02 mm too narrow the pressure drop of the fins goes from 4.8 to 6.1 to 6.5 kPa, over the 6.0 kPa of its rule. Six blocked channels side by side make the hottest point 3.0 to 5.5 K hotter. It proposes 0.24 mm gaps. That is a change of the pick, so Riccardo decides, after a review.
- 2027-01-01: **Checked with a second calculation. The numbers hold, the advice to go to 0.24 mm does not follow from them yet.** The check has its own pressure drop (exact series) and its own plate solver. The fluid data and the Level 1
  conductance per gap are shared. Seven cases of the branch come out within about 0.1%. What the branch left out:

  | Case, 1.5 L/min | Fin pressure drop, kPa | Center, even heat, mK/W | Hottest, chip, mK/W |
  |---|---|---|---|
  | 0.21 mm, as picked | 4.82 | 15.41 | 30.81 |
  | 0.21 mm, every gap 0.02 too narrow | 6.49 | 14.93 | 30.10 |
  | 0.21 mm, each gap off by its own amount up to 0.02, mean of 12 plates (worst) | 4.77 (4.93) | 15.58 (15.78) | 31.16 (31.61) |
  | 0.21 mm, 6 blocked side by side | 5.08 | 18.23 | 35.76 |
  | 0.24 mm, 6 blocked side by side | 3.67 | 19.28 | 37.40 |

  The pressure limit is missed only if every gap is narrow by the same amount. Gaps that scatter hardly matter. And a wider gap does not help against blocked channels: with the same number blocked it runs hotter, and its center, judged as in
  N10, is at 23.3 mK/W, over the 22 of N9. Whether wider gaps block less often was not looked at. The 6.0 kPa is the job's own limit, 20% over our allocation of 5, and no source gives a tolerance for the gap itself.
  So the pick stays at 0.21 mm for now. What decides it is whether a shop's mean gap can be off by 0.02 mm. That is a question for a shop, apart from the scatter between channels.
