# Build log

Raw material for the write-up (README and case study). One entry per working session:
what was tried, what the numbers were, what surprised us. Keep figures and commands reproducible.

## 2026-11-10 (Tue) — spec, toolchain, first solve
- Audit of the existing 1D model found circular-tube constants (Nu = 4.36, f = 64/Re) on rectangular
  channels and no fin efficiency, so the straight-fin screen is written fresh in this repo.
- Hand estimate before any code: channel-core ΔP is 0.6–5 kPa for 0.2–0.5 mm channels, Re 100–400.
  The 30 kPa budget only binds near 0.15 mm channels; no turbulence model is needed.
- Formulation: 2D conjugate cross-section, fully developed. Chosen because it keeps all four design
  variables and has exact reference solutions.
- Toolchain: gmsh + scikit-fem, pip-only. Validation against Shah & London at four aspect ratios:
  worst error 0.007% on f·Re and Nu_H1, 1.6 s total.
- First conjugate solves (PG25, 40 °C, 1 kW, 60×60 mm), 0.1–0.3 s each. The 1D column is a hand
  estimate (Shah & London polynomials + fin efficiency), not yet the packaged screen:

| Design (w × t × h mm, LPM) | Re | ΔP CFD / 1D (kPa) | R_th CFD / 1D (mK/W) |
|---|---|---|---|
| 0.5 × 0.5 × 2.0, 1.5 | 242 | 1.99 / 1.99 | 25.3 / 26.4 |
| 0.15 × 0.15 × 1.5, 1.5 | 110 | 26.45 / 26.46 | 9.31 / 9.24 |
| 0.3 × 0.3 × 3.0, 2.0 | 146 | 4.41 / 4.41 | 10.94 / 10.80 |
| 1.0 × 1.0 × 4.0, 1.0 | 161 | 0.17 / 0.17 | 46.7 / 48.9 |

- Observation: ΔP agrees to four figures because both models are fully developed with the same f·Re.
  The informative parity axis is R_th (−1% to +5% so far); ΔP parity only becomes interesting with
  entrance effects.

## 2026-11-10 (Tue, later) — field plot and a Level 2 prototype
- `tools/postprocess.py` plots axial velocity and temperature on the cross-section
  (`docs/figures/fields_w0300_t0300_h3000_q200.png`). Fin root-to-tip drop is about 2.3 K at 0.3 × 3 mm.
- Design ranges checked against published practice: Boyd lists copper skived fins at 0.1–0.8 mm thick with a
  0.1 mm minimum gap; an ASME direct-to-chip paper reports 100–200 µm fins and gaps, 1–2 mm tall
  (aspect ratio 10–20). Our 0.15 mm minimum and aspect ratio ≤ 10 sit inside that. No source found for base thickness.
- Prototype `docs/prototypes/level2_wavy_channel.py` (not part of V1): 2D planar steady Navier-Stokes, Taylor-Hood,
  Newton with Reynolds continuation, 15 s for eight solves.
  - Straight channel reproduces plane Poiseuille ΔP to three decimals at Re 20–200.
  - Sine-wave walls (0.3 mm gap, 0.3 mm amplitude, 2 mm wavelength): ΔP is 2.05× the straight-channel value at
    Re 20 and 2.31× at Re 200. Most of that is geometric (the gap normal to the flow narrows on the slopes);
    inertia adds about 13% between Re 20 and 200. No recirculation appears up to Re 200.
  - Surprise: in 2D at microchannel Reynolds numbers, wavy fins are a pressure-drop penalty with no new flow
    structure. The published enhancement (Sui et al. 2010) comes from Dean vortices, which are 3D.
    Wavy fins are therefore a Level 3 case, not a Level 2 one.

## 2026-11-10 (Tue, late) — V1 study runs end to end
- `run_study.py examples/gpu_coldplate.yaml`: 1008 designs screened in 3 ms, 10 solved with CFD in 1.6 s, about 3 s in total.
- 1D vs CFD on R_th along the front: mean |difference| 0.9%, max 2.9% (the widest, lowest-aspect-ratio channel).
- The honest reading: for straight fins in fully developed laminar flow, a correct 1D model is enough.
  The earlier 1D model (circular-tube constants, no fin efficiency) would not have been. CFD here is a check, not a discovery tool.
- Resistance floor: at 2 LPM the coolant heating term is 3.8 mK/W and the base 1.4 mK/W, so no fin design gets below about 5.2 mK/W.
  The best design in budget reaches 9.3 mK/W; flow rate and base, not fins, set what is left.
- Base thickness: literature spans 0.1–4.5 mm with no typical value; kept at 2 mm as a labelled assumption.

## 2026-11-10 (Tue, night) — requirements sense check, Level 2 solver, first slot-jet case
- ΔP budget check against published numbers: an 80 kW rack example budgets 124 kPa in total with 34 kPa in hoses and fittings;
  a 4 kW cold plate is quoted at 55 kPa for the full loop including fittings and quick-disconnects; one measured plate
  reaches 7.6 mK/W at 4 kPa. A 30 kPa budget for the channel core alone is high; 5–10 kPa is more representative.
  Flow guidance of 1.2–1.5 LPM per kW matches the 1–2 LPM range used here.
- The knee is real, not a plotting artefact: left of it, 10× more ΔP buys about 60% lower R_th (0.12 → 1.19 kPa, 39 → 15.7 mK/W);
  right of it, 22× more buys 41% (1.19 → 26.4 kPa, 15.7 → 9.3 mK/W). The bend comes from the coolant-heating and base terms,
  which fins cannot reduce.
- Level 2 solver (`level2/planar.py`): steady Navier-Stokes (Taylor-Hood, Newton with Reynolds continuation) plus energy.
  Validation on thermally developing flow between parallel plates (`validation/level2_thermal_entrance.py`):
  pressure drop exact to 4 decimals, fully developed Nu 8.243 vs 8.235 (+0.10%), local Nu within 0.64% of an independent
  finite-difference marching solution from x* = 0.002 to 0.1, energy balance −0.03%.
- First slot-jet case (0.3 mm slots, 0.6 mm gap, 6 mm pitch, 1.5 LPM): Re 30, ΔP 15 Pa, stagnation h 14.5 kW/m²K,
  mean 4.0 kW/m²K, R_th 71 mK/W. The field plot shows the stagnation zone, wall jet and a recirculation cell beside the jet
  (`docs/figures/slot_jet_example/fields.png`). Thermally it is far worse than fins: no area enhancement, and almost no pressure used.
- Scaling insight: slot Reynolds number depends only on the number of slots (Re = ρQ/μNL), and the wall-jet region behaves like a
  thin channel heated from one side, so heat transfer is set by the gap. Narrow gaps are where slot jets become competitive.

## 2026-11-10 (Tue, night) — slot-jet sweep vs straight fins
- 24 cases (slot 0.15/0.3 mm, gap 0.05–0.4 mm, pitch 2–8 mm, 1.5 LPM), 3–209 s each, all converged, energy balance within 0.01%.
  Results in `examples/output/level2_slot_jet/`.
- Thermal resistance is set almost entirely by the gap: about 57, 37, 24 and 16–17 mK/W at 0.4, 0.2, 0.1 and 0.05 mm.
  Slot width and pitch change it by a few percent.
- Pressure drop rises about 4× per doubling of pitch at fixed gap, with almost no thermal benefit, so the tightest pitch wins.
- Against the Level 1 fin front: slot jets are better below about 1 kPa (24 mK/W at 0.11 kPa vs 39 mK/W for fins at 0.12 kPa;
  16.4 at 0.85 kPa vs 18.2 at 0.79 kPa); fins are better above it (12 mK/W at 3.4 kPa, where the best jet is still 16).
  Caveats: the fin points at low ΔP are at 1.0 LPM and the jets at 1.5 LPM; every competitive jet design needs a gap of 0.05–0.1 mm,
  below the 0.15 mm feature limit applied to fins; pitches under 2 mm and gaps under 0.05 mm were not explored.

## 2026-11-10 (Tue, late night) — requirements amendment: rated flow, 6 kPa budget, 15 mK/W target
- Riccardo's sense check (SPEC Amendment 1): rated flow 1.5 LPM; core ΔP ≤ 6 kPa at rated flow; R_th ≤ 15 mK/W; recommend the
  lowest-ΔP CFD-verified design that meets both, else the lowest R_th within budget; the knee becomes secondary because it depends
  on where the front's end points are. Minimum slot-jet gap and slot width 0.1 mm. Plots restricted to the region of interest.
- Level 1, rated flow only, refined grid 12 × 8 × 7 = 672 designs (273 feasible). The 1D front within 6 kPa has only 9 points,
  so 9 designs (not 10) were solved with CFD.
- Recommended (rule `meets_target_lowest_dp`): 0.42 mm channels, 0.44 mm fins, 4.0 mm tall, 69 channels → 14.93 mK/W at 1.29 kPa,
  interface average 54.9 °C, peak 59.9 °C. The margin to the target is 0.5%; the 1D screen gives 14.79.
- Knee (secondary): 0.50 / 0.44 / 4.0 mm → 17.12 mK/W at 0.86 kPa. Lowest R_th within budget: 0.25 / 0.26 / 2.5 mm → 11.35 mK/W at 5.75 kPa.
- 1D vs CFD on R_th over the 9 designs: mean |difference| 1.1%, max 2.9%, mean signed +0.3%. ΔP within 0.03%. All confidence checks pass.
- Flow sensitivity of the recommended design (same geometry): 1.0 LPM → 0.86 kPa, 17.43 mK/W, 57.4 °C average;
  1.5 LPM → 1.29 kPa, 14.93 mK/W, 54.9 °C; 2.0 LPM → 1.73 kPa, 13.68 mK/W, 53.7 °C. The design misses the target below rated flow.
- Slot jets, 18 cases at 1.5 LPM (slots 0.1/0.2 mm, gaps 0.1/0.15/0.2 mm, pitches 1/2/4 mm), all converged in 1–85 s,
  energy balance within 0.002%. Best R_th 23.76 mK/W at 0.49 kPa (0.1 mm slot, 0.1 mm gap, 4 mm pitch). No case meets 15 mK/W;
  the best is 58% above it. R_th is set by the gap: about 24–26, 30–33 and 36–39 mK/W at 0.1, 0.15 and 0.2 mm.
- Jets vs fins at equal flow: jets win below about 0.35 kPa (24.6 mK/W at 0.03 kPa, where fins do not reach); fins match them at
  0.38 kPa (23.7 mK/W) and beat them above it, reaching the target at 1.3 kPa. With a flat base and ≥ 0.1 mm gaps, slot jets do not
  compete for this requirement; the earlier competitive cases needed 0.05 mm gaps.
- Slot-jet mesh study (0.2 mm slot, 0.1 mm gap, 2 mm pitch): 10/20/40 cells → R_th 24.3773/24.3780/24.3784 mK/W,
  ΔP 104.93/105.27/105.53 Pa; 20 → 40 changes R_th by +0.002% and ΔP by +0.25%.

## 2026-11-11 (Wed) — plan-view Level 2: fin planforms against the rated-flow requirements
- Riccardo asked for more ambitious fin topologies than straight fins (SPEC Amendment 2). Method: steady laminar 2D Navier-Stokes +
  energy in the plane of the fin layer (tall-fin limit), streamwise-periodic cell, developed dp/dx and h, put into the Level 1
  resistance network. New code: `level2/planforms.py` (gmsh builders), `level2/planview.py` (solve + network + figures),
  `level2/planview_sweep.py`, `validation/level2_planview_straight.py`; `level2/planar.py` gained the periodic solvers.
- Validation (gates): G1 straight channel f·Re = 24.0000 (exact to 1e-6) and Nu on 2w = 8.2353 (+0.004% vs 8.235);
  G2 energy balance 2e-15 on the straight cell; G3 Level 1 recommended design 0.422 / 0.444 / 4.0 mm: plan view ΔP 1.20 kPa vs
  Level 1 CFD 1.29 kPa (−7.1%), R_th 14.08 vs 14.93 mK/W (−5.7%). Both low, as expected without floor and cover.
- Why a periodic cell: a developing strip from a uniform inlet shows how slowly the thermal field settles at Pr 11.5. Periods
  needed to bring h within 2% of the periodic value: pins 3–4 (4–5 mm), offset strips 5 (10 mm), sinusoidal and zigzag 10 (20 mm),
  straight 20–25 mm. The last two developing periods agree within 0.2% on h and dp/dx and sit within 1% of the periodic cell
  (diamond +1.0%, others ≤ 0.5%). For straight fins over 60 mm the length-mean h is 8% above the developed value, so the
  developed values are conservative, as in Level 1.
- Mesh study (10 vs 20 cells across the reference gap, one design per topology): dp/dx ≤ 0.43%, h ≤ 0.55%. Energy balance ≤ 0.75%
  on every run (sharp-cornered diamonds worst). Thermal undershoot ≤ 0.3% of the wall-to-bulk difference, so no oscillation problem.
- Sweep at 1.5 LPM, 63 designs (12 straight, 10 sinusoidal, 10 zigzag, 10 offset strip, 11 circular pins, 10 diamond pins),
  all inside the limits, all converged, 231 s of solver time (Stage 2 checks 347 s).
- Best R_th within 6 kPa: circular pins 9.79 mK/W at 5.62 kPa (d 0.4, S_T 0.6, S_L 0.7, H 4); straight 10.48 at 4.35 (w 0.25);
  offset strips 11.36 at 5.66; zigzag 11.45 at 3.06; sinusoidal 11.54 at 3.24; diamond pins 10.38 at 5.30. Every topology meets 15 mK/W.
- At equal ΔP against the straight plan-view front (log-log interpolation): circular pins 1–7% lower R_th (−3.1% at 0.80 kPa,
  −3.8% at 1.86, −7.4% at 3.21, −3.3% at 5.62); zigzag +3%, sinusoidal +5%, diamond pins +2 to +8%, offset strips +2 to +12%.
  Nothing beats straight fins by more than 7.4%, so no "too good" alarm; the pin advantage is inside the plan view's own
  uncertainty (the tall-fin bias was measured on straight fins only).
- Why the others lose: in 2D, wavy channels at Re_Dh 90–150 have no Dean vortices and almost no separation, so they add length and
  pressure drop for Nu slightly below 8.235 (7.5); offset strips are held back by the 0.15 mm gap between rows, which forces in-row
  channels of 0.7 mm or more, half the fin density of straight fins at the same gap; pins win on h (8–16 kW/m²K) despite fin
  efficiencies of 0.38–0.55 at H = 4 mm.
- Recommendation (`tools.pareto.recommend`, rule `meets_target_lowest_dp`): circular pins d 0.4, S_T 1.0, S_L 0.9 mm, H 4 mm →
  14.90 mK/W at 0.80 kPa (Re_Dh 216, Re_d,max 50). Margin to target 0.7%; with the −5.7% tall-fin bias seen on straight fins it
  would miss. Straight fins in the same model: w 0.4 / t 0.4 → 13.36 mK/W at 1.31 kPa.

## 2026-11-11 (Wed, late) — requirements amendment 3: threshold and objective, 5 kPa, marginal-return rule
- Riccardo's changes (SPEC Amendment 3): threshold R_th ≤ 20 mK/W (must meet) and objective ≤ 15 mK/W (want) replace the single
  15 mK/W target; channel-core ΔP ≤ 5 kPa (one third of a 15 kPa plate allocation); recommendation by marginal return with cut-off
  0.25 replaces "lowest ΔP meeting the target" and the knee; capacity and pumping ratios reported; H / gap ≤ 10 applied to the plan view.
  Basis for the numbers in docs/literature.md (second pass, full-text OCP and Ortega et al. sources).
- New code: `tools.pareto.recommend_marginal_return` (pure function; returns index, rule, steps with returns, front, and whether the
  threshold and objective are met) and `tools.pareto.capacity_ratios`; `recommend` and `knee_index` kept but unused in reports.
  `tools.report.draw_requirements` draws the budget, threshold and objective lines with the two windows, used by all three comparison plots.
- Level 1 at 5 kPa: 672 designs screened, 258 feasible; the 1D front within budget has 8 points, so 8 designs were solved with CFD.
  1D vs CFD on R_th: mean |difference| 1.1%, max 2.9%, mean signed +0.4%. All confidence checks pass.
- Rule steps on the Level 1 CFD front (eligible front: 0.50, 0.42, 0.36, 0.30 mm channels):
  from 0.50 / 0.44 / 4.0 mm (17.12 mK/W at 0.86 kPa): returns 0.331 to 0.42 mm, 0.222 to 0.36 mm, 0.207 to 0.30 mm → move to 0.42 mm;
  from 0.42 / 0.44 / 4.0 mm (14.93 mK/W at 1.29 kPa): returns 0.141 to 0.36 mm, 0.159 to 0.30 mm → stop.
  Recommended: 0.42 / 0.44 / 4.0 mm, 14.93 mK/W at 1.29 kPa (the same design as under Amendment 1), meets the objective,
  interface 54.9 °C average. Capacity at the 20 K rise 1.34 kW, 1.04 kW per kPa, 30.9 kW per pumping W.
- Reference designs: lowest ΔP meeting the threshold 0.50 / 0.44 / 4.0 mm (17.12 mK/W, 0.86 kPa); lowest ΔP meeting the objective is the
  recommended design; lowest R_th within 5 kPa 0.30 / 0.26 / 2.5 mm (12.58 mK/W, 3.79 kPa). The 0.60 mm design (20.05 mK/W at 0.57 kPa)
  misses the threshold by 0.3%; had it qualified, its return to 0.50 mm is 0.39, so the walk would end at the same design.
- Slot jets (plot redrawn, no re-solve): best 23.76 mK/W at 0.49 kPa; no case meets the 20 mK/W threshold.
- Plan view, H / min gap ≤ 10 (gap = true minimum distance between solids): of the 63 original designs, 36 break it (straight 6,
  sinusoidal 4, zigzag 4, offset strip 7, circular pins 7, diamond pins 8). Offset strips (3 eligible), circular pins (4) and diamond
  pins (2) fell below 5, so 15 designs were added at H = 2–4 mm with gaps ≥ H/10 (`--extend` solved only those, all converged, 1–11 s
  each, energy balance ≤ 0.49%). Eligible now: 6, 6, 6, 8, 8, 8 of 78 converged.
- Per-topology picks (marginal return, plan-view numbers): straight w 0.4 / t 0.4 / H 4 → 13.36 mK/W at 1.31 kPa (one step from w 0.5,
  return 0.283); sinusoidal w 0.4, amp 0.3, λ 4 → 13.58 at 1.54 (single-point eligible front); zigzag w 0.4, amp 0.3, λ 4 → 13.44 at 1.46;
  offset strip l 2.0 / t 0.4 / p_t 1.6 → 18.36 at 0.50 (stops at its first point: every return 0.19–0.23; misses the objective);
  circular pins d 0.4 / S_T 0.8 / S_L 0.9 → 12.65 at 1.42 (two steps); diamond pins s 0.4 / S_T 1.0 / S_L 0.7 → 12.28 at 2.51.
- Cross-topology pick: circular pins d 0.4, S_T 0.8, S_L 0.9, H 4 → 12.65 mK/W at 1.42 kPa, meets the objective; path
  offset strip (0.50 kPa) → straight w 0.5 (0.75 kPa, e 0.404) → pins S_T 1.0 / S_L 0.9 (0.80 kPa, e 0.822) → S_T 0.9 / S_L 0.9
  (1.03 kPa, e 0.309) → S_T 0.8 / S_L 0.9 (1.42 kPa, e 0.264) → stop (best further 0.230). The 0.822 step joins two points 6% apart in ΔP;
  the nearest-qualifying rule would have taken that step at any return above 0.25, so it does not change the pick.
- Circular pins against the eligible straight front at equal ΔP: −3.1% (0.80 kPa), −3.7% (1.03), −2.6% (1.37), −4.1% (1.42), −5.8% (1.86).
  The eligible straight front ends at 3.10 kPa (w 0.3 / t 0.3 / H 3), so there is no comparison above that. Best within 5 kPa:
  pins 10.61 mK/W (d 0.3, H 3, 4.19 kPa) vs straight 11.63 (3.10 kPa). Wavy fins +2.4 to +4.3%, diamond pins +2 to +7%, offset strips
  +2 to +12%. The pin advantage remains inside the plan view's own 6% tall-fin bias.

## 2026-11-15 — Selection rule: objective clause, ΔP-ratio guard, denser Level 1 study, cut-off sensitivity (issue #13, SPEC Amendment 4)
- New code: `tools.pareto.recommend_marginal_return_objective` (the Amendment 3 walk plus a guard that ignores a further point less
  than `min_dp_ratio` = 1.10 × the current ΔP, and an objective clause), `cutoff_sensitivity`, `stable_cutoff_range`, `local_returns`;
  `tools.report.plot_cutoff_sensitivity` and `plot_local_returns`. `recommend_marginal_return` stays; with the guard and clause off the
  new function reproduces it on every test case.
- Level 1 grid 23 × 15 × 13 = 4,485 designs (nests the earlier 12 × 8 × 7), 1,783 feasible within 5 kPa, 18 on the 1D front, all 18
  solved with CFD (2.4 s of CFD, about 5 s for the whole study). Five earlier designs are solved again and reproduce their earlier CFD
  numbers exactly. 1D vs CFD on R_th: mean |difference| 1.0%, max 2.9%, mean signed +0.1%. Re 113–177. All confidence checks pass.
- The earlier pick (0.42 / 0.44 / 4.0 mm, 14.93 mK/W at 1.29 kPa) is no longer on the 1D front: 0.42 / 0.39 / 3.75 mm sits at almost
  the same point (14.90 mK/W at 1.29 kPa) and edges it in 1D (14.76 vs 14.79 mK/W). It is not solved in the new study.
- New Level 1 pick: 0.39 / 0.39 / 3.75 mm, 14.05 mK/W at 1.60 kPa (interface 54.0 °C average, 59.0 °C peak; capacity 1.42 kW at 20 K).
  Walk: 0.55 / 0.44 / 4.0 (18.47, 0.70 kPa) → 0.50 / 0.44 / 4.0 (e 0.378) → 0.46 / 0.44 / 4.0 (0.346) → 0.42 / 0.39 / 3.75 (0.327)
  → 0.39 / 0.39 / 3.75 (0.277) → stop (best further 0.187). Why it changed: the earlier grid had no front point between 1.29 and
  2.28 kPa, and the return to 2.28 kPa was 0.141; the denser grid adds a point 24% higher in ΔP whose return is 0.277. The rule is
  sensitive to how finely the front is sampled, in both directions; the guard handles points that are too close, not points that are
  too far apart.
- Local returns between neighbouring CFD front points fall from about 0.7 at 0.2 kPa to 0.28–0.38 between 0.7 and 1.6 kPa, then drop to
  0.13 (1.6 → 2.1 kPa), recover to 0.28 (2.15 → 2.64 kPa) and fall to 0.07 and 0.19. The falloff is gradual, not a knee: between
  0.7 and 1.6 kPa every step returns 0.28–0.41, and the pick moves by one front point (1.29 ↔ 1.60 kPa) as the cut-off crosses 0.277.
- Cut-off sensitivity, Level 1: 0.05–0.10 → 0.27 / 0.26 / 2.5 mm (11.92, 4.66 kPa); 0.15 → 0.33 / 0.34 / 3.25 (12.79, 2.64);
  0.20–0.25 → 0.39 / 0.39 / 3.75 (14.05, 1.60); 0.30–0.60 → 0.42 / 0.39 / 3.75 (14.90, 1.29), through the objective clause from 0.35 up.
- Plan view (re-selection from saved results, no solves; all design numbers unchanged): the objective clause fires on offset strips
  (walk stops at l 2.0 / t 0.4 / p_t 1.6, 18.36 mK/W at 0.50 kPa; continues to l 1.0 / t 0.3 / p_t 1.2 / H 3, 14.58 mK/W at
  1.57 kPa). The guard fires once, across topologies: from straight w 0.5 (0.75 kPa) the 0.82 return to sparse pins at 0.80 kPa
  (ratio 1.06) is skipped; the walk goes to pins S_T 0.9 / S_L 0.9 (e 0.404) and then to the same pick as before, circular pins d 0.4,
  0.8 × 0.9 mm, 12.65 mK/W at 1.42 kPa. Other per-topology picks unchanged.
- Cut-off sensitivity, plan view across topologies: 0.05–0.10 → pins d 0.3 (10.61, 4.19 kPa); 0.15–0.20 → pins 0.8 × 0.7 (11.88,
  1.86); 0.25 → pins 0.8 × 0.9 (12.65, 1.42); 0.30–0.40 → pins 0.9 × 0.9 (13.78, 1.03); 0.45–0.60 → pins 1.0 × 0.9 (14.90, 0.80),
  through the objective clause from 0.50. Circular pins win at every cut-off; which pin array is a cut-off choice.

## 2026-11-15 (Sun) — entrance effects (issue #12)
- Sources (full text): Muzychka & Yovanovich (2002) Parts I and II (MUN repository); dos Reis & Altemani (COBEM 1999) for Kays's laminar
  Kc, Ke fits. Not obtained: Shah & London (1978), Kays (1950), Shah (1978). The decoded Part I/II text needed a Type 3 font map
  (dvips glyph names, base 36 minus 360).
- 1D option (`tools/screen_1d.py`, `entrance_effects=True`): recommended design 14.79 → 14.30 mK/W (1D), core ΔP ×1.020, inlet/outlet
  +18.6 Pa (Kc 0.752, Ke 0.047, σ 0.487). Developed path unchanged: 24 new tests, the study output identical apart from a timing line.
- CFD-anchored (Level 1 CFD + 1D increment): 14.93 → 14.44 mK/W, 1.294 → 1.320 kPa core, 1.339 kPa with inlet/outlet. Objective margin
  0.5% → 3.7%. Widest channel 35.98 → 28.55 mK/W (x* 0.018). 0.60 / 0.44 / 4.0 mm drops from 20.05 to 18.58 mK/W and so enters the
  threshold window; the marginal-return walk becomes 0.60 → 0.50 → 0.42 mm (returns 0.337, 0.293) and stops at the same design (best further
  return 0.150). Ranking by R_th unchanged.
- Resolved (plan view, tall-fin limit, five designs): h +25.2%, +7.8%, +5.9%, +5.2%, +4.2% (w 1.0, 0.50, 0.42, 0.36, 0.30 mm) against the
  1D option in the plate limit +13.7%, +4.7%, +3.7%, +3.3%, +2.7%; core ΔP +5.2%, +1.7%, +1.3%, +1.2%, +1.0% against +7.3%, +2.4%, +1.9%,
  +1.7%, +1.4%. Resolved developing-channel excess 0.69–0.70 ρU²/2 on all five; plenum-to-plenum inlet + outlet −0.10 to +0.26 ρU²/2
  against Kays Kc + Ke 0.43–0.86. Mesh 8 → 16 cells: h +0.008%, ΔP −0.001%; energy balance ≤ 0.05%.
- First try put the uniform profile at x = 0 on the wall corner: the core-ΔP increment grew with the mesh (1.81 / 1.89 / 2.16% at 4 / 8 /
  16 cells) because the inlet pressure is singular there. A 1 mm slip lead-in fixed it (1.340 / 1.339%).
- Gate on 1D vs resolved increments (10%) fails on both R_th (−36%) and ΔP (+41%); diagnosis in the summary. Re-blending the source's
  entrance asymptotes with the exact developed Nu of parallel plates gives +6.0% against +5.9% resolved, so the thermal gap is the
  developed anchor, not the entrance asymptotes.

## 2026-11-15 — entrance effects re-anchored and rerun on the 18-design Level 1 set (issue #12, continued)
- Merged `main` (SPEC Amendment 4) into `feat/entrance-effects`; shared docs were append-only on both sides.
- K(∞) search: Ray, Durst & Ray (2017, arXiv:1707.04947) Table 2 gives K1 = 0.6802 for a parallel-plate channel at Kn = 10⁻⁴
  (high-Re asymptote of K_fd). Muzychka & Yovanovich (2009, J. Fluids Eng. 131, 111105) is now read in full: it gives Shah's
  model with K(∞) as Eq. 3 but no K(∞) table. du Plessis & Collins (1992) tabulate fRe and L+ only. Shah & London's 1971
  Stanford report (DTIC AD0736260), which has the rectangular-duct K(∞) table, could not be downloaded here.
- Re-anchored 1D: thermal blend to Nu_H1, ΔP = ΔP_fd + 0.680·ρU²/2, inlet/outlet separate. Default study output unchanged
  (run into a temp folder: results.json and figures byte-identical, report.md differs only in the timing line).
- Recommended design 0.39 / 0.39 / 3.75 mm (CFD + 1D increment): R_th 14.05 → 13.66 mK/W, core ΔP 1.600 → 1.617 kPa, Kays
  inlet/outlet 20 Pa (separate). Objective margin 6.3% → 8.9%. Widest 1.00 mm: 35.98 → 28.37 mK/W.
- Resolved tall-fin check (five designs, 1.00 / 0.42 / 0.39 / 0.36 / 0.27 mm channels): h +25.2, +5.9, +5.1, +4.8, +3.7% against
  1D +21.9, +6.0, +5.3, +5.0, +3.9%; core ΔP +5.19, +1.34, +1.18, +1.11, +0.86% against +5.15, +1.30, +1.14, +1.08, +0.83%.
  Contribution differences R_th −10.8, +1.9, +3.1, +3.6, +5.6%; ΔP −0.9, −2.7, −2.9, −2.8, −2.8%. Gate (recommended): pass.
  The earlier formulation on the same design: −36% and +41%. Mesh 8 → 16 cells: h +0.007%, ΔP −0.001%; energy ≤ 0.05%.
- Selection rule on the corrected values: walk 0.65 → 0.60 → 0.55 → 0.50 → 0.46 → 0.42 / 0.39 / 3.75 mm and stop: the step to
  0.39 / 0.39 / 3.75 returns 0.248 (0.277 fully developed). Not applied; reported for Riccardo.

## 2026-11-23 (Mon) — Level 3 stage one: 3D straight fins in OpenFOAM against Level 1 (issue #10)
- Toolchain. OpenFOAM v2406 (`opencfd/openfoam-default:2406`, native arm64, 1.9 GB) pulled and ran first time in Docker.
  FEniCSx 0.9 from conda-forge installed in 60 s with the libmamba solver but would not import until `yaml` was pinned to 0.2.5;
  a 3D Taylor-Hood Stokes probe with MUMPS took 14.7 s / 1.25 GB at 59 k unknowns and 92.5 s / 3.65 GB at 0.44 M, and had not
  finished after 20 min at 1.45 M (stopped). Pins need Navier-Stokes with Newton plus conjugate energy on a submesh, so FEniCSx means writing
  a solver; OpenFOAM is the pick.
- Model. Half fin + half channel, 2 mm base, adiabatic cover, symmetry both sides, cyclic over one pitch streamwise.
  `chtMultiRegionSimpleFoam`, two blockMesh regions conformal at the interface. Flow held at the Level 1 mean velocity by
  `meanVelocityForce` (its gradient is in Pa/m in the compressible solver: 26.7 kPa/m × 60 mm = 1.60 kPa). Energy as linear rise +
  periodic part, the sink a compiled `scalarCodedSource` normalised to remove exactly the applied heat. Two snags: coded sources
  refuse to compile as root (run the container as the host user), and the entrypoint changes directory (use absolute paths).
- Convergence. Cross-stream velocity and pressure residuals stay at O(0.1–1) normalised because the fields are round-off
  (|u_y| ≈ 1e-12 m/s), so `residualControl` never fires; runs use a fixed count and G4 checks u_x and both energy residuals and the
  flatness of R_th and ΔP. SIMPLEC with relaxation 0.9 / 1.0 diverged in 14 iterations; plain SIMPLE 0.7 / 0.7 / 0.9 converges
  linearly (u_x residual 1e-8 after about 500 iterations on the production mesh, 1500 on the fine one).
- Numbers (six cases in parallel, one core each, 9 min 20 s wall; peak memory 0.54–0.61 GB per container):

| Design | Level 1 R_th / ΔP | 3D coarse (1.1 k cells) | 3D production (8.6 k / 6.5 k) | 3D fine (69 k / 52 k) | Richardson |
|---|---|---|---|---|---|
| 0.387 / 0.387 / 3.75 (pick) | 14.049 mK/W / 1599.9 Pa | +0.66% / −2.20% | +0.17% / −0.54% (38 s) | +0.05% / −0.14% (559 s) | +0.01% / −0.00% |
| 1.000 / 0.444 / 4.00 (widest) | 35.979 mK/W / 181.6 Pa | +1.10% / −1.99% | +0.26% / −0.49% (32 s) | +0.07% / −0.12% (395 s) | +0.02% / −0.00% |

- Gates on the pick: G1 +0.17% / −0.54% (±2%), G2 +0.12% / −0.41% (±2%), G3 interface heat vs applied 9e-9% (1%), G4 residuals
  ≤ 4.2e-11, R_th and ΔP flat to 4.4e-8% over the last 10%. All pass. Observed order of accuracy 2.0–2.1. f·Re on the fine mesh
  21.061 against the exact duct series 21.090 (−0.14%), widest 18.211 against 18.233.
- What it means. The 3D finite-volume solve, built independently of Level 1 (different method, mesh, code, and a third dimension),
  converges to the Level 1 P2 finite-element numbers to within 0.02%. Level 1's production mesh is the more accurate of the two at
  the same cost; the 3D production mesh reads 0.2% high on R_th and 0.5% low on ΔP. For a straight channel the periodic 3D solution
  has no streamwise variation, so this validates the conjugate plumbing (interface coupling, base conduction, adiabatic cover,
  caloric term, bookkeeping of n, flux and flow), not three-dimensional flow physics; pins are where that starts.

## 2026-11-23 (Mon, evening) — Level 3 stage two: circular pins against straight fins in 3D (issue #10)
- Mesh. gmsh in plan (Frontal-Delaunay for quads, recombined: all quadrilaterals), extruded in z through the base and the fin
  layer, `gmshToFoam` → `splitMeshRegions -cellZonesOnly` → `createPatch` for cyclic and symmetry patches. Conformal interface,
  all hexahedra, non-orthogonality ≤ 31°, skewness ≤ 0.57. Cell x ∈ [−S_L/2, 3S_L/2] so no pin is cut by a cyclic plane.
  Production (factor 2): wall size gap/64, core gap/24, 48 layers over the pins, 8 in the base; 0.28–0.33 M cells.
- P0 (the pick as a 0.05 mm slip slab, fluid only, flux on the pin walls = the plan-view problem). Plan factor 1 / 2 / 4:
  h 11768 / 11263 / 11205 W/m²K, dp/dx 23772 / 23721 / 23736 Pa/m; plan view 11159 and 23675. Production +0.92% and +0.20%,
  2× finer +0.52% and −0.06%. Gate (3%, 2%) passed.
- Coarse conjugate pick (43 k cells) serial against four processes: 15.2288 mK/W and 1512.57 Pa both, to 4e-11 relative;
  749 s against 205 s. Parallel trusted.
- First production attempt stalled: three cases on two processes each, the solid energy equation hit 50 GAMG cycles every outer
  iteration (base cells of aspect ratio up to 170) and the containers ran at a quarter of their CPU, 4 s per iteration. Restarted
  with three processes each and the solid solve at relTol 0.1: 0.8 s per iteration, 5000 iterations in 65–71 min, peak 0.9–1.0 GB.
  Lesson: never oversubscribe the Docker VM with MPI jobs; a P0 rerun alongside slowed production two- to three-fold.
- Results (3D vs plan view): 0.9 × 0.7 mm 14.68 vs 12.91 mK/W (×1.137), 1.480 vs 1.370 kPa (×1.080); pick 0.8 × 0.9 mm
  15.24 vs 12.65 (×1.205), 1.518 vs 1.420 (×1.069); 0.8 × 0.7 mm 13.45 vs 11.88 (×1.132), 1.993 vs 1.865 (×1.069). Straight
  fins: plan-view pick 0.40 / 0.40 / 4.0 mm in 3D 14.14 mK/W at 1.387 kPa (×1.058, ×1.061; 2× finer +0.12%, −0.41%).
  Residuals ≤ 7e-10, R_th and ΔP flat to 2e-7, energy balance 8e-10. Coarse against production: −0.11% R_th, −0.36% ΔP.
- Why the pins lose more than straight fins: the floor. The plan-view network gives the floor (83% of the plan area for the pick)
  the pins' h, so 15–21% of the heat goes through it; in 3D the floor carries 3.7–5.4% (wall heat flux split by face orientation).
  The pin temperature falls to about the bulk temperature by mid-height (fin efficiency was already 0.46 in the plan view), so
  most pin heat leaves near the root, in the slow flow next to the floor.
  Corrected 2026-12-04 (`level3/height_profile.py`, read from the saved cases): the flux along the pin is nearly uniform
  (30–41 kW/m²) and the floor only slows the bottom 0.2 mm. The cause is coolant stratification: next to the floor the coolant
  is 8.0 K above its mean, at the cover 3.6 K below; the pin wall falls 8.0 K root to tip, the straight fin 2.8 K.
- Equal ΔP against the 3D straight reference (Level 1 CFD designs plus the two 3D straight points): +4.1%, +8.2%, −1.6%;
  plan view −2.6%, −4.1%, −5.8%. The pick is dominated in 3D by its 0.9 × 0.7 mm neighbour. Near 2 kPa the straight reference is
  a chord between Level 1 grid designs, and the 0.40 / 0.40 / 4.0 mm point shows such a chord can sit 3% above a real design, so
  −1.6% there is a tie.
- Detached: mesh gate (pick at factor 4, 2.6 M cells, five processes, 10000 iterations from a uniform start, about 3.5 s per
  iteration, so roughly ten hours; mapping the production solution with `mapFields` segfaulted on T at the coupled patches) and
  full-pitch transient (0.68 M cells, steady start, a lateral velocity kick in pin A's wake, then `chtMultiRegionFoam` to 0.15 s,
  second-order backward time stepping, Co ≤ 1.5). Two snags found by smoke tests on the coarse mesh: a `#` comment in controlDict is read as a
  directive, and `0/uniform/time` carried the steady deltaT of 1 s into the transient start.

## 2026-12-24 (Thu) — straight fins in 3D at each pin design's ΔP (work plan piece 9)
- One straight design per pin design, chosen by Level 1 CFD at no more ΔP, then solved in 3D at three mesh levels (cloud, 4 cores): 14.07, 14.01
  and 13.31 mK/W at 1.471, 1.504 and 1.980 kPa. Against Level 1 +0.16 to +0.17% R_th, −0.55% ΔP; 2× finer +0.12%, −0.41%. All gates pass.
- Pins against them: +4.3%, +8.8%, +1.0% (published, against the interpolated line: +4.1%, +8.2%, −1.6%).
- The last figure is fragile: with an aspect-ratio limit of 9.5 instead of 10 for the straight fins only, the pins lead there.

## 2026-12-24 (Thu) — before the representative-plate study (SPEC Amendment 5)
- One number carries a fin design to any plate: h_eff, fin root to local coolant per base area. In developed laminar flow it does not depend on flow,
  plate size or heat source, so one Level 1 solve per fin shape serves side-to-side and split flow (half the flow over half the length: a quarter of the
  fin pressure drop).
- 1D against CFD on a spread of 200 fins inside the limits: h_eff −8.5 to +13.7%, pressure drop within 0.06%. The low end is short, wide fins. The
  first search assumed the 1D value never reads low and would have missed designs there, so it now allows 10% and stops if a design breaks that.
- Conduction along the fins (N5), all fin copper added to the base along the channels, 0.21 / 0.20 / 4.0 mm fins, 1.5 L/min: centre +0.1 mK/W side to
  side and +0.7 to +0.9 with split flow; hottest point −1.5 to −4.4%. An upper bound, since real fins are cooler than their roots. Left out.

## 2026-12-24 (Thu) — the representative-plate study (`run_plate.py`, about 2 min on 4 cores)
- 5,606 fins screened, 403 solved. Pick 0.21 / 0.20 / 4.00 mm: h_eff 78.7 kW/m²K, 4.82 kPa. The first study's fins: 36.7 and 1.60 kPa.
- 1D h_eff against the CFD on the 403: −0.2 to +17.4%, inside the 10% the search allows for on the low side.
- Fins chosen for split flow come out at the floor of the design space (0.15 / 0.15 / 2.50 mm). That is the smallest gap allowed, not an optimum.
- Fins 40 mm square cannot carry the 50 mm heater, so that change is shown on the 35.3 mm heater only.
- Independent review before merging (own cross-section solver, own plate solution): 4.82 kPa, 15.42 at the centre, 30.83 at the hottest point of the 35.3 mm
  heater, against 4.82, 15.41 and 30.81 here. It found no unit or area error. It did find claims stronger than their evidence, now corrected: pins "lose"
  (0 to 8%, below what N15 lets us rank), 1D "agrees" (17% high on the new fins), jets compared at a different pressure drop, "27% lower" without saying it takes
  three times the pressure, and Pinkus quoted as needing more pressure when the paper compares at equal pressure.
- What the review added: the best fins at each thickness. Going from 0.20 to 0.30 mm costs about 0.5 mK/W.
- The search allows the 1D h_eff to read 10% low. Checked on 60 fins across the whole allowed range: worst 9.2% (0.50 / 0.50 / 1.00 mm, h_eff 8). The review found 9.4%.
  Close to the limit, but every such fin has under a third of the winning h_eff, and the study stops if a solved fin breaks it.
- The automatic Codex review of the pull request found two more, both real: a failed mesh check left the summary saying "Pick" and "meets must", and `--plot-only` would
  redraw maps with a changed configuration beside results saved for the old one. A failed check now withdraws the recommendation at the top of the
  summary, and `--plot-only` stops when any saved input (problem, fluid, heater, limits, targets, sweep values) differs.
- The new fins in 3D (`validation/level3_plate.py --run`, OpenFOAM v2406, 1,080 / 8,640 / 69,120 cells, 9.5 min): 12.212 mK/W and 4,795 Pa on the production mesh
  against 12.191 and 4,824 from the CFD (+0.17%, −0.61%); 12.199 and 4,817 on the fine mesh. Every gate of the first study passes. This is the plate part under
  even heat: no interface, no small heater, no ports.

## 2026-12-24 (Thu) — nine measured plates (`validation/measured_plates.py`, about 2 min on 4 cores)
**Superseded by the entry of 2026-12-25: 22 visible markers were missing from these readings.**
- Prediction against measurement, points within 10%: straight fins 14 of 14 (copper) and 9 of 9 (copper-tungsten); slim pins 10 of 14 and 17 of 17; wide pins 4 of 18 and 6 of 18;
  wide pins with wide slots 0 of 19 twice; split flow 2 of 5. Three plates of nine pass every point.
- Order of the four layouts: wrong for copper at 1.5, 2.5 and 3.5 L/min, right for copper-tungsten at 1.5 L/min only.
- Why pins miss: the plan-view solver heats the pin wall evenly. A copper pin holds nearly one temperature round its section, so its nose takes more heat. For the wide pins
  at 3.9 L/min the film also moves 11 to 19% between two meshes, so there is no settled steady answer. Part of why split flow reads high: the thin thermal layer where the cold water enters, under the sensor, is left out.
- Reading the plots: 20 automatic readings from figure 12A of the pins paper were white gaps between markers or hidden markers. All were dropped after a check by eye. No verdict changed.

## 2026-12-25 (Fri) — the nine plates again, after an adversarial review
- The review found visible markers missing from the readings. A sweep of every curve in figure 12A found 22: 5 for straight copper, 10 for straight copper-tungsten, 5 and 2 for the slim pins.
  Seven more were up to 0.1 mK/W off and are corrected. Two wide-pin markers at 0.94 L/min stay out: the rule starts at 0.95. How they were read: fit the outline of each marker to the pixels of its colour;
  on markers in full view the fit repeats the earlier readings to 0.02 mK/W, and figure 13C repeats the slim copper pins to 0.03.
- Solved at each measured flow instead of filling in between seven flows. The straight line had hidden up to 2 points of error at low flow.
- Points within 10%: straight fins 19 of 19 in both metals; slim pins 15 of 19 and 17 of 19; wide pins 5 of 18 and 6 of 18; wide slots 0 of 19 twice; split flow 2 of 5. **Two plates of nine pass, not three.**
  The slim copper-tungsten pins had passed only because their two lowest flows were missing.
- Straight fins: -7.4 to -0.3% (copper), -5.1 to +3.1% (copper-tungsten). 42 to 57% of each reading is interface, base and water. On the rest the copper error runs from -17% at 0.97 L/min to -0.5% at 3.89.
- A second solver, written by the reviewer, gives the same resistances within 1.2% on six points (`tests/test_measured_plates.py`).
- Order of the four layouts: wrong at every flow in copper, right only at 1.5 L/min in copper-tungsten. Lead of the slim copper pins over straight fins: measured 8, 13 and 19% at 1.5, 2.5 and 3.5 L/min, predicted 8% each time.
- The check on the 3D pins could pass on a number that was not finite, ignored the half-size mesh's own gates and said nothing about the middle flow. Fixed; the rule and the verdict did not change.
- Slim pins on the 1 kW plate (`level3/pins_on_plate.py --run`, 27,258 cells, 4 min): 0.92 kPa, 22.4 mK/W at the centre and 26.3 at the hottest point under the 50 mm heater, 39.9 and 41.4 under the 35.3 mm one.
  Best straight fins inside that pressure drop, 0.43 / 0.20 / 4.00 mm: 21.8 and 25.8, 38.9 and 40.5. Straight fins of 0.5 mm or more, 0.50 / 0.50 / 4.00 mm: 26.1 and 29.9, 45.9 and 46.9.

## 2026-12-31 (Thu) — the slim pins fail in 3D
- Highest flow on a mesh twice as fine (1,584,856 cells, 1.7 h in a cloud session): 8.45 against 7.60 K/kW, +11.2% with a limit of 10%. All solver checks met. The narrow pass of 2026-12-25 is gone, so no pin
  plate passes in 2D or 3D. `validation/level3_diamond_pins.py` now takes the highest flow from that mesh, and the page, README and C3 follow. Details in investigations 003 and 011.
- Wide pins with 0.5 mm slots, copper and copper-tungsten: no verdict. Half and full mesh differ by 7.6 and 6.9% with a limit of 3% (001, 002).
