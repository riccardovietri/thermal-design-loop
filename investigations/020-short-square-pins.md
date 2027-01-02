---
title: Does the pin model hold on a test that needs no interface value?
question: Every pin comparison so far leans on one paper and its stated interface. Does the model match a second lab's pins, with sensors in the copper?
could_change: Whether the pin misses come from the model or from the inputs of one test
status: answered
answered: 2027-01-02
answer: No. One pin with even heat reads 32% too cool at 420 kg/m²s, a miss by the rule. At 264 and 183 it reads 50 and 64% too cool, formally no answer because the pressure gradient has no usable order. Heat along the copper block probably explains most of it
decision: The miss is reported as a miss and no more pins are solved for it. Pins are called not settled, and the comparison of 026 is not solved
rule_set: 2027-01-02
rule: >-
  Compared is the temperature at the foot of the pins minus the temperature of the water, both 16.6 mm from the inlet, the mean of the three sensor positions. Inlet temperature and the warming of the water are taken out, because they
  say nothing about the pins. Water at 30 °C inlet, three flows, 420, 264 and 183 kg/m²s. At each flow the saved point is taken whose water at 16.6 mm is nearest to 45 °C, so that the flow changes and the water does not. These are 50.62 W/cm²
  and 52.66 °C, 33.18 and 53.18, 21.68 and 52.18. Measured against the water that is 8.4, 8.3 and 8.1 K. The limit is 15% at each flow. The uncertainty of the points is 9.5, 10.3 and 11.2%, so less than that could not be told apart, and the slim
  pins miss by about 25% when counted the same way. Before any verdict, every solve has to settle (residuals below 1e-8, flat to 0.1% over the last tenth, heat balance within 1%), and the three meshes need an observed order between 0.5 and
  2.1 for temperature and pressure drop, with an error band below 3%. Added on 2027-01-02 by Riccardo, before any of the nine: if the error shrinks faster than order 2.1, the band is worked out at order 2 and the same 3% holds. Then all three within 15% is a match, and any one outside is a miss at that flow. An error below the uncertainty of its point is not blamed on the model. The thin slice of
  water comes first. On the coarsest mesh it has to agree with finite elements within 2% in heat transfer and pressure gradient, otherwise no 3D mesh is solved. Nothing is fitted.
plan:
  decides: Whether the pin miss of 022 and 023 is looked for in the model or in the inputs of that one test. A match here points at the inputs or at the moving wake, a miss at the 3D pin model or at what both tests leave out
  hand: Textbook correlations for staggered pins (Nusselt number 0.9 Re^0.4 Pr^0.36, from memory) and a fin efficiency of 0.8 give 4 to 5 K at 420 kg/m²s, against 8.4 measured, and a cooling that grows with flow to the power 0.4 to 0.5. The
    measured one grows almost in proportion to the flow. So the model probably cools too well, and it is unlikely to be within 15% at all three flows. Heat lost to the room, largest at low flow, could bend the measurement that way
  flow: Reynolds number 140, 90 and 60 on the pin width and the speed between the pins, with the water at 16.6 mm. Below 200, so steady laminar, half a pin to each side. At the outlet it is at most 180 at these points
  mesh: Three sizes, 1, 1.4 and 2, all directions by the same factor. Rows that follow the pins, in water and copper, every corner square. 34 cells across the slot on size 1. First cells there 2.5 µm at the pins and 4.2 µm at floor and
    lid, 29 µm in the copper under the floor. About 190,000, 538,000 and 1,523,000 cells. Changed on 2027-01-01, after the first mesh missed the slice
  known: The same solver and schemes give the straight fins and a laminar channel, and the slim pins on such rows are within 1% of finite elements on a thin slice (024). The pins here get their own slice first
elsewhere:
  - {job: "Second round: a finer mesh that passes the thin slice, then one short solve for the time. No full solve. About 2 h", where: Claude cloud, branch: results/square-pins-setup, state: in,
     inputs: [validation/square_pins_data.json]}
  - {job: "Three mesh sizes at 420 kg/m2s. About 2.3 h", where: Claude cloud, branch: results/square-pins-420, state: in,
     cmd: uv run python validation/level3_square_pins.py --run --flow 420, results: [validation/square_pins/g420_1.json, validation/square_pins/g420_1.4.json, validation/square_pins/g420_2.json], inputs: [], hours: 2.5, docker: true}
  - {job: "Three mesh sizes at 264 kg/m2s. About 2.3 h", where: Claude cloud, branch: results/square-pins-264, state: in,
     cmd: uv run python validation/level3_square_pins.py --run --flow 264, results: [validation/square_pins/g264_1.json, validation/square_pins/g264_1.4.json, validation/square_pins/g264_2.json], inputs: [], hours: 2.5, docker: true}
  - {job: "Three mesh sizes at 183 kg/m2s. About 2.3 h", where: Claude cloud, branch: results/square-pins-183, state: in,
     cmd: uv run python validation/level3_square_pins.py --run --flow 183, results: [validation/square_pins/g183_1.json, validation/square_pins/g183_1.4.json, validation/square_pins/g183_2.json], inputs: [], hours: 2.5, docker: true}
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
- 2027-01-01: **A finer mesh passes the thin slice, and nothing in 3D was solved before this note.** Everything is saved in `validation/level3_square_pins.json` (`--slice`, `--tries`).
  - **The finite elements were not finished.** Their pressure gradient kept rising: 275,507, 276,409 and 276,964 Pa/m with 13, 18 and 25 cells. The pressure jumps at the sharp corners of the pins, and even cells settle slowly there. With the
    triangles split nine times at the corners only, it is 278,224, 278,660 and 278,692 Pa/m on three base meshes. The last one is the new reference, 1.2% above the old one. Heat transfer is 23,459 W/m²K, 0.1% below the old one.
  - **Where cells were missing: across the slot, and at the pin walls.** Size 1, one change at a time, against the new reference:

    | Plan mesh, size 1 | Cells | Heat transfer | Pressure gradient |
    |---|---|---|---|
    | As it was | 1,200 | +1.7% | +6.9% |
    | 20 cells instead of 10 on every line across the slot | 2,400 | +1.4% | +2.2% |
    | The same ahead of the pins | 1,600 | +1.6% | +7.6% |
    | The same behind the pins | 1,600 | +1.8% | +7.2% |
    | The same beside the pins, along the flow | 1,600 | +0.7% | +8.2% |
    | First cell 2.5 instead of 5 µm, 10 cells | 1,200 | +4.2% | +3.4% |
    | Growth 1.05 instead of 1.15, so 14 cells | 2,352 | +0.4% | +5.1% |

  - **The new sizes.** First cell 2.5 µm at the pins, growth 1.1 across the slot and 1.15 along the flow. Eleven combinations were tried after the six above (not saved), and
    eight pass. This one was taken because it has the fewest cells of those that grow by no more than 1.15 anywhere and are also within 2% of the old reference (+0.8%). So the pass does not come from the new reference. Over the height 40 layers instead of 30, so that the first cells at floor and lid stay within a factor of 2 of those at the pins.

    | Size | Cells in the slice | Cells in 3D | Heat transfer | Pressure gradient |
    |---|---|---|---|---|
    | 1 | 2,856 | 190,400 | +0.4% | -0.3% |
    | 1.4 | 5,760 | 537,600 | +0.2% | -1.2% |
    | 2 | 11,424 | 1,523,200 | +0.1% | -1.4% |

    All settled, residuals below 2e-9 and flat to 6e-8. Size 1 passes its 2%, and so do the other two.
  - **Size 1 is good on pressure partly by luck.** Too few cells in the slot read the pressure too high, and too few at the corners read it too low. On size 1 the two nearly cancel. The steps are -0.9% and -0.2%, observed order 4.6, band 0.2%.
    For heat transfer they are -0.3% and -0.03%, order 6.0, band 0.04%. Both orders are far above the 2 that the scheme can have, so the bands are too narrow: the pressure on size 2 is 1.4% off, not 0.2%.
  - **This can spoil the full set.** The rule asks for an order between 0.5 and 2.1 for temperature and pressure drop in 3D. If the 3D solves behave like the slice, the order is above 2.1 and the rule gives no answer, whatever the temperature is.
    Floor and lid can change the order in 3D, and that is not known before the solves. The rule is not changed. Riccardo should decide on this before the nine solves are paid for.
- 2027-01-01: **The short solve for the time, after the note above was committed.** Size 1 at 420 kg/m²s, 190,400 cells, 600 iterations in 87 s on 4 cloud cores, 0.11 s per iteration, 867 MB at the peak. The residuals were at 3.7e-5 and still falling
  evenly, so 1e-8 comes after about 1,700 iterations. On the slice that took 1,800, 3,300 and 5,100 for the three sizes, so the planned 3,000, 4,500 and 7,000 leave a margin. Its temperature is not settled and not an answer.

  | Size | Cells | Iterations | 420 kg/m²s | 264 kg/m²s | 183 kg/m²s | Memory |
  |---|---|---|---|---|---|---|
  | 1 | 190,400 | 3,000 | 0.1 h | 0.1 h | 0.1 h | 0.9 GB |
  | 1.4 | 537,600 | 4,500 | 0.4 h | 0.4 h | 0.4 h | 2.4 GB |
  | 2 | 1,523,200 | 7,000 | 1.75 h | 1.75 h | 1.75 h | 6.9 GB |

  Together about 6.7 h on one machine with 4 cores, or 1.75 h on nine. Only size 1 at the highest flow was timed. The rest assumes the same time and memory per cell, and the two lower flows were not timed. Larger meshes are often slower per cell,
  so size 2 could take half as long again.
- **Each of the nine can run alone:** `uv run python validation/level3_square_pins.py --run --flow 420 --size 1.4`. Each writes its own file in `validation/square_pins/`, so nine machines do not overwrite each other. Tested with 20 iterations at
  183 kg/m²s and size 1, saved outside the repository and thrown away. None of the nine was started.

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
- 2027-01-02: **Riccardo gave the go-ahead for the nine solves and for one line in the rule.** An order above 2.1 no longer means "no answer": the band is then worked out at order 2, which is wider. The 3% and the 15% stay, and a value that swings still gives no answer. No 3D solve had been made.
  Three cloud sessions, one for each flow. The cap of 030 does not matter here, because every corner of these cells is square.
- 2027-01-02: **Riccardo stops new pin runs once 022 and 020 have their verdicts.** This is one of the two. A miss is reported as a miss, and is not followed by more solves.
- 2027-01-02, 03:30: **Two of three flows are in on sizes 1 and 1.4, and the model is heading for a miss. Unfinished: size 2 and all of 264 kg/m²s are still running, so this is no verdict.** All four settled (`validation/square_pins/`).

  | Flow | Size 1 | Size 1.4 | Measured | Error |
  |---|---|---|---|---|
  | 420 kg/m²s | 5.636 K | 5.667 K | 8.38 K | -32% |
  | 183 kg/m²s | 2.964 K | 2.965 K | 8.14 K | -64% |

  The mesh moves this by 0.6% and less, so size 2 will not close it. The hand estimate of the plan, 4 to 5 K at 420, was on the right side.
- 2027-01-02, 03:30: **Likely reason: heat runs along the copper toward the cold inlet.** The 3D solve takes one pin and even heat. In the test the pins stand on a deep copper block. If copper carries heat upstream, more of it enters near the inlet,
  the water is warmer in the middle than we assume, and the pins read too warm against it. The effect is the same as the heater block in 027. `validation/square_pins_block.py` solves the block in 2D, with the film of the 3D solve on top and nothing fitted:

  | Flow | Even heat | Two slots, as drawn | Three slots, as written | Uncertainty of the point |
  |---|---|---|---|---|
  | 420 kg/m²s | -32% | -10 to -7% | -14 to -11% | 10% |
  | 264 kg/m²s, film between the other two, **written before its 3D solve is in** | -50% | -16 to -12% | -23 to -16% | 10% |
  | 183 kg/m²s | -64% | -21 to -15% | -28 to -20% | 11% |

  - **A second reading agrees.** From the first sensor to the mean of the three the plate warms less than even heat allows: 0.90, 0.86 and 0.80 of it at 420, 264 and 183. The block gives 0.81 to 0.86, 0.79 to 0.85 and 0.76 to 0.82.
  - **What it rests on.** The thesis says three narrow slots were cut from below "up through most of the heat sinks height" and gives no depth. Its figure 2.9 shows two, with 2 to 3 mm of copper above. That was read off a drawing that may not be to scale.
    The place of the third slot is a guess. With 5 mm of copper above two slots the miss would be 3 and 6%. Halving the cells changes the foot of the pins by less than 0.05 K.
  - **What it does not explain.** 7 to 28% is left, more at low flow, always on the cool side. Heat lost to the room is not in it, and neither are the bare ends of the plate.
  - **What it is worth.** It was worked out after the miss was seen, so it explains and does not count as a pass. The rule and its verdict stay with even heat. It corrects the note of 2027-01-01 that little heat runs along the plate, which is what the thesis aims for with the slots.
- 2027-01-02, 04:30: **264 kg/m²s reads 4.156 and 4.165 K on sizes 1 and 1.4, against 8.29 K measured (-50%), unfinished.** Both settled, says the log of the cloud session. Pushed and saved here at 04:40, and the checks are met. The note of 03:30 expected 4.15 K from the other two flows, and with that film the block leaves -12 to -23%.
  The two solves were already done on the cloud machine when that note was written, and nobody here had looked at them. So all three flows are outside the 15%, and size 2 decides whether the rule can call it a miss. It is slower than planned: 420 should end at about 05:40.
- 2027-01-02, 06:10: **264 kg/m²s is complete: 50% too cool, and "no answer" by the letter of the rule.** All three sizes settled, size 2 took 4 hours.

  | Size | Pins above water | Pressure gradient |
  |---|---|---|
  | 1 | 4.156 K | 142,943 Pa/m |
  | 1.4 | 4.165 K | 143,082 Pa/m |
  | 2 | 4.169 K | 143,359 Pa/m |
  | Measured | 8.29 K (uncertain by 10.3%) | not read off |

  - The temperature is clean: the steps are 0.21% and 0.09%, and the band at order 2 is 0.12%, with a limit of 3%.
  - **The pressure gradient spoils it.** Its steps are 0.10% and 0.19%, so the second is larger than the first and there is no order and no band. The rule asks for both. The slice showed why this can happen: too few cells in the slot and too few at the corners pull the pressure in opposite directions.
  - **What that means in plain words:** the rule gives no answer, and the temperature is not in doubt. It moves by 0.3% over all three meshes and would have to double. The rule is not changed.
- 2027-01-02, 06:45: **183 kg/m²s is complete: 64% too cool, and again "no answer" by the letter.** 2.964, 2.965 and 2.965 K on the three sizes, against 8.14 K measured (uncertain by 11.2%). All settled. The temperature has a band of 0.01%. The pressure gradient reads 81,610, 81,817 and 82,003 Pa/m,
  steps of 0.25% and 0.23%, order 0.3 with a lower limit of 0.5, so it has no band, as at 264. 420 kg/m²s is the last one, due at about 07:20.
- 2027-01-02, 07:20: **Verdict: a miss.** 420 kg/m²s is the last flow and the only one where every check is met. Nine solves, all settled.

  | Flow | Model, size 2 | Measured | Error | Uncertainty | Temperature over the three sizes | Pressure gradient | By the rule |
  |---|---|---|---|---|---|---|---|
  | 420 kg/m²s | 5.68 K | 8.38 K | -32% | 9.5% | order 3.1, band 0.24% | order 4.7, band 0.18% | **miss** |
  | 264 kg/m²s | 4.17 K | 8.29 K | -50% | 10.3% | order 2.4, band 0.12% | no order | no answer |
  | 183 kg/m²s | 2.97 K | 8.14 K | -64% | 11.2% | order 2.9, band 0.01% | order 0.3 | no answer |

  - The three are not a match, whatever the other two flows are called. The temperature moves by less than 0.8% over the meshes, so the mesh is not the reason.
  - **What the miss says.** The model keeps the heat even and the test does not. With the copper block of the test the calculation of 03:30 leaves -14 to -7%, -22 to -12% and -28 to -15%. So most of the gap is probably heat along the copper, and 7 to 28% is unexplained.
    That was worked out after the miss was seen, and the depth of the slots is read off a drawing.
  - **What it does not say.** It does not show that the cooling of the pins themselves is right or wrong. The test cannot tell the two apart without the true shape of the block.
  - By the decision of 2 January no more solves follow.
