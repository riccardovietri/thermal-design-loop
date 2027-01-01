# row-full: FAILED, no result

The whole row of slim copper pins with k-omega SST on the full mesh at 3.847 L/min (investigation 021). Run on a cloud machine from commit `c37ad9a`, code unchanged.
It stopped after 3 h 27 min at iteration 6349 of 7500, before it could write a results file.

**Do not quote a number from this run.** The copper had not converged and the mesh is retired. It was not restarted (Riccardo, 2027-01-01).

## What happened
- Iterations 1 to 6000 ran without errors, with limited diffusion correction in the copper. The copper energy residual stalled at 1.3e-3, against a limit of 1e-6.
- The second stage uses the full correction with 0.99 damping. The copper residual fell at first, then grew about 2.5 times every 30 iterations until a copper temperature went below zero kelvin.
- Flow and pressure stayed steady to the end. The failure is numerical and says nothing about turbulence or the real plate.
- Probable cause: the copper cells lean up to 66 degrees. `docs/notes/DECISIONS.md` (2026-12-24) records the same blow-up on such cells without damping. Here 0.99 was not enough. This was not tested.

## Worth knowing for the next mesh
- Average y+ on the pins and heated floor was 0.958 at iteration 6000, just under the limit of 1. The cover was at 2.04 and the unheated floor at 1.19, which the limit does not count.
- The copper residual was rising by about 60 iterations into the second stage. A look at about 100 would have shown the failure some 250 iterations early.

## Files
- `run.json`: commit, command, machine, times, error, mesh, and the state at iteration 6000.
- `history.csv`: residuals, temperature extremes (K), heated face mean (K) and pressure drop (Pa). Every 50 iterations, then every 5 after 6000.
- `solver_end.txt`: the last two iterations and the exact OpenFOAM error.
- `job.log`: output of the command.
