> **Closed on 2026-12-30.** Kept because code and results refer to it. Open questions are in [investigations/](../../../investigations/README.md).

# PLAN

| # | Day | Milestone | Acceptance check | Status |
|---|---|---|---|---|
| M0 | Tue 11/10 | Spec, toolchain decision, validation case | `validation/duct_fully_developed.py` within 1% of Shah & London; SPEC approved | done 11/10 |
| M1 | Wed 11/11 | One design end to end: geometry → mesh → solve → R_th, ΔP | Energy-balance error < 0.5%; limiting case (k_s → ∞, tall thin channel) reproduces duct validation; result within plausible range of 1D | done 11/10 (f·Re exact; parallel-plate Nu limit within 5%) |
| M2 | Wed/Thu | 1D straight-fin screen | Tests pass: polynomial vs Shah & London table, fin-efficiency hand calc, caloric term | done 11/10 |
| M3 | Thu 11/12 | Batch over ~10 Pareto-spread designs, `runs/<id>/` traceability | All runs complete from one command; each run dir has inputs, log, results JSON | done 11/10 (inputs, mesh, results, fields; no separate log file) |
| M4 | Fri 11/13 | Pareto + parity plots, confidence checks, `report.md` | `run_study.py examples/gpu_coldplate.yaml` produces all three; mesh-independence change < 1% | done 11/10 |
| M5 | Sat 11/14 | README, hero figure, publish | Fresh clone + `uv sync` + one command reproduces the report | done 11/12 (public repo; case study on GitHub Pages) |
| M6 | Sun 11/15 | Buffer | | used for SPEC Amendment 4 and the entrance-effect study |

Gate: if M1 is not working Wednesday night, stop and propose a simpler path.
After M4 (approved by Riccardo 11/10): Level 2 = 2D planar developing-flow Navier-Stokes, showcase case slot-jet impingement,
gated on the thermal solve validating against a known case (done 11/10 to 11/11, with the plan-view model for fin planforms).
Level 3 = 3D conjugate OpenFOAM model (done 11/23): straight fins as a check on Level 1, circular pins against straight fins.
Open work is tracked as GitHub issues; the order is in `docs/notes/work-plan.md`.
