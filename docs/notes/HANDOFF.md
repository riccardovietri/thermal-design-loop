# Where the work stands

For whoever picks this up next, person or agent. It is rewritten, not added to, so it only says what is true now. The findings are in [investigations](../../investigations/README.md) and the choices in
[DECISIONS.md](DECISIONS.md). If this page disagrees with them, they are right.

**Last written: 2027-01-01, 06:20.** Branch `feat/pin-mesh-sst`. No pull request yet. `main` and the page wait for a review by Riccardo.

## In one paragraph
Straight fins agree with their measured plate within 8%, and the heater block of the test explains most of what is left (027). Slim pins read 12% too warm at the highest flow on a mesh that no longer moves the answer (024). Water
properties, inlet turbulence and a steady k-omega SST model are not the reason (023). Solved in time on the new mesh, the wake swings and the miss shrinks to about 1%.
On the old mesh it hardly moves and 5% is left. So the effect depends on the mesh, and there is no verdict (022).

## Running
One whole pin in time, 3.85 L/min, on Riccardo's Mac, in this order. The first two take about 2 hours each:

    R="uv run python validation/level3_diamond_pins_transient.py --run --aligned"
    $R --mesh 0.7 --model laminar --passes 40
    $R --mesh 0.7 --model sst --passes 40
    $R --mesh 1 --model laminar --passes 80    # 40 are saved, and it goes on from pass 45
    $R --mesh 1 --model sst --passes 40

- Before starting anything: `docker ps`. A solve goes on in its container when the command that started it is stopped. Wait for it, then give the same command again. It carries on from the last pass, or only reads the result.
- One four-core solve at a time. The Mac has to be plugged in.
- The case folders are in `runs/`, which is not in git. If they are gone, the solve starts from zero (about 5 hours for 20 passes).
- The old mesh is done in the cloud (40 passes, `results/wake-full-40`, saved here as well). Nothing else is needed from it.

## Next, in this order
1. Compare sizes 0.7 and 1 in time. If they are more than 3% apart, solve size 1.4 in time before saying anything about the miss. A verdict also needs half the time step.
2. The rest of 024: low flow at size 1.4, then size 2 at both flows, and the whole pin in steady flow. That gives the error band.
3. Solve the pins on the 1 kW plate again on the new mesh (026). If the wake matters, in time.
4. Open a pull request for this branch with a list of what changes for readers.

## Traps
- After a merge with the wide-pin branch, the wide-pin results on `results/wide-pins-3d` read as "not solved", because the script changed. They have to be solved again, not copied.
- The old pin mesh (no `--aligned`) makes pins look better than they are, and its slanted copper cells can make the solver blow up (021).
- No heat number from a solve where the turbulence model stays on is quoted before 025 is answered. That includes k-omega SST in time, if it stays on.
- `level3/pins.py` still has the 2 mm base fixed in one place and hides a solver crash behind `|| true` in the steady runs. Fix both when nothing is running.

## Waiting on Riccardo
The heater block as a second column beside the nine plates (027), issue 22 (009), the package default (015) and the letter to the authors (017).
