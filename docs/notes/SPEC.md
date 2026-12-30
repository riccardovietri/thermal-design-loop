# SPEC — Cold-plate design loop (V1)

Status: **FROZEN 2026-11-10 (approved by Riccardo).** Changes need his sign-off.

## Purpose
Automate an engineer's design loop for a direct-to-chip cold plate:
need → design space → 1D screen → CFD on the shortlist → confidence checks → Pareto front → recommendation.
Every step is a plain function/CLI that runs without an LLM. One command reproduces the study.

## Requirements case (`examples/gpu_coldplate.yaml`)
| Item | Value |
|---|---|
| Heat load | 1,000 W, uniform flux over the finned footprint (27.8 W/cm²) |
| Footprint | 60 × 60 mm, flow length 60 mm |
| Coolant | PG25 (25 vol% ≈ 26 mass% propylene glycol), 40 °C inlet, constant properties at 40 °C from CoolProp `INCOMP::MPG[0.26]`: ρ = 1010.6 kg/m³, cp = 3958 J/kg·K, k = 0.481 W/m·K, μ = 1.394 mPa·s (Pr = 11.5) |
| Flow rate | 1–2 LPM (design variable) |
| ΔP budget | ≤ 30 kPa, channel core only (no manifolds/QDs), at 40 °C inlet |
| Plate | Copper, k = 390 W/m·K, 2 mm base (fixed), cover adiabatic, no tip clearance |

## Design variables
| Variable | Range |
|---|---|
| Channel width `w_ch` | 0.15–1.0 mm |
| Fin thickness `t_fin` | 0.15–1.0 mm |
| Fin height `h_fin` | 1.0–4.0 mm |
| Flow rate | 1.0–2.0 LPM |

Channel count = floor(60 mm / (w_ch + t_fin)).

## Constraints
- Core ΔP ≤ 30 kPa.
- Manufacturing (skived copper): w_ch ≥ 0.15 mm, t_fin ≥ 0.15 mm, h_fin / t_fin ≤ 10, h_fin / w_ch ≤ 10.

## Objectives
- Minimise R_th and core ΔP. **Hero plot: R_th vs ΔP.** Hydraulic pumping power is reported, not optimised.
- R_th = (area-average base temperature at the chip interface − T_inlet) / Q.
  Includes base conduction, fin/convection and caloric rise; excludes TIM and R_jc.
  The max-temperature version (outlet end) is also reported.

## Physics
### "CFD" (2D conjugate cross-section, fully developed)
Unit cell: half fin + half channel + base, symmetry on both sides.
- Momentum: μ∇²w = dp/dx in the fluid, no-slip on fin, base and cover.
- Energy: fluid ρ·cp·w·∂T/∂x = k_f∇²T; solid k_s∇²T = 0; ∂T/∂x constant from the overall energy balance.
- BCs: uniform flux on the base underside, adiabatic cover, symmetry sides, continuity at fluid–solid interfaces.
- Laminar only (expected Re ≈ 100–700); a design with Re > 2000 is rejected, not solved.
- Not captured: hydrodynamic/thermal entrance effects, inlet/outlet losses, flow maldistribution,
  property variation with temperature, axial variation of heat flux.

### 1D screen (in this repo; upstream to thermal-mcp-server after the demo)
- f·Re(α): Shah & London rectangular-duct polynomial.
- Nu(α): Shah & London Nu_H1 polynomial (four heated walls), applied with adiabatic-tip fin efficiency
  on the fin sides and η = 1 on the channel floor; cover adiabatic.
- R_th = R_base + R_fin/conv + caloric (Q / 2ṁcp). Fully developed, to match the CFD.
- thermal-mcp-server supplies the resistance-network structure; its circular-tube constants are not used.

## Pipeline
1. `screen_1d`: full-factorial/LHS sweep of ≥ 300 designs, filter by constraints.
2. `pareto`: 1D Pareto front; pick ~10 designs spread along it.
3. `make_geometry` + `mesh`: parametric unit cell in gmsh; mesh-quality metrics recorded.
4. `run_cfd`: scikit-fem solve; writes `runs/<design_id>/` (inputs, logs, results).
5. `check_confidence`: mesh independence (3 levels, one design), linear-solver residual, energy-balance error.
6. `postprocess` + `report`: CFD Pareto plot, 1D-vs-CFD parity plot, recommendation, `report.md`.

## Deliverables
- `uv run python run_study.py examples/gpu_coldplate.yaml` → Pareto plot, parity plot, `report.md`.
- `tools/` with typed, JSON-serialisable functions and a CLI each.
- Tests for the 1D screen and post-processing; confidence checks in the report.
- Public GitHub repo (MIT) with README: problem, 3-step diagram, hero figure, how to run.

## Out of scope (V1)
3D, developing flow in the main study, FEA, web UI, cloud runs, renaming thermal-mcp-server,
autonomous agent. Stretch: MCP wrapper over the same tools; one streamwise case to bound entrance error.

## Amendment 1 (2026-11-10, approved by Riccardo)
Supersedes the flow-rate, ΔP-budget and recommendation items above where they conflict; everything else stands.
- **Rated flow** is 1.5 LPM (1.5 LPM per kW). The Pareto study is run at rated flow only; flow is no longer a design variable.
  Flow sensitivity (1.0 and 2.0 LPM) is reported for the recommended design.
- **Pressure budget:** channel core ΔP ≤ 6 kPa at rated flow (replaces 30 kPa).
- **Thermal target:** R_th ≤ 15 mK/W.
- **Recommendation rule:** among CFD-verified designs that meet both the ΔP budget and the R_th target, recommend the one with
  the lowest ΔP. If none meets the target, recommend the lowest R_th within budget and say so. The knee (existing definition:
  the point on the CFD-verified front farthest from the chord between its end points in log-log space) is still computed and
  reported as secondary information.
- **Plots** show the region of interest only.

## Amendment 2 (2026-11-11, requested by Riccardo)
Adds to scope; everything above stands.
- **Scope now includes** a plan-view Level 2 evaluation of sinusoidal, zigzag, offset-strip and pin-fin (circular and diamond)
  planforms, with straight fins computed the same way as the reference, against the Amendment 1 requirements: 1 kW uniform over
  60 × 60 mm, PG25 at 40 °C, rated flow 1.5 LPM, channel-core ΔP ≤ 6 kPa, R_th ≤ 15 mK/W, copper k = 390 W/m·K, 2 mm base.
- **Manufacturing limits for these planforms:** minimum solid feature 0.15 mm, minimum fluid gap 0.15 mm, fin height ≤ 4 mm,
  fin height / minimum fin thickness ≤ 10.
- **Method:** steady laminar 2D Navier-Stokes + energy in the plane of the fin layer (tall-fin limit), developed-periodic
  pressure gradient and heat-transfer coefficient, put into the Level 1 resistance network (base + convection with fin efficiency
  + coolant heating). Entrance effects excluded, as in Level 1.
- **Level 1 pipeline unchanged** (`run_study.py`, `tools/`).

## Amendment 3 (2026-11-11, approved by Riccardo)
Supersedes the ΔP-budget, thermal-target and recommendation items of Amendment 1 (and their use in Amendment 2); everything else stands.
1. **Rated flow** stays 1.5 LPM.
2. **Two-tier thermal requirement:** threshold R_th ≤ 20 mK/W (must meet) and objective R_th ≤ 15 mK/W (want). This replaces the
   single 15 mK/W target.
3. **Pressure budget:** channel-core ΔP ≤ 5 kPa at rated flow (replaces 6 kPa), one third of a 15 kPa whole-plate allocation.
4. **Recommendation by marginal return** (replaces "lowest ΔP that meets the target" and the knee):
   - Candidates are the CFD-verified designs with ΔP ≤ budget and R_th ≤ threshold. Take their non-dominated front, sorted by ΔP
     ascending.
   - Start at the lowest-ΔP front point. From the current point i, look at every front point j further along and compute the
     return e(i→j) = −ln(R_j / R_i) / ln(ΔP_j / ΔP_i). If any j has e ≥ the cut-off, move to the nearest such j and repeat.
     Stop when no further point gives e ≥ the cut-off relative to the current point, and recommend the point where the walk stopped.
   - The cut-off is 0.25 (a doubling of ΔP must buy at least about 16% lower R_th); it is set in the requirements file as
     `marginal_return_cutoff`.
   - The report states whether the recommended design meets the objective.
   - If no design meets the threshold within budget, the lowest R_th within budget is recommended and the report says clearly that
     the threshold is not met. If no design is within budget, the study stops with an error.
   - The rule is a pure function in `tools/pareto.py` that returns the index, the rule name and the steps taken with their returns.
     The old `recommend` and `knee_index` functions stay in the code but are no longer used in the reports.
5. **Extra columns for every CFD-verified design** in the reports and results JSON: capacity_kw = threshold × heat load / R_th / 1000
   (the heat load the design could carry at the threshold base-to-inlet rise, 20 K at 1 kW); capacity_kw_per_kpa = capacity_kw / ΔP
   in kPa; kw_per_pumping_w = heat load / (ΔP × volumetric flow) / 1000, using hydraulic power. The definitions are stated in the
   report, with a note that both ratios always favour the lowest ΔP inside the window, which is why they are reported and not used
   to choose.
6. **Level 1 aspect-ratio limit H / gap ≤ 10 applies to the plan-view results** as well. Designs that break it are excluded from the
   fronts and the recommendation and listed as excluded with the reason. Solves are not repeated for this; a topology left with
   fewer than 5 eligible designs gets added designs to restore about 8.

## Amendment 4 (2026-11-15, approved by Riccardo)
Adds to the recommendation rule of Amendment 3 and to the Level 1 study size; everything above stands.
1. **Objective clause.** If the marginal-return walk stops at a design that misses the R_th objective, and a design further along the
   eligible front meets the objective, the rule continues to the lowest-pressure-drop design on that front that meets it. The report
   states this as its own outcome in plain words: the walk stopped at X; the rule continued to Y to meet the objective. If no further
   design meets the objective, the pick stays where the walk stopped and the report says the objective is not met.
2. **Guard against nearly coincident points.** When the return from the current point i to a further point j is computed, j is
   ignored if ΔP_j / ΔP_i is below a minimum ratio, so two designs that are almost the same point cannot produce a large return. The
   minimum ratio is 1.10 by default and is set in the requirements file as `min_dp_ratio`. The report states the guard and lists
   ignored points as skipped.
3. **Denser Level 1 study.** Every design on the 1D Pareto front within the budget is solved with the 2D conjugate CFD, not a spread
   of about ten (`n_cfd: all`). The design grid is refined so that it contains the earlier grid: channel width 23 geometric levels and fin
   thickness 15 geometric levels from 0.15 to 1.0 mm, fin height 13 levels from 1.0 to 4.0 mm in 0.25 mm steps (4,485 designs). The
   mesh setting is unchanged, and the whole study must still run in well under a minute.
4. The rule stays a pure function in `tools/pareto.py` (`recommend_marginal_return_objective`); `recommend_marginal_return`,
   `recommend` and `knee_index` stay in the code. A cut-off sensitivity (0.05 to 0.60 in steps of 0.05) is reported beside the
   recommendation; it does not change how the recommendation is made.

## Amendment 5 (2026-12-24, approved by Riccardo)
**Design conclusions move to a representative plate.** The 60 × 60 mm problem above spread the heat over the whole plate (28 W/cm²) and
judged it by a limit measured on a 30 × 30 mm heater, so the two did not describe the same test. It also set one flow path and an
aspect-ratio limit that shut out plates already on sale. Its results stay as published, marked as earlier work, and still serve as
solver checks.

1. **The problem** is `examples/plate_1kw.yaml`. Every value has a row in `docs/ASSUMPTIONS.md` (N1 to N16) with its source and the
   strongest objection to it.

   | | Design case | Harder case |
   |---|---|---|
   | Heat, 1 kW | even over 50 × 50 mm, 40 W/cm² | even over 35.3 × 35.3 mm with no lid, 80 W/cm² |
   | Finned copper | 50 × 50 mm on a 2 mm base | same |
   | Coolant | PG25 at 40 °C, 1.5 L/min | same |
   | Flow path | side to side, and split flow beside it | same |
   | Interface | 0.08 K·cm²/W | same |
   | Requirement, centre to inlet with interface | must 22, want 17 mK/W, after the plate part is divided by 0.8 | none; 30 mK/W as a yardstick, **indicative** |
   | Pressure drop at 1.5 L/min | 15 kPa: 10 for ports and manifolds (not modelled), 5 for the fins | same |
   | Fins | straight, skived; gap and fin ≥ 0.15 mm; height ≤ 4 mm and ≤ 20 × the thinner of the two | same |

2. **Reported:** centre, mean and hottest point, with plate and interface shown separately.
3. **One rule picks the fins:** the lowest resistance inside the pressure limit. It replaces the marginal-return rule and the objective
   clause of Amendments 3 and 4 for this problem. The same choice at limits from 1 to 20 kPa is reported beside it, because the limit is
   an allocation.
4. **One assumption is changed at a time** from the design case, with the fins fixed, and the effect is shown for each. The changes are listed
   under `shown_at`.
5. **No ranking on differences under 10%** without a measurement.
6. **Left out:** pins, slot jets, ports and manifolds, uneven flow. Left out is not ruled out.
7. **What was known beforehand.** Quick 1D and CFD runs of this problem were made while the code was written. No value above was changed
   because of them.
