---
name: verify
description: Use when a change to thermal-design-loop touches solvers, meshing, screening, selection rules, committed results, figures or quoted numbers, before committing, opening a pull request or saying it works; also for OpenFOAM in a cloud session, libGLU import errors, or a health check of main.
---

# Verify thermal-design-loop

Passing tests cover the bookkeeping. Also run the solver that the change affects, against an answer it did not produce.

## Run

From the repository root. The rows marked always are independent, so run them in parallel (about 45 s in total).

| Check | Command | Run it when |
|---|---|---|
| Tests, including quoted numbers | `uv run pytest -q` | always |
| Level 1 flow against Shah & London | `uv run python validation/duct_fully_developed.py` | always |
| Level 2 against known solutions | `uv run python validation/level2_thermal_entrance.py` and `uv run python validation/level2_planview_straight.py` | always |
| Representative plate, about 4 min | `uv run python run_plate.py examples/plate_1kw.yaml --out <temporary directory>` | the solvers, fluids, plate model or `examples/plate_1kw.yaml` changed |
| Whole Level 1 study | `uv run python run_study.py examples/gpu_coldplate.yaml --out <temporary directory>` | always |
| Saved 3D gates | `uv run python validation/level3_straight.py`, `uv run python validation/level3_pins.py`, `uv run python validation/level3_plate.py` and `uv run python validation/level3_diamond_pins.py` | always |
| Mesh, flow and solve checks of the 3D studies | `uv run python -m level3.card` | `level3/` or a saved 3D result changed; compare with `docs/CFD.md` |
| Nine measured plates | `uv run python validation/measured_plates.py` | always; add `--run` (about 6 min) when the solvers, fluids or plate model changed |
| 3D solve with OpenFOAM | `uv run python validation/level3_smoke.py` | `level3/`, fluids or the Level 1 recommendation changed |
| 3D gates from scratch, about 10 min | `uv run python validation/level3_straight.py --run` | the 3D formulation or mesh changed |
| The representative plate's fins in 3D, about 10 min | `uv run python validation/level3_plate.py --run` | the pick changed |

Compare the study's `recommended` design, R_th and ΔP with `examples/output/gpu_coldplate/results.json`.

Then try to break the change: NaN, zero and negative inputs, both sides of a selection cut-off, one more point on the front.

## Setup and side effects

- `OSError: libGLU.so.1`: `apt-get install -y libglu1-mesa libxcursor1 libxinerama1 libxft2`.
- No Docker daemon (cloud session): `setsid dockerd >/tmp/dockerd.log 2>&1 &`, wait for `docker info`, then
  `docker pull "$(uv run python -c 'from level3.foam import IMAGE; print(IMAGE)')"`.
- The three Level 1 and Level 2 validation scripts rewrite the tracked `validation/*.json` with round-off and run-time differences. Run
  `git status` first, and afterwards restore the ones you did not mean to change.

## Report

1. **Ran:** each command, with its result. If something did not run, name it and say why.
2. **Tried to break:** the inputs you chose and what came back.
3. **Moved:** R_th, ΔP and the recommended design, before and after. Say "none" if none did.
4. **Evidence level:** tests, a known solution, agreement between solvers, or measured hardware. Level 1 and OpenFOAM agreeing
   is "two solvers agree on the same idealised problem", never "validated". Nine measured plates are compared in `validation/measured_plates.py`: say which
   plates pass and which miss, and that they cover resistance with water and gaps from 0.23 to 1.0 mm only.
