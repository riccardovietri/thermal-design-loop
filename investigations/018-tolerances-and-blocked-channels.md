---
title: Do cutting tolerances or a few blocked channels change the pick?
question: The picked gaps are 0.21 mm. What do gaps a little off, fins that do not reach the lid, or blocked channels do to temperature and pressure?
could_change: The tolerance to ask a shop for, and whether wider gaps are the safer pick
status: idea
needs: Typical tolerances for skived or cut fins from a source that was read, and a rule. Minutes of computing with the models in the repo
rule_set: 2027-01-01
rule: >-
  On the picked plate (0.21 / 0.20 / 4.00 mm, side to side, 1.5 L/min PG25 at 40 C, 1 kW, interface 0.08 K*cm2/W), a wider nominal gap is the safer pick if the reference +/-0.02 mm skiving tolerance, a 0.10 mm tip
  clearance under the lid, or up to 5% blocked channels (open channels sharing equal header pressure) trips any of three limits: (1) fin pressure drop above 6.0 kPa at 1.5 L/min (+20% above the 5 kPa fin allocation);
  (2) design-case (50 x 50 mm) judged center resistance (plate / 0.8 + interface) above the 22 mK/W must requirement; or (3) hottest-point resistance rising by more than 2.0 mK/W (+2.0 K at 1 kW) on either the 50 x 50 mm
  design case or the 35.3 x 35.3 mm chip-size source. If a wider nominal gap keeps the worst-case -0.02 mm part at or below 5.0 kPa (or -0.05 mm inside 6.0 kPa) while adding less than 10% to center resistance (ASSUMPTIONS N15),
  recommend that wider gap and state the shop tolerance needed on clear gap and tip clearance. Every solve must pass existing checks (2D CFD mesh refinement < 1%, energy balance < 1e-3, linear residual < 1e-10, Re < 2000;
  plate mesh refinement < 1%, heat balance < 1e-9). No limit is loosened.
plan:
  decides: Whether to keep 0.21 mm nominal gaps or move to a wider nominal gap, and what tolerances on clear gap, tip clearance, and blockage margin to put on a shop drawing
  hand: >-
    Poiseuille scaling (dp proportional to 1/w^3) expects -0.02 mm (w = 0.19 mm) to raise fin dp by about +34% to 6.5 kPa at fixed pitch (+27% to 6.1 kPa at fixed fin thickness), tripping the 6.0 kPa pressure limit,
    and +/-0.05 mm to span about 2.6 to 10.7 kPa. Tip bypass conductance scales as c^3*p/(w^3*H): about 0.14% at c = 0.05 mm, 1.1% plus channel-top shear relief at 0.10 mm, 9% at 0.20 mm, and over 50% at 0.50 mm.
    Blocking 1, 2, or 5% of the 121 channels (1, 2, or 6 channels) at fixed 1.5 L/min raises fin dp by 1/(1-b) (+1.0, +2.0, +5.3%, to 5.08 kPa at 5%); scattered blockage adds roughly 0.3 mK/W at 5%, while 6 adjacent
    blocked channels (2.46 mm dead strip) add copper-base lateral spreading q''*a^2/(2*k*t_b) of about 0.4 K (even) to 0.8 K (chip) plus extra load on neighboring channels (~1.5 to 2.5 K total). At fixed header dp,
    total flow drops by b, adding +0.26 K center and +0.53 K outlet coolant warming at 5%. All target effects exceed the numerical error (< 0.2%).
  flow: >-
    Steady, fully developed laminar flow of PG25 at 40 C (Re about 50 to 100 across all cases, far below 2000; no turbulence model). Over L = 50 mm, fluid thermal diffusion distance sqrt(alpha*L/U) is about 0.16 mm,
    so a tip clearance c <= 0.15 mm equilibrates with the fin tips while larger clearances (c >= 0.20 mm) are only partially developed thermally; both the 2D fully-developed conjugate solve and the adiabatic-bypass bound
    are reported for tip clearance.
  mesh: >-
    Gap sweep uses the existing Level 1 gmsh P2 triangle unit cell (8 cells across the half channel, checked at 16) and tools/plate.py (1.25 mm, 8 base layers, checked at 0.625 mm). Tip clearance extends tools/mesh.py
    with a conformal fluid strip of height c above the fin and channel (at least 8 P2 cells across min(w/2, c) in the tip region, checked at 2x finer on c = 0.05, 0.10, 0.20 and 0.50 mm). Blocked channels extend
    tools/plate.py to the full 50 mm width without lateral symmetry (121 channel-pitch strips across y, 8 base layers, checked at 2x finer in x and y), plus a multi-channel 2D conjugate cross-check of one blocked channel
    between open channels to bound the half-fin cooling next to a blockage.
  known: >-
    Level 1 reproduces Shah & London to 0.007% and 3D OpenFOAM on these exact 0.21/0.20/4.00 mm fins within 0.2% R_th and 0.6% dp (validation/level3_plate.py). The tip-clearance 2D solver is checked against c = 0
    (matching tools/run_cfd.py) and against H -> 0 (exact parallel-plate f*Re = 24 and one-sided heated Nu = 5.3846). The full-width blocked-channel plate solver is checked against uniform unblocked flow (matching
    tools/plate.py to machine precision), an analytical 1D lateral-spreading solution across an adiabatic strip, heat balance < 1e-9, and 2x mesh refinement.
elsewhere:
  - {job: "Find real tolerances for cut fins, write the rule, then compute what they do to the picked plate. About 1 to 2 h", where: Claude or Antigravity cloud, branch: results/cutting-tolerances, state: running}
---

Uneven flow between channels belongs here too. Both reviews of 2026-12-30 ranked this or uneven flow among the most useful next steps.

## Sourced tolerances (read in full, 2027-01-01)
No published engineering standard or major Western fabrication guide read here gives a universal finished clear-gap or fin-thickness tolerance for 0.2 mm skived copper fins:
- **Boyd / Eaton** (Heat Sink Fabrications Guide, May 2025) and **Cofan Thermal** (Skived Fin Heatsink Overview, 2025) list copper skiving down to 0.1 mm fin and 0.1 mm gap, with no numeric tolerances ("Contact Factory for Tolerances").
- **XINXIANG** (Copper Skived Fin Heat Sinks: Manufacturing & QC Guide, Nov 2026) explicitly warns that skiving-machine axis repeatability (< 0.02 mm on WH-7016 / WH-3010) is not a finished fin-thickness or fin-pitch tolerance.
- **Jindu Tech** (`jindutech.com/skiving-fin-heat-sinks/`, C11000/C10100 copper skiving 0.1–2.0 mm, Table 7): **fin pitch ±0.02 mm** (optical comparator), **fin height ±0.05 mm** (CMM / 2.5D projector), fin count ±1–2. No separate fin-thickness or clear-gap tolerance is stated (for CNC-cut/etched channels it lists ±0.1 mm).
- **Good Gi** (`goodgitube.com/en-gb/skived-fin-heat-sink`, C1100/C1020 copper cold-plate fin stacks, 0.05–0.5 mm pitch): **skiving tolerance ±0.02 mm**, caveated as manufacturing capability rather than a guaranteed standard spec.
- **Thermal Machinery** (`thermalmachinery.com`, CT-SKV-600 CNC skiving machine, coarser copper fins ≥ 0.3 mm, pitch 1–5 mm): **fin thickness ±0.05 mm**, **fin height ±0.1 mm**.
- **Lee, Garimella & Liu (2005)** (already in `docs/literature.md`, CNC jeweler's saw in copper down to 0.194 mm channels): **±0.015 mm (±15 µm)** dimensional uncertainty on measured channel dimensions.
- **Pinkus et al. (2026)** (`docs/ASSUMPTIONS.md` C8): unbrazed covers leave **0.1 mm** tip clearance above the fins.

Because no source separates clear-gap tolerance from pitch tolerance at 0.2 mm skived copper, we take **±0.02 mm** as the reference fine-skiving tolerance (from Jindu/Good Gi) and sweep **±0.01 to ±0.05 mm** as an explicit assumption (rows B1–B4 in `docs/ASSUMPTIONS.md`), in both modes: gap change at fixed pitch (blade/fin-thickness shift, lean, or braze fillet) and gap change at fixed fin thickness (feed-pitch shift). For tip clearance we sweep **0.02 to 0.50 mm**, bracketing fin-height tolerance (0.05 mm), unbrazed cover clearance (0.10 mm), and severe assembly/warpage clearance (0.20–0.50 mm).

## Notes
- 2026-12-31: Narrower slots were considered as the reason for the pin miss and not run. The pressure drop leaves room for about 0.01 mm (017).
- 2027-01-01: Sourced tolerances, rule, and plan committed before running any solver.

## Cloud job
1. Find tolerances for skived or cut copper fins near 0.2 mm in a source that was read. Name it. If there is none, say so and use a stated range as an assumption.
2. Write the rule and the plan into this file and commit them before computing: how much hotter, or how much more pressure, would make a wider gap the safer pick.
3. With the models in the repo, on the picked plate: gaps a little wider and narrower, a small opening under the lid, and one, two and five percent of the channels blocked, where the other channels take the flow at the same pressure.
4. Report temperature and pressure for each, and the tolerance to ask a shop for.
