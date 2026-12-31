---
title: Which mesh gives the pins an answer that stops moving?
question: Each time the slim-pin mesh is refined, the resistance rises by the same 2.5%. Where does that come from, and which mesh ends it?
could_change: Every 3D pin number in this project, and whether 021, 022 and 023 can tell their causes apart
status: waiting
needs: Riccardo's go-ahead for step 1, about 1 hour on 4 cores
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
- 2026-12-31: The SST setup alone, in a plain channel (`validation/level3_channel_sst.py`): friction within 0.5% of direct simulation at Re 10000 and 1.8% at 2857, and it dies out at 170, where the flow is laminar. It
  still failed its rule, because the last refinement moved it by 1.4% and the limit is 1%. Two finer meshes follow. The limit stays.
