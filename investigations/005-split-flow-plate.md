---
title: Why does the split-flow plate miss its measurement?
question: The model reads 4 to 13% high. Developing flow could explain 7 to 11% of it (ASSUMPTIONS C7). Does it?
could_change: Whether split flow can be compared with side-to-side flow at all
status: idea
needs: A model with developing flow for this plate, and a rule before it is solved
elsewhere:
  - {job: "Write the rule, then add developing flow to the split-flow model and compare. No 3D solve. About 1 to 2 h", where: Claude or Antigravity cloud, branch: results/split-flow-developing, state: in}
---

The base thickness is in doubt too: the paper's table says 0.7 mm and its text 0.07 mm (ASSUMPTIONS C6).

## Cloud job
1. Read C6 and C7 in `docs/ASSUMPTIONS.md` and the `split` function in `validation/measured_plates.py`.
2. Write the rule and the plan (`docs/CFD.md`) into this file and commit them before computing anything. The limit is the one of the nine plates: every reading within 10%. Nothing is fitted to the measurement.
3. Add the better cooling near the inlet with a published relation that was read. Keep it as a second column. The verdict of the nine plates does not change here.
4. Report the error at all five flows, with the base at 0.7 mm. The 0.07 mm of the paper's text goes beside it as a what-if, not as a result.

- 2027-01-01: **The result is in on its branch, `results/split-flow-developing`, and not reviewed or merged yet.** With developing flow and the 0.7 mm base the model reads 3.1 to 7.0% too cold at all five flows, where it read 4.2 to 13.0% too warm. Its mesh check missed the limit on the observed order, so the branch itself calls it no formal pass. The verdict of the nine plates stays.
