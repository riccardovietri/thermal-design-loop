---
title: Do cutting tolerances or a few blocked channels change the pick?
question: The picked gaps are 0.21 mm. What do gaps a little off, fins that do not reach the lid, or blocked channels do to temperature and pressure?
could_change: The tolerance to ask a shop for, and whether wider gaps are the safer pick
status: waiting
needs: >-
  Riccardo's choice on whether to keep 0.21 mm nominal gaps (needs asymmetric +0.02/-0.00 mm or +/-0.01 mm clear gap to stay near 5 kPa) or widen to 0.24 mm (holds -0.02 mm + 5% blockage under 5.0 kPa for +4.7% center resistance)
  or 0.26 mm (holds -0.05 mm inside 5.4 kPa for +8.0% center resistance), plus tip clearance <= 0.10 mm and filtration against clustered blockage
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
  - {job: "Find real tolerances for cut fins, write the rule, then compute what they do to the picked plate. About 1 to 2 h", where: Claude or Antigravity cloud, branch: results/cutting-tolerances, state: in}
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

## Results (2027-01-01, `validation/cutting_tolerances.json`)
All values are for the picked 50 × 50 mm plate (`0.21 / 0.20 / 4.00 mm`, $n = 121$ channels, PG25 at 40 °C inlet, 1.5 L/min side-to-side, 1 kW, interface 0.08 K·cm²/W). At 1 kW and 40 °C inlet, temperature in °C is `40 + R` (with `R` in mK/W). **Baseline:** fin ΔP **4.82 kPa**, design-case center **15.41 mK/W** (55.4 °C; judged 18.47), design-case hottest **19.66 mK/W** (59.7 °C), chip-size hottest **30.81 mK/W** (70.8 °C).

**Rule verdict: wider nominal gap triggered.** Under the committed rule, two mechanisms trip the limits on the 0.21 mm pick:
1. **Gap cut `-0.02 mm` narrow**: fin ΔP climbs to **6.49 kPa** (fixed pitch, +34%) or **6.14 kPa** (fixed fin, +27%), exceeding the **6.0 kPa** pressure trigger. If header ΔP is instead capped at 4.82 kPa, flow drops to 1.12–1.18 L/min and chip-size hottest temperature rises by **+2.4 to +3.2 K**.
2. **5% clustered blockage (6 adjacent channels, 2.46 mm dead band)**: raises design-case hottest by **+3.03 K** (constant flow) to **+3.55 K** (constant ΔP), chip-size hottest by **+4.92 K** to **+5.53 K**, and at constant ΔP pushes design-case judged center to **22.33 mK/W** (past the 22 mK/W must requirement). Scattered 5% blockage and tip clearance up to 0.10 mm do not trip any limit.

### 1. Clear-gap tolerance (at 1.5 L/min)
Fixed pitch ($p = 0.41$ mm, $n = 121$, $t = 0.20 - \Delta w$):

| $\Delta w$ (mm) | Gap / fin (mm) | Fin ΔP (kPa) | Design center / hottest (mK/W) | Design judged (mK/W) | Chip hottest (mK/W) | If ΔP capped at 4.82 kPa: flow (L/min) / chip hot (mK/W) |
|---:|---|---:|---:|---:|---:|---|
| -0.05 | 0.16 / 0.25 | 10.82 | 14.29 / 18.61 | 17.06 | 29.15 | 0.67 / 43.72 |
| -0.03 | 0.18 / 0.23 | 7.62 | 14.71 / 19.00 | 17.59 | 29.76 | 0.95 / 36.46 |
| -0.02 | 0.19 / 0.22 | **6.49** | 14.93 / 19.21 | 17.86 | 30.09 | 1.12 / 34.04 |
| -0.01 | 0.20 / 0.21 | 5.58 | 15.17 / 19.43 | 18.16 | 30.43 | 1.30 / 32.21 |
| 0.00 | 0.21 / 0.20 | 4.82 | 15.41 / 19.66 | 18.47 | 30.81 | 1.50 / 30.81 |
| +0.01 | 0.22 / 0.19 | 4.20 | 15.67 / 19.91 | 18.79 | 31.21 | — |
| +0.02 | 0.23 / 0.18 | 3.68 | 15.95 / 20.17 | 19.14 | 31.63 | — |
| +0.03 | 0.24 / 0.17 | 3.25 | 16.25 / 20.46 | 19.51 | 32.08 | — |
| +0.05 | 0.26 / 0.15 | 2.56 | 16.92 / 21.09 | 20.35 | 33.08 | — |

Fixed fin thickness ($t = 0.20$ mm, $n = \lfloor 50 / (w + 0.20)\rfloor$):

| $\Delta w$ (mm) | Gap (mm), $n$ | Fin ΔP (kPa) | Design center / hottest (mK/W) | Design judged (mK/W) | Chip hottest (mK/W) | If ΔP capped at 4.82 kPa: flow (L/min) / chip hot (mK/W) |
|---:|---|---:|---:|---:|---:|---|
| -0.05 | 0.16, 138 | 9.49 | 14.32 / 18.63 | 17.10 | 29.18 | 0.76 / 40.49 |
| -0.03 | 0.18, 131 | 7.04 | 14.74 / 19.03 | 17.63 | 29.80 | 1.03 / 35.08 |
| -0.02 | 0.19, 128 | **6.14** | 14.96 / 19.23 | 17.90 | 30.13 | 1.18 / 33.24 |
| -0.01 | 0.20, 125 | 5.40 | 15.18 / 19.45 | 18.18 | 30.45 | 1.34 / 31.81 |
| 0.00 | 0.21, 121 | 4.82 | 15.41 / 19.66 | 18.47 | 30.81 | 1.50 / 30.81 |
| +0.01 | 0.22, 119 | 4.27 | 15.65 / 19.89 | 18.76 | 31.17 | — |
| +0.02 | 0.23, 116 | 3.84 | 15.89 / 20.11 | 19.06 | 31.53 | — |
| +0.03 | 0.24, 113 | 3.48 | 16.14 / 20.35 | 19.37 | 31.90 | — |
| +0.05 | 0.26, 108 | 2.87 | 16.64 / 20.83 | 20.00 | 32.67 | — |

### 2. Opening under the lid (tip clearance $c$)
For $c \le 0.15$ mm the fluid thermal diffusion length over 50 mm ($\approx 0.16$ mm) exceeds $c$, and the 2D fully developed conjugate model agrees with the adiabatic-bypass bound (where bypass flow carries zero heat) within 0.25 K. Above $c = 0.20$ mm, bypass is thermally developing over 50 mm, so the 2D fully developed model overstates resistance by forcing all bypass flow to warm at the same $dT/dx$; the adiabatic-bypass bound is the realistic estimate there.

| Tip clearance $c$ (mm) | Bypass flow | Fin ΔP (kPa) | Design center / hottest, 2D (mK/W) | Design center / hottest, adiab. bound (mK/W) | Chip hottest, 2D / adiab. (mK/W) |
|---:|---:|---:|---:|---:|---:|
| 0.00 | 0.0% | 4.82 | 15.41 / 19.66 | 15.41 / 19.66 | 30.81 / 30.81 |
| 0.02 | 0.1% | 4.80 | 15.42 / 19.67 | 15.42 / 19.67 | 30.81 / 30.81 |
| 0.05 | 0.5% | 4.76 | 15.42 / 19.67 | 15.44 / 19.71 | 30.82 / 30.86 |
| 0.10 | 2.2% | 4.65 | 15.45 / 19.70 | 15.53 / 19.88 | 30.87 / 31.06 |
| 0.20 | 11.1% | 4.19 | 16.36 / 20.56 | 16.06 / 20.84 | 32.24 / 32.21 |
| 0.30 | 27.1% | 3.41 | 23.02 / 26.93 | 17.34 / 23.15 | 42.36 / 35.00 |
| 0.50 | 60.7% | 1.81 | 75.75 / 78.51 | 23.55 / 34.20 | 110.55 / 48.37 |

### 3. Blocked channels (1, 2, and 6 of 121 channels = 0.83%, 1.65%, 4.96%)
Open channels share equal header-to-header pressure drop, shown both at fixed total flow (1.5 L/min, fin ΔP rises as $N/(N-k)$) and at fixed nominal fin ΔP (4.82 kPa, total flow drops as $(N-k)/N$).

| Blocked | Pattern | Mode | Fin ΔP (kPa) | Design center / hottest (mK/W) | Design judged (mK/W) | Chip hottest (mK/W) |
|---|---|---|---:|---:|---:|---:|
| 1/121 (0.83%) | center | const flow | 4.86 | 15.80 / 20.09 | 18.94 | 31.50 |
| 1/121 (0.83%) | center | const ΔP | 4.82 | 15.84 / 20.17 | 19.00 | 31.60 |
| 2/121 (1.65%) | scattered | const flow | 4.91 | 15.39 / 20.02 | 18.44 | 30.74 |
| 2/121 (1.65%) | scattered | const ΔP | 4.82 | 15.48 / 20.18 | 18.55 | 30.92 |
| 2/121 (1.65%) | clustered | const flow | 4.91 | 16.21 / 20.56 | 19.47 | 32.25 |
| 2/121 (1.65%) | clustered | const ΔP | 4.82 | 16.30 / 20.72 | 19.58 | 32.44 |
| 6/121 (4.96%) | scattered | const flow | 5.08 | 15.65 / 20.01 | 18.77 | 31.22 |
| 6/121 (4.96%) | scattered | const ΔP | 4.82 | 15.92 / 20.50 | 19.10 | 31.79 |
| 6/121 (4.96%) | clustered | const flow | 5.08 | 18.21 / **22.69** | 21.96 | **35.73** |
| 6/121 (4.96%) | clustered | const ΔP | 4.82 | 18.50 / **23.21** | **22.33** | **36.34** |

Cross-check on the full-pitch `h_eff = 0` strip model: a 2D multi-channel conjugate solve with 1 blocked channel per 20 (5.0% scattered, stagnant fluid inside the blocked channel and active cooling on the outer faces of its two bordering fins) gives ΔP = 5.078 kPa (exact to 0.0001%), average resistance +0.19 mK/W, and local peak under the blocked channel +0.26 mK/W, against +0.24 mK/W center and +0.35 mK/W hottest in the 3D strip model (~0.09 K conservative for isolated channels).

### 4. Wider nominal gaps and shop tolerance to ask for
All rows keep `t_fin = 0.20 mm` and `H = 4.00 mm`. Worst-case `-0.02 mm` and `-0.05 mm` fin ΔP are shown as `fixed pitch / fixed fin`.

| Nominal gap (mm) | Nominal ΔP (kPa) | Design center / hottest (mK/W) | Chip center / hottest (mK/W) | Center cost vs 0.21 (even / chip) | Worst-case `-0.02 mm` ΔP (kPa) | Worst-case `-0.05 mm` ΔP (kPa) |
|---:|---:|---:|---:|---:|---:|---:|
| 0.21 | 4.82 | 15.41 / 19.66 | 27.62 / 30.81 | +0.0% / +0.0% | 6.49 / 6.14 | 10.82 / 9.49 |
| 0.22 | 4.27 | 15.65 / 19.89 | 28.06 / 31.17 | +1.5% / +1.6% | 5.67 / 5.40 | 9.19 / 8.10 |
| 0.23 | 3.84 | 15.89 / 20.11 | 28.51 / 31.53 | +3.1% / +3.2% | 5.03 / 4.82 | 7.95 / 7.04 |
| **0.24** | **3.48** | **16.14 / 20.35** | **28.96 / 31.90** | **+4.7% / +4.9%** | **4.50 / 4.27** | 6.95 / 6.14 |
| 0.25 | 3.14 | 16.39 / 20.58 | 29.42 / 32.28 | +6.3% / +6.5% | 4.02 / 3.84 | 6.08 / 5.40 |
| **0.26** | **2.87** | **16.64 / 20.83** | **29.89 / 32.67** | **+8.0% / +8.2%** | 3.64 / 3.48 | **5.41 / 4.82** |

**What to put on a shop drawing (under the committed rule):**
- **Recommended safer nominal pick:** **`0.24 / 0.20 / 4.00 mm`** (adds +4.7% center resistance = +0.73 K design / +1.09 K chip hottest, well below the 10% N15 resolution), asking the shop for **clear gap `0.24 ± 0.02 mm`** (or asymmetric `0.24 +0.03 / -0.02 mm`), which keeps worst-case `-0.02 mm` plus 5% channel blockage under 5.0 kPa (`4.50 / 0.95 = 4.74 kPa`).
- **If the shop holds only `±0.05 mm` on clear gap:** move nominal gap to **`0.26 / 0.20 / 4.00 mm`** (`0.26 ± 0.05 mm`), keeping worst-case `-0.05 mm` at 5.41 kPa (fixed pitch) / 4.82 kPa (fixed fin) for +8.0% center resistance (+1.23 K design, still under 10% N15).
- **If keeping `0.21 mm` nominal:** specify asymmetric **`0.21 +0.02 / -0.00 mm`** (tighter than published skiving capability) or accept up to 5.6 kPa at **`+0.03 / -0.01 mm`**.
- **Lid / fin-tip clearance:** specify **`≤ 0.10 mm`** maximum clearance (brazed fin tips, or unbrazed stack-up ≤ 0.10 mm; do not let clearance exceed 0.15 mm).
- **Blockage control:** scattered blockage up to 5% is benign (+0.2–0.4 K), but 6 adjacent blocked channels add +3.0–5.5 K; specify **50 µm loop filtration** (OCP PG25 guideline) and post-braze flow/pressure screening so adjacent channels cannot plug together.

### Checks (all pass, no limit loosened)
- Narrowest gap (`0.16 / 0.25 / 4.00 mm`) 8 vs 16 cells: $R_{\text{th}}$ change **0.0007%**, ΔP change **0.00002%** (< 1%).
- Tip clearance 8 vs 16 cells across $c = 0.05, 0.10, 0.20, 0.50$ mm: worst $R_{\text{th}}$ change **0.035%**, worst ΔP change **0.025%** (< 1%).
- Hardest blocked case (`6/121` clustered, both sources) 1× vs 2× mesh in $x$ and $y$: worst change **0.097%** (< 1%), heat balance `< 1e-13` (< 1e-9).
- All 2D CFD solves: linear residual `< 1e-10`, base flux error `< 1e-3`, SICN `> 0.3`, Re `< 100` (< 2000).

## Notes
- 2026-12-31: Narrower slots were considered as the reason for the pin miss and not run. The pressure drop leaves room for about 0.01 mm (017).
- 2027-01-01: Sourced tolerances, rule, and plan committed before running any solver (`d45a108`).
- 2027-01-01: Solved gap sweep, tip clearance, blocked channels, and wider nominal candidates in `validation/cutting_tolerances.py` (saved in `validation/cutting_tolerances.json`, 9 unit/analytical tests in `tests/test_cutting_tolerances.py`). All checks pass. Result: wider nominal gap triggered by `-0.02 mm` pressure spike (6.14–6.49 kPa > 6.0 kPa) and 5% clustered blockage (+3.0 to +5.5 K). Moving to `0.24 ± 0.02 mm` (or `0.26 ± 0.05 mm`) restores full pressure margin for +4.7% (or +8.0%) center resistance; tip clearance ≤ 0.10 mm adds ≤ 0.25 K. Waiting on Riccardo's decision.

## Cloud job
1. Find tolerances for skived or cut copper fins near 0.2 mm in a source that was read. Name it. If there is none, say so and use a stated range as an assumption.
2. Write the rule and the plan into this file and commit them before computing: how much hotter, or how much more pressure, would make a wider gap the safer pick.
3. With the models in the repo, on the picked plate: gaps a little wider and narrower, a small opening under the lid, and one, two and five percent of the channels blocked, where the other channels take the flow at the same pressure.
4. Report temperature and pressure for each, and the tolerance to ask a shop for.
