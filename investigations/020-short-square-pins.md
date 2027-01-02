---
title: Does the pin model hold on a test that needs no interface value?
question: Every pin comparison so far leans on one paper and its stated interface. Does the model match a second lab's pins, with sensors in the copper?
could_change: Whether the pin misses come from the model or from the inputs of one test
status: idea
needs: A mesh that passes the thin slice on its coarsest size (pressure gradient is 8.1% off, limit 2%), then the timing run and Riccardo's go for the full set
rule_set: 2027-01-02
rule: >-
  Compared is the temperature at the foot of the pins minus the temperature of the water, both 16.6 mm from the inlet, the mean of the three sensor positions. Inlet temperature and the warming of the water are taken out, because they
  say nothing about the pins. Water at 30 °C inlet, three flows, 420, 264 and 183 kg/m²s. At each flow the saved point is taken whose water at 16.6 mm is nearest to 45 °C, so that the flow changes and the water does not. These are 50.62 W/cm²
  and 52.66 °C, 33.18 and 53.18, 21.68 and 52.18. Measured against the water that is 8.4, 8.3 and 8.1 K. The limit is 15% at each flow. The uncertainty of the points is 9.5, 10.3 and 11.2%, so less than that could not be told apart, and the slim
  pins miss by about 25% when counted the same way. Before any verdict, every solve has to settle (residuals below 1e-8, flat to 0.1% over the last tenth, heat balance within 1%), and the three meshes need an observed order between 0.5 and
  2.1 for temperature and pressure drop, with an error band below 3%. Then all three within 15% is a match, and any one outside is a miss at that flow. An error below the uncertainty of its point is not blamed on the model. The thin slice of
  water comes first. On the coarsest mesh it has to agree with finite elements within 2% in heat transfer and pressure gradient, otherwise no 3D mesh is solved. Nothing is fitted.
plan:
  decides: Whether the pin miss of 022 and 023 is looked for in the model or in the inputs of that one test. A match here points at the inputs or at the moving wake, a miss at the 3D pin model or at what both tests leave out
  hand: Textbook correlations for staggered pins (Nusselt number 0.9 Re^0.4 Pr^0.36, from memory) and a fin efficiency of 0.8 give 4 to 5 K at 420 kg/m²s, against 8.4 measured, and a cooling that grows with flow to the power 0.4 to 0.5. The
    measured one grows almost in proportion to the flow. So the model probably cools too well, and it is unlikely to be within 15% at all three flows. Heat lost to the room, largest at low flow, could bend the measurement that way
  flow: Reynolds number 140, 90 and 60 on the pin width and the speed between the pins, with the water at 16.6 mm. Below 200, so steady laminar, half a pin to each side. At the outlet it is at most 180 at these points
  mesh: Three sizes, 1, 1.4 and 2, all directions by exactly the same factor. Rows that follow the pins, in water and copper, every corner square. 20 cells across the slot on size 1. First cells there 5 µm at the pins and 6.5 µm at floor and
    lid, 29 µm in the copper under the floor. About 64,000, 176,000 and 512,000 cells
  known: The same solver and schemes give the straight fins and a laminar channel, and the slim pins on such rows are within 1% of finite elements on a thin slice (024). The pins here get their own slice first
elsewhere:
  - {job: "Second round: a finer mesh that passes the thin slice, then one short solve for the time. No full solve. About 2 h", where: Claude cloud, branch: results/square-pins-setup, state: running,
     inputs: [validation/square_pins_data.json]}
---

Siu-Ho (2007), master's thesis, University of Hawaii, [record](https://scholarspace.manoa.hawaii.edu/items/545b8e62-40f1-47dc-a9fb-8640f85f570e). Published in part as Qu and Siu-Ho (2008), J. Heat Transfer 130.

- **The plate:** 1,950 staggered square copper pins, 0.2 x 0.2 mm and 0.67 mm tall, 0.4 mm apart both ways, over 10 x 33.8 mm.
- **The test:** water at 30 and 60 °C, Reynolds numbers of 46 to 180. Three sensors sit 2.505 mm below the pins. The pressure drop was measured with and without heat, but between the plenums.
- **Stated errors:** 0.3 °C on temperature and 4% on flow. The heat lost to the room was 3 to 34% and was subtracted.

**What it cannot settle:** these pins are short and square. Ours in 001 to 003 and 013 are 4 mm tall diamonds, and the wide ones shed vortices at high flow.

## Notes
- 2026-12-31: The thesis was read for its geometry, conditions and errors. The data are plotted, not tabulated.
- 2027-01-02: **The cloud job stopped at step 1, with nothing read off and nothing solved.** The university's repository answers a download from the cloud with a bot check, for the PDF and for its text. It was not
  worked around. OpenAlex lists no open copy of the two 2008 papers. So there are no points from figures 3.1 and 3.2, no rule, no mesh and no time estimate. The rule has to come before the first solve, so steps 2 to 4 wait.
  The abstract was readable: six maximum mass velocities at each of the two inlet temperatures, 183 to 420 kg/m²s, Reynolds numbers 45.9 to 179.6. That is below the 200 in `docs/CFD.md`, so steady laminar flow is enough.
  To go on, the job needs the PDF, or the pages with the two figures and the plate's dimensions, from a normal browser.
- 2027-01-01: **The measured points are in the repository now,** in `validation/square_pins_data.json`, with the geometry, the conditions and the stated errors. They were read off figures 3.1 and 3.2 of Riccardo's
  copy of the thesis. The PDF stays out, because this repository is public. Readings that appear in two figures agree within 0.4 °C. The job can go on without the thesis.
- **What the thesis adds to the conditions.** The temperature is given at the foot of the pins, worked out from the sensors with one-dimensional conduction. Three narrow slots were cut into the copper from below, so that little heat
  runs along the plate. The heat flux counts the whole base, 10 x 33.8 mm, after the heat lost to the room. The pressure drop was not read off.
- 2027-01-02: **Rule and plan written before any solve.** What the saved data say about them:
  - The flow area in the data, 3.352 mm², is the width times the height times one half. So the pins stand with a flat side to the flow, as drawn in the model. Turned by 45 degrees it would be 1.96 mm².
  - 1,950 pins at 0.4 mm fill 31.2 of the 33.8 mm. **Missing: where the first row starts.** The heat of the bare ends goes into the pins next to them, which makes the outer two positions worse than the middle one. At 420 kg/m²s the middle one and the
    mean of the three agree within 0.1 K, so the mean is used at all flows.
  - **Missing: the conductivity of copper that the thesis used** to get from the sensors to the foot of the pins. 385 W/mK is assumed. 3% either way is 0.1 K.
  - **Missing: how well the heat loss to the room is known.** It was 3 to 15% of the power at 30 °C inlet. It is not in the uncertainty above.
  - **Missing: the lid.** It is taken as insulated. The pressure drop was not read off, so it is not compared.
  - Correction to the first note of 2027-01-02: Reynolds number 180 is at the inlet. The water warms, and at the highest heat flux it reaches 255 at the outlet. The points above stay below 200 everywhere.
- 2027-01-02: **The thin slice misses its limit, so no 3D mesh was solved, not even the short one for the time.** An even heat flux on the pin walls, 420 kg/m²s, against finite elements (23,488 W/m²K and 275,507 Pa/m on the finest of three). All
  solves settled, residuals below 1e-10 and flat to 1e-9 (`validation/level3_square_pins.json`, `validation/level3_square_pins.py --slice`):

  | Size | Cells | Heat transfer | Pressure gradient |
  |---|---|---|---|
  | 1 | 1,200 | +1.6% | **+8.1%** (limit 2%) |
  | 1.4 | 2,352 | +0.2% | +3.3% |
  | 2 | 4,800 | -0.1% | +0.7% |

  The pressure gradient falls with an observed order of 2.0 and a band of 3.1%. Carried on, it would end near 270,700 Pa/m, 1.7% below the finite elements, which were still rising by 0.3% per step themselves. So the two methods agree on the heat
  transfer, and on the pressure only to about 2%. The coarsest mesh is simply too coarse for the pressure. Where the cells are missing was not looked for.
- 2027-01-02: **The time is an estimate from other solves, not a timing.** The slim pins on rows took about 0.85 µs per cell and iteration on the Mac with 4 cores (024). With guessed 3,000, 4,500 and 7,000 iterations, the three sizes at three flows are
  about 3 hours. A finer set costs more: three sizes that start at today's size 2 have 8 times the cells, which is a day or more.
- Next, before any 3D: change the plan mesh, test it on the slice (2 minutes for all three sizes), and write the new sizes here with a dated note. The 2% stays, and so does the 15% of the rule.
- 2027-01-01: Riccardo gave the go-ahead for the finer mesh. The steps are below. The full set is still not started.

## Cloud job
The first round is done: rule, data, script and the slice that failed are on `results/square-pins-setup`. Work on that branch, and start with `git switch results/square-pins-setup`. Everything needed is there. Do not look for the thesis.
1. Start Docker with `uv run python -c "from investigations.job import ready_docker; ready_docker()"`.
2. Find where cells are missing. On the slice at 420 kg/m²s, change one thing at a time in the plan mesh of size 1: cells across the slot, cells along the flow in front of and behind a pin, first cell, growth. Six tries are enough.
   Solve the finite elements once more on a finer mesh than 13 cells, because their pressure still rose by 0.3% per step.
3. Choose three sizes, all directions by the same factor of about 1.4. The coarsest has to be within 2% in heat transfer and pressure gradient. Show all three, with order and band, because errors of opposite sign can cancel on one size.
   Write sizes, cell counts and the slice table here with a dated note, and commit, **before any 3D solve.** The 2%, the 15% and everything else in the rule stay.
4. If nothing passes, commit what was tried, say what the best one misses by, and stop. No 3D then.
5. If it passes: the short solve on the coarsest size (`--time`), for the time only. Its temperature is not an answer.
6. Give `--run` the options `--flow` and `--size`, so that each of the nine solves can run alone on its own machine, and test that. Write down the hours and memory of each of the nine, from the timing. Start none of them.
7. Run the tests, commit and push. Change no file that the other pin scripts use in a way that changes their cases.
