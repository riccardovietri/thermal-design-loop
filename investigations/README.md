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
| [015. Should thermal-mcp-server keep its invented package resistance?](015-package-resistance-defaults.md) | A choice. Recommended is to use the estimate from the chip area as a band and drop the invented value. Not urgent, because the docs call it a placeholder |
| [017. Does the model get the pressure drop of the measured plates right?](017-pressure-drop-of-the-measured-plates.md) | The measured data from the authors of Pinkus et al. (2026), who offer it on request. |
| [025. Does the turbulence setup carry heat correctly, and not only friction?](025-heat-in-the-turbulence-setup.md) | The answer of the second round. Until then no heat number from a turbulent solve is quoted |
| [027. Does the copper block under the measured plates change what we compare with?](027-the-heater-block-under-the-plates.md) | A choice. Recommended is to add the block as a second column beside the comparison of the nine plates, marked as worked out after the measurements were seen, and to leave every verdict as it is |

## Running or queued

Worked on at night, one at a time.

| Question | What it could change | Status | Solving left |
|---|---|---|---|
| [024. Which mesh gives the pins an answer that stops moving?](024-a-pin-mesh-that-converges.md) | Every 3D pin number in this project, and whether 021, 022 and 023 can tell their causes apart | active | 7 h |
| [022. Does the wake behind the slim pins move, and is that the miss?](022-wake-behind-the-slim-pins.md) | Why the slim pins fail at the highest flow, and how every pin plate has to be solved from now on | queued | 7 h |

## Running elsewhere

Started by Riccardo in the cloud. The result comes in as a branch.

| Question | Job | Where | Branch |
|---|---|---|---|
| [020. Does the pin model hold on a test that needs no interface value?](020-short-square-pins.md) | Three mesh sizes at 420 kg/m2s. About 2.3 h | Claude cloud | results/square-pins-420 |
| [020. Does the pin model hold on a test that needs no interface value?](020-short-square-pins.md) | Three mesh sizes at 264 kg/m2s. About 2.3 h | Claude cloud | results/square-pins-264 |
| [020. Does the pin model hold on a test that needs no interface value?](020-short-square-pins.md) | Three mesh sizes at 183 kg/m2s. About 2.3 h | Claude cloud | results/square-pins-183 |
| [022. Does the wake behind the slim pins move, and is that the miss?](022-wake-behind-the-slim-pins.md) | New mesh, size 0.7, half the time step, 80 passes | Claude cloud | results/wake-aligned-0.7-half-step |
| [022. Does the wake behind the slim pins move, and is that the miss?](022-wake-behind-the-slim-pins.md) | New mesh, size 1.4, 20 passes | Claude cloud | results/wake-aligned-1.4 |
| [024. Which mesh gives the pins an answer that stops moving?](024-a-pin-mesh-that-converges.md) | Steady, size 2, 3.847 L/min, no turbulence model. About 5.5 h | Claude cloud | results/aligned-steady-size2-high-laminar |
| [024. Which mesh gives the pins an answer that stops moving?](024-a-pin-mesh-that-converges.md) | Steady, size 2, 3.847 L/min, k-omega SST. About 4 h | Claude cloud | results/aligned-steady-size2-high-sst |
| [024. Which mesh gives the pins an answer that stops moving?](024-a-pin-mesh-that-converges.md) | Steady, size 2, 0.962 L/min, no turbulence model. About 5.5 h | Claude cloud | results/aligned-steady-size2-low-laminar |
| [024. Which mesh gives the pins an answer that stops moving?](024-a-pin-mesh-that-converges.md) | Steady, size 2, 0.962 L/min, k-omega SST. About 4 h | Claude cloud | results/aligned-steady-size2-low-sst |
| [025. Does the turbulence setup carry heat correctly, and not only friction?](025-heat-in-the-turbulence-setup.md) | Second round: does the heat transfer stop rising when omega is set by its exact wall law in every cell next to the wall? About 2 h | Claude cloud | results/channel-heat-2 |
| [028. Does the transient model also match the slim pins at the lower flows?](028-transient-pins-at-the-lower-flows.md) | Slim copper pins, transient, 0.962 L/min, 40 passes (2.6 s of flow), with the two changes of 029 | Claude cloud | results/pins-transient-low-flow-3 |
| [028. Does the transient model also match the slim pins at the lower flows?](028-transient-pins-at-the-lower-flows.md) | Slim copper pins, transient, 2.446 L/min, 80 passes (2.0 s of flow), with the two changes of 029 | Claude cloud | results/pins-transient-mid-flow-3 |
| [030. Does a cap in the water solve shift the 3D results of the pins?](030-capped-correction-in-the-water.md) | The steady slim pin without the cap in the water, size 1, both flows | Claude cloud | results/pin-no-cap |

## Not started

An idea has no pass rule or script yet. A blocked one needs something we do not have.

| Question | What it could change | Status | Needs |
|---|---|---|---|
| [005. Why does the split-flow plate miss its measurement?](005-split-flow-plate.md) | Whether split flow can be compared with side-to-side flow at all | idea | A model with developing flow for this plate, and a rule before it is solved |
| [006. How much pressure do the ports and manifolds take?](006-port-and-manifold-pressure.md) | The pressure limit of the fins, and with it their size | idea | Sources that were read, then a hand calculation. No solving. The model belongs in thermal-mcp-server, its issue 35 |
| [014. How far off are the results in thermal-mcp-server because coolant properties stay at 25 °C?](014-coolant-properties-with-temperature.md) | Every number the package prints for a warm loop | idea | A published property source that was read, and a go-ahead. This piece (P3 in its docs/work-plan.md) was put off until after the demo |
| [016. Can thermal-mcp-server size a rack, and not only add up its plates?](016-rack-pressure-and-pumping.md) | Whether a rack result may be called feasible | idea | The answer to 006 for the plate end, component data that was read, and approval for Milestone 2 |
| [018. Do cutting tolerances or a few blocked channels change the pick?](018-tolerances-and-blocked-channels.md) | The tolerance to ask a shop for, and whether wider gaps are the safer pick | idea | Typical tolerances for skived or cut fins from a source that was read, and a rule. Minutes of computing with the models in the repo |
| [019. Is one pin and no turbulence model enough at high flow?](019-turbulence-and-wake-length-in-pins.md) | Whether the results of 001, 002 and 013 can be trusted at the highest flow | idea | The mesh of 024 first, then 021, 022 and 023, which test one cause each |
| [020. Does the pin model hold on a test that needs no interface value?](020-short-square-pins.md) | Whether the pin misses come from the model or from the inputs of one test | idea | The three cloud runs that started on 2 January |
| [028. Does the transient model also match the slim pins at the lower flows?](028-transient-pins-at-the-lower-flows.md) | Whether the slim copper plate can pass at all, and whether every pin plate should be solved this way | idea | The two runs that started in the cloud on 1 January, just before midnight |
| [030. Does a cap in the water solve shift the 3D results of the pins?](030-capped-correction-in-the-water.md) | Every 3D number of the pins, the settled 7.65 K/kW of 022 included, and the setting for all later pin solves | idea | The cloud run that started on 2 January |
| [008. Is the heat spreading under a small chip right?](008-heat-spreading-from-a-small-chip.md) | The hot-spot numbers, which are marked as indicative | blocked | A measured plate with a heater smaller than its fins and every dimension given |
| [013. Do the wide copper pins with 1.0 mm slots agree in 3D?](013-wide-copper-pins-with-wide-slots.md) | Whether 3D holds for the worst plate of the nine | blocked | The answer to 019. The Reynolds number is about 1,400 and these runs have no turbulence model, so 45 more hours would likely repeat the problem of 001 |
| [021. Do the slim copper pins agree when a whole row is solved from inlet to outlet?](021-slim-pins-as-a-whole-row.md) | Whether pins can be sized with this model, and how 001, 002 and 013 should be solved | blocked | The mesh of 024. The branch feat/pin-mesh-sst holds the scripts and results |
| [023. Which one makes the pins miss, turbulence, the entrance, water that changes with temperature or a moving wake?](023-what-makes-the-pins-miss.md) | Which model every pin plate is solved with, and whether 013 is worth running at all | blocked | The mesh of 024. The branch feat/pin-mesh-sst holds the scripts and results |
| [026. Do slim pins still tie with straight fins on the 1 kW plate?](026-pins-on-the-1-kw-plate-again.md) | What the page says about pins as a choice. The pick itself would only get firmer if the pins read worse | blocked | The mesh size that 024 finds good enough, then a rule. About 15 minutes of solving |

## Answered

The decision is what the project did about the answer.

| Question | Answer | Decision | Date |
|---|---|---|---|
| [001. Do the wide copper pins with 0.5 mm slots agree with their measurement in 3D?](001-wide-copper-pins-in-3d.md) | No verdict. The full mesh reads 7.05 against 6.92 K/kW at the highest flow, but it is 7.6% away from the half-size one, with a limit of 3% | Stop here. The Reynolds number is about 2,300, where the authors use a turbulence model and we have none. 019 looks at that. A finer laminar mesh would cost about 100 hours for this plate | 2026-12-31 |
| [002. Do the wide copper-tungsten pins with 0.5 mm slots agree in 3D as well?](002-wide-copper-tungsten-pins-in-3d.md) | No verdict. The full mesh reads 9.41 against 9.00 K/kW at the highest flow, but it is 6.6% away from the half-size one, with a limit of 3% | Stop here. The Reynolds number is about 2,200, where the authors use a turbulence model and we have none. 019 looks at that. A finer laminar mesh would cost about 100 hours for this plate | 2026-12-31 |
| [003. Do the slim copper pins still pass on a finer mesh?](003-slim-pins-on-a-finer-mesh.md) | No. 8.45 against 7.60 K/kW (+11.2%), with every solver check met. The slim pins fail | The page and the README say so. No finer laminar mesh. The next step is a turbulence model and a flow that can change in time (019) | 2026-12-31 |
| [004. How much do the verdicts lean on the interface value?](004-interface-value.md) | Four flip. Straight copper fins fail at 0.6. The slim pins in 3D fail at 1.2 and would pass up to 1.11. Slim copper-tungsten pins pass near 1.65. Split flow passes with 10% less interface | The verdicts stay at the stated value. ASSUMPTIONS C3 lists the ranges, and the page does not lean on them | 2026-12-30 |
| [007. Does the model hold for fins as fine as the ones we picked?](007-fins-as-fine-as-the-pick.md) | Not within 10%. Our prediction of the heat transfer is 16% too low on average, so the real channels cooled better than we said. A full 3D solve of the same channel is still 13% low | The pick stays. The miss is to the safe side, and most of it is not our quick formula | 2026-12-31 |
| [010. How far is the model from plates that other people measured?](010-nine-measured-plates.md) | Both straight-fin plates pass, within 8%. In 2D all six pin plates and the split-flow plate fail | The pick stays with straight fins | 2026-12-25 |
| [011. Do the slim copper pins agree in 3D?](011-slim-copper-pins-in-3d.md) | No. -7.0, +3.2 and +11.2% at three flows. It passed narrowly with +8.8% until the finer mesh of 003 | Pins stay out of the pick. On the 1 kW plate they tie with the best straight fins at the same pressure drop | 2026-12-31 |
| [012. Do round pins beat straight fins at the same pressure drop?](012-round-pins-against-straight-fins.md) | No. In 3D the three pin designs are 4.3, 8.8 and 1.0% worse than straight fins chosen for the same pressure drop | Straight fins | 2026-12-24 |
| [029. Why do transient pin solves heat up by themselves at the start?](029-calm-start-for-transient-pins.md) | Two faults. A setting for steady solves turned the mass error of the first steps into heat, and the wall temperature in the copper was one solve old, which makes noise grow at long time steps. With both changed, both lower flows run clean | The lower flows are solved with the start called stable, which carries both changes (028) | 2027-01-01 |
