# CFD practice

What has to be true before a 3D run is queued, and what has to be reported after it. Written on 2026-12-31, after the slim pins showed what was missing.

`uv run python -m level3.card` prints these checks for the saved studies. `--before` prints the ones that need no solve. Each line reads pass, fail or unknown. Unknown is not a pass.

## Why this page exists
- **No turbulence model was planned for the pins.** They ran laminar at Reynolds numbers from 211 to 2,300, and the paper we compare with uses k-omega SST throughout. Riccardo raised it, not the checks.
- **The mesh check was too weak.** It asked for less than 3% between the two finest meshes. The slim pins passed it, while each refinement moved the answer by the same 2.5%. Changes that do not shrink mean that nobody knows where the answer ends.
- **The straight fins had the better check all along** (observed order, in `level3/straight.py`). It was never carried over to the pins.
- **2D was used where it does not hold.** A cross-section of a long straight channel is a sound 2D problem, and 3D agrees with it within 0.3%. A plan view of short pins is not. It leaves out the floor and the lid, and it missed measured plates by up to 40%. It may rank ideas. It may not give a number for a pin plate.

## Before a run
A run cannot be queued until its investigation has a `plan` with these five answers. `investigations/board.py` checks that they are there.

| Key | Question |
|---|---|
| `decides` | Which decision changes with the answer? If none does, do not run it |
| `hand` | What does a hand calculation expect, and is the effect larger than the mesh error and the measurement uncertainty? |
| `flow` | Reynolds number, distance the flow needs to settle, steady or moving, and the model with its reason |
| `mesh` | The three meshes, first cell at every wall, y+ expected there, cells across the narrowest gap |
| `known` | Which case with a published answer has this setup already reproduced? |

**Flow model for pins.** Below a Reynolds number of 200, steady laminar is enough. Above it, the same mesh is solved three ways: steady laminar, k-omega SST down to the wall, and in time so that a wake can move.
200 is our own limit, on the safe side. No source gives one number for all pins. Inlet turbulence of 1, 5 and 10% is tried wherever there is an inlet.

**Mesh.**
- Three meshes, refined by the same factor in every direction, at least 1.3.
- At least 10 cells across a slot on the coarsest one.
- **Cells in rows that follow the walls, in the water and in the copper.** Filling a narrow slot with cells in no order read the heat transfer 13 to 38% too high, and it still looked like a mesh that was slowly settling (024).
- **A thin slice first.** Solve a thin slice of water with an even heat flux on the new mesh and compare it with a second method. It takes minutes and it found what three full 3D meshes had hidden.
- With a turbulence model, y+ below 1 at every wall and not only on average. The first cells at pins, floor and lid stay within a factor of 2 of each other.
- **Repeating cells with copper walls that lean into the flow** need the heat that the copper carries along the flow (`wall_term` in `level3/pins.py`). The heat balance cannot show that it is missing.
- `checkMesh` passes. It says that the cells are well shaped. It does not say that there are enough of them.
- **Heat needs its own check.** A setup that gets friction right in a turbulent channel can still be off in heat transfer. In water it also needs thinner cells than friction does (025).

**Pilot.** The coarsest mesh runs first. If it does not settle, find out where the flow still moves before anything longer starts.

## After a run
| Check | Pass |
|---|---|
| Settled | Residuals below the limit in the rule, answer flat to 0.1% over the last tenth |
| Balance | Heat in equals heat out within 1% |
| Mesh | Observed order between 0.5 and 2.1 for resistance and for pressure drop. Then the error band (GCI, factor 1.25) is reported. Below 0.5 there is no band and no verdict |
| y+ | Largest value at every wall, beside the average |
| Turbulence model at work | Mean eddy viscosity between the pins over that of the water. Below 0.1 the model switched itself off, so "it changes nothing" is no result |
| Against a measurement | The error beside its uncertainty: measurement, mesh and inputs, added in squares (ASME V&V 20). An error smaller than that cannot be blamed on the model, and it cannot be called agreement of the model either |

The pass rule still comes first and does not move. This table adds to it.

Still missing in the code: saving the eddy viscosity ratio and the `checkMesh` result with the older pin solves. The card shows them as unknown.

## What the card says today
| | Picked straight fins | Slim copper pins, highest flow |
|---|---|---|
| Resistance, change per refinement | -0.37%, then -0.11% | +2.54%, then +2.53% |
| Observed order | 1.8 | 0.0 |
| Error band | 0.06% | none |

On the old pin meshes the first cell at the floor is 5 times thicker than the one at the pins.
The card still shows the old pin mesh. The one that replaced it (`validation/level3_pin_aligned.py`) has first cells of 8 µm at the pins and 12 µm at the floor and lid. Over three sizes the steady resistance moves by 0.2% or less
([investigation 024](../investigations/024-a-pin-mesh-that-converges.md)). Solved over time, sizes 0.7 and 1 are 1.5% apart ([022](../investigations/022-wake-behind-the-slim-pins.md)).

## Where this comes from
- **NIST IR 8298** (Yeo, 2020), a summary of ASME V&V 20 and others: the code and the mesh first, the comparison with a measurement after. At least three meshes. https://nvlpubs.nist.gov/nistpubs/ir/2020/NIST.IR.8298.pdf
- **NASA Glenn**, grid convergence tutorial. Our test repeats its worked example. https://www.grc.nasa.gov/www/wind/valid/tutorial/spatconv.html
- **Weinmeister (2024)**, VVUQ2024-127747: which observed orders to accept, and adding meshes one at a time until the error is small enough for the decision. https://www.osti.gov/servlets/purl/2406787
- **EasyFoam and ExtFoamBench (2026)**, arXiv 2611.14525: agents that run CFD. Automatic checks scored pass, fail or unknown. Of their FoamBench cases 75% were numerically sound and 44% gave the right quantity. No automatic mesh study. https://arxiv.org/html/2611.14525
- **Shi and Zhang (2026)**, arXiv 2609.03718: "it ran", "it converged" and "it is physically right" have to be reported apart, because benchmarks mix them up. https://arxiv.org/pdf/2609.03718

What the last two suggest, and what this page does: let the machine do the checks that have a number, and let a person decide what to model.
