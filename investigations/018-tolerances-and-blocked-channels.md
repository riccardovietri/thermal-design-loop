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
