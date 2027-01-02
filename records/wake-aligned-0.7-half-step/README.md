# Half the time step on the new mesh: CRASHED, no result

One slim copper pin in time, aligned mesh, size 0.7, no turbulence model, 3.847 L/min (investigation 022). Cloud, commit `7f8e8c4`, code and settings unchanged.
There is no `passes.csv` and no results JSON, because not one of the 80 passes was finished. Nothing here settles anything, and no resistance from it may be quoted.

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
- **It is not proven.** It is one run of each, and the step was not the only difference:
  - The mesh is split over the four cores by scotch, which gave another split in each run. The steady starts already differ in the sixth digit (317.947 and 317.958 K on the heated face).
  - The container restarted in between, so the processor may differ.
- The start is rough in both. After the push the largest side velocity jumps to 4.3 and 4.8 m/s, about 12 times the mean flow, and both get a hot spot. The first three time steps are the same in both runs and the jumps
  are not. So what follows the push depends on the split.
  The size 1.4 run crashed right there, on step 5.

## What would separate the causes (not started)
Run both steps from the same start and with the same split. A half step started from a calm point of a full-step run would also take the push out of it.

## Files
- `run.json`: both commands, times, mesh, and what was and was not the same.
- `steps.csv`: each time step of the crash, and of the test the first 100 and then every tenth. Time step, side velocity, temperatures (K) and heat into the water (W).
- `solver_end.txt`: the last steps of the crash and the exact error.
- `job.log`: output of the crashed command.

The fields and full logs were only on the cloud machine.
