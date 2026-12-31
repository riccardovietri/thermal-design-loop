# Level 3: straight fins in 3D at each pin design's pressure drop

**None of the three pin designs beats straight fins at the same pressure drop. The pins' R_th differs by +1.0% to +8.8%.** The published comparison (`examples/output/level3_pins_vs_straight/`) read the straight fins off a line between Level 1 grid designs and could not separate the two near 2 kPa. Here each pin design meets one straight design solved in the same 3D model. The pin results are the published ones, not solved again.

| Pin pitch (0.4 mm diameter, 4 mm tall) | Pins ΔP (kPa) | Pins R_th (mK/W) | Straight channel / fin / height (mm) | Straight ΔP (kPa) | Straight R_th (mK/W) | Pins against straight | Published |
|---|---|---|---|---|---|---|---|
| 0.9 × 0.7 mm | 1.480 | 14.68 | 0.394 / 0.385 / 3.850 | 1.471 | 14.07 | +4.3% | +4.1% |
| 0.8 × 0.9 mm | 1.518 | 15.24 | 0.391 / 0.388 / 3.850 | 1.504 | 14.01 | +8.8% | +8.2% |
| 0.8 × 0.7 mm | 1.993 | 13.45 | 0.356 / 0.358 / 3.550 | 1.980 | 13.31 | +1.0% | -1.6% |

The smallest difference, +1.0%, is larger than the mesh error: refining the mesh 2x changes R_th by 0.12% on the straight fins and 0.15% on the one pin design refined (0.8 × 0.9 mm). It is small, though, and rests on the aspect-ratio limit below.

## How much rests on the aspect-ratio limit

Both kinds of fin sit at the same limit, height at most 10 times the thickness: the pins are 4 mm tall and 0.4 mm across. If only the straight fins had to stay under a tighter limit, the comparison would move by several percent (Level 1 CFD, straight fins chosen again by the same rule):

| Pin pitch | Limit 10 | Limit 9.5 | Limit 9 |
|---|---|---|---|
| 0.9 × 0.7 mm | +4.5% | +2.5% | -1.0% |
| 0.8 × 0.9 mm | +9.0% | +6.4% | +3.3% |
| 0.8 × 0.7 mm | +1.2% | -1.4% | -4.0% |

So the ranking holds when both are built to the same limit, and would not hold at every pressure drop if straight fins had to be stubbier than pins. Pins under a tighter limit have not been run.

![Pins against straight fins](equal_dp.png)

Channel-core ΔP and R_th at 1.5 LPM, PG25 at 40 °C, 1 kW over 60 × 60 mm, copper, 2 mm base, fully developed flow. Labels: pin pitch across × along the flow, and pin R_th relative to the straight fins at the same ΔP. Dashed: the reference line used in the published comparison.

## How the straight designs were chosen

The rule is the lowest Level 1 CFD R_th with ΔP no higher than the pin design's, within the Level 1 limits: channel and fin at least 0.15 mm, height at most 4 mm and at most 10 times the channel and the fin. The search covers widths on a 1 µm grid and heights in 0.05 mm steps, with the fins filling the 60 mm width. The 1D screen ranks every design, those within 1% of the best are solved with the Level 1 CFD, and the winner goes to 3D. The runner-up is 0.00%, 0.01%, 0.56% behind in the three cases, in table order.

| Straight design | Mesh | Cells | R_th (mK/W) | ΔP (Pa) | Residual | Energy balance |
|---|---|---|---|---|---|---|
| `w0394_t0385_h3850_q150` | Level 1 CFD (2D) | | 14.049 | 1479.2 | | |
| | coarse | 1,080 | 14.141 | 1446.7 | 6.2e-12 | +9.1e-10% |
| | production | 8,640 | 14.073 | 1471.2 | 1.7e-11 | -4.7e-11% |
| | fine | 69,120 | 14.056 | 1477.2 | 4.3e-11 | -1.1e-09% |
| `w0391_t0388_h3850_q150` | Level 1 CFD (2D) | | 13.990 | 1512.7 | | |
| | coarse | 1,080 | 14.081 | 1479.5 | 6.4e-12 | -8.1e-10% |
| | production | 8,640 | 14.013 | 1504.5 | 1.6e-11 | +1.3e-10% |
| | fine | 69,120 | 13.997 | 1510.7 | 5.5e-11 | -4.6e-10% |
| `w0356_t0358_h3550_q150` | Level 1 CFD (2D) | | 13.292 | 1990.7 | | |
| | coarse | 1,080 | 13.377 | 1946.9 | 6.6e-12 | +2.5e-10% |
| | production | 8,640 | 13.314 | 1979.9 | 1.9e-11 | -1.9e-10% |
| | fine | 69,120 | 13.299 | 1988.0 | 5.9e-11 | -5.1e-10% |

| Straight design | Gate (docs/notes/history/work-plan.md, issue #10) | Value | Limit | Result |
|---|---|---|---|---|
| `w0394_t0385_h3850_q150` | G1 R_th vs Level 1 | +0.17% | ±2% | pass |
| `w0394_t0385_h3850_q150` | G1 ΔP vs Level 1 | -0.55% | ±2% | pass |
| `w0394_t0385_h3850_q150` | G2 R_th production vs fine | +0.12% | ±2% | pass |
| `w0394_t0385_h3850_q150` | G2 ΔP production vs fine | -0.41% | ±2% | pass |
| `w0394_t0385_h3850_q150` | G3 energy balance: heat into the coolant across the interface vs applied | 1.1e-09% | 1% | pass |
| `w0394_t0385_h3850_q150` | G4 final initial residual (Ux, h fluid, h solid) | 4.3e-11 | < 1e-8 | pass |
| `w0394_t0385_h3850_q150` | G4 R_th and ΔP flat over the last 10% of iterations | 4.4e-08% | 0.1% | pass |
| `w0391_t0388_h3850_q150` | G1 R_th vs Level 1 | +0.17% | ±2% | pass |
| `w0391_t0388_h3850_q150` | G1 ΔP vs Level 1 | -0.55% | ±2% | pass |
| `w0391_t0388_h3850_q150` | G2 R_th production vs fine | +0.12% | ±2% | pass |
| `w0391_t0388_h3850_q150` | G2 ΔP production vs fine | -0.41% | ±2% | pass |
| `w0391_t0388_h3850_q150` | G3 energy balance: heat into the coolant across the interface vs applied | 4.6e-10% | 1% | pass |
| `w0391_t0388_h3850_q150` | G4 final initial residual (Ux, h fluid, h solid) | 5.5e-11 | < 1e-8 | pass |
| `w0391_t0388_h3850_q150` | G4 R_th and ΔP flat over the last 10% of iterations | 4.4e-08% | 0.1% | pass |
| `w0356_t0358_h3550_q150` | G1 R_th vs Level 1 | +0.16% | ±2% | pass |
| `w0356_t0358_h3550_q150` | G1 ΔP vs Level 1 | -0.55% | ±2% | pass |
| `w0356_t0358_h3550_q150` | G2 R_th production vs fine | +0.11% | ±2% | pass |
| `w0356_t0358_h3550_q150` | G2 ΔP production vs fine | -0.41% | ±2% | pass |
| `w0356_t0358_h3550_q150` | G3 energy balance: heat into the coolant across the interface vs applied | 5.1e-10% | 1% | pass |
| `w0356_t0358_h3550_q150` | G4 final initial residual (Ux, h fluid, h solid) | 5.9e-11 | < 1e-8 | pass |
| `w0356_t0358_h3550_q150` | G4 R_th and ΔP flat over the last 10% of iterations | 3.6e-08% | 0.1% | pass |

## What this does and does not show

- It is a comparison of two geometries in one model, with the same assumptions as the published one: fully developed flow, constant properties, uniform flux, no manifolds. Nothing here is compared with a measurement.
- The straight fins were optimised for each pressure drop. The pins were picked by the plan-view model, which misjudges them, so a pin design chosen in 3D could do better. Shorter and thicker pins have not been run.
- The straight designs use slightly less pressure than the pins, which counts against the straight fins.
- Sizes such as 0.394 mm are search results, not tolerances anyone would specify.
