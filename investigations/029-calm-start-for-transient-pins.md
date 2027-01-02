---
title: Why do transient pin solves heat up by themselves at the start?
question: Four transient solves of the slim pins crashed within their first 61 steps. Which start avoids it without changing what is averaged?
could_change: Whether the lower flows (028) and finer meshes can be solved in time at all, and how every later transient run starts
status: answered
answered: 2027-01-01
answer: Two faults. A setting for steady solves turned the mass error of the first steps into heat, and the wall temperature in the copper was one solve old, which makes noise grow at long time steps. With both changed, both lower flows run clean
decision: The lower flows are solved with the start called stable, which carries both changes (028)
rule_set: 2027-01-01
rule: >-
  One pass each at 2.446 and 0.962 L/min, size 0.7 of the mesh of 024, no turbulence model, with three starts in this order: as now, a first time step of 0.1 us, and no push to one side. A start is calm if the pass ends and, in its second
  half, no water is more than 0.1 K hotter than the hottest copper. The first start in that order that is calm at both flows is used for 028. If none is, 028 waits and the cause has to be found first.
plan:
  decides: The start for 028. Nothing is read off these tests about cooling, one pass is far too short for that
  hand: Heat enters through the copper, so water hotter than the hottest copper, 318 K, cannot be real
  flow: As in 028
  mesh: As in 028, 156,672 cells
  known: The start as now crashed at both flows on step 20 and step 25, so the first two tests have to repeat that
elsewhere:
  - {job: "Six tests of one pass each, to find a start that does not crash. About 1 h", where: Claude cloud, branch: results/pin-start, state: in,
     cmd: uv run python validation/pin_start_check.py --run, results: [validation/pin_start_check.json], inputs: [], hours: 1, docker: true}
  - {job: "Second round, the crash at the start, 2.446 L/min, two starts, each with and without the bounded form", where: Claude cloud, branch: results/pin-heat-start, state: in,
     cmd: uv run python validation/pin_heat_check.py --run start start-push, results: [validation/pin_heat_check.json], inputs: [], hours: 1, docker: true}
  - {job: "Second round, the slow failure at 0.962 L/min: as now, without the bounded form, three solves per step", where: Claude cloud, branch: results/pin-heat-late-1, state: in,
     cmd: uv run python validation/pin_heat_check.py --run late-1, results: [validation/pin_heat_check.json], inputs: [], hours: 1.5, docker: true}
  - {job: "Second round, the slow failure at 0.962 L/min: as now, copper capped, water not capped, short step", where: Claude cloud, branch: results/pin-heat-late-2, state: in,
     cmd: uv run python validation/pin_heat_check.py --run late-2, results: [validation/pin_heat_check.json], inputs: [], hours: 1.5, docker: true}
  - {job: "Third round, the wall temperature worked out again after every step, 0.962 L/min, against the method as now", where: Claude cloud, branch: results/pin-wall-alone, state: in,
     cmd: uv run python validation/pin_heat_check.py --run late-3, results: [validation/pin_heat_check.json], inputs: [], hours: 1, docker: true}
  - {job: "Third round, the whole setting for 028 with its own start, 0.962 L/min for 4 passes and 2.446 L/min for 1", where: Claude cloud, branch: results/pin-wall-both-flows, state: in,
     cmd: uv run python validation/pin_heat_check.py --run low mid, results: [validation/pin_heat_check.json], inputs: [], hours: 1, docker: true}
---

Every transient run starts from the steady flow, with a push to one side in a small box behind the pin. The push sets the speed of the water in that box, close to the wall, and does not conserve mass.

| Run | Flow, L/min | Size | Stopped on step |
|---|---|---|---|
| 022, cloud | 3.847 | 1.4 | 5 |
| 028, cloud | 2.446 | 0.7 | 20 |
| 028, cloud | 0.962 | 0.7 | 25 |
| 022, half the time step, cloud | 3.847 | 0.7 | 61 |

- 2027-01-01: **The runs that survive have the same false heat, and it dies out.** Read from the Mac logs at 3.847 L/min: right after the push the hottest water is at 322.8 K on size 0.7 and at 329.5 K on size 1, while the hottest copper is at
  317.9 K. After 21 and 29 steps the water is colder than the copper again and stays so, as far as the first 2,570 steps were read. The means of 022 leave out the first half of a run, so this does not touch them.
- **Not proven yet:** that the push is the cause. The tests with a smaller first step and without the push are there to tell.
- Without a push the wake may need longer to begin swinging. The test prints the side velocity at the end of the pass, and 028 keeps its own check that the mean has settled.
- 2027-01-01: Sent by Riccardo, started at 18:58 in the cloud. It is the first job that uses `investigations/job.py`.
- **If no start is calm,** the next idea comes from the session that ran the lowest flow: cap the time step until the push has died down, then go on from that calm state. There the step grew to 63 us, three times what the highest flow settles
  at, but the heating had begun at 6 us. It is not part of this test and needs a dated plan first.
- 2027-01-01: **The answer is the small first step.** One pass each, 51 minutes in the cloud, `validation/pin_start_check.json`:

  | Start | 2.446 L/min | 0.962 L/min |
  |---|---|---|
  | as now, first step 1 us | crashed on step 19 | crashed on step 30 |
  | first step 0.1 us | calm, water never hotter than the copper | calm in the second half, but the hottest water passed 900 K before that |
  | no push | crashed on step 9 | calm |

  By the rule 028 uses the small first step at both flows (`--start small-step`).
- **The push is not the only cause.** Without it the middle flow crashed even sooner, with a first step of 1 us. So the jump from the steady solve to a first step that is too long is enough by itself.
- **What is left over at the lowest flow.** The false heat begins near step 19 at a step of 3 us, peaks at 929 K and warms the hottest spot of the copper by up to 17 K or more for a moment. In the second half of the pass the hottest water is 0.79 K below the hottest copper, the
  same as without a push. The copper keeps its real heat capacity, so heat left in it fades in about a second (estimate). The average of 028 leaves out the first 20 of 40 passes, 1.3 s, and its drift check would show what stays. If that check is missed there, this is the first suspect. Why the heat appears is still not known.
- 2027-01-01, 20:35: **Opened again. The small first step is not a reliable start.** The long run of 028 at 2.446 L/min used it and crashed on step 36, after 0.24 ms of flow. The test here was calm at the same flow for a whole pass, 752 steps. The settings on
  record are the same except for the end time. Both runs made their own steady solve first. Their side velocity agrees to 11 digits on step 1 and is 0.51 against 0.30 m/s on step 2, then 8.5 against 0.5 m/s on step 4. So the same start can go either way,
  and one calm test did not show that it holds. That was the weak point of the rule: it asked for one test per flow.
- In the crashed run the water had cooled to 317.3 K again by step 26. It then ran away once the time step had grown past about 14 us, to 689 K on step 31 and 195 million K on step 35. Why two equal runs differ is not known. A different split over the four cores is a suspect, not checked.
- 2027-01-01, 20:40: **The lowest flow failed as well, and there the start was not the trouble.** With the small first step it ran 5,661 steps, into pass 9 of 40, and stopped on "Negative initial temperature". The flow was calm to the end: the largest side velocity
  stayed at 0.054 m/s and the mean water temperature at 311.58 K. The hottest copper left its normal range (317.9 K) at 0.376 s, in pass 6, and the swings then grew until the crash at 0.532 s. The time step was 94 us throughout.
- **What the failures share is the temperature solve, not the flow.** At the middle flow the water ran away when the step had grown past 14 us. Water and copper are solved once each per time step, one after the other. That exchange is the suspect, not proven.
- **The saved runs at the highest flow show no sign of it.** Every step in the logs on the Mac was read: size 1 without a model over all 80 passes at 14.6 us, size 0.7 without a model to pass 49 and with SST to pass 40, both at 21 us. After the start the copper stays between 313.7 and 318.0 K and its hottest point only falls.
- 2027-01-01, 21:20: **There are two faults, not one.** Riccardo gave the go-ahead to look for the cause in the cloud.
  - **The crash near the start comes with lost mass in one cell.** In the last steps of the middle flow the mass error that the solver prints is 3.2e-7 of all the water, and its sum over the cells equals its total. So it sits in one cell. The solver pins the pressure
    in one cell, the first one of the first core, and what the pressure solve leaves over ends up there. That cell depends on the split over the cores, which would explain why two equal runs differ. In the runs that go well the error is down to 1e-12 by step 30 and stays there.
  - **Our settings turn that lost mass into heat.** The energy equation uses the form `bounded`, which takes `h div(phi)` out. That is right in a steady solve. In a transient one the density already carries the mass error, so it is taken out twice. By hand, a loss of 89% of the
    mass of a cell in one step heats it 12 times per step, which is the rate in the log. The transient example cases of OpenFOAM do not use this form. The size of the pinned cell in the cloud is not known, so this is a fit and not yet a proof.
  - **The slow failure at the lowest flow is another one.** Its mass error was 1e-12. A copy of the temperature equations in Python on the real mesh showed no growth, neither for the copper alone nor with the water in a frozen flow. So the first idea, the copper setting that
    is not capped, is not supported, and the copy leaves something out.
  - **022 is not touched.** In its settled runs the mass error is 1e-12 from step 30 on and the jitter from step to step is flat over all passes.
- **Second round, written before it runs.** `validation/pin_heat_check.py`. Inside a group every test starts from the same steady flow on the same core split and changes one thing. Each step prints the largest jump in temperature from step to step, so growth shows long before a crash.
  - `start` and `start-push`, 2.446 L/min, one pass: as now, and without `bounded`. If the first crashes and the second ends with no water hotter than the copper, `bounded` is the cause. If both crash, it is not.
  - `late-1` and `late-2`, 0.962 L/min, four passes: as now, without `bounded`, water and copper solved three times per step, copper capped, water not capped, and a step of 21 us for one pass. The test as now has to show growth of more than 0.1% per step in its second half, or the group says nothing.
    The change that takes the growth away points to the cause.
  - Nothing here is a result about cooling. A setting that changes goes into 028 as a dated line before 028 runs again, and the full steady and transient checks stay as they are.
- 2027-01-01, 21:55: **The crash at the start is explained: the setting `bounded` makes the false heat.** Cloud, `validation/pin_heat_check.json`, 2.446 L/min, each pair from the same steady flow on the same core split:

  | Start | As now | Without `bounded` |
  |---|---|---|
  | no push, first step 1 us | crashed on step 11, water up to 6,345 K | whole pass, 734 steps, water never above 317.31 K |
  | push, first step 1 us | whole pass, but water up to 419 K near the start | whole pass, 739 steps, water never above 317.30 K |

  This meets what was written before the test: the first crashes, the second ends with no water hotter than the copper (318.1 K). The mass error is still there in the first steps without `bounded` (up to 1.2e-6), and it no longer turns into heat. In all three passes that ended it is 1e-12 at the end.
- At the end of the pass the temperature jitter of the two runs with the push agrees within 2%. So once the start has died out, both forms give the same solve, as they should without a mass error.
- The side velocity still jumps to about 5 m/s in the first steps. That comes from the lost mass and dies out. The mean leaves out the first half of a run.
- The slow failure at 0.962 L/min is still open, `late-1` and `late-2` are running.
- 2027-01-01, 22:40: **The slow failure comes from the copper, and only at a long time step.** Cloud, 0.962 L/min, four passes at about 95 us per step unless noted. The jitter is the largest jump in temperature from step to step:

  | Change | Growth per step, end of the run | Jitter in the copper at the end |
  |---|---|---|
  | as now, two runs on two machines | +0.23% and +0.23% | 0.013 and 0.018 K, rising |
  | without `bounded` | +0.23% | 0.013 K, rising |
  | water not capped | +0.22% | 0.014 K, rising |
  | water and copper solved three times per step | +18% | crashed on step 131 |
  | copper capped | flat from about step 1,000 on | stays near 0.01 K, does not die out |
  | step of 21 us, one pass | -0.16% | 5e-10 K, rounding noise |

  The test as now grew by more than 0.1%, so the group counts. In all of them the largest jitter of the copper sits in the thin cells at the sharp tips of the pins. `bounded` has nothing to do with this one. The cap in the copper only holds the noise down.
- **The cause: next to the wall, the copper uses a wall temperature that is one solve old.** Read in the source of OpenFOAM v2406: the wall temperature is worked out when a solve is set up, the solve gives a new one, and the update of the material data then puts the older value back.
  The slope correction of the next step uses that value. In the tip cells, whose centre is 0.58 um from the wall, this makes the noise swing with a growing size.
  - The copy of the equations in Python had used the new wall temperature, which is why it showed nothing. With the old one the copper alone grows at the same tips: -0.11% per step at 50 us, +0.25% at 70 us, +1.0% at 94 us. With the new one it is stable at every step tried, from 15 to 94 us.
  - Checked in OpenFOAM itself, five steps on one core: after each step the stored wall value is off by up to 1.7 mK. With the new code below it agrees to 6e-11 K.
  - **With the water included the rate fits too.** Water and copper together, 1,500 steps of 94.7 us, no cap: +0.21 to +0.28% per step with the old wall temperature, rising slowly along the run, at the same tips, against +0.22 to +0.23% in the cloud. With the new one the noise is still falling at the end, and is eight orders of magnitude smaller by then.
  - **Not explained yet:** the copy does not show the crash with three solves per step. That setting is not used in any run.
- **What this says about 022:** its runs use steps of 14 to 21 us on sizes 0.7 and 1, and their jitter is flat. The limit of 50 to 70 us was worked out for size 0.7 only. 2.446 L/min steps at 35 us, below it.
- **Third round, written before it runs.** The new start `stable` is the small first step with two changes: no `bounded` in the water, and the wall temperature worked out again after every step. Neither changes what a settled solve converges to. It is an option of its own, so all saved runs keep their settings.
  - `late-3`: as now against the fresh wall temperature alone, same flow, same core split. The cause is confirmed if the first grows by more than 0.1% per step again and the jitter of the second is below 1e-5 K at the end and not growing. If the second grows too, this is not the cause.
  - `low` and `mid`: the whole setting with the start of 028, push included, at both flows. Each has to end, with the jitter at the end below 1e-3 K and not growing, and no water more than 0.1 K hotter than the hottest copper in the second half.
  - If all of that holds, 028 runs both flows again with `--start stable`, as Riccardo agreed. If not, 028 waits.
- 2027-01-01, 23:40: **The cause of the slow failure is confirmed in the solver.** `late-3`, cloud, 0.962 L/min, 2,738 steps of up to 95 us, same start, flow and core split. As now the noise grows by 0.24% per step, to 0.020 K in the copper. With the wall temperature worked out again after every step it does not grow:
  4.5e-9 K in the copper and 9.0e-6 K in the water at the end. The limit was 1e-5 K, so the water is only just below it. Its noise is flat over the whole run and sits in the middle of the flow and not at a wall. Both runs end at the same temperatures, 317.9170 K in the copper and 317.1263 K in the water.
- 2027-01-01, 23:50: **The whole setting holds at both flows, so 029 is answered.** Cloud, start `stable` with the push, as 028 uses it:

  | | 0.962 L/min, 4 passes | 2.446 L/min, 1 pass | Limit |
  |---|---|---|---|
  | Ended | yes, 2,745 steps | yes, 752 steps | has to end |
  | Noise at the end, water and copper | 9.5e-6 and 1.6e-8 K | 3.3e-4 and 2.2e-6 K | 1e-3 K |
  | Growth per step, water and copper | -0.02 and -0.17% | -0.39 and -0.42% | not growing |
  | Hottest water of the whole run, hottest copper at the end | 317.27 and 317.90 K | 317.40 and 318.10 K | water at most 0.1 K hotter |

- **What this does not show:** four passes and one pass are short against the 40 and 80 of 028. The old fault grew from the first passes on, and here the noise falls, so it should not come back. The long runs are the real test.
