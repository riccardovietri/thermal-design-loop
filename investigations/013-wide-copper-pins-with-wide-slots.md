---
title: Do the wide copper pins with 1.0 mm slots agree in 3D?
question: This is the plate the 2D model misses by up to 39%. The full mesh is still too coarse for it. What does a mesh twice as fine say?
could_change: Whether 3D holds for the worst plate of the nine
status: blocked
needs: A new go-ahead. Put aside on 2 January, when Riccardo stopped new pin runs after the verdicts of 022 and 020
issue: 46
rule_set: 2026-12-30
rule: >-
  Within 10% of the measured resistance at the lowest and the highest flow, plate by plate. Residual below 1e-8, resistance and pressure drop
  flat to 0.1%, heat balance within 1%, half-size mesh within 3% at the highest flow. No verdict from a solve that does not settle.
runs:
  - cmd: uv run python validation/level3_wide_pins_transient.py --run --mesh 1 --co 1 --gap 1 --passes 40
    branch: feat/wide-pins-3d
    cores: 4
    hours: 2.5
    restarts: true
    done: 2026-12-30
  - cmd: uv run python validation/level3_wide_pins_transient.py --run --mesh 1 --co 1 --gap 1 --passes 80
    branch: feat/wide-pins-3d
    cores: 4
    hours: 2
    restarts: true
  - cmd: uv run python validation/level3_wide_pins_transient.py --run --mesh 1 --co 0.5 --gap 1 --passes 80
    branch: feat/wide-pins-3d
    cores: 4
    hours: 7
    restarts: true
  - cmd: uv run python validation/level3_wide_pins_transient.py --run --mesh 2 --co 1 --gap 1 --passes 40
    branch: feat/wide-pins-3d
    cores: 4
    hours: 36
    restarts: true
elsewhere:
  - {job: "A mesh with rows along the slots for the wide pins, checked on a thin slice, then a few steps in time for the hours. No full solve. About 2 h", where: Claude cloud, branch: results/wide-pins-rows, state: in,
     inputs: [level3/pins.py, validation/level3_wide_pins.py, validation/level3_wide_pins_transient.py, validation/level3_pin_aligned.py, validation/level3_diamond_pins_transient.py, validation/measured_plates_data.json]}
---

Same rule and scripts as 001. The full mesh now plays the half-size one.
The 36 hours are scaled from the full mesh: 1.77 million cells instead of 228,000, and steps half as long. That is five nights or more, so it runs last.

## Notes
- 2026-12-30: 1.0 mm slots, highest flow, half-size mesh, time-varying: 11.3 against 8.90. The wake dies out on that mesh, so it is too coarse. If the full mesh
  differs from it by more than 3%, a mesh twice as fine takes over as the production mesh (`--mesh 2`) and the limits stay.
- 2026-12-30: 1.0 mm slots, highest flow, full mesh, 40 passes: 9.52 against 8.90 (+7.0%). The resistance is steady to 0.04%, but the pressure drop still drifts by 0.36%, so it is not
  settled. The half-size mesh gave 11.31, which is 21.5% away without the interface, with a limit of 3%, so there can be no verdict from this pair. It needs the mesh twice as fine, and a timing run before that is queued.
- 2026-12-30: Neither of those two solves had settled, and the half-size one is an earlier run of 20 passes. The 19% shows that a finer mesh is needed. It does not measure the mesh error.
- 2027-01-01: **Riccardo gave the go-ahead for a mesh test before any long solve.** The 36 hours above are for the old mesh, which fills the slots with cells in no order. 024 found that this mesh type was the cause of the error on the slim pins,
  and rows along the slots fixed it with fewer cells. The same is tried here first.

## Cloud job
Goal: know which mesh the wide pins need and what a solve in time on it costs. No comparison with the measurement in this job.
1. Write a small script of its own, in the way of `validation/level3_pin_aligned.py` (`--slice`), for the copper plates with 1.0 and 0.5 mm slots. Use `"plan": {}` of `level3.pins`, which builds the rows. These pins are blunter than the slim ones, so the cells lean more,
   up to about 27 degrees. Look at skewness and angles before solving.
2. Write the plan of the meshes into this file and commit it before any solve. First cells so that y+ stays below 1 at the highest flow, three sizes, all directions by the same factor of about 1.4.
3. Thin slice of water with an even heat flux on the pin walls, **at the lowest measured flow,** where the flow is steady, old mesh and new, against the finite elements of `level2.planview` on at least three meshes. **A mesh is good enough if its coarsest size is within 2% in heat
   transfer and pressure gradient, with an order between 0.5 and 2.1 over the three sizes.** At the highest flow do the same only if both methods settle. If they do not, say so and do not quote those numbers.
4. If a mesh passes: one whole pin in time on its coarsest size at the highest flow, started with a first step of 0.1 us (029, which does not always hold, so a crash here says nothing about the mesh), 200 steps, for the time only. From it, hours and memory for 80 passes on each size, and for half the time step. The result is not an answer.
5. If nothing passes after six tries, stop, and say what the best one misses by.
6. Do not start a full solve. Do not change the cases of the other pin scripts. Write results and a dated note here. Tests, commit, push to `results/wide-pins-rows`.

## Mesh plan of the cloud job
Written on 2027-01-02 before any solve. Script: `validation/level3_wide_pins_aligned.py`.

| | Size 1 | Size 1.4 | Size 2 |
|---|---|---|---|
| First cell at the pins, µm | 5 | 3.6 | 2.5 |
| First cell at the floor and the lid, µm | 8 | 5.6 | 4.1 |
| Layers in the slots, in the base | 48, 4 | 67, 6 | 96, 8 |
| Cells in the slice, 1.0 mm slots | 4,760 | 9,408 | 19,040 |
| Cells in the slice, 0.5 mm slots | 3,472 | 7,040 | 13,888 |
| Cells of a whole pin, 1.0 mm slots | 571,584 | 1,597,824 | 4,572,672 |
| Cells of a whole pin, 0.5 mm slots | 434,304 | 1,245,088 | 3,474,432 |

- **Try 1:** each cell 1.2 times as thick as the one before, away from the pins and away from their corners, and 15 µm along the wall at the corners. Numbers of cells are whole, so the steps are 1.4 within a few percent.
- **y+ expected at the highest flow, size 1:** about 0.9 with 0.5 mm slots and 0.7 with 1.0 mm slots. The slim pins had 1.09 with 8 µm on a whole pin, and y+ grows with the speed to the power of 0.75. The water in the 0.5 mm slots is 1.4 times as
  fast. This is an estimate. The slice has no floor and no lid, so it cannot check them.
- **Shape, looked at before any solve:** all cells of the water are four-sided, 27 degrees off square at most, with a skewness of at most 1.25. `checkMesh` passes on the slices and on a whole pin of size 1, in the water and in the copper.
- **Finite elements:** 4, 6, 9 and 13 cells across a slot. The finest is the reference.
- **What counts as settled:** residual below 1e-8 and flat to 0.1% over the last tenth, the limits that are used everywhere else.
- **Try 1 misses, and the cells are not the cause.** With 1.0 mm slots at 0.962 L/min the heat transfer is 9.1% above the finite elements on size 1 and 9.1% on size 1.4, so refining does not help. The suspect is a solver setting that every pin
  solve has used. Diffusion between cells that lean needs a correction, and it was capped (`limited corrected 0.5`). Beside a leaning wall the temperature changes much faster across the row than along it, so the cap is reached on every size.
- **Two single tests, size 1, same cells, without the cap:** 0.3% above the finite elements in heat transfer and 1.7% in pressure gradient. On the slim pins at 3.847 L/min the heat transfer goes from 0.8% below to 0.4% above.
- **Try 2, written before its three sizes are solved on both plates:** the cells of try 1, with the full correction in the water (`corrected`). Nothing else changes, and the limits stay. The other pin scripts keep the cap.
- **Tries 1 and 2 on both plates, lowest flow.** Off from the finite elements on sizes 1, 1.4 and 2:

  | | Heat transfer | Order | Pressure gradient | Order |
  |---|---|---|---|---|
  | 1.0 mm slots, try 1 (capped) | +9.1, +9.1, +9.3% | 0.0 | +2.0, +0.8, +0.8% | none, it swings |
  | 1.0 mm slots, try 2 (full) | +0.3, +0.1, +0.2% | none, it swings | +1.7, +1.0, +0.5% | 1.7 |
  | 0.5 mm slots, try 1 (capped) | -1.3, -1.9, -2.1% | 3.3 | +4.5, +3.9, +3.3% | 0.2 |
  | 0.5 mm slots, try 2 (full) | +1.1, +0.4, +0.2% | 3.0 | +2.3, +1.3, +0.7% | 1.5 |

  Try 2 misses by a little: 2.3% in pressure gradient with 0.5 mm slots, where the limit is 2%, and an order of the heat transfer that is out of range on both plates. The limits stay.
- **Tries 3 and 4, written before they are solved.** Both keep the full correction and refine one direction, to see which one carries the error. Try 3: cells across the slot grow by 1.12 instead of 1.2. Try 4: cells along the wall grow by 1.1 instead of 1.2.
  Three sizes and both plates each. What they show decides tries 5 and 6, which are the last ones.
- **Tries 3 and 4, lowest flow, neither passes.** Off from the finite elements on sizes 1, 1.4 and 2:

  | | Heat transfer | Order | Pressure gradient | Order |
  |---|---|---|---|---|
  | 1.0 mm slots, try 3 (across) | +0.36, +0.32, +0.31% | 7.0 | +1.5, +0.9, +0.5% | 1.6 |
  | 1.0 mm slots, try 4 (along) | +0.14, +0.08, +0.15% | none, it swings | +1.4, +0.8, +0.5% | 1.5 |
  | 0.5 mm slots, try 3 (across) | +0.81, +0.41, +0.25% | 2.7 | +2.4, +1.4, +0.8% | 1.8 |
  | 0.5 mm slots, try 4 (along) | +0.90, +0.37, +0.18% | 3.2 | +1.7, +1.0, +0.6% | 1.3 |

  More cells along the wall bring the coarsest size within 2% on both plates. What is still missed is the order of the heat transfer.
- **Try 5, written before it is solved: both refinements together.** If the two effects simply add up, the 0.5 mm slots end at about +0.6, +0.35 and +0.2% in heat transfer with an order near 2, and would pass. The 1.0 mm slots would end at about +0.24, +0.29 and
  +0.30%. That changes by less than 0.1% in all, so its order says little, and it may well miss.
- **Try 5, 0.5 mm slots, does not pass:** heat transfer +0.63, +0.35 and +0.22% with an order of 2.6, pressure gradient +1.8, +1.1 and +0.6% with an order of 1.6. With 1.0 mm slots, size 2 ended at a residual of 1.2e-8 against a limit of 1e-8, so it gets 9,000
  iterations instead of 6,000. The limit stays.
- **A fault in the three sizes of tries 1 to 5:** numbers of cells are whole, so the directions were not refined by the same factor, which step 2 asks for. With 0.5 mm slots the cells along the wall go 11, 15, 22 in one part and 18, 25, 36 in the other. Those are
  factors from 1.36 to 1.47, and the order is sensitive to that.
- **Try 6, the last one, written before it is solved.** The cells of try 5, with 13 µm at the corners and a growth of 1.095 along the wall, so that every line has an even number of cells on size 1. The sizes are 1, 1.5 and 2, so every direction is refined by exactly 1.5 and
  then 1.33, 1.41 on average. In height that is 48, 72 and 96 layers in the slots and 4, 6 and 8 in the base. Expected: about the same errors as try 5 and a cleaner order. If it misses, the job stops here by step 5.
- 2027-01-02: **Result of the cloud job: no mesh passes, so there was no timing run.** Six tries, both plates, lowest flow. What is missed is the order of the heat transfer and nothing else on the best one. Try 6, off from the finite elements:

  | | Size 1 | Size 1.5 | Size 2 | Order |
  |---|---|---|---|---|
  | 1.0 mm slots, heat transfer | +0.22% | +0.26% | +0.28% | 0.32, the limit is 0.5 to 2.1 |
  | 1.0 mm slots, pressure gradient | +0.99% | +0.52% | +0.33% | 1.50 |
  | 0.5 mm slots, heat transfer | +0.53% | +0.25% | +0.18% | 2.77, the limit is 0.5 to 2.1 |
  | 0.5 mm slots, pressure gradient | +1.46% | +0.77% | +0.48% | 1.53 |

  All six solves settled. The coarsest size meets its 2% limit on both plates. Try 5 with 1.0 mm slots, with the longer solve: +0.29, +0.30 and +0.31%, order 2.2, pressure order 1.4. It misses as well.
- **The old mesh** is 12% too high in heat transfer on size 1 with 1.0 mm slots and 10% with 0.5 mm slots, and still 3 and 2% on size 2.
- **How to read the missed order.** Over the three sizes the heat transfer changes by 0.06% with 1.0 mm slots and by 0.35% with 0.5 mm slots. The finite elements themselves still moved by 0.26 and 0.04% in their last step. An order from changes that small
  says little. The rule has no exception for that, so this is a miss, and whether it is good enough anyway is for Riccardo to decide.
- **The main finding is the capped diffusion correction** (`limited corrected 0.5` in `level3/pins.py`). It costs 9% in heat transfer on the 1.0 mm slots at every size, and lifting it in the water brings that to 0.3% on the same cells. Every pin solve saved so far has the cap in the water.
  With the slim pins, which lean 14 degrees, lifting it moves the slice at 3.847 L/min from 0.8% below the finite elements to 0.4% above on size 1, and the pressure gradient from 1.6 to 1.1% above. It has not been tried in a 3D solve.
- **Highest flow: no comparison.** The finite elements give no steady answer there. Between 6 and 9 cells across a slot the heat transfer still changes by 12% on both plates, and the heat balance is off by up to 13%. So nothing is quoted, and the slices were not solved.
- **Not known yet:** hours and memory for 80 passes, and y+ at the floor, lid and pins. They need the timing run of step 4. A whole pin of try 6 on size 1 has 1,151,488 cells with 1.0 mm slots and 765,440 with 0.5 mm slots. Try 2 has 571,584 and 434,304, and with 1.0 mm slots
  its size 1 is also within 2% (+0.3% and +1.7%).
- 2027-01-02: **Riccardo stops new pin runs once 022 and 020 have their verdicts.** So this question is put aside. The six meshes and the finding about the cap stay on record, and no whole wide pin is solved on them.
