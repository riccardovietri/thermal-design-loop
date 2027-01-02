---
title: Why do transient pin solves heat up by themselves at the start?
question: Four transient solves of the slim pins crashed within their first 61 steps. Which start avoids it without changing what is averaged?
could_change: Whether the lower flows (028) and finer meshes can be solved in time at all, and how every later transient run starts
status: waiting
needs: Riccardo's go-ahead for a second round of six short tests, about 1 h in the cloud. The start found in the first round crashed when it was used again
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
- **Proposed second round, not agreed and not started.** At 2.446 L/min, one pass each, size 0.7, three fresh runs per start, each with its own steady solve. All three have to be calm by the check above. Three calm runs make a start likely, not certain.
  1. No push and a first step of 0.1 us. The first round never tried the two together: without the push, its first step was 1 us.
  2. The push and a first step of 0.1 us, with water and copper solved three times per step instead of once.

  The first is preferred if both are calm, because it changes no equation setting. Without a push the wake may start to swing late, so the side velocity has to be read as well. About 10 minutes each, 1 h in all.
