# Slim pins in time at the lowest flow: CRASHED, no result

One slim copper pin in time, aligned mesh, size 0.7, no turbulence model, 0.962 L/min (investigation 028). Cloud, commit `6dfea2c`, code, settings and limits unchanged, nothing else running.
The solver stopped on step 25, at 0.5 ms, or 0.8% of the first of 40 passes. There is no results JSON and no mean resistance. It was not started again.

    FOAM FATAL ERROR: (openfoam-2406)
    Negative initial temperature T0: -49729862.0499
    in file ./src/thermophysicalModels/specie/lnInclude/thermoI.H at line 57.

## What happened
- **The steady start was good:** 13.83 K/kW, or 15.03 with the interface, against 16.06 measured (-6.4%). That is a steady number and not the answer to 028.
- **The push:** the largest side velocity jumped to 1.21 m/s on step 4, 13 times the mean flow, and was back at 0.08 m/s on step 6. From then on it stayed below 0.18 m/s.
- **The heating:** the hottest water was back at 317.11 K on step 4. From step 10 it rose on every step without limit, at a calm flow: 319 K on step 10, 386 K on step 16, 1,699 K on step 20, 905,618 K on step 23.
- **The time step** was still growing by up to 20% a step. It was 6 us when the heating began and 63 us on the last full step. The Courant number had not reached its target of 1.
- The pressure residual met its target on every step.

## What it does and does not say
- It looks like the crash at half the time step in 022: a calm flow, and water that heats up without limit.
- At the highest flow the full step levels off near 21 us. At this flow the same Courant target allows a longer one, and this run went to three times that. The heating began before, at 6 us, so a long step alone does not explain the start of it.
- **The cause is not proven.** It is one run. The push, the split over the cores and the time step are not told apart. Where the hot spot sits was not looked at.

## Files
- `run.json`: the command, commit, machine, mesh and settings.
- `steps.csv`: all 24 finished steps. Time step, side velocity, temperatures (K), heat into the water (W).
- `solver_end.txt`: the last steps and the exact error.
