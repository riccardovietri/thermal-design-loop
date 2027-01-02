---
title: Which one makes the pins miss, turbulence, the entrance, water that changes with temperature or a moving wake?
question: The slim pins read 11% high at the highest flow. Four things were left out of that model. How much does each one change the answer when it is switched on alone?
could_change: Which model every pin plate is solved with, and whether 013 is worth running at all
status: answered
answered: 2027-01-02
answer: The moving wake. It takes the slim pins from 12% too warm to 1 or 2% at the highest flow. Water that changes with temperature gives 0.6%, turbulence at the inlet nothing. The entrance gives 1.6% the other way, on a coarse mesh
decision: Pins at high flow have to be solved over time. The effects are not combined in one last solve, because no new pin runs start
rule_set: 2026-12-31
rule: >-
  One change at a time, same plate, half-size mesh, 3.85 L/min, interface left out. A cause that moves the plate resistance by less than 1% is out. Those that move it by more are switched on together
  and solved on the full mesh, and that model is judged by the limits of 021. To land on the measured value the plate resistance of the finest laminar solve has to fall by 12%, and by 1.3% to come within
  the 10% limit. Turbulence is only out if two more tests also stay below 1%, the turbulence at the inlet raised to 10 and 20%, and the full-mesh run in time without a model (022). If all four together do not bring it down, the model is not the reason, and the inputs come next. Those are the slot width, the interface value and the pressure drop (004, 017, 018).
runs:
  - cmd: uv run python validation/level3_diamond_row.py --run --mesh 0.5 --water varies
    branch: feat/slim-pins-unsteady
    cores: 4
    hours: 1
    done: true
  - cmd: uv run python validation/level3_diamond_row.py --run --mesh 0.5 --flow 3.847 --intensity 0.01
    branch: feat/slim-pins-unsteady
    cores: 4
    hours: 0.3
    done: true
  - cmd: uv run python validation/level3_diamond_row.py --run --mesh 0.5 --flow 3.847 --intensity 0.1
    branch: feat/slim-pins-unsteady
    cores: 4
    hours: 0.3
    done: true
  - cmd: uv run python validation/level3_diamond_row.py --run --mesh 0.5 --flow 3.847 --intensity 0.2
    branch: feat/slim-pins-unsteady
    cores: 4
    hours: 0.3
    done: true
  - cmd: uv run python validation/level3_diamond_row.py --run --mesh 1 --flow 3.847
    branch: feat/slim-pins-unsteady
    cores: 4
    hours: 3.5
elsewhere:
  - {job: "Whole row, water that changes with temperature, three flows", where: Antigravity cloud, branch: results/water, state: in}
  - {job: "Whole row, 1, 10 and 20% turbulence at the inlet, highest flow", where: Antigravity cloud, branch: results/inlet-turbulence, state: in}
  - {job: "Whole row, full mesh, k-omega SST, highest flow", where: Claude cloud, branch: results/row-full, state: stopped}
---

| Cause | Compare | With |
|---|---|---|
| Turbulence | whole row with k-omega SST and 1, 5, 10 and 20% turbulence at the inlet | the same without a model (019, 021) |
| Entrance | whole row from inlet to outlet | one repeating pin, same model and mesh (021) |
| Water | whole row, viscosity and conductivity follow the local temperature | whole row, water at the mean temperature |
| Moving wake | one whole pin solved in time | one pin, steady and mirrored (022) |

Density and heat capacity stay fixed, so mass flow and heat are the same in both water cases. Between 26 and 45 °C they change by less than 1%.

## Notes
- 2026-12-31, before this rule: two of the four had a first answer on the half-size mesh. SST lowers the resistance of the repeating pin by 0.4%. The whole row reads 1.6% higher than the repeating pin.
- 2026-12-31, before this rule: on a mesh four times coarser than the full one, only to test the code, water that changes with temperature lowers the resistance by 0.5% and the pressure drop by 2.9%.
- 2026-12-31, before the runs of this rule: the SST answer so far says little about turbulence. In the half-size whole row at the highest flow the model starts with 5% turbulence, and between the pins
  its eddy viscosity is 4% of the water's own on average. The model switched itself off, so SST and laminar had to agree. It is a model known to do that at low Reynolds numbers. It does not show that
  the real flow is laminar. The water also reaches the real pins from a plenum that is not modeled. That is why the inlet sweep and the run in time decide, and the full-mesh runs without a model and with
  varying water were dropped from this list.
- 2026-12-31: Stopped until 024 is done. On these meshes two layouts of the same pin differ by 2%, and one refinement moves the answer by 2.5%. The effects to be told apart are 0.5 to 1.6%.
- 2026-12-31: The slot width is no longer a likely reason. The pressure the pins do not explain is the same as on the straight copper plate (017).
- 2026-12-31, from the cloud: **water that changes with temperature is out.** It lowers the plate resistance by 0.5, 0.6 and 0.6% at the three flows and the pressure drop by 3.1, 2.4 and 1.8%. The rule asks for 1% in
  resistance. Everything else in the two solves is the same.
- 2026-12-31, from the cloud: **the turbulence of the incoming water changes nothing in this model.** 1, 10 and 20% at the inlet give 6.960 K/kW each, within 0.002% of the solve with 5%. This is one of the two extra tests the
  rule asks for. The other is the run in time on the full mesh (022), so turbulence is not out yet. The eddy viscosity was not saved, so these solves do not show whether the model was at work between the pins.
- 2026-12-31: Both ran on the old half-size mesh, which 024 has replaced, with a largest y+ of 7 to 8. At the highest flow the residuals are 5e-6 for the velocity along the pins, 2e-6 for pressure and 1e-6 for the water temperature, where
  021 asks for less than 1e-6. The resistance itself is flat to 0.001%. The comparisons hold, because both sides use the same mesh settings. The cloud mesh has 14 cells more out of 346,918. The values themselves are not to be quoted. The water run is repeated once on the new mesh.
- 2026-12-31: Two causes are now small and SST switches itself off on the new mesh as well, so the inputs of the test get a closer look while the solves run. Antigravity reads the paper and the literature for what the model
  leaves out, with a hand estimate for each candidate. Nothing is solved for this.
- 2026-12-31: **The causes outside the flow, by hand.** Antigravity read the paper in full. Its own ranking puts sensors and interface first: the paper gives 0.6 K/kW as one standard deviation at the highest flow, and with the interface,
  copper and dimensions that becomes about 0.7, so 12% is 1.3 standard deviations. That is right for one plate alone. But the straight copper plate used the same sensors, pad and heater and agrees within 1% at all 19 flows once the
  heater block is counted (027). So a shared error of 12% is unlikely, and what is left is an error of that one mounting or the flow between the pins. The pin error starts at zero at a Reynolds number of 211 and is 13% at 750.
- 2026-12-31: Other candidates from the same reading, all by hand and not checked here: water entering faster along the middle than at the sides (up to 0.7 K/kW at the highest flow), narrower slots from burrs (0.2 to 0.35),
  copper of 398 instead of 380 W/mK (0.09). The 0.1 mm gap above the pins goes the other way. The authors' own model, with a turbulence model and the whole plate, reads below the measurement and misses the pressure drop by 37%.
- 2026-12-31: The next test is the pin solved in time on the mesh of 024 (022). If the wake moves and the mean resistance falls by 0.5 K/kW or more, that is the miss. If it stays still, the flow as modeled is not the reason.
- 2027-01-02: **The moving wake is the cause** (022), and the question is closed with the stop of new pin runs. By the rule every cause above 1% would be switched on together and solved on the full mesh. That is not done. The entrance (+1.6%, half-size old mesh) is the only other one above 1%.
  How much turbulence in the real plate adds stays open. k-omega SST switches itself off between these pins, so it cannot show it.
