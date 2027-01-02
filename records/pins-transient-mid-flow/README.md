# Slim copper pins in time, middle flow: CRASHED, no result

One slim copper pin, aligned mesh, size 0.7 (156,672 cells), no turbulence model, 2.446 L/min, 80 passes at the full time step (investigation 028). Cloud, commit `6dfea2c`, code, settings and limits unchanged.
The solver stopped on step 20, at 0.008 of the first pass. Nothing was averaged, so there is no row in the results JSON and no verdict. It was not started again.

    FOAM FATAL ERROR: (openfoam-2406)
    Negative initial temperature T0: -9841.22891429
    in file ./src/thermophysicalModels/specie/lnInclude/thermoI.H at line 57.

| Step | Time step | Largest side velocity | Hottest water |
|---|---|---|---|
| 1 | 1.2 µs | 0.12 m/s | 317.3 K |
| 4 | 2.1 µs | 3.35 m/s, after the push | 317.3 K |
| 12 | 8.9 µs | 0.17 m/s | 318.6 K |
| 15 | 15 µs | 0.23 m/s | 319.5 K |
| 16 | 18 µs | 0.28 m/s | 341.9 K |
| 17 | 22 µs | 0.36 m/s | 435.1 K |
| 18 | 25 µs | 0.50 m/s | 1,485 K |
| 19 | 28 µs | 0.74 m/s | coldest water -9,841 K |

- The steady flow it started from reads 8.78 K/kW, or 9.98 with the interface, against 9.51 measured (+4.9%). That is the steady solve, not the answer to 028.
- The pressure residual met its target on all 19 finished steps, and the largest Courant number was 0.83 on step 19. `checkMesh` found only the long copper cells known from 024.
- The cause is not proven. The water heats up after the jump in side velocity has died down, like the half-step crash of 022, but here at the full step.

## Files
- `run.json`: command, mesh, setup and the steady start.
- `steps.csv`: each time step. Time step, side velocity, temperatures (K) and heat into the water (W). Step 20 has no temperatures, because the solver stopped in it.
- `solver_end.txt`: the last steps and the exact error.
- `job.log`: output of the command.

The fields and full logs were only on the cloud machine.
