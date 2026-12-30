# Thermal design loop

**Choosing the fins of a liquid cold plate for a 1 kW chip, starting with simple models and adding detail only where the answer needs it.
The pick is thin, tall, straight copper fins. The size of the heat source and the interface material move the result more than the choice
among good fins.**

![Best fins at each pressure limit](examples/output/plate_1kw/front.png)

**[Read the case study](https://riccardovietri.github.io/thermal-design-loop/)**

*The best straight fins at every pressure limit from 1 to 20 kPa: side to side (blue), and the same fins with split flow (orange). Circles:
the pick. Squares: the pick of the first study. Dotted line: the 5 kPa allotted to the fins. 1 kW, 25% propylene glycol at 40 °C, 1.5 L/min.*

| Plate | Gap / fin / height (mm) | Fins only (kPa) | 50 × 50 mm heater: centre / hottest | 35.3 × 35.3 mm heater: centre / hottest |
|---|---|---:|---:|---:|
| First study's fins, side to side | 0.39 / 0.39 / 3.75 | 1.60 | 21.2 / 25.2 | 38.0 / 39.6 |
| **The pick, side to side** | 0.21 / 0.20 / 4.00 | 4.82 | **15.4 / 19.7** | **27.6 / 30.8** |
| The same fins, split flow (model not trusted yet) | 0.21 / 0.20 / 4.00 | 1.21 | 11.9 / 19.1 | 23.6 / 28.9 |

*Resistance from the heated face to the coolant inlet, in mK/W (the same as °C per kW), interface material included.*

**Limits**
- These are model results. The pick has not been built or measured. [Nine published plates](#against-measured-plates) show how far the models can be trusted.
- Ports, manifolds and uneven flow between channels are not modelled, so no pressure drop is given for a whole plate.
- The 35.3 mm column is indicative. How heat spreads from a source smaller than the fins has not been confirmed by a measurement.

Full results: [summary](examples/output/plate_1kw/summary.md). Every input, its source and the strongest objection to it:
[assumptions N1 to N16](docs/ASSUMPTIONS.md).

## The problem

A 1 kW device sits under 50 × 50 mm of skived copper fins on a 2 mm base. Which fins should it have? Two heaters are used. The 50 × 50 mm one matches published
plate tests. The 35.3 × 35.3 mm one is closer to a chip, and harder.

Of the 15 kPa allowed for the plate, 5 kPa goes to the fins. Gaps and fins are at least 0.15 mm, and fins are at most 4 mm tall and 20 times as tall
as the thinner of the two. The target on the 50 × 50 mm heater is 22 mK/W at most and 17 mK/W if possible, the median and the best of ten published
plates, on heaters of several sizes. Before it is compared, the plate part of each result is divided by 0.8 to allow for model error.

## What it found

**The pick is really a range.** From 3 to 10 kPa the best fins read within 10% of the pick under both heaters, and the models cannot separate differences that
small. Those gaps run from 0.17 to 0.26 mm. Thicker fins cost little too: at 0.30 mm, which is easier to make, the best fins inside 5 kPa read 15.9 mK/W instead of 15.4.

**It meets the limit, not the wish.** With the allowance the pick reads 18.5 mK/W against 22 and 17. On the chip-size heater it reads 27.6 as calculated and
32.9 with the allowance. The yardstick there is 30, which is a 75 °C lid with 45 °C coolant, so that case is not settled.

**What surrounds the fins matters more.** Shrinking the heater to chip size adds 12.2 mK/W. A poorer interface adds 4.8. Using the 1D model in place of CFD changes the
answer by 0.7, and allowing for developing flow by 0.1.

![What moves the answer](examples/output/plate_1kw/changes.png)

*One assumption changed at a time. Blue: the problem. Orange: the modelling detail.*

**Split flow is not declared the winner.** Coolant enters across the middle and leaves at both ends, which cuts the fin pressure drop to a quarter. The centre reads 3.5 mK/W
lower, partly because the coldest coolant arrives right under the sensor. The hottest point is only 0.6 lower.

**What changed from the first study**, which heated a 60 × 60 mm plate evenly and left the interface out:

| Earlier finding | Now |
|---|---|
| Best fins 0.39 / 0.39 / 3.75 mm | Changes. The new pick is 27% lower at the centre, for 3 times the fin pressure drop |
| 14.0 mK/W meets a 15 mK/W objective | Dropped. The same fins read 21.2 on the new problem |
| 1D, 2D and 3D models agree for straight fins | Narrowed. 2D and 3D still agree on the new fins, where the 1D fin conductance reads 17% high |
| Slot jets do not compete | Stands, for jets onto a flat face |
| Round pins lose to straight fins | Not resolved. The gap is smaller than the models can separate |

## Against measured plates

The same models were run on nine cold plates that other people built and measured, with nothing fitted. The main rule was fixed before the run: every measured point within 10%, plate by plate. Points below about 1 L/min were left out from the start.
**Two of the nine pass.**

![Prediction error on nine measured plates](docs/img/measured_plates.png)

*One mark per flow compared. Blue passes at every flow, orange does not. The 3D row covers three flows only. Measurements: [Pinkus et al. 2026](https://doi.org/10.1016/j.ijheatmasstransfer.2025.128080) and, for
split flow, [Radmard et al. 2023](https://par.nsf.gov/servlets/purl/10435668).*

- **Straight fins pass**, within 8% in copper and in copper-tungsten. It is one fin size in two metals. About half of each reading is the interface, the base and the water warming up, not the fins.
  On the fins' own part the model reads 17% low on the copper plate at the lowest flow and within 1% at the highest.
- **Pins do not.** The plan-view model misses by up to 40% and puts the shapes in the wrong order: in copper, the wide pins measured better than straight fins at 1.5, 2.5 and 3.5 L/min,
  and the model says the opposite each time. It is not used to rank pins.
- **Split flow does not**: 2 of 5 points are inside, and the worst reads 13.0% high.

What this does not cover: the straight-fin plates have 0.5 mm gaps and use water, while the pick has 0.21 mm gaps and uses glycol. The split-flow plate is the closest to the pick, with fine gaps and a small heater, and it fails.
Pressure drop was compared too, but those plot readings have not been checked, so no numbers are given. It was not a blind test: the measured points had been read before the run. The straight fins here also get a correction for developing
flow that the pick leaves out. Without it they read -7.2 to +5.9% and still pass. Inputs and objections: [assumptions C1 to C8](docs/ASSUMPTIONS.md).
Run it with `uv run python validation/measured_plates.py --run`.

**Slim diamond pins do not change the pick.** Solved in 3D they land within 9% of the measured copper plate at three flows, a narrow pass. On the 1 kW plate they read 22.4 mK/W at 0.92 kPa. The best straight fins
at that pressure drop read 21.8, too close to call. Against straight fins with gaps and fins no finer than 0.5 mm, the pins read 14% lower. They are worth a look only if finer fins can't be made.

## How it works

1. **Screen.** A 1D model rates 5,606 fin shapes at the rated flow.
2. **Solve.** A 2D conjugate CFD model of the channel cross-section solves them, best first, until no fin left could win (474 solved).
3. **Put them on a plate.** A plate model adds the heater, the interface, heat spreading in the base and the flow path.
4. **Change one assumption at a time**, and check the meshes and the heat balance.

At a fixed flow, the fins that conduct best from their root to the coolant are best under any heater, interface or base. So the fins are ranked once, and one CFD solve per fin serves every case.

## Run it

```bash
uv sync
uv run python run_plate.py examples/plate_1kw.yaml --out examples/output/plate_1kw
```

This takes about 4 minutes on 4 cores. On Linux, gmsh also needs a few system libraries:
`sudo apt-get install -y libglu1-mesa libxcursor1 libxinerama1 libxft2`.

How it was built: I set the direction and the requirements and accepted the assumptions. AI coding agents did the research, wrote the code and ran the studies.
The pipeline itself is deterministic and calls no LLM.

## What has been checked

- The CFD of the cross-section agrees with a separate finite-volume code to within 0.1%, and with a 3D OpenFOAM model, on the new fins and on two of the
  first study's designs, to within 0.3% on resistance and 0.7% on pressure drop.
- The plate model reproduces exact solutions for spreading and for coolant warming ([tests](tests/test_plate.py)).
- Meshes twice as fine change the fins by 0.002% and the plate by 0.20%.

This shows the equations are solved correctly. Whether they describe a real plate is what the [measured plates](#against-measured-plates) test.

## The first study

The first study picked fins for a 60 × 60 mm plate, then checked them in 2D and 3D and against slot jets, wavy fins and pins. **Its pick is superseded.** Its solver checks still stand, and so
does its explanation of why a 2D view flatters tall round pins. It is written up in [docs/first-study.md](docs/first-study.md).

## Layout

- `run_plate.py`, `tools/plate.py`, `tools/plate_report.py`: the representative plate. `run_study.py`: the first study.
- `tools/`: one function per engineering step, such as `screen_1d`, `mesh`, `run_cfd` and `pareto`.
- `level2/`: 2D Navier-Stokes models of slot jets, plan-view fin shapes and developing flow. `level3/`: 3D conjugate models in OpenFOAM (Docker).
- `examples/`: the requirements files and a committed copy of each study's output. `validation/`: solver checks and their saved results.
- `docs/`: the case study and the project record: scope ([`SPEC.md`](docs/SPEC.md)), decisions ([`DECISIONS.md`](docs/DECISIONS.md)), assumptions
  ([`ASSUMPTIONS.md`](docs/ASSUMPTIONS.md)), current state ([`PROGRESS.md`](docs/PROGRESS.md)), order of work ([`work-plan.md`](docs/work-plan.md)), build log and literature.
- `AGENTS.md`: commands and rules for coding agents working on the repository.

MIT licence.
