# Thermal design loop

**Choosing the fins of a liquid cold plate for a 1 kW chip: a 1D model screens the designs, 2D and 3D CFD check it,
and the answer is plain straight fins.**

![Thermal resistance vs pressure drop](examples/output/gpu_coldplate/pareto.png)

*Straight fins at 1.5 LPM. Grey dots: the 1D screen; blue: designs checked with CFD; ring: the recommendation. Shading marks the 5 kPa budget
with the 20 mK/W threshold (light) and the 15 mK/W objective (darker).*

| Designs screened | Recommended design | 1D screen vs CFD | Circular pins in 3D |
|:---:|:---:|:---:|:---:|
| **4,485** | **14.0 mK/W at 1.60 kPa** | **1.0%** average, **2.9%** worst | **4.1% worse, 8.2% worse, 1.6% better** |
| 1D model; the 18 on the Pareto front checked with CFD | straight copper fins: 0.39 mm channels, 0.39 mm fins, 3.75 mm tall | difference in thermal resistance over the 18 CFD designs | three pin designs against straight fins at equal pressure drop; a 2D plan-view model had pins 3–6% ahead |

Limits: everything here is model against model. No measured plate has been compared yet; that is a first-pass limitation
([issue #11](https://github.com/riccardovietri/thermal-design-loop/issues/11)).

**[Read the case study: Choosing a cold plate for a 1 kW chip](https://riccardovietri.github.io/thermal-design-loop/)**

![Temperature and heat flux along the fin height](examples/output/level3_pins_vs_straight/height_profiles.png)

*Why pins lose in 3D. Along the fin height, for the plan-view picks: fin wall (copper) and coolant (blue) temperature relative to the mean coolant temperature, and the heat flux through the fin wall.*

**In one line: the plan view over-credits pins because it cannot see that heat has to travel up the pin and that the coolant at the bottom is already warm.**
More in [Pins in 3D](#pins-in-3d).

## Run it

One command, about five seconds on a laptop:

```bash
uv sync
uv run python run_study.py examples/gpu_coldplate.yaml
```

On Linux, gmsh also needs a few system libraries (the ones CI installs):
`sudo apt-get install -y libglu1-mesa libxcursor1 libxinerama1 libxft2`.

How it was built: I set the requirements, made the modelling decisions and reviewed the results; AI coding agents assisted
development. The pipeline itself is deterministic and calls no LLM.

## The problem

A 1 kW chip on a 60 × 60 mm copper cold plate, cooled by 25% propylene glycol at 40 °C. At a rated flow of 1.5 LPM, with a channel-core
pressure budget of 5 kPa, a thermal-resistance threshold of 20 mK/W that must be met and an objective of 15 mK/W, which fin geometry
is worth its pressure drop, and how far can a hand-calculation-level model be trusted to answer that?

## How it works

A 1D physics model screens 4,485 fin geometries, a conjugate CFD model checks all 18 on the Pareto front, and the output is
a recommendation with the evidence for trusting it.

```mermaid
flowchart LR
    A[Requirements<br/>requirements.yaml] --> B[1D screen<br/>4,485 designs, 15 ms]
    B --> C[CFD on the shortlist<br/>every design on the 1D Pareto front]
    C --> D[Confidence checks<br/>mesh, residuals, energy balance]
    D --> E[Pareto front, parity plot,<br/>recommendation, report.md]
```

1. **Screen.** A 1D resistance network (Shah & London laminar duct correlations, fin efficiency, coolant heating) evaluates every
   combination of channel width, fin thickness and fin height at rated flow, and discards designs that break the pressure or manufacturing limits.
2. **Verify.** Every design on the 1D Pareto front within the budget (18 here) is solved with a 2D conjugate finite-element model of the channel cross-section
   (gmsh + scikit-fem): fluid velocity, and temperature in the fluid, fin and base together.
3. **Decide.** Mesh independence, solver residual and energy balance are checked and reported (the last two are conservation
   and consistency checks, not evidence of thermal accuracy). Among CFD-verified designs within the
   pressure budget that meet the threshold, the rule starts at the lowest pressure drop and moves along the front while a further design
   returns at least 0.25 in log-log terms (a doubling of pressure drop must buy at least about 16% lower resistance), ignoring designs
   less than 10% further in pressure drop; it recommends the point where that stops. If that point misses the objective and a further
   design meets it, the rule continues to the lowest pressure drop that does, and says so. If nothing meets the threshold, the lowest
   resistance within budget is recommended and flagged.

## What it found

The figure at the top of this page is the result: the 1D screen in grey, the CFD-checked front in blue, the recommendation ringed.

| | Channel / fin / height | R_th | ΔP |
|---|---|---|---|
| Recommended (marginal return, meets the 15 mK/W objective) | 0.39 / 0.39 / 3.75 mm | 14.0 mK/W | 1.60 kPa |
| Lowest ΔP meeting the 15 mK/W objective | 0.42 / 0.39 / 3.75 mm | 14.9 mK/W | 1.29 kPa |
| Lowest ΔP meeting the 20 mK/W threshold | 0.55 / 0.44 / 4.0 mm | 18.5 mK/W | 0.70 kPa |
| Lowest resistance within 5 kPa | 0.27 / 0.26 / 2.5 mm | 11.9 mK/W | 4.66 kPa |

The rule walks the front from 0.55 mm channels in four steps, with returns of 0.38, 0.35, 0.33 and finally 0.28 from 0.42 mm to 0.39 mm
channels (6% lower resistance for 1.24× the pressure drop); every further design returns 0.19 or less, so it stops there. The report
lists every step, and for each design the heat load it could carry at a 20 K rise (1.42 kW for the recommended one) and the heat moved
per watt of pumping power.

The cut-off of 0.25 is a judgment, so the report re-runs the rule from 0.05 to 0.60: the pick holds from 0.20 to 0.25; from 0.30 up it
is the 0.42 mm design at 1.29 kPa, below 0.20 it moves to higher pressure drop. Returns between neighbouring designs fall gradually
(about 0.7 at 0.2 kPa, 0.28–0.41 from 0.7 to 1.6 kPa, mostly below 0.2 beyond), so there is no sharp knee for the cut-off to find.
An earlier, coarser grid stopped at 1.29 kPa because it had no design between 1.29 and 2.28 kPa; the denser grid adds one whose
return clears the cut-off.

All at the 1.5 LPM rated flow. The recommended design averages 54.0 °C at the chip interface; at 1.0 LPM it rises to 16.5 mK/W
(56.5 °C), at 2.0 LPM it falls to 12.8 mK/W (52.8 °C).
The 1D screen and the CFD agree on thermal resistance to 1.0% on average and 2.9% at worst.
For the straight-fin designs studied here (laminar, fully developed, uniform heat flux, 2D cross-section), the 1D model gives the
same answer as the CFD; the CFD is the evidence for that statement, not a replacement for it. Agreement between two models is not
agreement with hardware: no measured plate has been compared yet ([issue #11](https://github.com/riccardovietri/thermal-design-loop/issues/11)).

![1D vs CFD](examples/output/gpu_coldplate/parity.png)

*1D screen against conjugate CFD for the 18 designs on the front: thermal resistance (left) and pressure drop (right).*

The velocity and temperature fields of the recommended design's cross-section are in the
[report](examples/output/gpu_coldplate/report.md#confidence-checks), with the mesh study.

Full output: [`examples/output/gpu_coldplate/report.md`](examples/output/gpu_coldplate/report.md).

Level 2 (`level2/`, 2D planar Navier-Stokes) tests confined slot-jet arrays on a flat base at the same flow, with jet gaps and slots
of at least 0.1 mm: the best reaches 23.8 mK/W at 0.49 kPa, so none meets the 20 mK/W threshold
([comparison](examples/output/level2_slot_jet/pareto_compare.png): 18 slot-jet arrays coloured by jet gap, marker by slot width,
against the straight-fin CFD designs, all at 1.5 LPM PG25, 1 kW over 60 × 60 mm).

## More topologies

Level 2 also has a plan-view model (`level2/planview.py`): 2D Navier-Stokes and energy in the plane of the fin layer for
sinusoidal and zigzag channels, offset strip fins and staggered circular and diamond pins, solved as developed-periodic cells and put
into the same resistance network as Level 1, at the same 1.5 LPM, footprint and 0.15 mm manufacturing limits, with fin height at most
10 times the narrowest gap.

![Pareto front of each fin planform at equal flow](examples/output/level2_planview/pareto_topologies.png)

*Thermal resistance against pressure drop for six fin shapes (78 plan-view designs solved, 1.5 LPM); the ring is the design the rule picks in this plan-view model. It does not hold up in 3D (below).*

The figure shows each planform's Pareto front over its eligible designs (1.5 LPM PG25 at 40 °C, 1 kW over
60 × 60 mm, copper, 2 mm base). The ring is the design the rule picks across all planforms. The 36 designs whose fins are taller
than 10 × their narrowest gap are left out. The plan view has no floor or cover: on straight fins it reads ΔP 7% and R_th 6% below
the cross-section CFD.

![Each fin planform against straight fins](examples/output/level2_planview/pareto_topologies_panels.png)

*One panel per planform: its designs and front in colour against the straight-fin front in grey, with the planform's own pick ringed.*

![Flow and temperature around staggered circular pins](examples/output/level2_planview/fields_pin_circle.png)

*Staggered circular pins in plan view (0.4 mm diameter, 0.7 × 0.6 mm pitch, 1.5 LPM): speed with streamlines (top) and temperature above the local bulk (bottom).*

Staggered circular pins are the best planform in this plan-view model, but only by 3–6% at equal pressure drop,
which is inside the 6% this model reads low on straight fins because it has no floor or cover. The same marginal-return rule picks
pins of 0.4 mm diameter at 0.8 × 0.9 mm pitch (12.6 mK/W at 1.42 kPa) across all topologies, and 0.4 mm straight fins and channels
(13.4 mK/W at 1.31 kPa) among straight fins. For offset strips the walk stops at its first point (18.4 mK/W), and the objective
clause continues to the lowest-pressure design that meets 15 mK/W (14.6 mK/W at 1.57 kPa). Across planforms the pick names a
different pin array at 0.20 and at 0.30, but it is circular pins at every cut-off from 0.05 to 0.60. Nobody has shown a volume process for 0.15 mm pin or wavy features in copper, so a
non-straight pick carries manufacturing risk this model does not assess. Wavy fins and offset strips do not beat straight fins here: in 2D a wavy channel at these
Reynolds numbers adds pressure drop without new flow structure (the Dean vortices that help real wavy fins are 3D), and the 0.15 mm
gap between strip rows halves the fin density.
Picks, rule steps and excluded designs: [`summary.md`](examples/output/level2_planview/summary.md); field plots and all numbers:
[`examples/output/level2_planview/`](examples/output/level2_planview/).

### Pins in 3D

A 3D conjugate model (`level3/`, OpenFOAM v2406 in Docker; fully developed periodic cells with the floor, the cover and the copper
base) was run on the three circular-pin designs on the plan-view front, all 4 mm tall and 0.4 mm across, and on two straight-fin designs.

![Circular pins against straight fins in 3D and in plan view](examples/output/level3_pins_vs_straight/pins_vs_straight.png)

*Solid markers: 3D; hollow: plan view; arrows join the same design. Orange circles: pins (ring: the plan-view pick). Blue squares and line: straight fins.*

The pin lead does not survive. At equal pressure drop the three pin designs are 4.1% worse, 8.2% worse and 1.6% better than straight fins,
where the plan view had them 2.6 to 5.8% better, and the plan-view pick is dominated by its neighbour. Near 1.5 kPa pins are about 4%
worse. Near 2 kPa the two are level: the straight-fin reference there is interpolated between Level 1 designs, so a 1.6% difference is not resolved.

The height-profile figure at the top of this page shows why.

Why: in fully developed flow the coolant stratifies. Next to the floor it runs 8.0 K warmer than the mean, so the floor between the
pins, which the plan-view model credits with 15 to 21% of the heat, carries 3.7 to 5.4%. Heat leaves the pin wall at a nearly uniform
flux along its height, and a thin pin has little copper to conduct it: the pin wall falls 8.0 K from root to tip, the straight
fin 2.8 K. Local heat transfer on the pin surface is as good as the plan view says; the loss is in getting heat up the pin and
into coolant that is cooler than the layer at the floor.

Scope: three pin designs chosen by the plan view, in the fully developed limit. Shorter or thicker pins, and developing flow
(stratification takes most of the 60 mm plate to build up), are not tested. Straight fins remain the recommendation.
Full tables, gates and the mesh and transient checks: [`summary.md`](examples/output/level3_pins_vs_straight/summary.md).

## Why trust the solver

`uv run python validation/duct_fully_developed.py` solves laminar flow and heat transfer in rectangular ducts at four aspect ratios
and reproduces the Shah & London reference values for f·Re and Nu to within 0.008%. This verifies the toolchain (gmsh, scikit-fem,
the element choice) on a separate fluid-only problem. It does not call the production conjugate solver (`tools/run_cfd.py`), whose
older tests are looser (0.2% on f·Re, 5% on a limiting Nusselt number).

The production conjugate solver is checked against two independent codes instead. The test suite compares it with a separate
finite-volume solution of the same cross-section problem on three cases, to within 0.1% on thermal resistance and pressure drop
(`uv run python validation/level1_conjugate.py`). A 3D conjugate OpenFOAM model reproduces the 2D CFD
on two straight-fin designs within 0.3% on thermal resistance and 0.6% on pressure drop. `level3/` solves the same conjugate problem
in 3D, on the recommended design and the widest-channel design, and agrees with it to +0.17% and +0.26% on thermal resistance
and −0.54% and −0.49% on pressure drop ([summary](examples/output/level3_straight_validation/summary.md);
`uv run python validation/level3_straight.py` re-checks the saved gates). Two codes agreeing shows the equations are solved
correctly, not that they describe a real plate.

The residual and energy-balance rows of the report's confidence checks are conservation and consistency checks. They pass close to
machine precision partly by construction, so they show each solve is self-consistent, not that the thermal model is accurate.

## What it does not do

The default study (1D screen and CFD) is a 2D cross-section with fully developed flow; entrance effects are quantified separately
(13.7 mK/W at 1.62 kPa, objective margin 8.9%, [summary](examples/output/entrance_effects/summary.md)). For the recommended design,
developing flow lowers R_th from 14.05 to 13.66 mK/W and raises the channel-core ΔP from 1.600 to 1.617 kPa, so the objective margin
grows from 6.3% to 8.9%. That correction is checked only between parallel plates (tall-fin limit), not in the real duct. The study does
not capture manifolds, flow maldistribution, or any geometry that varies along the flow, and it has not been compared with a measured
plate. Every assumption is listed with its basis in [`docs/ASSUMPTIONS.md`](docs/ASSUMPTIONS.md).

## Reproducing the figures

| Figure | Command | Time |
|---|---|---|
| `examples/output/gpu_coldplate/pareto.png`, `parity.png` and the report | `uv run python run_study.py examples/gpu_coldplate.yaml --out examples/output/gpu_coldplate` | about five seconds |
| `examples/output/level2_planview/pareto_topologies.png` | `uv run python -m level2.planview_sweep --plot-only` | seconds |
| `examples/output/level3_pins_vs_straight/height_profiles.png` | `uv run python -m level3.height_profile --plot-only` | seconds |

After one full run, `run_study.py ... --plot-only` redraws the Level 1 figures without re-solving. The 3D solves need Docker and take
about 70 minutes on a laptop (commands in [`AGENTS.md`](AGENTS.md)); their results are committed. Numbers reproduce across machines
to the printed precision; mesh node counts and image bytes differ slightly between macOS and Linux.

## Layout

- `run_study.py` — the deterministic orchestrator.
- `tools/` — one function per engineering step: `screen_1d`, `mesh`, `run_cfd`, `postprocess`, `check_confidence`, `pareto`, `report`.
- `level2/` — 2D Navier-Stokes models: slot jets, plan-view fin planforms and the entrance-effect check.
- `level3/` — 3D conjugate models in OpenFOAM (Docker): straight fins as a check on Level 1, and circular pins against straight fins.
- `examples/` — the requirements file and a committed copy of each study's output.
- `validation/` — toolchain and solver checks against analytical and independent solutions, with their saved results.
- `docs/` — the case study (`index.html`, published with GitHub Pages) and the project record: scope ([`SPEC.md`](docs/SPEC.md)),
  milestones ([`PLAN.md`](docs/PLAN.md)), decisions ([`DECISIONS.md`](docs/DECISIONS.md)), assumptions
  ([`ASSUMPTIONS.md`](docs/ASSUMPTIONS.md)), current state ([`PROGRESS.md`](docs/PROGRESS.md)), build log, literature survey and work plan.
- `docs/prototypes/` — exploratory code (a wavy-channel Level 2 prototype); not covered by tests and not part of the pipeline.
- `AGENTS.md` — commands and rules for coding agents working on the repository.

MIT licence.
