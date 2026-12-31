> **Closed on 2026-12-30.** Kept because code and results refer to it. Open questions are in [investigations/](../../../investigations/README.md).

# PROGRESS

## Resume here
**2026-12-30, issue #46, transient branch.** Only short timing runs so far. No high-flow verdict. Run
`uv run python validation/level3_wide_pins_transient.py --run --mesh 0.5` first (both slots and both Courant targets, one four-core job at a time).
Inspect drift and energy before `--run --mesh 1`. Repeat the same command after interruption. Use `--gap 0.5` or `--gap 1` and
`--co 1` or `--co 0.5` to isolate a case for extension with `--passes 40`, then 80 if needed. No options judges the saved high endpoints.
Keep the low and middle points from the steady study. The failed steady high points stay in their own file.

- From the half-size steady snapshots for 0.5 and 1 mm slots, subtract half the bulk rise divided by 1 kW from the plate R to estimate
  the solid-to-water R (4.80 and 7.99 mK/W). Copper and water volumes times volumetric heat capacity give 86/36 and 71/55 J/K.
  A fixed water temperature gives RC of 0.41 and 0.57 s. The periodic sink removes the imposed heat, so both temperatures can move.
  A two-lump difference decays with R times C_s C_f / (C_s + C_f), about 0.12 and 0.25 s, versus 9.51 and 17.38 ms per cell transit.
  These are sizing estimates. Neither a steady snapshot nor a transit count proves the mean has settled.
- Four-core OpenFOAM timing under `runs/level3/pins/wide_transient/` on AC with other solves running. Half-size `smoke05` and `smoke10`
  took 42 s / 109 steps and 9 s / 56 steps to 2 ms. Production-mesh `timing05` and `timing10` used 60 SIMPLE steps, then 0.4 and 0.8 ms.
  After the ramp the last halves took 58 s / 25 steps of 8 µs and 8 s / 14 steps of 28.6 µs. Allow about 16 and 2 hours for 20 passes
  including warm-up, excluding the separate half-size checks. Flow changes, CPU contention and additional passes could change this substantially.

**2026-12-29.** The public page is one case study, `docs/index.html`, built on pictures: a 3D view of the plate under four heat layouts, all 5,606 fin shapes with the pick, the heat layouts side
by side, and the model against measured plates. The engineering detail is folded at the bottom. The separate hotspot pages redirect into it, and the README shows the same pictures. The first study is
in `docs/notes/first-study.md` and is not linked from the front. No study result changed. The next thing worth solving is one wide-pin layout in 3D at a low and a high flow, to learn why those
plates miss by up to 40%. It would not change the pick.

**State on 2026-12-25: the design problem has been replaced.** Riccardo judged the 60 × 60 mm problem unrealistic and accepted a new set of assumptions
(SPEC Amendment 5, ASSUMPTIONS N1 to N16). `run_plate.py` solves it and `examples/output/plate_1kw/summary.md` has the results. The older README
text is in `docs/notes/first-study.md`.

- **Measured plates** (`validation/measured_plates.py`, ASSUMPTIONS C1 to C8): nine published plates, nothing fitted, every point within 10% or the plate fails. **Two pass, both with the same
  0.5 mm straight fins, in copper (-7.4 to -0.3%) and copper-tungsten (-5.1 to +3.1%).** All six pin plates and the split-flow plate fail. The readings were corrected on 2026-12-25 after a review found
  missing markers: ignore every earlier number, "within 3.5%" and "three of nine" included.
- **Slim diamond pins in 3D** (`validation/level3_diamond_pins.py`): -7.0, +3.2 and +8.8% against the measured copper plate. A narrow pass. On the 1 kW plate (`level3/pins_on_plate.py`) they read 22.4 mK/W
  against 21.8 for the best straight fins at the same pressure drop: too close to rank, so the pick stays.
- Pick: 0.21 / 0.20 / 4.00 mm (gap / fin / height), 15.4 mK/W at the centre and 19.7 at the hottest point of a 50 × 50 mm heater, interface included,
  4.8 kPa in the fins. On a 35.3 × 35.3 mm heater: 27.6 and 30.8. The best fins from 3 to 10 kPa are within 10% of it, and
  a 0.30 mm fin costs 0.5 mK/W.
- The heater size (+12.2) and the interface (−1.6 to +4.8) move the centre reading more than any modelling detail in the first study (0.7 or less, 1.4 on the
  smaller heater).
- Reviewed on 2026-12-24 by an independent agent and by Codex; findings and fixes are in `docs/notes/build-log.md`. The new fins agree with a 3D solve within 0.2% on
  resistance and 0.7% on pressure drop (`validation/level3_plate.py`). The 1D screen reads 17% high on them, so do not quote it for tall, thin fins.
- Still open: no ports, manifolds or uneven flow, no measured plate with fins as fine as the pick, spreading from a small source not confirmed.
- **Next: the steps under "Finish line" in `docs/notes/work-plan.md`.**

### The first study (60 × 60 mm), as it stood
State on 2026-12-04: Levels 1 to 3 are merged to `main` and the README and case study (`docs/index.html`) quote the 3D result.
On 2026-12-10 the planning files and `prototypes/` moved under `docs/` and the README first screen was reworked (no results changed).

- Level 1 recommends 0.39 / 0.39 / 3.75 mm straight fins: 14.05 mK/W at 1.60 kPa, 6.3% margin on the 15 mK/W objective
  (4,485 designs screened, 18 solved, 1D vs CFD 1.0% mean, 2.9% max).
- Level 3 stage one (3D OpenFOAM, straight fins) reproduces the Level 1 CFD: +0.17% R_th, −0.54% ΔP on the recommended design,
  +0.26% / −0.49% on the widest channel. The test suite also checks `run_cfd()` against a separate
  finite-volume code, within 0.021% on three cases (issue #24, closed).
- Level 3 stage two (issue #10): the plan view's pin lead does not survive in 3D. At equal ΔP the three pin designs are +4.1%,
  +8.2% (the plan-view pick, dominated by its 0.9 × 0.7 mm neighbour) and −1.6% (a tie within the straight reference's uncertainty
  near 2 kPa), against −2.6%, −4.1%, −5.8% in the plan view. Mesh gate and transient check finished and pass.
- Why (`level3/height_profile.py`, `examples/output/level3_pins_vs_straight/height_profiles.png`): fully developed coolant is
  stratified, 8.0 K above its mean next to the floor, so the floor carries 3.7–5.4% of the heat instead of the 15–21% the plan-view
  network gives it (ASSUMPTIONS V4); the flux along the pin is nearly uniform and the thin pin falls 8.0 K root to tip (straight fin 2.8 K).

**The order of work for both repositories is now in `docs/notes/work-plan.md`** (2026-12-24), with validation first. Issue #11 has an owner.
**Pieces 2 to 5 of that plan (issues #24, #25, #23, #20) are done**, merged 2026-12-24 as pull requests #36 to #39. Pieces 6 and 7 are
in thermal-mcp-server.

**Piece 9 is done** (`level3/equal_dp.py`, `examples/output/level3_straight_equal_dp/summary.md`): against straight fins chosen for the same ΔP
and solved in 3D, the three pin designs are +4.3%, +8.8% and +1.0% in R_th, so the −1.6% near 2 kPa came from the interpolated reference.
The +1.0% rests on the aspect-ratio limit of 10: with 9.5 for the straight fins only, it turns into a pin lead. The README and case study
still quote the earlier comparison.

What those four changed for anyone running the code:
- `run_cfd()` and the 1D screen refuse impossible inputs, and `run_cfd()` refuses Re > 2000. A study with a flow-sensitivity point above
  that limit stops with an error.
- `planview_sweep --extend` reuses a result only if its recorded inputs and solver version match. The committed results have no such
  record, so the first `--extend` solves all 78 designs again (about 5 min). Re-solved on Linux they agree with the committed values
  within 0.05% on R_th and 0.13% on ΔP, with the same picks.
- With `entrance_effects=True`, peak R_th uses the local h at the outlet: 18.84 instead of 18.49 mK/W on the recommended design. Average
  R_th and all published numbers are unchanged.

The list below is the older one, kept for its reasoning.

Earlier list: (1) issue #11, a measured plate, the main gap; (2) a 3D pin sweep over shorter and thicker pins, which the
stratification argument says should lose less (not run); (3) done 2026-12-24;
(4) code issue #22 (#20, #23, #24 and #25 are done).

`level3/` also runs in a cloud session (2026-12-23): on a root host the solver drops to an ordinary user, and peak memory falls back
to cgroup v1. Setup is in `.claude/skills/verify/SKILL.md`; `validation/level3_smoke.py` repeats the committed coarse and production
results there. The fine mesh runs there too (about 10 min, three at once). Not tried in the cloud: the pin cases. `--launch-long` still uses the macOS `caffeinate`, and
`run_study.py --plot-only` needs `runs/` from one full run.

## Open questions
- **Closed 2026-12-24: is the design problem representative?** No, and it is replaced (SPEC Amendment 5). The flow is sourced (1.5 LPM per kW, OCP). The heat is spread evenly over the whole 60 × 60 mm
  (ASSUMPTIONS R2, 28 W/cm²), while the 20 mK/W threshold comes from a guideline for a 30 × 30 mm heater (R8, 111 W/cm²), so the two do not
  describe the same test. The 5 kPa budget is still our own allocation (N11), so the best fins at each limit from 1 to 20 kPa are now shown.
- Entrance effects (issue #12, closed): with the correction applied, the selection rule would stop at 0.42 / 0.39 / 3.75 mm
  (return 0.248 against 0.25). Selection uses fully developed values; the case study says so.
- The 0.25 cut-off is a judgment; the pick holds for 0.20 to 0.25 (sensitivity in the report).
- Non-straight planforms have no known volume process at 0.15 mm in copper (ASSUMPTIONS V11); they are a modelling comparison only.

## Done
- 2026-11-10: M0 spec frozen, toolchain validated (0.007% vs Shah & London).
- 2026-11-10: M1 one design end to end (`tools/mesh.py`, `tools/run_cfd.py`).
- 2026-11-10: M2 1D straight-fin screen (`tools/screen_1d.py`), Pareto tools (`tools/pareto.py`).
- 2026-11-10: M3/M4 batch study, confidence checks, plots, report (`run_study.py`, `tools/check_confidence.py`,
  `tools/report.py`). `uv run pytest` → 16 passed.
- 2026-11-10: Level 2 solver (`level2/planar.py`), validation (`validation/level2_thermal_entrance.py`), slot-jet case and sweep
  (`level2/slot_jet.py`, `level2/sweep.py`). `uv run pytest` → 18 passed.
- 2026-11-10: Level 2 prototype (`docs/prototypes/level2_wavy_channel.py`), findings in `docs/notes/build-log.md`.
- 2026-11-10: SPEC Amendment 1: rated flow, 6 kPa budget, 15 mK/W target, `tools.pareto.recommend`, flow sensitivity,
  region-of-interest plots, 18-case slot-jet sweep at rated flow with a mesh study. `uv run pytest` → 21 passed.

- 2026-11-11: SPEC Amendment 2, plan-view Level 2 for fin planforms (`level2/planforms.py`, `level2/planview.py`,
  `level2/planview_sweep.py`, `validation/level2_planview_straight.py`); gates G1–G3 pass; 63 designs, all converged.
  `uv run pytest` → 30 passed.
- 2026-11-11: SPEC Amendment 3: two-tier R_th (20 / 15 mK/W), 5 kPa budget, `tools.pareto.recommend_marginal_return` (cut-off 0.25)
  and `capacity_ratios`, new report columns and step table, plots with threshold and objective windows; plan view: H / gap ≤ 10
  applied (36 designs excluded), 15 designs added (78 converged), per-topology and cross-topology picks in
  `examples/output/level2_planview/summary.md`. `uv run pytest` → 38 passed.

- 2026-11-12: Readable figures (`feat/readable-figures`): shared style `tools/plotstyle.py`, one-line titles with captions in
  the markdown, plan-view comparison split into an overview (`pareto_topologies.png`) and per-planform panels
  (`pareto_topologies_panels.png`), `--plot-only` for `run_study.py`, `--fields` for the plan-view sweep, `--cells` for the slot-jet CLI.
  No numeric result changed.
- 2026-11-15: Entrance effects (issue #12, `feat/entrance-effects`): 1D option `entrance_effects=True` (off by default),
  `level2/entrance.py`, `examples/output/entrance_effects/summary.md`. Recommended design 14.93 → 14.44 mK/W, core ΔP
  1.294 → 1.320 kPa; objective still met; recommendation unchanged. Resolved-check gate on the 1D increments fails
  (−36% R_th, +41% ΔP, tall-fin limit), reported untuned. `uv run pytest` → 64 passed.
- 2026-11-15: Entrance correction re-anchored (approved) and rerun on the 18-design Level 1 set: thermal blend to Nu_H1,
  K(∞) = 0.680 (Ray, Durst & Ray 2017), inlet/outlet separate. Recommended 0.39 / 0.39 / 3.75 mm: 14.05 → 13.66 mK/W, core ΔP
  1.600 → 1.617 kPa, objective margin 8.9%. Gate now passes (+3.1% R_th, −2.9% ΔP). On corrected values the rule would stop at
  0.42 / 0.39 / 3.75 mm (return 0.248 vs 0.25); not applied. `uv run pytest` → 81 passed.

- 2026-11-15: SPEC Amendment 4 (issue #13): `tools.pareto.recommend_marginal_return_objective` (objective clause, ΔP-ratio guard
  1.10), denser Level 1 study (4,485 designs, all 18 front designs solved, about 5 s), cut-off sensitivity and local-return figures;
  plan view re-selected from saved results (offset strips now 14.58 mK/W at 1.57 kPa via the clause). Details in `docs/notes/build-log.md`.
- 2026-11-15: README and case study brought in line with Amendment 4 (`docs/case-study-update`): fin-shape comparison as the first
  README figure, every case-study number and figure from the committed results, cut-off and local-return paragraph, entrance-effect
  paragraph (numbers from #18), indicative measured-plate comparison (issue #11), work-plan gate for issue #10 reads results.json.
- 2026-11-18: Review corrections (`docs/review-corrections`), after an external adversarial review (Codex, GPT-6) of main at
  d85f40c: `tests/test_docs_consistency.py` (README and case study against the committed results, written failing first);
  case study and README corrected (cross-topology pick 12.6 not 12.7 mK/W, 1D split labelled as 1D with its 13.9 total,
  wetted area 6.2 to 10.3 times the heated footprint, ratio wording, entrance gate scope, energy-balance and duct-validation
  scope, heated width 59.64 mm); report, plan-view and entrance generators reworded and regenerated without solves. No
  results JSON changed.

- 2026-11-23: Level 3 (issue #10): 3D conjugate OpenFOAM model (`level3/`). Stage one, straight fins against Level 1, gate passed.
  Stage two, circular pins against straight fins: the plan-view pin lead does not survive. Failed confidence checks now block
  the recommendation (issue #21).
- 2026-12-04: Height profiles of the saved 3D cases (`level3/height_profile.py`) explain the pin result; README, case study,
  ASSUMPTIONS V4 and the 3D summary updated; issues triaged and labelled.

## Result of the example study
Rated flow 1.5 LPM, 4,485 designs screened (1,783 feasible within 5 kPa), all 18 on the 1D front solved. 1D vs CFD on R_th: mean
|diff| 1.0%, max 2.9%. All confidence checks pass.
Recommended (`marginal_return`, cut-off 0.25, ΔP-ratio guard 1.10): 0.39 mm channels, 0.39 mm fins, 3.75 mm tall → 14.05 mK/W at
1.60 kPa, meets the objective (margin 6.3%), interface 54.0 °C average, 59.0 °C peak. Walk: 0.55 / 0.44 / 4.0 (18.47, 0.70 kPa) →
0.50 (0.378) → 0.46 (0.346) → 0.42 / 0.39 / 3.75 (0.327) → 0.39 / 0.39 / 3.75 (0.277) → stop (best further 0.187).
Pick holds for cut-offs 0.20–0.25; 0.30–0.60 → 0.42 / 0.39 / 3.75 mm (14.90 mK/W at 1.29 kPa); 0.15 → 2.64 kPa; ≤ 0.10 → 4.66 kPa.
Flow sensitivity: 1.0 LPM 16.55 mK/W (misses the objective), 2.0 LPM 12.80 mK/W.
Lowest ΔP meeting the threshold: 0.55 / 0.44 / 4.0 mm → 18.47 mK/W at 0.70 kPa. Lowest R_th in budget: 0.27 / 0.26 / 2.5 mm → 11.92 mK/W at 4.66 kPa.
Slot jets at 1.5 LPM with ≥ 0.1 mm features: best 23.8 mK/W at 0.49 kPa; none meets the 20 mK/W threshold.

## Open items
- Open code finding of the 2026-11-18 review: #22 (selection guard depends on front sampling). #20, #21, #23, #24 and #25 are fixed.
- The slot-jet and Level 3 solvers have no input checks like those of issue #25, and their saved results no record like that of #23.
- CLIs exist for screen_1d, mesh, postprocess and run_study; run_cfd, check_confidence, pareto and report are functions only (#14).
- The energy-balance check passes at 1e-12 because the base temperature field is linear near the chip interface;
  it is a real check but a weak one.
- Dow lists cp about 4% above CoolProp for PG25; unresolved, low impact.

## Notes for a fresh session
- Run everything with `uv run`.
- GitHub: public repo riccardovietri/thermal-design-loop (renamed from coldplate-design-loop on 2026-11-12); work goes on branches and merges by pull request.
