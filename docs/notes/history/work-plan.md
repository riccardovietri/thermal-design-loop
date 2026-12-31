> **Closed on 2026-12-30.** Kept because code and results refer to it. Open questions are in [investigations/](../../../investigations/README.md).

# Work plan: thermal-design-loop and thermal-mcp-server

One plan for both repositories, for whoever picks up the work, human or agent. Combined on 2026-12-24 from this file and
`docs/notes/work-plan.md` in [thermal-mcp-server](https://github.com/riccardovietri/thermal-mcp-server). It says what to do, in what order and
when to stop. Read `AGENTS.md` first, or `CLAUDE.md` in the other repository; the rules of the repository you are editing apply.

**Goal: a comparison with measured hardware that a reader can check.** The first one, nine published plates, is in `validation/measured_plates.py`. Work that
widens it, or makes the models in it more trustworthy, comes first.

## Finish line

The project is finished when it can say: for this 1 kW problem, use straight skived fins near these sizes, expect this resistance, and here is how
far the same model was from measured plates. Five steps get there. Each has a point where it stops, whatever the answer is.

| Step | State | Stop when |
|---|---|---|
| A. A problem an experienced engineer would accept | Done 2026-12-24: SPEC Amendment 5, `examples/output/plate_1kw/` | Done |
| B. The straight-fin model against measured plates (piece 1) | Nine plates compared, corrected 2026-12-25. Both straight-fin plates pass, within 8%. All six pin plates and the split-flow plate fail | The signed errors are published with every input marked as read, digitised or assumed |
| C. Slim diamond pins in 3D against a published measurement (piece 10) | Done 2026-12-25: a narrow pass. On the 1 kW plate they tie with the best straight fins at the same pressure drop, so the pick stays | Within ±10% at the lowest and highest flow: pins join the design space. Otherwise they stay out, and the text says so |
| D. Whole-plate pressure drop (piece 7) | Not started | A loss budget from sources that were read replaces the assumed split of 10 kPa for ports and 5 for the fins |
| E. The case study rewritten around the new problem | Written on a branch and corrected after an adversarial review, 2026-12-25. Waits for Riccardo, whose name is on it | Published |

Heat spreading from a source smaller than the fins stays "indicative" unless a test with every dimension turns up. After E, only a bench test would teach
more. Not worth doing: finer sweeps, more meshes or more fin shapes. The best fins already differ by less than the models can separate.

## What each claim needs

| Claim | Evidence it needs | Where we are |
|---|---|---|
| Verified | The code solves its equations: known solutions, hand calculations, mesh refinement, energy balance | Both repositories |
| Agrees with another model | Two models with the same assumptions, difference stated | 2D against 3D for straight fins, the new pick included. 1D reads 17% high on the new pick |
| Compared with a measurement | Published test, every input marked as read, digitised or assumed, error stated | Resistance of nine plates (ASSUMPTIONS C1 to C8). No pressure drop, no 0.2 mm gaps, no glycol |
| Validated | The above with complete geometry, an acceptance error fixed before the run, measurement uncertainty included, and the range stated | Not yet. Do not use the word |

## Order

**Priority from Riccardo, 2026-12-24: piece 1 first.** The review of the 60 × 60 mm problem is finished and that problem is replaced (step A), which also
settled piece 8. Pieces 2 to 5, 8 and 9 are done. Next: 1, 10, 7.

"Alone" means an agent can finish it without a decision from Riccardo: the check in the last column settles whether it worked. Merging is
always his.

| # | Piece | Repository | Alone? | Settled by |
|---|---|---|---|---|
| 1 | Measured plates, issue #11 (also MCP P5) | both | First comparison done | Acceptance error fixed before the comparison |
| 2 | Conjugate benchmark through `run_cfd()`, issue #24 | loop | Yes | An independent solution; the test fails if an interface or fin term is wrong |
| 3 | Input checks and the laminar limit, issue #25 | loop | Yes | The bad inputs listed in the issue, each a failing test first |
| 4 | Saved plan-view results reused after settings change, issue #23 | loop | Yes | Changing flow, conductivity or mesh forces a new solve |
| 5 | Peak temperature with entrance effects, issue #20 | loop | Yes | Hand-calculated profile; the reviewer's 18.85 against 18.50 mK/W |
| 6 | Temperature-dependent properties, 25% propylene glycol, MCP P3 | MCP | Research and draft only | Every value within a stated tolerance of a source that was read |
| 7 | Manifold and minor losses, MCP issue #35 | MCP | Draft only | Hand-calculated loss budget from a source that was read |
| 8 | Selection rule, issue #22 | loop | Done for new work | New studies take the lowest resistance inside the pressure limit (N14). The marginal-return rule stays only to reproduce the first study |
| 9 | Straight fins in 3D at each pin design's ΔP | loop | Yes, hours of compute | Gates G1 to G4 below |
| 10 | Slim diamond copper pins in 3D, one layout at three flows | loop | Done | Step C above. Acceptance limits written down before the run |
| 11 | MCP Milestone 2, constrained rack sizing | MCP | No | `docs/product-thesis-review.md` in that repository |

Any time: command-line wrappers (issue #14) and memo snapshot tests (MCP issue #30).

Why 6 and 7 come before Milestone 2: measured tests do not run at a constant 25 °C, and published pressure drops usually include ports and
manifolds. Without both, a measured comparison is limited to thermal resistance with a property error nobody has sized.

## Where things live

- **Order and scope:** this file. **State:** `docs/notes/PROGRESS.md` here, `docs/dev/PROGRESS.md` in thermal-mcp-server.
- **Shared physics:** the MCP `straight_fin` path repeats `tools/screen_1d.py` as of commit `189f017`, and a test there pins its numbers. A
  change to those equations here needs a matching pull request there. The entrance option added since then has not been carried over.
- **Checks before a pull request:** `.claude/skills/verify/SKILL.md` in each repository.
- **Unpublished findings:** kept out of both repositories, including issues and pull requests.

## Waiting on Riccardo

- The package resistance defaults in the MCP schema, which are unsourced placeholders.
- The glycol property source for piece 6.
- The rewritten case study and README, before anything is merged.

## Ground rules
- **One owner per issue.** Comment "taking this" on the issue before starting and say when you stop. Do not work on an issue someone else has claimed.
- **One issue, one branch, one pull request.** Branch from an up-to-date `main`. Merge only when CI passes. Do not bundle issues.
- **The first study does not change.** `docs/notes/SPEC.md` (with Amendments 1–4), its requirement numbers, the selection rule and the committed
  results under `examples/output/` stay as they are unless the issue says otherwise. New work adds results beside them.
- **No number without a source or a derivation.** A correlation or property value goes into `docs/ASSUMPTIONS.md` with a source that was
  actually read. Do not use constants from memory.
- **Never loosen a gate, a test or a confidence limit to pass.** If a gate fails, stop and report the numbers.
- **Physics-judgment calls go to Riccardo.** That means: thermal boundary conditions, what counts as the reference result, any change to
  requirements, and anything that would change the recommended design. Plumbing is yours to decide; log it in `docs/notes/DECISIONS.md`.
- **Report honestly.** Each pull request states what was verified, what was not, and anything that looked physically wrong.
- **Machine limits.** Apple M3 Pro, 11 cores, 18 GB RAM, or a cloud session with 4 cores and 15 GB. Level 3 needs Docker on either; the cloud
  has run the coarse and production straight cases only. A cloud machine is deleted when idle, so push results as they finish.

## Definitions to keep fixed
**Representative plate (new work).** Resistance = (heated face − coolant inlet) / heat load at the centre, with the hottest point always beside it, interface
included and also listed on its own. Pressure drop is for the fins only. Operating point: rows N1 to N16 of `docs/ASSUMPTIONS.md`.

**First study (60 × 60 mm), and the older pieces below that refer to it:**
- **R_th** = (area-average temperature of the plate base at the chip interface − coolant inlet temperature) / heat load. Includes base
  conduction, fins, convection and coolant heating. Excludes interface material and the chip.
- **ΔP** = channel-core pressure drop over the 60 mm flow length. No manifolds, ports or fittings unless a result says so explicitly.
- **Operating point:** 1 kW uniform over 60 × 60 mm, 25% propylene glycol at 40 °C inlet with constant properties from `tools/fluids.py`,
  1.5 LPM total, copper k = 390 W/m·K, 2 mm base.
- **Comparisons between designs are at equal total flow and equal footprint**, then read at equal ΔP. Never at equal Reynolds number.

## Issue #11: validation against a measured cold plate
**Status: first comparison done (2026-12-24, corrected 2026-12-25).** Two of nine pass. Nine plates from two papers with complete geometry, `validation/measured_plates.py`, inputs C1 to C8. Resistance only.
A separate workstream is comparing the model with another published experiment. Do not start a second one. Its findings are unpublished: nothing from it goes
into this public repository, an issue or a pull request until Riccardo releases it. This piece also covers P5 of the `thermal-mcp-server` plan: one
experiment, both models.
**Still missing:** a plate with gaps near 0.2 mm, glycol and a small heater, and any comparison of pressure drop.

**Question.** How far is the model from a real plate?

**Do.**
1. Find a published single-phase test of a straight-fin copper cold plate with **complete** data: fin thickness, channel width, fin
   height, flow length, plate or finned width, base thickness, coolant and inlet temperature, heat load and heated area, where the
   temperatures were measured, and R_th (and ideally ΔP) against flow. Ortega et al. (ASME InterPACK 2022, in `docs/literature.md`)
   lacks width and base thickness in its text; check its figures and cited CFD setup before discarding it.
2. Use scholarly APIs and read the full text. Mark every number as read from text, read from a figure, or inferred.
3. Run Level 0 and Level 1 at the test conditions. Compare R_th over the measured flow range. Compare ΔP only if manifold losses can be
   separated; otherwise say it cannot be compared.

**Done when.** A script under `validation/` with the reference data and citation, a model-against-measurement plot, and a stated error.
If no complete data set exists, a short note listing what was searched and what each candidate lacked is an acceptable result.
**Do not.** Fill missing geometry with guesses and present the result as validation. A sensitivity band over a stated assumption is fine if labelled.

## Piece 10: slim diamond pins in 3D against a measurement
**Rules, fixed on 2026-12-24 before the first solve.** Inputs and objections: `docs/ASSUMPTIONS.md` C1 to C8.

- **Plate.** Pinkus et al. (2026), sample 9: copper pins 1 mm across, 4 mm along the flow, 4 mm tall, 0.5 mm slots, 2 mm base, 1 kW even over 75 × 75 mm, water at 26 °C.
- **Runs.** The periodic 3D cell (`level3/pins.py`) at three measured flows: 0.96, 2.45 and 3.85 L/min. Nothing is fitted.
- **Pass.** Resistance within ±10% of the measured one at 0.96 **and** at 3.85 L/min. The measurement itself is good to about ±7%.
- **Solver gates.** Residuals below 1e-8, resistance and pressure drop flat to 0.1% over the last tenth of the run, heat balance within 1%, and a mesh half as fine
  within 3% on resistance at 3.85 L/min. If the steady solver does not settle, the answer is "no verdict", not a pass.
- **Not blind.** The measured points were read before the run, and the plan-view model had been compared with them.
- **Forecast.** About −11% at 0.96 and +9% at 3.85 L/min, from the plan-view flow with each pin at one temperature round its section.
- **If it passes,** the same pins are solved on the representative plate at 1.5 L/min beside straight fins with the same pressure drop, and pins may enter the design space.
  **If it fails,** no pin ranking from our models is published, and the text rests on the measurements alone. The limit does not move either way.

**Result, 2026-12-25** (`validation/level3_diamond_pins.py`): -7.0% at 0.96, +3.2% at 2.45 and +8.8% at 3.85 L/min, every solver gate met on both meshes. It meets the rule, narrowly.
The finer mesh moved the top end up by 2.3%, so a still finer one could end near or past 10%, and an interface value 0.6 mK/W too low or high moves it by 8 points. The model falls
45% from the lowest to the highest flow, against 53% measured.
On the 1 kW plate (`level3/pins_on_plate.py`, half-size mesh, 0.92 kPa): pins 22.4 mK/W, the best straight fins 21.8, straight fins with gaps and fins of 0.5 mm or more 26.1. The first two are
too close to rank. The pins lead by 14% only where finer fins can't be made.

## Issue #14: command-line entry points
Thin `argparse` wrappers for `run_cfd`, `check_confidence`, `pareto` and `report`, JSON in and out, one test each. No behaviour changes.

## How to hand back
In the pull request: what was done, the evidence for each acceptance point, what was not done, deviations from this plan with the reason,
and anything that looked physically suspicious. Update `docs/notes/PROGRESS.md` ("Resume here") in the same pull request.

## Finished pieces

Kept because the solver code and its gates refer to them. Nothing below is open.

### Issue #12: entrance effects in the straight-fin study
**Question.** How much do developing flow and inlet/outlet losses move R_th and ΔP for the recommended design, and does it still meet the
15 mK/W objective?

**Do.**
1. Find a published developing-flow treatment for laminar flow in rectangular ducts (hydrodynamic and thermal, uniform-flux-type boundary)
   and for contraction and expansion losses. Read the source; record it in `docs/literature.md` and `docs/ASSUMPTIONS.md`.
2. Add it to the 1D screen as an option that is off by default, so existing results reproduce unchanged. Tests against values from the source.
3. Check it with a resolved solve on the recommended design. The plan-view developing strip in `level2/planview.py` already does the
   in-plane part; state clearly that it is the tall-fin limit.
4. Report R_th and ΔP for the recommended design and the two neighbours on the front, with and without entrance effects, in a short
   section added to the example report or a new `examples/output/entrance_effects/summary.md`.

**Done when.** Tests pass; the with/without table exists; `docs/ASSUMPTIONS.md` row P2 is updated; the write-up says whether the objective is still met.
**Do not.** Change the default study, the recommendation or the committed Level 1 results.

### Issue #10: 3D check of straight fins against circular pins
**Question.** The plan-view model puts circular pins 3–6% below straight fins at equal ΔP. The same model reads 5.6% low on R_th and 7.1% low
on ΔP for straight fins because it has no floor or cover. Does the pin lead survive in 3D?

#### Stage 1: toolchain and validation gate
1. Choose a 3D conjugate solver that runs on the machine above. Candidates: OpenFOAM in Docker, FEniCSx. The existing scikit-fem direct
   solves will not scale to 3D here. Log the options and the choice in `docs/notes/DECISIONS.md`.
2. Build a 3D model of the **straight-fin** unit cell: one fin pitch wide with symmetry planes, full fin height with the floor, the
   adiabatic cover, the 2 mm base with uniform flux underneath, conjugate conduction in fin and base. Use a streamwise-periodic
   (fully developed) formulation so it is comparable with Level 1; a short developing run is optional.
3. Run the Level 1 recommended design, read from the committed `examples/output/gpu_coldplate/results.json` (`recommended`);
   since SPEC Amendment 4 it is 0.39 mm channel, 0.39 mm fin, 3.75 mm tall (`w0387_t0387_h3750_q150`).

**Gate.** R_th and ΔP within 2% of the Level 1 cross-section CFD for that design, taken from the same `results.json` (currently 14.05 mK/W,
1.60 kPa), mesh change under 2% at one refinement, energy
balance within 1%. **If the gate fails, stop and report.** Do not proceed to pins on an unvalidated model.

**Status (2026-11-23): stage one done, gate passed; stage two done (see `examples/output/level3_pins_vs_straight/summary.md`).** OpenFOAM v2406 in Docker,
streamwise-periodic conjugate cell (`level3/`, `uv run python -m level3.straight`). Recommended design: 3D 14.072 mK/W and
1591.2 Pa against Level 1 14.049 mK/W and 1599.9 Pa (+0.17%, −0.54%); 2× refinement +0.12%, −0.41%; energy balance 9e-9%;
residuals ≤ 4e-11, monitors flat to 4e-8%. Widest channel (1.00 / 0.44 / 4.0 mm): +0.26%, −0.49%. Details in
`examples/output/level3_straight_validation/summary.md`; `uv run python validation/level3_straight.py` checks the gates.

#### Stage 2: pins
1. Circular-pin unit cell with the same boundaries: floor, cover, base, conduction along the pin. Streamwise-periodic, lateral symmetry.
2. Designs: the cross-topology pick (0.4 mm diameter, 0.8 × 0.9 mm pitch, 4 mm tall) and its two neighbours on the pin front in
   `examples/output/level2_planview/results.json`; for straight fins, the plan-view pick (0.4 / 0.4 / 4.0 mm) and the Level 1 pick.
3. Steadiness: at pin Reynolds numbers up to about 140 the wake may shed. Run a transient or otherwise show the steady solution is
   stable. If it sheds, report time-averaged values and say so.
4. Mesh independence and energy balance for at least one pin case.

**Status: stage two done. Steady results in; the mesh gate and steadiness check have since finished and pass (`docs/notes/PROGRESS.md`).** `level3/pins.py`,
`level3/pins_study.py`, results in `examples/output/level3_pins_vs_straight/`. P0 (pick as a slip slab, the plan-view problem):
dp/dx +0.20%, h +0.92% against the plan view, refinement −0.06% / +0.52% (gate passed). Conjugate production (about 0.3 M cells,
5000 iterations, residuals ≤ 7e-10, flat to 2e-7, energy 8e-10): 0.9 × 0.7 mm 14.68 mK/W at 1.480 kPa, pick 0.8 × 0.9 mm
15.24 mK/W at 1.518 kPa, 0.8 × 0.7 mm 13.45 mK/W at 1.993 kPa; R_th 13–21% and ΔP 7–8% above the plan view (straight fins about
6% and 6–7%). Against straight fins at equal ΔP: +4.1%, +8.2%, −1.6% (plan view −2.6%, −4.1%, −5.8%). The pin lead does not
survive; at about 2 kPa it is a tie within the straight reference's uncertainty.

**Deliver.** `level3/` code with a validation script; results under `examples/output/level3_pins_vs_straight/`; one figure (R_th against
ΔP for both, 3D and plan view) in the shared plot style; a table at two or three equal-ΔP levels; a paragraph answering the question;
`docs/ASSUMPTIONS.md`, `docs/notes/DECISIONS.md`, `README.md` and `docs/notes/PROGRESS.md` updated. CI should run the validation only if it is fast; otherwise
commit its output and document the command.
**Do not.** Add fin shapes, add manifolds, or change the plan-view results. If 3D contradicts the plan view, report it; do not tune either model.
