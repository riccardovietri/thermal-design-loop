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
| [025. Does the turbulence setup carry heat correctly, and not only friction?](025-heat-in-the-turbulence-setup.md) | Riccardo decides whether the longer laminar solve counts, and whether the pins get the same omega near the wall. Until then no heat number from a turbulent solve is quoted |
| [027. Does the copper block under the measured plates change what we compare with?](027-the-heater-block-under-the-plates.md) | A choice. Recommended is to add the block as a second column beside the comparison of the nine plates, marked as worked out after the measurements were seen, and to leave every verdict as it is |

## Running elsewhere

Started by Riccardo in the cloud. The result comes in as a branch.

| Question | Job | Where | Branch |
|---|---|---|---|
| [022. Does the wake behind the slim pins move, and is that the miss?](022-wake-behind-the-slim-pins.md) | New mesh, size 1.4, 20 passes | Claude cloud | results/wake-aligned-1.4 |

## Not started

An idea has no pass rule or script yet. A blocked one needs something we do not have.

| Question | What it could change | Status | Needs |
|---|---|---|---|
| [005. Why does the split-flow plate miss its measurement?](005-split-flow-plate.md) | Whether split flow can be compared with side-to-side flow at all | idea | A model with developing flow for this plate, and a rule before it is solved |
| [006. How much pressure do the ports and manifolds take?](006-port-and-manifold-pressure.md) | The pressure limit of the fins, and with it their size | idea | Sources that were read, then a hand calculation. No solving. The model belongs in thermal-mcp-server, its issue 35 |
| [014. How far off are the results in thermal-mcp-server because coolant properties stay at 25 °C?](014-coolant-properties-with-temperature.md) | Every number the package prints for a warm loop | idea | A published property source that was read, and a go-ahead. This piece (P3 in its docs/work-plan.md) was put off until after the demo |
| [016. Can thermal-mcp-server size a rack, and not only add up its plates?](016-rack-pressure-and-pumping.md) | Whether a rack result may be called feasible | idea | The answer to 006 for the plate end, component data that was read, and approval for Milestone 2 |
| [018. Do cutting tolerances or a few blocked channels change the pick?](018-tolerances-and-blocked-channels.md) | The tolerance to ask a shop for, and whether wider gaps are the safer pick | idea | Typical tolerances for skived or cut fins from a source that was read, and a rule. Minutes of computing with the models in the repo |
| [008. Is the heat spreading under a small chip right?](008-heat-spreading-from-a-small-chip.md) | The hot-spot numbers, which are marked as indicative | blocked | A measured plate with a heater smaller than its fins and every dimension given |
| [013. Do the wide copper pins with 1.0 mm slots agree in 3D?](013-wide-copper-pins-with-wide-slots.md) | Whether 3D holds for the worst plate of the nine | blocked | A new go-ahead. Put aside on 2 January, when Riccardo stopped new pin runs after the verdicts of 022 and 020 |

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
| [011. Do the slim copper pins agree in 3D?](011-slim-copper-pins-in-3d.md) | No. -7.0, +3.2 and +11.2% at three flows. It passed narrowly with +8.8% until the finer mesh of 003 | Pins stay out of the pick. They looked level with the best straight fins on the 1 kW plate, but on a mesh that makes pins look better than they are, so that is withdrawn (026) | 2026-12-31 |
| [012. Do round pins beat straight fins at the same pressure drop?](012-round-pins-against-straight-fins.md) | No. In 3D the three pin designs are 4.3, 8.8 and 1.0% worse than straight fins chosen for the same pressure drop | Straight fins | 2026-12-24 |
| [019. Is one pin and no turbulence model enough at high flow?](019-turbulence-and-wake-length-in-pins.md) | One pin is enough, a steady solve is not. A whole row moves the plate by 1.6%. A turbulence model changes nothing because it switches itself off. Letting the wake swing takes the miss from +12% to between +0.7 and +2.0% | Answered through 021, 022 and 023 | 2027-01-02 |
| [020. Does the pin model hold on a test that needs no interface value?](020-short-square-pins.md) | No. One pin with even heat reads 32% too cool at 420 kg/m²s, a miss by the rule. At 264 and 183 it reads 50 and 64% too cool, formally no answer because the pressure gradient has no usable order. Heat along the copper block probably explains most of it | The miss is reported as a miss and no more pins are solved for it. Pins are called not settled, and the comparison of 026 is not solved | 2027-01-02 |
| [021. Do the slim copper pins agree when a whole row is solved from inlet to outlet?](021-slim-pins-as-a-whole-row.md) | Not known, no verdict. On the half-size old mesh the whole row reads -5.4, +2.1 and +7.4%, and only 1.6% above one repeating pin. So the entrance does not explain the miss. The full mesh crashed | Not solved again. The moving wake explains most of the miss (022), and no new pin runs start | 2027-01-02 |
| [022. Does the wake behind the slim pins move, and is that the miss?](022-wake-behind-the-slim-pins.md) | Yes, it moves, and it is most of the miss. By the rule there is no verdict. The steady solve reads 12% too warm at the highest flow. Solved over time the same pins read +0.7 to +2.0% on two meshes, and both settled runs are within 1.2%. The size 0.7 run at the full time step still drifts by 0.45% with a limit of 0.1%, and k-omega SST has settled on neither mesh | Closed by Riccardo without a verdict, with the numbers shown. No more solving for it | 2027-01-02 |
| [023. Which one makes the pins miss, turbulence, the entrance, water that changes with temperature or a moving wake?](023-what-makes-the-pins-miss.md) | The moving wake. It takes the slim pins from 12% too warm to 1 or 2% at the highest flow. Water that changes with temperature gives 0.6%, turbulence at the inlet nothing. The entrance gives 1.6% the other way, on a coarse mesh | Pins at high flow have to be solved over time. The effects are not combined in one last solve, because no new pin runs start | 2027-01-02 |
| [024. Which mesh gives the pins an answer that stops moving?](024-a-pin-mesh-that-converges.md) | Size 1 is fine enough. By the letter the rule is missed. Over sizes 1, 1.4 and 2 the steady resistance moves by 0.06% or less in the last step at both flows, but its order lies above the range the rule allows, and a whole pin does not settle in steady flow because its wake swings | Size 1 of this mesh is the one used for the slim pins. No more meshes, because no new pin runs start | 2027-01-02 |
| [026. Do slim pins still tie with straight fins on the 1 kW plate?](026-pins-on-the-1-kw-plate-again.md) | Not known. It was to be solved only if the slim and the square pins both passed, and the square pins missed | Nothing is solved. The page has to say that pins are not settled instead of quoting the number from the old mesh. The pick of straight fins does not rest on it | 2027-01-02 |
| [028. Does the transient model also match the slim pins at the lower flows?](028-transient-pins-at-the-lower-flows.md) | Yes, within 10% at both flows on size 0.7, -6.4% at the lowest and +4.9% at the middle one. The wake does not swing at either, so the steady solve gives the same answer there | Steady solves are enough for this plate at the two lower flows. Size 1 is not solved there, because Riccardo stopped new pin runs. One mesh does not pass the plate | 2027-01-02 |
| [029. Why do transient pin solves heat up by themselves at the start?](029-calm-start-for-transient-pins.md) | Two faults. A setting for steady solves turned the mass error of the first steps into heat, and the wall temperature in the copper was one solve old, which makes noise grow at long time steps. With both changed, both lower flows run clean | The lower flows are solved with the start called stable, which carries both changes (028) | 2027-01-01 |
| [030. Does a cap in the water solve shift the 3D results of the pins?](030-capped-correction-in-the-water.md) | Hardly, on the slim pins. Without the cap the plate reads 0.05% lower at the lowest flow and 0.24% higher at the highest, with a limit of 1%. The wide pins were not solved | The cap stays in the slim pin runs and the shift is stated next to their results. 022 and 028 are not repeated for it, and the 160 passes of 022 go ahead | 2027-01-02 |
