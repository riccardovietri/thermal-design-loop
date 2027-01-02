# AGENTS.md

Instructions for any coding agent (or person) picking this project up cold.

## Read in this order
0. `docs/notes/HANDOFF.md`: what is running, what comes next and the traps. Rewrite it whenever one of those changes, and always before a session ends.
1. `investigations/README.md`: every open question, what it could change, its status, and what was answered. Start here to see what to do next.
2. `docs/notes/SPEC.md`: frozen scope. Do not change it without Riccardo's OK; propose scope changes in one line with the reason.
3. `docs/ASSUMPTIONS.md`: every external number and modelling choice, with its basis. Add a row before relying on a new one.
4. `docs/CFD.md`: what has to be true before a 3D run is queued and what is reported after it.
5. `docs/notes/DECISIONS.md`: choices about the model, the tools and the text, and one line for every investigation that settles something.
6. `docs/literature.md`: literature survey with confidence flags; snippet-level numbers are unverified.
7. `docs/notes/build-log.md`: what was tried and what the numbers were; raw material for the write-up.

`docs/notes/history/` holds the plans and progress notes that `investigations/` replaced on 2026-12-30. Do not add to them.

## Investigations
One file per question in `investigations/`, YAML at the top, dated notes below. `uv run python -m investigations.board` checks them and rewrites the board.
- **This is the only list,** for thermal-mcp-server too. GitHub issues are for bugs and code tasks. An investigation can name its issue, but the state is in the file.
- **The rule comes first.** `rule` is committed before the first solve and does not move afterwards. A miss is an answer. If the plan has to change, say so in a dated note.
- **Every session that learns something adds a dated note** to the file, with the number, what it was compared with, and whether the solve settled.
- **Log before you report.** A result, a decision by Riccardo or a change of plan goes into the investigation and, if it settles something, into `docs/notes/DECISIONS.md` as a line that names the number, like (007).
  That happens in the same piece of work, before it is told to anyone, and nobody should have to ask for it. The board refuses an answer that is not in the decision log.
- **Work outside the Mac** is listed under `elsewhere` with its branch and a state: ready, running, in or stopped. "ready" means that a cloud session can start it. "in" means that the result has arrived. If it stays on its branch and is not saved here, a note says so.
- **A cloud session sees this repository and nothing else.** A ready job lists its `inputs`, and the board refuses one that is not here. Numbers from a paper are read off on the Mac and saved as data with the source first. The paper itself stays out.
- **Two kinds of cloud job.** One that only runs a known solve has `cmd`, `results` and `hours`, and `uv run python -m investigations.job <branch>` does all of it: it checks the machine, solves, waits, records and pushes.
  Write no launcher, watcher or log filter around it. One that needs thinking has steps under "Cloud job" in the file. `--prompt` prints the message that starts either one.
- **To close one,** fill in `answer`, `decision` and `answered`. The decision is what the project did about it, "nothing" included.
- **A new question** starts as `idea`. It becomes `queued` when it has a rule, a command, an estimate in hours from a timing run and a `plan` that answers the five questions in `docs/CFD.md`.
- **Unpublished findings stay out.** This repository is public.

**Night runs.** `uv run python -m investigations.night` works down the queue from 23:00 to 07:00 on Riccardo's Mac, when it is plugged in. At the start of a session there, read
`~/.thermal-night/latest.md`, copy the results and a note into the investigation, commit from the checkout in `~/.thermal-night/work/`, and set `done` on the run. The runner
never commits, pushes or judges: "finished" means that the command ended without an error, not that the solve settled. It has one four-core place and two single-core ones, because more at
once was measured to gain nothing. Before solving by hand, check that it is not at work. It leaves other people's solves alone and starts only what fits beside them.

## Commands
- `uv sync` then `uv run pytest` (must pass before any commit).
- `uv run python run_study.py examples/gpu_coldplate.yaml --out examples/output/gpu_coldplate` — the first Level 1 study (60 × 60 mm, superseded for design), about 5 s (regenerates the committed example output).
  `--plot-only` redraws its three figures from `results.json` and `runs/` without CFD.
- `uv run python run_plate.py examples/plate_1kw.yaml --out examples/output/plate_1kw` — the representative 1 kW plate (SPEC Amendment 5), about
  4 min on 4 cores; this is where design conclusions come from. `--plot-only` redraws its figures and `summary.md` from `results.json`.
- `uv run python validation/duct_fully_developed.py` — toolchain verification (gmsh, scikit-fem) on fluid-only ducts against Shah & London.
- `uv run python validation/level1_conjugate.py` — the production Level 1 conjugate solver against a separate finite-volume code, about 2 s.
- `uv run python validation/level2_thermal_entrance.py` — Level 2 solver validation (developing flow between plates), about 20 s.
- `uv run python -m level2.slot_jet --slot_mm 0.3 --gap_mm 0.6 --pitch_mm 6 --flow_lpm 1.5` — one slot-jet case with a field plot
  (`--cells 25 --out docs/figures/slot_jet_example` reproduces the docs example exactly).
- `uv run python validation/level2_planview_straight.py` — plan-view gates G1–G3 on straight fins, about 3 s.
- `uv run python -m level2.planview_sweep` — plan-view checks (mesh, periodicity, developing strip, field figures, about 6 min) and the
  78-design topology sweep with the comparison plot and `summary.md` (about 5 min); `--checks`, `--sweep`, `--plot-only` run parts;
  `--extend` reuses a saved result only if its recorded inputs and solver version match, and solves the rest (all of them the first
  time: the committed results predate that record); `--fields` re-solves only the six field-figure designs (about 20 s).
- `uv run python -m level2.sweep --plot-only` — redraw the slot-jet comparison from saved results.
- `uv run python -m tools.screen_1d --w_ch_mm 0.42 --t_fin_mm 0.44 --h_fin_mm 4 --flow_lpm 1.5 --entrance` — one design with
  developing flow and inlet/outlet losses (the option is off by default; `analyze_1d(..., entrance_effects=True)`).
- `uv run python -m level2.entrance` — entrance effects on every CFD design in `examples/output/gpu_coldplate/results.json`
  and the resolved tall-fin check on five picked from it (widest, recommended and neighbours, narrowest); writes
  `examples/output/entrance_effects/` (about 5 min). Rerun after the Level 1 results change; `--level1`, `--out` select
  other files; `--plot-only` redraws the figure and summary.
- Level 3 (3D conjugate, issue #10 stage one) needs Docker: `docker pull opencfd/openfoam-default:2406` (about 1.9 GB, native
  arm64; the code pins it by digest, `level3.foam.IMAGE`). `uv run python -m level3.straight` solves the Level 1 recommended and
  widest-channel designs at three mesh levels in parallel (about 10 min, six one-core containers, under 0.7 GB each) and writes
  `runs/level3/<design_id>/level<k>/` and `examples/output/level3_straight_validation/`; `--design <id> --levels 1 2` selects cases,
  `--summary-only` rewrites the summary from `runs/level3/`. `uv run python validation/level3_straight.py` checks gates G1–G4 on
  the committed results in seconds (`--run` re-solves first).
- Level 3 stage two (circular pins against straight fins, same Docker image): `uv run python -m level3.pins_study --p0`
  (plan-view cross-check, about 2 min), `--parallel-check` (coarse pick serial against four processes, about 5 min),
  `--steady` (the three pin designs on three processes each plus the plan-view straight pick, about 70 min),
  `--summary-only` (rewrite `examples/output/level3_pins_vs_straight/` from `runs/level3/`, seconds), `--launch-long`
  (detached mesh-gate and transient jobs in containers `l3pins_mesh_gate` and `l3pins_transient`, kept awake with
  `caffeinate -i`; hours). `uv run python -m level3.status` says whether each detached job is running, finished or failed
  and prints its latest R_th and ΔP; `--summary-only` folds finished jobs into the summary.
  `uv run python validation/level3_pins.py` checks the recorded stage-two gates in seconds.
  `uv run python -m level3.height_profile --runs runs/level3` reads the saved pin and straight cases and writes
  `height_profiles.json` and `.png` (temperature and heat flux along the fin height); `--plot-only` redraws from the committed json.
- `uv run python validation/level3_plate.py --run` solves the representative plate's fins in 3D (Docker, about 10 min); without `--run` it checks the saved result.
- Straight fins at each pin design's ΔP in 3D: `uv run python -m level3.equal_dp --select` (choose the designs, about 1 min), `--run` (three
  mesh levels in Docker, about 15 min), no option (rewrite `examples/output/level3_straight_equal_dp/` from `runs/level3/`, seconds).
- `uv run python validation/measured_plates.py` compares nine published measured plates with the models and redraws the two figures of them in the README and the case study (seconds); `--run` predicts them again
  first (about 6 min). A plate that fails is a result. Do not tune a model to it.
- `uv run python -m level3.card` prints the checks of `docs/CFD.md` for the saved 3D studies (seconds); `--before` prints the ones that need no solve.
- `uv run python validation/level3_diamond_pins.py` judges the slim diamond pins in 3D on the retired mesh (024) against their measurement (seconds); `--run` solves both meshes in Docker (about 45 min).
  `uv run python -m level3.pins_on_plate` sets the same pins beside straight fins on the 1 kW plate; `--run` solves again (Docker, a few minutes).
- `uv run python validation/level3_pin_aligned.py` shows the slim pins on the mesh that replaces it, laminar and k-omega SST. `uv run python validation/fine_channels.py` and `fine_channel_3d.py` compare
  channels as fine as the pick with a measurement (007).
- `uv run python -m validation.hotspots` solves the picked fins under four heat layouts, coolant from either side (seconds), and compares with the saved numbers; `--write` saves them,
  redraws `heat_layouts.png` and `hotspot_reversal.png` in `docs/img/`, and writes `docs/js/maps.js`, the maps behind the 3D view (`docs/js/plate3d.js`).
- `docs/index.html` is the one public page, served from `docs/`. `plate_choice.png` and `plate_changes.png` in `docs/img/` are copies of `choice.png` and
  `changes.png` from `examples/output/plate_1kw/`; copy them again after a new run.
  `docs/hotspots/` only redirects old links to it. Use US spelling in public text. A figure has to make sense to someone who has never seen the project: say in words on the figure what each mark is.
- Figures share one style, `tools/plotstyle.py` (8 in wide, 200 dpi, text ≥ 10 pt so it stays legible at 700 px). Titles are one
  short line; conditions and caveats go in the markdown caption next to the figure.
- `uv run python -m level2.sweep` — slot-jet mesh study, the 18-case sweep at rated flow and the comparison plot with fins, 10–20 minutes.

## Verify
Before committing a change to code, results or quoted numbers, follow `.claude/skills/verify/SKILL.md` (plain Markdown, any agent
can use it). It includes the cloud setup for OpenFOAM and `uv run python validation/level3_smoke.py`, a 40 s check that OpenFOAM
runs on this machine and repeats the committed 3D numbers.

## Rules
- Every tool in `tools/` is a plain function with typed, JSON-serialisable inputs and outputs. No LLM calls in the pipeline.
- Before any run or study that takes hours: list its assumptions in `docs/ASSUMPTIONS.md` with their basis, compare them with published
  hardware data, and say what an experienced cold-plate engineer would object to. If a main assumption has no empirical basis, stop and ask
  Riccardo first (Riccardo, 2026-12-24).
- A physics change needs: a row in `docs/ASSUMPTIONS.md` or `docs/notes/DECISIONS.md`, and a test against a hand calculation or a published value.
- Do not weaken a test or a confidence-check limit to make a run pass.
- Every CFD number that is quoted must trace to a saved JSON in `validation/` or `examples/output/`. `runs/` is not in git, so a number that is only there is lost.
- Work on a branch; merge to `main` by pull request once tests pass. Conventional commit prefixes (`feat:`, `fix:`, `docs:`, `test:`, `examples:`).
- Do not write outside this repository: no edits to other repositories, no writes to external services or note systems. The one exception is `~/.thermal-night`, where the night runs live.
- One issue or investigation, one branch, one pull request, from an up-to-date `main`. Merging is Riccardo's.
- Physics-judgment calls go to Riccardo: thermal boundary conditions, the reference result, any change to requirements, and anything that would change the recommended design.
- `docs/prototypes/` is exploratory code: not covered by tests, not part of the pipeline.
- Test first for pure functions, physics formulas and selection logic: write the failing test from a hand calculation or a
  published value before the implementation. Field solves are validated against known solutions instead.
- External review (for example Codex, read-only) is optional input, not a merge gate. Use it when Riccardo asks for it, or for a
  change to physics, validation or selection logic where a second opinion is worth the time. Triage the findings, fix what is
  real, and stop after one round unless something major turns up.
- Text that quotes results (README.md, docs/notes/first-study.md, docs/index.html) must pass `tests/test_docs_consistency.py`; add a check there when
  a new number is quoted.

## What each claim needs
| Claim | Evidence it needs |
|---|---|
| Verified | The code solves its equations: known solutions, hand calculations, mesh refinement, energy balance |
| Agrees with another model | Two models with the same assumptions, difference stated |
| Compared with a measurement | Published test, every input marked as read, digitised or assumed, error stated |
| Validated | The above with complete geometry, an acceptance error fixed before the run, measurement uncertainty included, and the range stated. Nothing here is there yet: do not use the word |

## Review guidelines
CI already covers tests, so spend the review on what it cannot see. Treat these as P1:
- A formula, unit, sign, reference area or bulk-temperature definition that disagrees with `docs/ASSUMPTIONS.md` or its cited source.
- An expected value in a test that comes from the code under test instead of a hand calculation or a published value.
- A looser tolerance, gate or confidence limit, or a failed check that no longer stops the recommendation.
- A saved result reused after flow, fluid, conductivity, mesh or solver settings changed.
- A claim stronger than its evidence: "validated" for agreement between solvers, or a plan-view or periodic result stated as if it
  covered a real 3D plate.

For each finding, give the input that goes wrong and the wrong output. Leave out style, naming and anything a test already catches.
