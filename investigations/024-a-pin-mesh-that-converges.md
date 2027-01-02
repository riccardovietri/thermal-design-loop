---
title: Which mesh gives the pins an answer that stops moving?
question: Each time the slim-pin mesh is refined, the resistance rises by the same 2.5%. Where does that come from, and which mesh ends it?
could_change: Every 3D pin number in this project, and whether 021, 022 and 023 can tell their causes apart
status: answered
answered: 2027-01-02
answer: Size 1 is fine enough. By the letter the rule is missed. Over sizes 1, 1.4 and 2 the steady resistance moves by 0.06% or less in the last step at both flows, but its order lies above the range the rule allows, and a whole pin does not settle in steady flow because its wake swings
decision: Size 1 of this mesh is the one used for the slim pins. No more meshes, because no new pin runs start
rule_set: 2026-12-31
rule: >-
  The measurement is not looked at in this one. Step 1, slim pins at 3.85 L/min, laminar and steady, starting from the full mesh. Refine only the layers along the pin height by 2, then only the plan by 2. The mesh with
  both refined is already solved (003). The direction that moves the plate resistance by more than half of the 0.183 K/kW between those two meshes is the one to fix. If neither does, both are. Step 2, a new mesh with first
  cells at the pins, floor and lid within a factor of 2 and y+ below 1 at every wall, on three sizes a factor 1.4 apart, at 0.96 and 3.85 L/min. It is good enough when the observed order is between 0.5 and 2.1 for
  resistance and pressure drop, the error band is below 3%, and half a pin and a whole pin agree within that band. If the order stays below 0.5 with the walls resolved, the steady flow itself is in doubt, and
  the same three meshes are solved in time.
plan:
  decides: Whether any 3D pin result can be quoted with an error, and which mesh 021 to 023 use
  hand: The straight fins converge at order 1.8 to 2.0 with the same solver and schemes, so the pins should reach at least 1. The 2.5% step is larger than the 0.5 to 1.6% effects in 023
  flow: Reynolds number 211 and 750. Steady laminar on purpose, to test the mesh and nothing else. The flow between the pins settles to 0.02% on the half-size mesh (021)
  mesh: Today the first cell is 16 µm at the pins and 76 µm at the floor on the full mesh, y+ about 0.8 and 4. The new one starts below 20 µm at every wall on the coarsest size
  known: Laminar duct flow and the straight fins are reproduced. Not yet done is a case with published numbers for a turbulent channel, needed before SST results count, and pins without an interface (020)
runs:
  - cmd: uv run python validation/level3_pin_aligned.py --run laminar sst --size 1 1.4 2
    branch: feat/pin-mesh-sst
    cores: 4
    hours: 7
    restarts: true
elsewhere:
  - {job: "Steady, size 1.4 at 0.96 L/min, and the whole pin at size 1 at 3.85 L/min, each with and without SST", where: Antigravity cloud, branch: results/aligned-steady-small, state: in}
  - {job: "Steady, size 2, 3.847 L/min, no turbulence model. About 5.5 h", where: Claude cloud, branch: results/aligned-steady-size2-high-laminar, state: stopped,
     cmd: uv run python validation/level3_pin_aligned.py --run laminar --size 2 --flow 3.847, results: [validation/level3_pin_aligned.json], inputs: [], hours: 5.5, docker: true}
  - {job: "Steady, size 2, 3.847 L/min, k-omega SST. About 4 h", where: Claude cloud, branch: results/aligned-steady-size2-high-sst, state: in,
     cmd: uv run python validation/level3_pin_aligned.py --run sst --size 2 --flow 3.847, results: [validation/level3_pin_aligned.json], inputs: [], hours: 4, docker: true}
  - {job: "Steady, size 2, 0.962 L/min, no turbulence model. About 5.5 h", where: Claude cloud, branch: results/aligned-steady-size2-low-laminar, state: in,
     cmd: uv run python validation/level3_pin_aligned.py --run laminar --size 2 --flow 0.962, results: [validation/level3_pin_aligned.json], inputs: [], hours: 5.5, docker: true}
  - {job: "Steady, size 2, 0.962 L/min, k-omega SST. About 4 h", where: Claude cloud, branch: results/aligned-steady-size2-low-sst, state: in,
     cmd: uv run python validation/level3_pin_aligned.py --run sst --size 2 --flow 0.962, results: [validation/level3_pin_aligned.json], inputs: [], hours: 4, docker: true}
---

| Step | Solves | Time on 4 cores |
|---|---|---|
| 1 | Height only, 0.38 million cells. Plan only, 0.79 million | 1 h |
| 2 | Three sizes, about 0.3, 0.8 and 2.2 million cells, two flows | 7 h |
| 3 | k-omega SST in a plain channel against published direct simulation, then 021 to 023 on the new mesh | after step 2 |

Times are scaled from the finer solve of 003, 1.58 million cells and 6,500 iterations in 1.7 hours. Step 2 is a guess until its coarsest mesh has run.

First suspect: the layers along the height. The floor between the pins is where the heat enters the water, and its first cell is 5 times thicker than the one at the pins on every mesh.
Other candidates are the sharp tips of the diamonds and a wake that grows longer as the mesh gets finer.

## Notes
- 2026-12-31: Step 1, height refined alone: 7.072 against 7.068 K/kW before. That is 2% of the step of 0.183. The first suspect was wrong.
- 2026-12-31: Riccardo gave the go-ahead for step 2 with k-omega SST beside the laminar solves, on the same meshes. The limits of the rule stay. For SST, k and omega are left out of the residual check, because
  they are noise where the turbulence dies out. The residual limit for velocity, pressure and temperature is 1e-6 there. Reported beside it: the largest y+, and the eddy viscosity over the water's own.
- 2026-12-31: The SST setup alone, in a plain channel (`validation/level3_channel_sst.py`): friction 0.5% low against direct simulation at Re 10000 and 1.8% at 2857, and it dies out at 170, where the flow is laminar. It
  still failed its rule, because the last refinement moved it by 1.4% and the limit is 1%. Two finer meshes follow. The limit stays.
- 2026-12-31: **The cause.** The old mesh fills the slots with cells in no order. On a thin slice of water between the pins, with an even heat flux, it reads the heat transfer 38% too high at size 0.5 and 13% too high
  at size 1, against finite elements that have stopped moving (6,355 W/m²K). So the cooling looked too good, and less so on each finer mesh. That is the step of 2.5%. With rows that follow the walls of the slots and
  fewer cells, the same solver and schemes are within 1% at size 1. The solve with only the plan refined was stopped after a fifth, because it could only confirm this.
- 2026-12-31: Written before the first 3D solve on the new mesh. Estimate: the plate comes out worse than on the old meshes, 7.4 to 7.6 K/kW without the interface at 3.85 L/min, or 13 to 16% above the measurement
  with it. The old fine mesh gave 7.25. If so, a better mesh moves laminar flow away from the measurement, and something in the flow or the test is missing from the model.
  SST: the slots run at a Reynolds number near 170 on half their gap, far below where a channel is turbulent, so it should switch itself off again. One solve starts from strong turbulence to see whether it stays on.
- 2026-12-31: A review by Codex found an error in the equations, the same on every mesh. The solver works with the temperature minus its steady rise along the flow. On walls that lean into the flow, the copper
  carries 4.6 kW/m² along that rise at 3.85 L/min, a fifth of the mean heat flux at the wall. The copper and water sides did not account for it. It cancels over a pin, so the heat balance could not show it. Straight fins are not
  affected. It is now a switch (`wall_term`), on for the new solves and off for everything saved before. The new mesh is solved with and without it to see what it changes. Expected: below 1%.
- 2026-12-31: First solves on the aligned mesh, size 1, 3.85 L/min, 186,000 cells. Laminar 7.319 K/kW, without the wall term 7.330, so that error was worth 0.15%. SST 7.318: it switches itself off, with an eddy viscosity of
  0.00007 times the water's. The largest y+ is 1.20, at one spot on the pins, and the limit is 1. So the first cell at the pins goes from 10 to 8 µm on all three sizes before the finer ones are solved. The limit stays.
- 2026-12-31: The plain channel now passes its rule. The finest mesh needed 24,000 iterations to settle: friction 1.2% high at 10000, last step 0.8%, laminar at 170 to 0.04%.
- 2026-12-31: Size 1 again with 8 µm first cells, laminar, 3.85 L/min: 7.318 K/kW against 7.319 before, so the thinner cells do not move the answer. With the interface that is 8.52 against 7.60 measured (+12.1%). The other two
  sizes follow, so there is no error band yet.
- 2026-12-31: `checkMesh` passes in the water. In the copper it fails one check: 32 cells out of 48,576 are up to 1,900 times longer than they are thin. Skewness and angles are fine there, and the heat balance closes to 1e-6. By
  the rule of docs/CFD.md that is a miss, so it stays open until the finer sizes show whether the answer still moves.
- 2026-12-31: **A review by Antigravity tried to break the wall term and could not.** On a stack of water and copper with an exact answer, sign, size and units are right, and the error shrinks with the cell size, from 17% to 3% to
  0.8%. On the pins that error is below 0.06% of the resistance.
- 2026-12-31: The same review found four gaps in the checks, before any second size was solved. Fixed: the two mesh steps are not equal, so the order now uses the real numbers of cells. A last stage that crashes no longer
  counts as settled. The aspect ratio of a failed mesh check is saved. The printout says when SST switched itself off. The limits did not move.
- 2026-12-31: Still open from it: cells are whole numbers, so the directions are not refined by quite the same factor (11, 15 and 22 along the flow, 4, 6 and 8 in the base). If one direction dominates the error, the band could be
  too narrow by a factor of up to 3. So the band is quoted together with that factor. The heat transfer of a turbulent solve is a question of its own (025).
- 2026-12-31: The laminar solve of size 1 misses the residual limit by a hair, 1.1e-8 in pressure against 1e-8. The first stage had settled long before its end, and the last one was too short. So iterations move from the first
  stage to the last on all three sizes, 2,000 and 2,000 on size 1, and size 1 is solved again. The limit stays.
- 2026-12-31: The thin slice is now saved (`validation/level3_pin_slice.json`). Old mesh at sizes 0.5, 1, 1.4 and 2: heat transfer 38, 13, 8 and 4% above the finite elements. New mesh: 3% above, then 0.8, 1.0 and 1.1% below.
  The new one has stopped moving, by 0.1% in the last step, and the two methods end about 1% apart. That last 1% is not explained. In the plate it would be worth well under 1% and makes the pins read a little too warm.
- 2026-12-31: Size 1 laminar with the longer last stage: 7.318 K/kW again, with a residual of 4e-10. Settling, flatness and heat balance now all pass. The long thin cells in the copper remain.
- 2026-12-31: **k-omega SST on size 1 with y+ below 1 at every wall** (0.99 at the pins, 0.78 at the lid): 7.318 K/kW, the same as laminar to 0.005%. The eddy viscosity is 0.00004 times the water's. Started from strong
  turbulence instead of weak, it ends at the same answer. So this model finds no turbulence between these pins, from either side. It is a model known to switch itself off at low Reynolds numbers, so this is not proof about the real flow.
- 2026-12-31: The first solves with 10 µm cells are kept in `validation/level3_pin_aligned_wall10.json`. The height-only solve of step 1 (7.072) and the 4% eddy viscosity in 019 and 023 were read from local runs that were not saved.
- 2026-12-31: Small faults in the scripts, to be fixed when no solve is using them: the base is always meshed 2 mm thick whatever the plate says, which is right for every plate so far, and a crashed solver does not stop
  the case script. The mesh study of this page now catches the second one.
- 2026-12-31: Size 1.4, laminar, 3.85 L/min, 587,520 cells: 7.313 K/kW against 7.318 at size 1, a change of 0.06%. Pressure drop 0.6% lower. The old mesh moved by 2.5% at each step. With the interface it is 8.51 against 7.60 measured
  (+12.0%), so the miss at the highest flow does not come from the mesh. Size 2 still has to confirm it before there is an error band.
- 2026-12-31: Size 1.4 with SST: 7.313 K/kW, the same as without a model. Largest y+ 0.77, eddy viscosity 0.00002 times the water's, so it switches itself off again. The low flow on size 1 is next, and the pin solved in time (022) after it.
- 2026-12-31: Size 1, laminar, 0.962 L/min: 13.80 K/kW, or 15.00 with the interface against 16.06 measured (-6.6%). The old full mesh gave -7.0%, so at low flow the mesh hardly mattered.
- 2026-12-31: Size 1 with SST, 0.962 L/min: 13.80 K/kW, the same as without a model.
- 2027-01-01: **The four solves of size 2 move from the Mac to the cloud,** one machine each, so that they run side by side: both flows, each with and without SST. Same script, same settings, same limits. They were next in the Mac's queue, where
  they would have taken about 10 hours one after the other. In the cloud each takes about 1.8 times as long, judged from size 1.4 in 022. They complete the three sizes of the rule, so the error band follows from them.
- 2027-01-01, 20:05: **Four solves from Antigravity are in and merged.** Same settings as here, and only new rows were added.
  - Low flow, size 1.4: 13.784 K/kW, with and without SST, against 13.803 at size 1. That is 0.14% lower. All solver checks are met. With the interface 14.98 against 16.06 measured (-6.7%).
    SST switches itself off.
  - **A whole pin at 3.85 L/min does not settle in steady flow,** with or without SST: 6.87 and 6.82 K/kW at the end, still moving by 2.5 and 2.2% over the last tenth, residuals near 5e-4, heat balance off by 1.9 and 1.5%. These are snapshots and not results.
    Half a pin on the same mesh settles at 7.318. So the mirror plane in the middle of the pin is what holds the steady flow still, and the solve in time (022) shows the swing it suppresses.
  - For the rule this means that half a pin and a whole pin cannot be compared in steady flow at the highest flow. That part is missed there and stays missed. Size 2 still gives the error band of the steady half pin.
- 2027-01-02: **The last 1% of the thin slice probably comes from a solver setting** (found in the cloud job of 013). The correction for cells that lean is capped in the water (`limited corrected 0.5`). On size 1 at 3.847 L/min the heat transfer goes from 0.8% below the finite
  elements to 0.4% above without the cap. On the wide pins, which lean twice as much, the cap costs 9% and does not shrink with the cells. So three sizes can agree with each other and still share this error. Not tried in 3D, and no running solve was changed.
- 2027-01-02, 01:20: **Size 2 at the lowest flow is in (cloud, no turbulence model, 5.5 h): 13.776 K/kW, or 14.98 with the interface against 16.06 measured (-6.8%).** All solver checks are met: residual 4.1e-9, flat to 1e-6, heat balance within 1e-6.
  Over sizes 1, 1.4 and 2 the resistance goes 13.803, 13.784, 13.776, so the last step is 0.06%. The pressure drop goes up by 0.09% and down by 0.06%.
  **By the letter the rule is missed here:** the order of the resistance is 2.5 with a limit of 2.1, and the pressure drop swings, so it has no order. The limits stay. Worked out at order 2, the error band of the resistance would be 0.07%, far below the 3% of the rule.
  In plain words, the mesh is not why this flow reads 7% too cool. Whether a change this small needs an exception, as in 020, is for Riccardo, and nothing waits for it. The three other solves of size 2 are still going.
- 2027-01-02, 02:10: **Size 2 at the highest flow with SST is in: 7.312 K/kW, or 8.51 with the interface (+12.0%).** All solver checks are met, largest y+ 0.59, and SST switches itself off again. Over the three sizes the resistance goes 7.318, 7.313, 7.312, a last step of 0.02%, at order 2.8 with a limit of 2.1.
  The pressure drop meets the rule: last step 0.31%, order 2.09, error band 0.4%. So the same as at the lowest flow: by the letter the order of the resistance is missed, and its error band at order 2 would be 0.03%. The steady answer at the highest flow does not depend on the mesh any more, and it is 12% too warm because it holds the wake still (022).
- 2027-01-02, 02:40: **Size 2 at the lowest flow with SST is in, and it is the same as without a model:** 13.776 K/kW. SST switches itself off. One of the four is left, the highest flow without a model, and with SST that one already reads 7.312.
- 2027-01-02, 09:20: **The last steady solve, size 2 at the highest flow without a model, stopped halfway and gave no result.** Its cloud machine restarted on 1 January at 23:04, at step 4,045 of 8,000. Docker was off afterwards and the runner did not start it again, so the job ended. The session reported it at 23:07.
  It was seen here only ten hours later, because the watch looks for pushed branches and a job that dies pushes nothing. The runner now starts Docker again before it goes on (`investigations/job.py`, with a test).
- It is not repeated. With k-omega SST the same solve is in (7.312 K/kW), and on sizes 1 and 1.4 the two differ by less than 0.01%, because SST switches itself off. It would cost 5.5 hours and no new pin runs start (decision of 2 January).
- 2027-01-02: **Closed with the stop of new pin runs.** The rule is missed by the letter and stays as it was. The mesh is not the reason for any miss of the slim pins larger than a few tenths of a percent in steady flow. In time the spread between sizes 0.7 and 1 is 1.5% (022).
