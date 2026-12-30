# Thermal design loop

How far can you trust a cheap cooling model before you build hardware? AI coding agents built this pipeline, which picks the fins of a liquid cold plate for a 1 kW chip and then
tests its own models on nine plates that other people built and measured. Straight fins came out within 8% and pins missed by up to 40%, so the models are used to size straight
fins and not to rank other shapes.

**[Read the case study](https://riccardovietri.github.io/thermal-design-loop/)**

![Prediction error on nine measured plates](docs/img/measured_plates.png)

*One mark per flow compared. Blue passes at every flow, orange does not. Measurements: [Pinkus et al. 2026](https://doi.org/10.1016/j.ijheatmasstransfer.2025.128080) and, for
split flow, [Radmard et al. 2023](https://par.nsf.gov/servlets/purl/10435668).*

## One loop, three questions

| Question | What changes | Answer |
|---|---|---|
| Which fins? | The fins, with the heat held fixed | Thin, tall, straight fins: 0.21 mm gaps, 0.20 mm fins, 4.00 mm tall |
| Where does it get hot? | The heat layout and flow direction, with the fins held fixed | With two uneven sources, reversing the flow makes the hottest point about 6 °C hotter and the center sensor about 3 °C cooler |
| Can I trust it? | The plate, for ones that were measured | For straight fins, in a narrow range. Two of the nine pass, both with straight fins |

1. **Screen.** A 1D model rates 5,606 fin shapes at the rated flow.
2. **Solve.** 2D CFD of the channel cross-section solves them, best first, until no fin left could win (474 solved).
3. **Map.** A plate model adds the heat source, the interface material and the coolant warming up.
4. **Check.** The same models predict plates that someone has measured.

## Limits

- The picked plate has not been built or measured.
- The straight fins that passed have 0.5 mm gaps and ran on water. The pick has 0.21 mm gaps and uses glycol.
- Ports, manifolds and uneven flow between channels are not modeled, so there is no pressure drop here for a whole plate.
- It studies one 50 × 50 mm plate. It is not a general simulator for any chip or power module.

## Run it

```bash
uv sync
uv run python validation/measured_plates.py                                            # the nine plates, seconds
uv run python -m validation.hotspots                                                   # the flow reversal, seconds
uv run python run_plate.py examples/plate_1kw.yaml --out examples/output/plate_1kw     # pick the fins, about 4 min on 4 cores
```

On Linux, gmsh also needs `sudo apt-get install -y libglu1-mesa libxcursor1 libxinerama1 libxft2`.

## How it was built

I set the direction and the requirements and accepted the assumptions. AI coding agents did the research, wrote the code and ran the studies. The pipeline itself is deterministic and calls no LLM.

## Where things are

- `run_plate.py`, `tools/`: the pipeline, one function per step. `level2/`, `level3/`: 2D flow models and 3D OpenFOAM models (Docker).
- `validation/`: the nine plates, the flow reversal and the solver checks. `examples/`: inputs and saved results ([summary](examples/output/plate_1kw/summary.md)).
- [docs/ASSUMPTIONS.md](docs/ASSUMPTIONS.md): every input, its source and the strongest objection to it. [docs/first-study.md](docs/first-study.md): the first study, on an easier problem, superseded.
- `docs/notes/`: working notes, decisions and plans. `AGENTS.md`: rules for coding agents.
- [thermal-mcp-server](https://github.com/riccardovietri/thermal-mcp-server): a quick 1D cold plate calculator that AI assistants can call.

MIT license.
