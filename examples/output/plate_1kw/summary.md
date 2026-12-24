# The representative 1 kW plate

Problem: SPEC Amendment 5. Every input has a source and an objection in [ASSUMPTIONS](../../../docs/ASSUMPTIONS.md), rows N1 to N16. 5,606 fin shapes screened in 1D, 403 solved with the Level 1 CFD. **Model results. Nothing here is a measurement, and ports, manifolds and uneven flow are not modelled.**

**Pick: 0.21 / 0.20 / 4.00 mm (gap / fin / height), straight skived copper fins.** Side to side at 1.5 L/min it reads 15.4 mK/W at the centre of a 50 × 50 mm heater, interface included, for 4.8 kPa in the fins. The earlier pick reads 21.2.

## Plates

**Design case: 1 kW over 50 × 50 mm** (mK/W, heated face to inlet, interface included)

| Plate | Gap / fin / height (mm) | Fins only (kPa) | Centre | Mean | Hottest | Plate + interface at the centre | Judged |
|---|---|---:|---:|---:|---:|---|---|
| Earlier fins, side to side | 0.39 / 0.39 / 3.75 | 1.60 | 21.2 | 21.2 | 25.2 | 18.0 + 3.2 | 25.7, misses must |
| **New fins, side to side** | 0.21 / 0.20 / 4.00 | 4.82 | 15.4 | 15.4 | 19.7 | 12.2 + 3.2 | 18.5, meets must |
| **Same new fins, split flow** | 0.21 / 0.20 / 4.00 | 1.21 | 11.9 | 15.6 | 19.1 | 8.7 + 3.2 | 14.1, meets want |
| Fins chosen for split flow | 0.15 / 0.15 / 2.50 | 3.88 | 10.3 | 14.1 | 17.8 | 7.1 + 3.2 | 12.0, meets want |

**Chip-size source, indicative: 1 kW over 35.3 × 35.3 mm** (mK/W, heated face to inlet, interface included)

| Plate | Gap / fin / height (mm) | Fins only (kPa) | Centre | Mean | Hottest | Plate + interface at the centre |
|---|---|---:|---:|---:|---:|---|
| Earlier fins, side to side | 0.39 / 0.39 / 3.75 | 1.60 | 38.0 | 32.4 | 39.6 | 31.5 + 6.4 |
| **New fins, side to side** | 0.21 / 0.20 / 4.00 | 4.82 | 27.6 | 24.5 | 30.8 | 21.2 + 6.4 |
| **Same new fins, split flow** | 0.21 / 0.20 / 4.00 | 1.21 | 23.6 | 24.7 | 28.9 | 17.1 + 6.4 |
| Fins chosen for split flow | 0.15 / 0.15 / 2.50 | 3.88 | 20.4 | 22.6 | 27.0 | 14.0 + 6.4 |

- Judged: the plate part divided by 0.8 for model error, plus the interface, against must 22 and want 17 mK/W.
- Yardstick for the chip-size source: 30 mK/W at the centre is 75 °C with 45 °C coolant. Side to side, the new fins read 27.6 as calculated and 32.9 with the same allowance for model error, so this case is **not settled** by the model.
- The centre flatters split flow: the coldest coolant enters right under the sensor, and conduction along the fins, left out here, would add up to 0.9 mK/W (N5). At the hottest point the two flow paths are within 3% and 6%, closer than the models can separate.

![Best fins at each pressure limit](front.png)

The best fins at every pressure limit from 1 to 20 kPa side to side, and the same fins with split flow. Circles: the new fins. Dotted line: the 5 kPa allocation.

**From 3 to 20 kPa the best fins read within 10% of the pick, which is less than the models can separate (N15).** So the choice is a range, gaps of 0.15 to 0.26 mm with fins 0.15 to 0.20 mm thick, and the wider gaps are the easier ones to make and keep clean.

| Limit, side to side (kPa) | Gap / fin / height (mm) | Centre, design case | Hottest, chip-size source |
|---:|---|---:|---:|
| 1 | 0.42 / 0.20 / 4.00 | 21.5 | 40.0 |
| 2 | 0.31 / 0.20 / 4.00 | 18.0 | 34.7 |
| 3 | 0.26 / 0.20 / 4.00 | 16.6 | 32.7 |
| 5 | 0.21 / 0.20 / 4.00 | 15.4 | 30.8 |
| 7 | 0.19 / 0.20 / 3.75 | 14.9 | 30.1 |
| 10 | 0.17 / 0.15 / 3.00 | 14.4 | 29.4 |
| 15 | 0.15 / 0.15 / 2.75 | 13.9 | 28.6 |
| 20 | 0.15 / 0.15 / 2.50 | 13.9 | 28.6 |

## What moves the answer

![What moves the answer](changes.png)

One assumption changed at a time from the design case, same fins unless a limit changed. Orange: what much of the 60 × 60 mm work went into.

| Changed | To | Design case, centre / hottest | Chip-size source, centre / hottest |
|---|---|---:|---:|
| Flow path | split flow | -3.5 / -0.6 | -4.1 / -1.9 |
| Flow (L/min) | 1.25 | +1.0 / +1.9 | +1.4 / +2.3 |
| Flow (L/min) | 2.0 | -1.3 / -2.3 | -1.8 / -2.8 |
| Interface (K·cm²/W) | 0.04 | -1.6 / -1.6 | -3.2 / -3.2 |
| Interface (K·cm²/W) | 0.2 | +4.8 / +4.8 | +9.6 / +9.6 |
| Base (mm) | 1 | -1.1 / -0.8 | -1.8 / -0.8 |
| Base (mm) | 3 | +1.1 / +0.9 | +1.6 / +0.8 |
| Finned square (mm) | 60 | +1.0 / +0.6 | +1.4 / +2.2 |
| Finned square (mm) | 40 | — | -1.3 / -1.9 |
| Pressure for the fins (kPa) | 3: 0.26 / 0.20 / 4.00 | +1.2 / +1.2 | +2.3 / +1.9 |
| Pressure for the fins (kPa) | 10: 0.17 / 0.15 / 3.00 | -1.0 / -0.9 | -1.8 / -1.4 |
| Height limit (× gap or fin) | 10: 0.27 / 0.25 / 2.50 | +2.6 / +2.4 | +4.7 / +3.9 |
| Smallest gap and fin (mm) | 0.2: 0.21 / 0.20 / 4.00 | +0.0 / +0.0 | +0.0 / +0.0 |

![Temperatures](maps.png)

Copper on the heated side above the coolant inlet, new fins, interface not included. Dashed: the heater.

## Earlier findings under the new assumptions

| Earlier finding | Now | Why |
|---|---|---|
| Best fins 0.39 / 0.39 / 3.75 mm | **Changes** to 0.21 / 0.20 / 4.00 mm, 27% lower at the centre | The height limit of 10:1 and the marginal-return rule kept the fins coarse |
| 14.05 mK/W meets the 15 mK/W objective | **Dropped** | Heat over the whole 60 × 60 mm plate, no interface. The same fins read 21.2 here and 38.0 under a chip-size source |
| 1D, 2D and 3D models agree for straight fins | **Stands** | 1D instead of CFD moves the new answer -0.7 mK/W |
| Developing flow is a small correction | **Stands** | -0.1 mK/W |
| Round pins lose to straight fins at equal pressure drop | **Stands for those three pin layouts only** | +0 to +8% in resistance with straight fins held to 10:1, +14 to +21% at 20:1. Slim diamond pins, which beat straight fins in published tests, were never tried |
| Slot jets do not compete | **Stands** at these gaps | Best jet h_eff 16 against 79 kW/m²K for the new fins |
| Flow path was never tested | **New** | Same fins, split flow: a quarter of the fin pressure drop, centre -3.5, hottest point -0.6 mK/W |

## Checks

| Check | Value | Limit | Result |
|---|---|---|---|
| Fin mesh, w0210_t0200_h4000_q150: production against 2x finer | 0.002% | < 1.0% | pass |
| Fin mesh, w0150_t0150_h2500_q150: production against 2x finer | 0.001% | < 1.0% | pass |
| Plate mesh: production against 2x finer, worst of centre, mean and hottest | 0.20% | < 1% | pass |
| Plate heat balance, worst case | 3e-14 | < 1e-9 | pass |
| 1D h_eff against the CFD h_eff on the 403 fins solved | -0.2 to +17.4% | > -10% | pass |
| Highest Reynolds number | 168 | < 2000 | pass |
