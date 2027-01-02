# Thermal design loop

Which fins keep a 1 kW chip coolest, where does it get hot, and can you trust the answer? AI coding agents built this pipeline. It picks the fins of a liquid cold plate, maps the
temperature, and tests its own models on nine plates that other people built and measured.

**[See the case study](https://riccardovietri.github.io/thermal-design-loop/)**, with a 3D view of the plate.

### 1. It picks the fins

It screened 5,606 fin shapes and kept the coolest one inside the pressure allowed. The answer is thin, tall, straight fins: 0.21 mm gaps, 0.20 mm fins, 4.00 mm tall.

![Every fin shape by pressure drop and hottest temperature, with the pick at 59.7 °C, and three designs drawn to scale](docs/img/plate_choice.png)

### 2. It maps where the chip gets hot

Same 1 kW and same fins. Only the place where the heat enters changes, and the hottest point goes from 59.7 to 76.9 °C.

![Temperature maps of four heat layouts at 1 kW](docs/img/heat_layouts.png)

### 3. It checks itself against real plates

Straight fins came out within 8% of the measurement at every flow, on both plates tested. Nothing was fitted. That is the shape I use the model for.

![Model against measurement for two plates with straight fins](docs/img/straight_fins.png)

Two of the nine pass, both with straight fins. [All nine](https://riccardovietri.github.io/thermal-design-loop/#nine) are in the case study.

**Pins are not settled.** In the quick model they missed by up to 40%, so I don't use it to rank them. A 3D model that lets the flow behind each pin swing comes within 7% on one pin plate, at the three flows I solved.
On pins from a second lab the same 3D approach reads 32 to 64% too cool. [What we know about pins](docs/pins.md) has every number.

![The slim pins cut open in 3D, with warm water near the floor and cold water higher up](docs/img/pin_flow_3d.png)

*3D flow between the slim copper pins at the highest flow tested, solved over time. One pin is solved and repeated.*

![The water between the same pins moving. Above, its temperature, with the streams behind each pin swinging. Below, only the change, as warm and cold patches that travel along the gaps](docs/img/pin_flow.gif)

*The same pins from above, slowed down about 300 times. Top: water temperature. Bottom: only what the swing changes, red for warmer than usual at that spot and blue for colder. A steady solve freezes this swing and reads 12% too hot.*

*Measurements: [Pinkus et al. 2026](https://doi.org/10.1016/j.ijheatmasstransfer.2025.128080). The ninth plate, with split flow, is from
[Radmard et al. 2023](https://par.nsf.gov/servlets/purl/10435668). The second lab's pins are from
[Siu-Ho 2007](https://scholarspace.manoa.hawaii.edu/items/545b8e62-40f1-47dc-a9fb-8640f85f570e).*

## Limits

- The picked plate has not been built or measured.
- It sits at the edge of the limits I set: fins 20 times as tall as they are thick. Fins of 0.30 mm are easier to make and run about 0.5 °C hotter.
- The search stopped at those limits, not at the best shape there is. With both limits doubled, the best fins are 5.0 mm tall and run only about 0.2 °C cooler.
- The straight fins that passed have 0.5 mm gaps and ran on water. The pick has 0.21 mm gaps and uses glycol.
- On [published tests of channels 0.19 mm wide](investigations/007-fins-as-fine-as-the-pick.md), the predicted heat transfer was 16% too low on average. Real channels that fine cool better than predicted, so the miss is on the safe side.
- The quick 1D model reads low on the measured plate closest to the pick, which has nearly the same fins and also ran on glycol. Its base thickness is not published, so this is a
  [rough check](https://github.com/riccardovietri/thermal-design-loop/issues/11) and not one of the nine.
- Eight of the nine measured plates come from one paper. The points are read off its charts, and the interface value is the one its authors state. The pressure drop has not been checked.
- Ports, manifolds and uneven flow between channels are not modeled, and the temperatures stop at the interface, not inside the chip.

## Run it

```bash
uv sync
uv run python validation/measured_plates.py                                            # the measured plates, seconds
uv run python -m validation.hotspots                                                   # the heat layouts, seconds
uv run python run_plate.py examples/plate_1kw.yaml --out examples/output/plate_1kw     # pick the fins, about 4 min on 4 cores
```

On Linux, gmsh also needs `sudo apt-get install -y libglu1-mesa libxcursor1 libxinerama1 libxft2`.

## Where things are

- `run_plate.py`, `tools/`: the pipeline, one function per step. `level2/`, `level3/`: 2D flow models and 3D OpenFOAM models (Docker).
- `validation/`: the measured plates, the heat layouts and the solver checks. `examples/`: inputs and saved results ([summary](examples/output/plate_1kw/summary.md)).
- [investigations/](investigations/README.md): every question asked, the pass rule set before solving, and the answer, misses included.
- [docs/ASSUMPTIONS.md](docs/ASSUMPTIONS.md): every input, its source and the strongest objection to it. `docs/notes/`: working notes. `AGENTS.md`: rules for coding agents.
- [thermal-mcp-server](https://github.com/riccardovietri/thermal-mcp-server): a quick 1D cold plate calculator that AI assistants can call.

I set the direction and the requirements and accepted the assumptions. AI coding agents did the research, wrote the code and ran the studies. The pipeline itself is deterministic and
calls no LLM. MIT license.
