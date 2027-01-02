# Half the time step on the new mesh

**Status: the 80 passes are RUNNING, started again from a calm checkpoint. 10 of 80 are done. UNFINISHED, no result.**

One slim copper pin in time, aligned mesh, size 0.7, no turbulence model, 3.847 L/min (investigation 022). Cloud, commit `7f8e8c4`, code and limits unchanged.

- **Pass 1 used the full time step** (Courant target 1) and the push to one side. Passes 2 to 80 use half the step (target 0.5), from the checkpoint at the end of pass 1, on the same split over the cores.
- The mean is taken over passes 40 to 80, so pass 1 is not in it.
- The script checks the peak Courant number of the whole series against 0.75. Pass 1 ran at 1, so this check will be missed whatever the rest does. The limit stays and the miss is reported.
- `passes_UNFINISHED.csv` comes every 10 passes: one row per pass with the mean resistance without the interface, the difference to this run's own steady start, and the heat into the water over the heat applied. No number in it may be quoted.

The rest of this page is about the first attempt, which crashed, and the two short tests.

# First attempt: CRASHED, no result

One slim copper pin in time, aligned mesh, size 0.7, no turbulence model, 3.847 L/min (investigation 022). Cloud, commit `7f8e8c4`, code and settings unchanged.
The first attempt left no table and no results JSON, because not one of its 80 passes was finished. It settles nothing, and no resistance from it may be quoted.

| | Half step (`--co 0.5 --passes 80`) | Test at the full step (`--co 1`) |
|---|---|---|
| Outcome | **Crashed on step 61**, at 0.03 of the first pass | No crash. Stopped on purpose after 673 steps, at 0.89 of the first pass |
| Time step | about 10 µs | about 21 µs |
| Hottest water | 317 K, then from step 21 without limit to 197,003 K | 336 K on step 4, back to 317 K by step 80, 317.15 K from step 300 to the end |
| Counts as | a failed run | a test, **not a result** |

    FOAM FATAL ERROR: (openfoam-2406)
    Negative initial temperature T0: -21.42492568
    in file ./src/thermophysicalModels/specie/lnInclude/thermoI.H at line 57.

## What the two runs say
- The same mesh, commit and solver settings run at the full step in the cloud, so the cloud alone does not explain the crash.
- The half step heats up after the push has died down: the largest side velocity is calm, 0.27 m/s and falling, while the hottest water rises on every step. That fits the suspect of 022, that water and copper, solved once
  each per step, feed each other at a small step on thin cells.
- **It is not proven, and the second test below speaks against the step alone.** It is one run of each, and the step was not the only difference:
  - The mesh is split over the four cores by scotch, which gave another split in each run. The steady starts already differ in the sixth digit (317.947 and 317.958 K on the heated face).
  - The container restarted in between, so the processor may differ.
- The start is rough in both. After the push the largest side velocity jumps to 4.3 and 4.8 m/s, about 12 times the mean flow, and both get a hot spot. The first three time steps are the same in both runs and the jumps
  are not. So what follows the push depends on the split.
  The size 1.4 run crashed right there, on step 5.

## Second test: half the step from a calm start
Asked for by Riccardo on 2027-01-02. **Also a test, not a result.** The full step ran to the end of the first pass, 754 steps. From that checkpoint the run went on with `maxCo` 0.5, on the same split over the cores.

| | Crashed run, half step right after the push | Half step from the checkpoint after one pass |
|---|---|---|
| Steps | 60, crashed on the next | **733, no crash**, ended at 1.5 passes as planned |
| Time step | about 10 µs | 10.86 to 10.99 µs |
| Hottest water | 197,003 K | 317.15 K throughout |
| Hottest copper | 6,125 K | 317.96 K throughout |
| Largest side velocity | 4.3 m/s on step 4 | 0.194 to 0.200 m/s |

- **The small step alone does not cause the crash.** This changes the reading above. With this split and a calm flow it runs 12 times as many steps as the crashed run without any heating.
- Investigation 022 said before the test how to read it: if it stays calm, the rough start was the trouble and the 80 passes can start that way.
- One gap stays. The push and the split of the crashed run, each alone or together with the small step, are not told apart: the crashed run had another split, and that one was not tried from a calm start.
- On the same split the run repeats itself. Steps 1 to 673 of the full step came out the same to every logged digit. So the differences between runs come from the split and not from chance in the solver.

## Files
- `run.json`: the commands, times, mesh, and what was and was not the same.
- `steps.csv`: each time step of the crash, and of the two tests the first 100 and then every tenth. Time step, side velocity, temperatures (K) and heat into the water (W).
- `solver_end.txt`: the last steps of the crash and the exact error.
- `job.log`: output of the crashed command.

The fields and full logs were only on the cloud machine.
