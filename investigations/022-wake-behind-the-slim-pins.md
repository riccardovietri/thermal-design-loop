---
title: Does the wake behind the slim pins move, and is that the miss?
question: Every slim-pin solve so far is steady and mirrors the flow in the middle of each pin. Both keep the wake still. What does the plate read when the wake is free to swing?
could_change: Why the slim pins fail at the highest flow, and how every pin plate has to be solved from now on
status: answered
answered: 2027-01-02
answer: Yes, it moves, and it is most of the miss. By the rule there is no verdict. The steady solve reads 12% too warm at the highest flow. Solved over time the same pins read +0.7 to +2.0% on two meshes, and both settled runs are within 1.2%. The size 0.7 run at the full time step still drifts by 0.45% with a limit of 0.1%, and k-omega SST has settled on neither mesh
decision: Closed by Riccardo without a verdict, with the numbers shown. No more solving for it
rule_set: 2026-12-31
rule: >-
  One whole pin, periodic along the flow and to the side, solved in time at 3.85 L/min from the steady flow with a push to one side. k-omega SST decides and a run without a turbulence model is
  the control. Averaging and checks are those of the wide pins (issue 46). Half-size mesh first. The full mesh is solved without a model in any case, because a
  coarse mesh can hold a wake still that would move. If the mean plate resistance is within 1% of the steady cell on the same mesh in all of them, the wake is not the reason. If it moves by more,
  the full mesh is solved with SST as well, and the half-size one again with half the time step. Then the plate has to land within 10% of the measured
  7.60 K/kW, interface included, with both meshes and both time steps within 3% without the interface. A missed check means no verdict.
plan:
  decides: Whether the missing wake explains why the slim pins read 12% too warm at the highest flow. If it does, every pin plate has to be solved in time
  hand: If the wake is the miss, the plate falls by about 0.9 K/kW, from 7.3 to 6.4. A fall below 0.2 rules it out as the main cause. On the half-size old mesh it moved by 0.1%
  flow: Reynolds number 750 on the pin width. No turbulence model first, because k-omega SST switches itself off on this mesh (024). SST follows only if the wake moves
  mesh: The aligned mesh of 024 at size 1, one whole pin, 422,400 cells, y+ 0.99. The three steady sizes of 024 give its error band
  known: The same solver and averaging were used on the wide pins, where the wake does move. A few steps on this mesh run with the residuals below 1e-8
elsewhere:
  - {job: "One whole pin in time, full mesh, no turbulence model", where: Claude cloud, branch: results/wake-full, state: in}
  - {job: "The same run taken to 40 passes", where: Claude cloud, branch: results/wake-full-40, state: in}
  - {job: "New mesh, size 0.7, half the time step, 80 passes", where: Claude cloud, branch: results/wake-aligned-0.7-half-step, state: in}
  - {job: "New mesh, size 1.4, 20 passes", where: Claude cloud, branch: results/wake-aligned-1.4, state: running}
---

Why this one: the wide pins already show it. With a wake that is free to move, the full mesh goes from +8.7 to +1.9% on the wide copper pins and from +10.9 to +7.0% with wide slots, at the highest flow.
The two first numbers are snapshots of steady solves that never settled, so the size of the step is not to be quoted
(branch results/wide-pins-3d, steady against time-varying). Those plates have no verdict yet because of the mesh. The slim pins were never solved this way.

Why it may not be the reason: the steady slim solve settles to a residual of 1e-8, which the wide ones never do. In rows of diamond pins the wake was seen to swing only when the pins stand at least
two pin widths apart to the side (Rasouli et al. 2018), and these stand closer. That map was not made for pins four times longer than wide.

## Notes
- 2026-12-31: On the half-size mesh the wake does not move, with or without k-omega SST. The push to one side dies out within the first passes and the flow is steady again, with a ripple of 0.02% in resistance.
  Against the steady flow it started from, the resistance changes by 0.1%.
- 2026-12-31, changed after these two runs: the script first said "matters", because it compared with the mirrored cell of 019, which has another mesh and reads 2% lower. The rule asks for the same mesh, so the
  script now compares with the steady start of each run. Both numbers point away from a pass: the whole pin reads 8.23 K/kW without a model and 8.19 with SST, against 7.60 measured.
- 2026-12-31: The full mesh without a model is still to come and decides, because a coarse mesh can hold a wake still.
- 2026-12-31: A full-mesh run without a model was started in the cloud. It uses the mesh that 024 questions, so it can show whether the wake moves there and it cannot decide a pass.
- 2026-12-31, **written before the solve on the mesh of 024**: the limits of the rule stay. Three things change. The mesh is the aligned one at size 1, because the old one is retired. The steady flow to compare with is the
  one the run starts from, on the same mesh. And the run without a model comes first, with SST only if the wake moves, because SST switches itself off on this mesh when steady.
- 2026-12-31: One limit of this setup to keep in mind. A single pin with periodic sides forces every pin to shed in step with its neighbours. If the wake stays still here, it could still move in a longer row.
- 2026-12-31: A smoke test found the pressure solver stuck at 1.5e-6 after 1,000 iterations on the thin cells, at 17 s a step. A symmetric smoother fixes it, at 2.7 s a step on two cores with another solve running.
  A full run is about 21,000 steps, or 6 to 7 hours on four cores. The copper mesh still misses the one check on long cells (024), and the script lets that one through for this mesh only.
- 2026-12-31: **The full-mesh run from the cloud is in, on the old mesh, and it has not settled.** After 20 passes the resistance still drifts by 0.43%, with a limit of 0.1%, and 0.9% more heat leaves the copper than enters it. So there is no
  verdict. So far it reads 0.8% below the steady flow it started from, on the same mesh (6.84 against 6.90 K/kW without the interface), and it was still falling slowly. The half-size mesh moved by 0.1%.
- 2026-12-31: The cloud reported 3.2%. That compares with the mirrored cell, which has another mesh. Its script was older than the fix above. The steady start was worked out here from the last lines of its steady log.
  For the wake to explain the miss the drop has to be near 12%. The run on the mesh of 024 is next and may need 40 passes instead of 20.
- 2026-12-31, 20:00, **seen while it runs, not a result**: on the mesh of 024 the wake starts to swing by itself around pass 3. By pass 6 of 20 the resistance has gone from 7.31 to 7.01 K/kW without the interface and is still falling. About 9%
  more heat leaves the copper than enters it, so the copper is still cooling down. A hand estimate from that puts the end near 6.7, or 7.9 with the interface against 7.60 measured. Written down now so that it can be checked later.
- 2026-12-31: Next, set before the end is known: this run goes on to 40 passes, then the same with k-omega SST, as the rule asks when the wake moves the answer by more than 1%. A second mesh and half the time step are still needed for a verdict.
- 2027-01-01, 00:00: **The first 20 passes on the mesh of 024 are in, not settled, so no verdict.** The mean over passes 10 to 20 is 6.68 K/kW, 8.7% below the steady flow it started from (7.31). With the interface that is 7.88 against 7.60
  measured (+3.6%, steady +12%). It misses two checks: the resistance drifts by 1.7% (limit 0.1%) and 3.1% more heat leaves the copper than enters it (limit 1%). Pressure drop 2% above the steady one. Residuals and time step are fine.
- 2027-01-01, 00:00: It went on by itself to 40 passes. At pass 21.9 it reads 6.54, or 7.74 with the interface (+1.9%), and still falls by about 0.015 a pass. The estimate written at 20:00 was 7.9 for the end, so the fall goes further than
  expected. If 40 passes do not settle it, 80 follow, as for the wide pins.
- 2027-01-01, 06:00: **40 passes on the mesh of 024, still no verdict.** The mean over passes 20 to 40 is 6.49 K/kW, 11.2% below the steady flow. With the interface that is 7.69 against 7.60 measured (+1.2%, steady +12%). The heat balance now
  meets its limit (0.7%), and so do the residuals, the time step and the pressure drop. The resistance still drifts by 0.75%, with a limit of 0.1%, because the mean includes the end of the fall.
- 2027-01-01, 06:00: The curve itself is nearly flat. At pass 45.6 it reads 6.45, or 7.65 with the interface (+0.7%), and falls by less than 0.001 a pass. It goes on to 80 passes as written at midnight, so that the mean starts after the fall. The
  heater block (027) would add about 1%.
- 2027-01-01, 06:15: **The two full-size meshes do not agree in time, so the 1% is not to be leaned on.** The cloud took the old mesh to 40 passes (branch `results/wake-full-40`): 6.80 K/kW, 1.3% below its steady start, or 8.00 with the interface
  (+5.3%). The new mesh falls by 11.2%. The cloud run misses the drift limit by a hair (0.11% against 0.1%), and its resistance hardly moves any more, so its wake looks almost still. On the new mesh the flow does swing:
  the largest side velocity moves by 1% around its mean, and as much at pass 45 as at pass 20.
- 2027-01-01, 06:15: So the size of the effect depends on the mesh, and a second size of the new mesh decides more than a longer mean. The run on size 1 is stopped at pass 45 and goes on later. Size 0.7 of the same mesh comes first,
  145,000 cells, 40 passes, without a model and with k-omega SST, about 2 hours each. Written before it starts: within 3% of 6.49 K/kW, the limit of the rule, the two sizes agree. If the coarser one holds the wake still, size 1.4 has to be solved in
  time before anything is said about the miss.
- 2027-01-01, 08:05, **seen while it runs, not a result**: size 0.7 of the new mesh swings as well, from about pass 3 and by the same 1%. At pass 34.6 of 40 it reads 6.62 K/kW against 6.47 for size 1 at the same point, 2.4% apart, with a limit
  of 3%. With the interface that is 7.82 (+2.9%). It still falls by about 0.004 a pass. So the swing is not an accident of one mesh. The finer mesh reads lower, so a still finer one may go lower again.
- 2027-01-01, 10:10: **Size 0.7 of the new mesh, 40 passes, no model:** 6.64 K/kW over passes 20 to 40, 8.9% below its steady start, or 7.84 with the interface (+3.2%). Size 1 gives 6.49 over the same passes, so the two are 2.3% apart, inside the
  limit of 3%. Neither has settled yet: the drift is 0.68% here and 0.75% on size 1. Both go on to 80 passes.
- 2027-01-01, 10:10, **seen while it runs**: k-omega SST in time on size 0.7 switches itself off, with an eddy viscosity of 0.0001 times the water's at pass 23. The flow swings all the same and the resistance follows the run without a model.
  So the swing is resolved by the mesh and the time step, and the model adds nothing to it. Largest y+ 1.5 at one spot and 0.4 on average on this coarser mesh.
- 2027-01-01, 10:10: Order from here: size 0.7 and then size 1 to 80 passes, size 0.7 with half the time step, SST on size 1. Size 1.4 in time takes about a day on the Mac. Its first 20 passes can be compared with the other two pass by pass,
  since all start the same way, and that can run in the cloud.
- 2027-01-01, 12:10: **Size 0.7 with k-omega SST, 40 passes:** 6.67 K/kW over passes 20 to 40, or 7.87 with the interface (+3.5%). That is 0.3% from the run without a model (6.64). Eddy viscosity 0.0001 times the water's at the end, so it stays
  switched off. Drift 0.64%, so not settled, like the other two. Size 1 without a model goes on and is at pass 48: 6.45, flat to the third digit over the last five passes.
- 2027-01-01, 14:45, **a gap in the queue, seen before the runs start**: half the time step is queued for 40 passes. With the full time step, size 0.7 still drifted by 0.68% at 40 passes, with a limit of 0.1%, so the half one will probably miss it
  too, and the rule then gives no verdict. Going on to 80 passes costs about 4.5 hours more. k-omega SST on size 1 is queued for 20 passes and will not settle either (1.7% drift without a model at that point). It can only be compared pass by
  pass. Nothing is added to the queue until Riccardo decides. The limits stay.
- 2027-01-01, 14:55: Riccardo sent two runs to the cloud, both from commit 7f8e8c4 and without a model. Size 0.7 with half the time step goes straight to 80 passes, which closes the gap above, and the 40-pass version is off the queue on the Mac.
  Size 1.4 gets 20 passes. It will not settle in that time. It is compared with sizes 0.7 and 1 pass by pass, each against the steady start on its own mesh.
- 2027-01-01, 16:30: **Both cloud runs crashed within the first pass. No result, and nothing was pushed.** The records are only in the two cloud sessions. Neither was started again.
  Half the time step, size 0.7: the water at the copper wall heats up without limit from about step 20, with a time step of 10 us and a calm flow, and the solver stops at step 61. Size 1.4: the flow itself runs away right after the push to
  one side, and the solver stops at step 5. Its steady start was good (7.3135 K/kW, as in 024).
- 2027-01-01, 16:30: The causes are not proven. For half the time step, the suspect is the step itself: water and copper are solved once each per step, and that exchange may be unstable with small steps on thin cells. The Mac run with the full step
  passes 10 us on the way up and stays at 21 us. The other candidate is the machine. For size 1.4 the suspect is the push. The runs on the Mac also had a hot spot right after it that died out, 5.6 K above the start on size 0.7 and 12.4 K on size 1.
- 2027-01-01, 16:30: **Without half the time step there is no verdict here**, whatever the other runs say. The limits stay. Short tests on copies in the cloud are proposed and wait for Riccardo.
- 2027-01-02: **The same command at the full step does not crash in the cloud.** A test on a copy, asked for by Riccardo, not a result: 673 steps, stopped on purpose at 0.89 of the first pass. Its hot spot after the push (336 K)
  dies out, and the hottest water stays at 317.15 K from step 300 on. The half step crashed on step 61. So the cloud alone does not explain the crash, and the small step stays the main suspect. It is not proven: one run of each, and the mesh was
  split over the four cores differently, because scotch does not repeat itself. The first three time steps are the same in both runs, and the jump in side velocity after the push is not (up to 4.3 and 4.8 m/s, 12 times the mean flow).
  The next test should use the same start and the same split for both steps. Record: branch `results/wake-aligned-0.7-half-step`, `records/wake-aligned-0.7-half-step/`. Still no verdict here.
- 2027-01-01, 17:15: **Size 1.4 gets past the start with a first time step of 0.1 us instead of 1 us.** A test on a copy in the cloud, not a result: 222 steps, 12% of the first pass, same push. The side velocity still jumps to 21.9 m/s, falls below 0.3 m/s within 43 us
  and is at 0.21 m/s at the end. The hottest water is back at 317.03 K from step 50 on, and the pressure residual met its target at every step. The run that crashed was at 593 m/s by step 4. Nothing was pushed from this test.
- 2027-01-01, 17:15: Two steps are proposed and wait for Riccardo. Size 1.4: the 20 passes with this first step, for this size only, about 23 hours. Half the time step: one pass at the full step, then a few hundred steps at half of it from that
  same state and core split, in minutes. If that stays calm, the rough start was the trouble and the 80 passes can start that way. If it heats up again, the small step itself is, and water and copper have to be solved more than once per step.
- 2027-01-01, 17:40: Riccardo agreed to both. Size 1.4 started again in the cloud at 17:36 from its steady warm-up, 20 passes, with the smaller first step for this size only. It starts a little differently from sizes 0.7 and 1, which the comparison pass by pass has to say.
  The short test with half the time step from a calm state runs as well. The 80 passes are not started.
- 2027-01-02: **Half the time step stays calm from a calm start.** The second test on a copy, not a result: one pass at the full step, then on from its checkpoint on the same core split with `maxCo` 0.5. 733 steps of 10.9 us, to 1.5 passes,
  without a crash. Hottest water 317.15 K and hottest copper 317.96 K throughout, largest side velocity 0.20 m/s. So the small step alone is not the cause. By the reading written at 17:15 on 1 January, the rough start was the trouble and
  the 80 passes can start from a calm checkpoint. One gap stays: the crashed run had another core split, and that one was not tried from a calm start. On the same split the full step repeats to every logged digit, so the split is what
  makes runs differ. The 80 passes are not started and wait for Riccardo. Same record. Still no verdict here.
- 2027-01-02, **written before the solve: the 80 passes at half the time step start from a calm checkpoint** (Riccardo). Size 0.7, no model, commit 7f8e8c4. Pass 1 is the one of the test, at the full step and with the push. From its
  checkpoint the run goes on with `maxCo` 0.5 on the same core split, to the end of pass 80. So 79 passes are at half the step. The mean is taken over passes 40 to 80, as always, so pass 1 is not in it. No limit changes.
  One check will be missed whatever happens: the script wants the peak Courant number of the whole series below 0.75, and pass 1 ran at 1. It is reported as missed, with the peak of the half-step part beside it. Whether that counts is
  for Riccardo. About 11 hours in the cloud. A table goes to the branch every 10 passes, marked UNFINISHED. It is not a result.
- 2027-01-01, 18:40, **decided before any result of this run is in** (Riccardo): the check on the size of the time step leaves out the first 16 ms of the half-step run, which used the normal step to get past the rough start. From there on no step
  may move the water by more than 0.75 of a cell, the same limit as before. All other checks stay. Those 16 ms are not in the average, which covers the last 0.64 s. It goes into the script with a test when the run is in, because the
  queue on the Mac is using that script.
- 2027-01-01, 18:40: This question covers the highest flow only. The two lower flows are 028.
- 2027-01-01, 20:06: **Size 1 has settled: 7.65 K/kW with the interface against 7.60 measured (+0.7%).** New mesh, no turbulence model, 3.85 L/min, 80 passes, which is 1.28 s of flow. The mean covers the last 0.64 s. Plate alone 6.452 K/kW,
  11.7% below the steady flow it started from (7.311), so the moving wake is worth 0.86 K/kW. That is close to the 0.9 written down before the first solve.

  | Check | Value | Limit |
  |---|---|---|
  | Drift, resistance and pressure drop | 0.037% and 0.002% | 0.1% |
  | Flatness over the last tenth | 0.005% and 0.001% | 0.1% |
  | Heat balance | 0.02% | 1% |
  | Residual | 5.0e-9 | 1e-8 |
  | Peak Courant number | 1.02 | 1.5 |

  After 40 passes it read 6.493 and had not settled, so the second half took off another 0.6%.
- **Still no verdict.** Size 0.7 has to settle as well: its 40 passes read 6.644 and were still falling, and size 1 is 2.9% below that, just inside the limit of 3%. Its 80 passes run on the Mac now. Half the time step is at work in the cloud.
  The finer mesh reads lower, so size 1.4 could still move the answer. A fall as large as the last one would leave it about 2% below the measurement, far inside the 10%.
- 2027-01-01, 20:45: **The copper temperature of the size 1 run was read step by step, because the lowest flow of 028 failed there.** Over all 80 passes the hottest copper only falls, from 317.91 to 317.62 K, and after the start no water is hotter than it. So the settled result of size 1 does not carry that fault. Size 0.7 is clean up to pass 49.
- 2027-01-01, 22:40: **Size 0.7 took its 80 passes and just misses one check, so it is not settled.** New mesh, no turbulence model, 3.85 L/min, 1.28 s of flow, the mean covers the last 0.64 s. It reads 7.80 K/kW with the interface against 7.60 measured (+2.7%), and 6.602 for the plate alone.

  | Check | Value | Limit |
  |---|---|---|
  | Drift, resistance and pressure drop | **0.144%** and 0.027% | 0.1% |
  | Flatness over the last tenth | 0.032% and 0.005% | 0.1% |
  | Heat balance | 0.06% | 1% |
  | Residual | 5.0e-9 | 1e-8 |
  | Peak Courant number | 1.04 | 1.5 |

  The limit stays. After 40 passes the drift was 0.68%, so it is fading.
- **The two mesh sizes differ by 2.3% without the interface** (6.602 on size 0.7, 6.452 on size 1). That is inside the 3% of the rule, and it does not count until size 0.7 has settled. Still no verdict. The next length the script offers is 160 passes, about 5 more hours on the Mac. That run is not in the queue, so it waits for Riccardo.
  The half step in the cloud has 80 passes on the same mesh and may miss the same check.
- 2027-01-02: **Riccardo stops new pin runs once 022 and 020 have their verdicts.** The 160 passes at size 0.7 still belong to this verdict and wait for 030. If 030 says the runs have to be repeated without the cap, that is over 6 hours of solving, so Riccardo is asked first.
- 2027-01-02, 01:25: 030 is in. The cap moves the steady slim plate by 0.24% at this flow, so nothing here has to be repeated for it. **Size 0.7 goes on to 160 passes** on the Mac, after the run with k-omega SST, as Riccardo approved. The rule and the limits stay. It is the last length the script offers.
- 2027-01-02, 03:15, **unfinished readings, not results: the finer mesh, size 1.4, follows size 1.** Cloud, 5 of 20 passes, about 1.9 hours a pass, so the end is Sunday morning. Each size is compared with the steady flow it started from, on its own mesh:

  | Pass | Size 0.7 | Size 1 | Size 1.4 |
  |---|---|---|---|
  | 1 | -0.2% | -0.2% | -0.3% |
  | 3 | -0.4% | -0.5% | -0.5% |
  | 4 | -0.9% | -1.3% | -1.4% |
  | 5 | -1.8% | -2.5% | -2.7% |

  The wake starts to swing in the same pass on all three. The gap from size 1 to 1.4 is 0.2 points at pass 5, and from 0.7 to 1 it is 0.7. So far nothing says that a finer mesh ends somewhere else, but most of the fall is still to come.
- 2027-01-02, 04:25: **Size 1 with k-omega SST, 20 passes, in, not settled, as expected.** New mesh, 3.85 L/min, mean over passes 10 to 20: 7.84 K/kW with the interface against 7.60 measured (+3.1%), 6.636 for the plate alone.

  | Check | Read | Limit |
  |---|---|---|
  | Drift, resistance and pressure drop | **1.95%** and **0.38%** | 0.1% |
  | Flatness over the last tenth | **0.36%** and 0.07% | 0.1% |
  | Heat balance | **3.5%** | 1% |
  | Residual | 5.0e-9 | 1e-8 |
  | Peak Courant number | 1.02 | 1.5 |

- **It follows the run without a model pass by pass.** Over passes 10 to 20 it is 0.6% lower, and never more than 0.75% in any pass. The run without a model read 7.88 over the same passes and ended at 7.65 after 80. The turbulence model is off: its eddy viscosity is at most 0.06% of the water's at the end, and 0.003% on average.
- **A gap in the verdict, for Riccardo.** By the letter of the rule the run with k-omega SST decides and the one without a model is the control. Neither SST run has settled (size 0.7 after 40 passes, size 1 after 20). So 022 cannot pass by the letter, even if half the time step and the 160 passes come in clean.
  Taking size 1 with SST to 80 passes would be about 14 hours on the Mac, plus a few hours for size 0.7. The other way is to let the settled runs without a model decide, because the model is off. That is a change of the rule after results were seen, so it is not made here and would have to be stated next to the verdict.
- 2027-01-02, 03:45: Size 0.7 went on from pass 80 towards 160 on the Mac. It was at pass 90 at 04:21.
- 2027-01-02, 12:38 UTC: **Half the time step is in and settled.** New mesh, size 0.7, no turbulence model, 3.85 L/min, 80 passes in the cloud, mean over passes 40 to 80: 7.69 K/kW with the interface against 7.60 measured (+1.2%), 6.491 for the plate alone, 11.3% below its steady start.
  Pass 1 used the full step and the push, passes 2 to 80 half the step from that checkpoint.

  | Check | Read | Limit |
  |---|---|---|
  | Drift, resistance and pressure drop | 0.058% and 0.0001% | 0.1% |
  | Flatness over the last tenth | 0.008% and 0.0002% | 0.1% |
  | Heat balance | 0.04% | 1% |
  | Residual | 5.0e-9 | 1e-8 |
  | Peak Courant number after the first 16 ms | 0.51 | 0.75 |
  | The same over the whole run | **1.02** | 0.75 |

  The last line is missed by pass 1 only. By the decision of 1 January, 18:40, the line above it counts. The script does not know that yet and prints "not settled". The change with its test is still to be made.
- **Against the full step on the same mesh it is 1.7% lower** (6.491 and 6.602), with a limit of 3%. That does not count until the full step has settled, which is what the 160 passes are for. The faults of 029 do not show in this run: no water hotter than the
  copper after pass 1, mass error below 1e-12, no growing jitter. Still no verdict here. Record and table: `records/wake-aligned-0.7-half-step/`.
- 2027-01-02, 05:10: **The script now knows the decision of 1 January, 18:40.** The largest Courant number after the first pass is saved next to the one of the whole run, and only a first pass of up to 16 ms before the mean may be left out. With it the half step counts as settled.
  The script also prints the last part of the rule in one place: both meshes and both time steps settled and within 3%, then within 10% of the measurement. Today it says no verdict, because the full step on size 0.7 has not settled.
- **Seen while it runs, not a result: the full step on size 0.7 does not level off, and will probably miss the drift check at 160 passes too.** Mean of single passes, K/kW without the interface:

  | Pass | Size 0.7, full step | Size 0.7, half step | Size 1, full step |
  |---|---|---|---|
  | 20 | 6.704 | 6.714 | 6.576 |
  | 40 | 6.613 | 6.503 | 6.460 |
  | 60 | 6.603 | 6.490 | 6.452 |
  | 80 | 6.591 | 6.489 | 6.451 |
  | 90 | 6.580 | | |
  | 100 | 6.567 | | |

  The half step and size 1 are flat from about pass 55. The full step on size 0.7 was nearly flat around pass 50 and then began to fall again, by now 0.0013 a pass and a little faster each time. It looks as if it sat in a flow that does not last and is on its way to the one the half step found.
  **Written at pass 100:** if that is so, it ends near 6.49, the three runs lie within about 1% of each other, and the mean over passes 80 to 160 still misses 0.1%, because the fall is inside it. If it stops well above 6.49, the time step matters on this mesh.
  160 is the longest length the script offers, and a longer run is not started without Riccardo.
- **On the cost of settling SST.** The rule can also be read so that the half step is asked for with SST as well. Then the 14 hours named at 04:25 are a lower bound.
- 2027-01-02, 06:50, **seen while it runs, pass 132 of 160:** the fall of the full step on size 0.7 is slowing down. 6.567 at pass 100, 6.546 at 120, 6.539 at 132, now 0.0005 a pass. So it may stop near 6.53 and not at 6.49 as written at pass 100. That would leave it 0.7% above the half step and 1.3% above size 1, inside the 3%.
- 2027-01-02, 08:30: **Size 0.7 at the full step took its 160 passes and misses the drift check, by more than at 80 passes.** 2.56 s of flow, mean over the last 1.28 s: 7.75 K/kW with the interface against 7.60 measured (+2.0%), 6.552 for the plate alone.

  | Check | Read | Limit |
  |---|---|---|
  | Drift, resistance and pressure drop | **0.45%** and 0.018% | 0.1% |
  | Flatness over the last tenth | 0.068% and 0.003% | 0.1% |
  | Heat balance | 0.08% | 1% |
  | Residual | 5.0e-9 | 1e-8 |
  | Peak Courant number | 1.04 | 1.5 |

  The mean has the second fall in it, from 6.59 at pass 80 to 6.534 at pass 160. At the end it loses about 0.0001 a pass, so it is nearly flat. It stopped at 6.53 and not at 6.49, so the note of pass 100 was wrong about the level and right about the missed check.
- **Verdict of 022: no verdict.** The last part of the rule, as the script prints it, without a turbulence model:

  | Run | With the interface | Error | Settled |
  |---|---|---|---|
  | Size 1, full step | 7.65 K/kW | +0.7% | yes |
  | Size 0.7, half step | 7.69 K/kW | +1.2% | yes |
  | Size 0.7, full step | 7.75 K/kW | +2.0% | **no** |

  - Between the two meshes 1.5%, between the two time steps 0.9%, limit 3%. Against the measurement at most 2.0%, limit 10%. So every number is inside its limit, and two conditions are not met: size 0.7 has not settled, and the rule lets k-omega SST decide, which has settled on neither mesh.
  - **The question itself has an answer.** The wake moves at this flow, and it is most of the miss: +12% with a still wake, +0.7 to +2.0% when it may swing. It does not move at the two lower flows (028).
  - **Could a finer mesh change it?** A little, and not past 10%. Size 1 reads 1.3 to 1.5% below size 0.7. Another step of that size would end about 0.5% below the measurement. Size 1.4 in the cloud shows it on Sunday.
- **Two ways on, for Riccardo.**
  1. Close it as it is, without a verdict, and say so next to the numbers. No more solving.
  2. Go for the formal pass: size 0.7 to 240 passes, about 5 hours, which would probably just meet the drift check. And either SST to the end, 14 hours or more, or a change of the rule so that the runs without a model decide, made after the results.
  Since the square pins missed (020), a pass here would not change what the page says about pins, and 026 stays unsolved either way.
- 2027-01-02: **Riccardo closes this without a verdict, with the numbers shown and no more solving.** What the rule asks for and does not have: a drift below 0.1% on size 0.7 at the full time step, and a settled k-omega SST run on both meshes.
  What is there: two settled runs, +0.7% (size 1) and +1.2% (size 0.7, half the time step), meshes 1.5% apart and time steps 0.9% apart, with a limit of 3%. Size 1.4 in the cloud finishes on Sunday, is compared and noted here, and does not reopen the question.
- 2027-01-02, 11:45: **One more pass for a moving picture, agreed with Riccardo.** A copy of the settled size 1 run went on for 16 ms on the Mac and saved cuts every 0.2 ms (`surfaces` with cutting planes at 2.5, 4.0 and 4.6 mm, in water and copper). The saved result was not touched.
  The flow comes back to almost the same picture after 10 ms, so the wakes swing about 100 times a second. The clip is `docs/img/pin_flow.mp4`, drawn by `validation/flow_pictures.py --movie`.
- 2027-01-02, 13:30, **unfinished readings, not results: size 1.4 is halfway and still follows size 1.** Cloud, 10 of 20 passes, each size against the steady flow it started from, on its own mesh:

  | Pass | Size 0.7 | Size 1 | Size 1.4 |
  |---|---|---|---|
  | 6 | -2.9% | -3.6% | -3.7% |
  | 8 | -4.5% | -5.3% | -5.5% |
  | 10 | -5.6% | -6.6% | -6.8% |

  At pass 10 the step from size 1 to 1.4 is 0.2 points, and from 0.7 to 1 it is 1.0. Size 1.4 began with a smaller first time step than the other two.
- 2027-01-02, 13:50: **Two gaps in the script closed, found by the review of pull request 53. No number changes.** The rule for the plate did not check that the half time step is really smaller. It is, 10.7 against 21.2 µs, and now the script asks for it.
  A case that was carried on could be labeled with new settings while it kept its old mesh. Now it stops. The saved runs were compared with today's settings: only rounding between machines and one later option that is off.
