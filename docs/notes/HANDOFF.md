# Where the work stands

For whoever picks this up next, person or agent. It is rewritten, not added to, so it only says what is true now. The findings are in [investigations](../../investigations/README.md) and the choices in
[DECISIONS.md](DECISIONS.md). If this page disagrees with them, they are right.

**Last written: 2027-01-02, 13:30.** Branch `docs/presentation`, which starts from `feat/pin-mesh-sst`. The pull request to `main` is open for a review by Riccardo. Merging it publishes the page.

**Where this stops (Riccardo, 2 January):** the slim pins (022) are closed without a verdict and the square pins (020) missed, so no new pin runs start. What is running finishes. 013, 018 and 027 are put aside. 019, 021, 023 and 024 are closed as well.

**The pin answer in one page:** [docs/pins.md](../pins.md). Riccardo has not reviewed it yet, nor the new wording and the flow pictures in the README and on the page.

## Where each part stands
| Part | State | What is left |
|---|---|---|
| Picking the fins (pressure drop against temperature, the Pareto front) | **Done.** 5,606 shapes, the pick is straight fins, 0.21 mm gaps, 59.7 °C at 1 kW. Nothing is running | The three pin designs on that chart come from the old mesh. 020 missed, so they are not solved again, and the page has to say that pins are not settled (026) |
| Comparison with nine measured plates | **Done with the quick models.** 2 of 9 pass, both straight fins, within 8%. Six pin plates and the split-flow plate fail | Nothing now. The heater block as a second column is put aside (027) |
| Slim pins in 3D against their measurement | **No verdict** (022), all numbers inside their limits. The square pins of another lab missed (020) | See below |
| Other pin plates in 3D | No verdict (001, 002), or put aside (013) | Nothing. No new pin runs after 022 and 020 |
| Fins as fine as the pick | **Done.** Misses by 16%, on the safe side (007) | Nothing |
| Public page and `main` | Unchanged since 31 December | A pull request, then a review by Riccardo |

**The slim pins, at the highest flow, with the interface, against 7.60 K/kW measured:**

| Solve | K/kW | Error | Settled |
|---|---|---|---|
| Steady, new mesh, with or without k-omega SST | 8.51 | +12% | yes |
| In time, old mesh, 40 passes (cloud) | 8.00 | +5.3% | just missed |
| In time, new mesh, size 0.7, 160 passes | 7.75 | +2.0% | missed, drift 0.45% with a limit of 0.1% |
| The same with k-omega SST, which switches itself off | 7.87 | +3.5% | no |
| **In time, new mesh, size 0.7, half the time step, 80 passes** | **7.69** | **+1.2%** | **yes, all checks met** |
| **In time, new mesh, size 1, 80 passes** | **7.65** | **+0.7%** | **yes, all checks met** |

Solved in time, the wake swings and cools the pins better. That looks like most of the miss. By the rule it is no verdict (022): size 0.7 at the full step still drifts by 0.45% after 160 passes, and SST has settled on neither mesh. A finer mesh may read about 1% lower still.
Water properties and inlet turbulence are ruled out (023).

## Cloud runs
| Branch | What | State |
|---|---|---|
| `results/water`, `results/inlet-turbulence` | Water that changes with temperature, turbulence at the inlet | In, both without effect |
| `results/wake-full`, `results/wake-full-40` | One pin in time, old mesh | In, saved here |
| `results/row-full` | A whole row, old mesh | Crashed, no result. The record of the crash was pushed on 1 January. Not to be repeated (021) |
| `results/wake-aligned-1.4` | One pin in time, new mesh, size 1.4, 20 passes | Crashed once on step 5. Started again on 1 January, 17:36, with a first time step of 0.1 us (022). It got past the start. At 18:49 it was at pass 0.3, with about 36 hours left by its own pace. A table every 5 passes. The code change is on that branch |
| `results/aligned-steady-small` | Four steady solves for 024 from Antigravity: size 1.4 at 0.96 L/min, and the whole pin at size 1 at 3.85 L/min, each with and without SST | In and merged. Low flow moves by 0.14% from size 1. The whole pin does not settle in steady flow at the highest flow, because its wake is free to swing |
| `results/aligned-steady-size2-{high,low}-{laminar,sst}` | The four steady solves of size 2 for 024, one machine each. Moved here from the Mac's queue | Started by the agent on the Mac on 1 January at 19:46 as one-time cloud tasks. 4 to 5.5 hours each. Each branch adds one row to `validation/level3_pin_aligned.json`, so merge them by row. All are in and merged except the high flow without a model. That one died when its machine restarted and is not repeated (024) |
| `results/square-pins-setup` | Second round of 020: a finer mesh that passes the thin slice | In and merged |
| `results/square-pins-420`, `-264`, `-183` | The nine solves of 020, three sizes at one flow on each branch | Started on 2 January, two at 00:53 and 183 at 01:25. About 2.5 hours each. Every solve writes its own file, so they merge without conflict. All nine are in and merged: 32, 50 and 64% too cool at 420, 264 and 183. A miss at 420, formally no answer at the other two. 020 is answered. `validation/square_pins_block.py` shows that heat along the copper block is probably most of it |
| `results/pin-no-cap` | The steady slim pin without the cap in the water, both flows (030) | In and merged. The cap moves the plate by 0.05 and 0.24%, so nothing is repeated |
| `results/pins-transient-low-flow-2`, `results/pins-transient-mid-flow-2` | The slim pins in time at the two lower flows (028), with the start of 029 | **Both failed, no result.** 029 found the two faults behind it |
| `results/pin-heat-start`, `results/pin-heat-late-1`, `results/pin-heat-late-2` | One change at a time to find why the temperatures run away (029) | All in and merged. Two causes: the setting `bounded` at the start, and a wall temperature that is one solve old at long time steps |
| `results/pin-wall-alone`, `results/pin-wall-both-flows` | Third round of 029: the fix, alone and as the whole setting at both flows | In and merged. It holds, 029 is answered |
| `results/pins-transient-low-flow-3`, `results/pins-transient-mid-flow-3` | The slim pins in time at the two lower flows (028), with the fix | Started by the agent on the Mac on 1 January, just before midnight. About 3 and 5.5 hours. Merge them by row. Both are in and merged: -6.4% and +4.9%, all checks met. 028 is answered |
| `results/wide-pins-rows` | A mesh with rows along the slots for the wide pins, checked on a thin slice (013) | In and merged. Six meshes, none meets the whole rule: the coarsest size is within 2%, the order of the heat transfer is out of range. Riccardo decides whether it is good enough. It found that a cap in the water solve shifts all pin solves, now 030 |
| `results/channel-heat-2` | Second round of the turbulent channel: how omega is set at the wall (025) | In and merged. The drift had one cause, omega in the second cell from the wall, and it is gone with the fix. By the rule no verdict, because one laminar mesh had not settled. Nothing waits for it |
| `results/wake-aligned-0.7-half-step` | One pin in time, new mesh, size 0.7, half the time step, 80 passes | **In, and settled** (022): 7.69 K/kW with the interface, +1.2%. Pass 1 used the full step. The first 16 ms are left out of the time step check, as decided on 1 January, and the script does that now |

**Sent by Riccardo on 1 January, about 18:35, each on its own branch:** 005, 018 and 025 are in, each on its branch, to be reviewed before a merge (the notes in the files say what they found). Both runs of 028 crashed within minutes, at the start, like two runs of 022 before. 029 found a first time step
of 0.1 us calm at both flows, one test each. 028 ran again with it and both flows failed (`results/pins-transient-low-flow-2`, `results/pins-transient-mid-flow-2`). 029 has since found both causes and a fix, and 028 runs a third time with it. 020 stopped because the thesis was not in the repository. With its data here it went on, set its rule, and stopped again because its coarsest mesh
fails the check on a thin slice. The second round for a finer mesh runs in the cloud. The numbers of 018 were checked and hold, its advice to change the gap does not follow yet. Riccardo agreed on 1 January that the agent on the Mac tries to start the next cloud job itself, the two runs of 028 after 029.

**New cloud runs start with one command,** `uv run python -m investigations.job <branch>`, and `--prompt` prints the message for the session. It is tested with a small command in place of a solver. 029 and the four solves of size 2 are the first to use it. The agent on the Mac may start sessions for jobs that are already on the board without asking (Riccardo, 1 January). It asks before a new question or a run over 6 hours.

**A cloud job that dies pushes nothing.** So look at the sessions themselves (`list_runs`, then `get_run_log`) when a job is an hour late, and not only at the branches.

**The cloud runs about ten sessions at once.** One more is turned away with "Too many tasks at once" and tried again every six minutes, so the newest run of a task is the one to look at (seen on 2 January with 183 and 025).

## Running
Nothing on the Mac. Its queue ended on 2 January at 08:20. In the cloud: size 1.4 of the slim pin in time (`results/wake-aligned-1.4`, pass 8 of 20 at 09:09, until about 07:00 on Sunday). It is the only run left.

- Before starting anything: `docker ps`. A solve goes on in its container when the command that started it is stopped. Wait for it, then give the same command again. It carries on from the last pass, or only reads the result.
- One four-core solve at a time. The Mac has to be plugged in.
- The case folders are in `runs/`, which is not in git. A copy of the slim-pin cases with their flow fields is on the Mac in `~/.thermal-night/fields/`. The flow pictures are made from it. The moving picture comes from `~/.thermal-night/movie/` (note in 022).

## Next, in this order
1. Riccardo reviews the branch `docs/presentation`: the README, `docs/index.html`, `docs/pins.md` and the flow pictures (`validation/flow_pictures.py`).
2. When size 1.4 is in, compare it with sizes 0.7 and 1 pass by pass and note it in 022. It does not reopen the question.
3. Open a pull request to `main` after that review. Merging publishes the page.

## Traps
- After a merge with the wide-pin branch, the wide-pin results on `results/wide-pins-3d` read as "not solved", because the script changed. They have to be solved again, not copied.
- The old pin mesh (no `--aligned`) makes pins look better than they are, and its slanted copper cells can make the solver blow up (021).
- No heat number from a solve where the turbulence model stays on is quoted before 025 is answered. That includes k-omega SST in time, if it stays on.
- `level3/pins.py` still has the 2 mm base fixed in one place and hides a solver crash behind `|| true` in the steady runs. Fix both when nothing is running.

## Waiting on Riccardo
The README, the page and the flow pictures on `docs/presentation`.

The heater block as a second column beside the nine plates (027), issue 22 (009), the package default (015) and the letter to the authors (017).
