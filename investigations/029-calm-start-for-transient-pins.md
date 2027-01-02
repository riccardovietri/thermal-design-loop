---
title: Why do transient pin solves heat up by themselves at the start?
question: Four transient solves of the slim pins crashed within their first 61 steps. Which start avoids it without changing what is averaged?
could_change: Whether the lower flows (028) and finer meshes can be solved in time at all, and how every later transient run starts
status: waiting
needs: Riccardo's go-ahead for two tests in the cloud, about 2.5 and 3.5 h side by side. Both runs of 028 failed with the start found in the first round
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
- **Proposed second round, not agreed and not started.** Two tests at 0.962 L/min, size 0.7, 12 passes each, because that is past the crash in pass 9. One change each, on one cloud machine each:
  1. Water and copper solved three times per step instead of once. About 2 to 2.5 h (estimate).
  2. The time step held at 20 us or less, which the highest flow has survived for 49 passes. About 3.5 h (estimate).

  A test passes if the copper stays within 0.5 K of its range in pass 1. If only the first passes, the exchange is the cause. If only the second does, the step is too long for this method at low flow. The middle flow then needs the same change, tried from three fresh starts, because its start can go either way.
