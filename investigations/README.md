# Investigations

<!-- Written by `uv run python -m investigations.board`. Do not edit by hand. -->

Every open question about the cold plate study, in one place: what we want to know, what the answer could change, and what we found.
Each row links to one file. To add a question, copy a file, fill in the top and run `uv run python -m investigations.board`.
The rules are in [AGENTS.md](../AGENTS.md#investigations).

## Waiting on Riccardo

Nobody else can settle these.

| Question | What is needed |
|---|---|
| [009. Should the old selection rule still be fixed?](009-old-selection-rule.md) | Close issue 22 or ask for a fix. Closing is recommended, because new work picks the lowest resistance inside the pressure limit |

## Running or queued

Worked on at night, one at a time.

| Question | What it could change | Status | Solving left |
|---|---|---|---|
| [001. Do the wide copper pins agree with their measurement once they are solved in 3D?](001-wide-copper-pins-in-3d.md) | What the page says about pins, and whether the 3D model can be trusted on them. Not the straight-fin pick | active | 16.5 h |

## Not started

An idea has no pass rule or script yet. A blocked one needs something we do not have.

| Question | What it could change | Status | Needs |
|---|---|---|---|
| [002. Do the wide copper-tungsten pins agree in 3D as well?](002-wide-copper-tungsten-pins-in-3d.md) | Whether 3D works for a second metal, or only for copper | idea | The result of 001. The time-varying script only knows the copper plates so far |
| [003. Do the slim copper pins still pass on a finer mesh?](003-slim-pins-on-a-finer-mesh.md) | The only pin plate that passes. Past 10% it no longer does, and the page has to say so | idea | A mesh twice as fine in `validation/level3_diamond_pins.py`, timed, and its rule written here before it runs |
| [004. How much do the verdicts lean on the interface value?](004-interface-value.md) | How firmly the page may say pass or fail | idea | A few lines in `validation/measured_plates.py`. No solving |
| [005. Why does the split-flow plate miss its measurement?](005-split-flow-plate.md) | Whether split flow can be compared with side-to-side flow at all | idea | A model with developing flow for this plate, and a rule before it is solved |
| [006. How much pressure do the ports and manifolds take?](006-port-and-manifold-pressure.md) | The pressure limit of the fins, and with it their size | idea | Sources that were read, then a hand calculation. No solving. The model belongs in thermal-mcp-server, its issue 35 |
| [007. Does the model hold for fins as fine as the ones we picked?](007-fins-as-fine-as-the-pick.md) | How much to trust the pick itself | blocked | A published test with complete geometry, or a bench test. None found so far |
| [008. Is the heat spreading under a small chip right?](008-heat-spreading-from-a-small-chip.md) | The hot-spot numbers, which are marked as indicative | blocked | A measured plate with a heater smaller than its fins and every dimension given |

## Answered

The decision is what the project did about the answer.

| Question | Answer | Decision | Date |
|---|---|---|---|
| [010. How far is the model from plates that other people measured?](010-nine-measured-plates.md) | Both straight-fin plates pass, within 8%. In 2D all six pin plates and the split-flow plate fail | The pick stays with straight fins | 2026-12-25 |
| [011. Do the slim copper pins agree in 3D?](011-slim-copper-pins-in-3d.md) | Yes, narrowly. -7.0, +3.2 and +8.8% at three flows | Pins stay out of the pick. On the 1 kW plate they tie with the best straight fins at the same pressure drop | 2026-12-25 |
| [012. Do round pins beat straight fins at the same pressure drop?](012-round-pins-against-straight-fins.md) | No. In 3D the three pin designs are 4.3, 8.8 and 1.0% worse than straight fins chosen for the same pressure drop | Straight fins | 2026-12-24 |
