# Pin fins: does the model agree with measurement?

**2 January 2027.**

**Short answer.** The quick 2D model does not: it reads pins up to 39% too warm at the highest flow. The 3D model does much better. All ten readings we have from it on five pin plates of one lab are within 10% of the measurement.
One of those plates, the slim copper pins, is within 7% at all three flows, and it is the only one solved on a good mesh. By the strict rule it has no verdict, because one of the runs at the highest flow still drifts. Riccardo closed it that way on 2 January, with no more solving. The others are promising and not proven. We know the two main reasons for the miss of the quick model.

**A second lab does not fit yet.** On its square pins the 3D model reads 32 to 64% too cool, which is a miss by the rule set before. Most of that is probably heat that runs along the copper block of the test, which the model leaves out (see below).

The choice of straight fins for the 1 kW plate does not rest on any of this.

## Each design

Error in thermal resistance, predicted against measured. Plus means that we predict too warm.
The interface between heater and plate, 1.2 K/kW as stated by the authors, is included. Nothing was fitted. The measurement itself carries about 7%.

| Pin plate | Flow | Quick 2D model | 3D model | How sure |
|---|---|---|---|---|
| Slim, copper | highest | +14.7% | **+0.7%** | Good. Settled on a mesh that was checked against a second method. On a coarser mesh, half the time step gives +1.2%, settled, and the full step +2.0%, not settled |
| Slim, copper | lowest | -9.3% | **-6.4%** | Good. Solved in time, all checks met. The wake does not swing at this flow, and three steady meshes lie within 0.2% of each other |
| Slim, copper | middle | +3.7% | **+4.9%** | Good. Solved in time, all checks met, one mesh. The wake does not swing here either |
| Wide, copper | highest | +38.9% | +1.9% | Weak, old mesh |
| Wide, copper | lowest | -1.4% | -6.7% | Fair, old mesh |
| Wide, copper-tungsten | highest | +30.0% | +4.6% | Weak, old mesh |
| Wide, copper-tungsten | lowest | -4.1% | -5.9% | Fair, old mesh |
| Wide with wide slots, copper | highest | +39.3% | +7.0% | Weak, old mesh, not settled. Could end above 10% |
| Wide with wide slots, copper | lowest | +20.7% | -0.8% | Fair, old mesh |
| Wide with wide slots, copper-tungsten | lowest | +21.5% | +5.1% | Fair, old mesh. Highest flow not solved in 3D |
| Slim, copper-tungsten | all | -11.7 to +4.3% | not solved | |
| Square pins, second lab | 420 kg/m²s | not solved | **-32%** | **A miss.** All checks met on three meshes. The error is in pins minus water, not in the whole resistance |
| Square pins, second lab | 264 kg/m²s | not solved | **-50%** | All three meshes, within 0.3% of each other. Formally no answer, because the pressure drop does not settle from mesh to mesh |
| Square pins, second lab | 183 kg/m²s | not solved | **-64%** | As at 264 |

"Old mesh" means cells that carry 10 to 12% too much heat from the wide pins into the water on a thin slice. That flatters pins, so those plates may read a few percent warmer on a good mesh.

No pin plate has a formal pass yet. The rules were set before the solves and ask for more than being within 10%: a second mesh, half the time step, and a drift below 0.1%.

## Why the quick model misses

1. **It sees the pins from above only.** It has no floor, no lid and no height. This is most of the miss on the wide pins: about +39% in 2D becomes about +9 to +11% in steady 3D. Those steady solves never fully settle, so read them as a rough split.
2. **It holds the wake still.** Behind each pin the flow swings from side to side and carries heat away. A steady solve cannot show that. This is most of the miss on the slim pins: +12% in steady 3D becomes +0.7% when the flow is solved in time.

![The slim pins from above at mid height, steady on the left and over time on the right](img/pin_flow.png)

*Both are the same mesh at the highest flow. In the steady solve a cold stream never mixes with the warm water at the pins. One pin is solved and repeated. Drawn by `validation/flow_pictures.py`.*

## Why 3D still reads low at the lowest flow

Four of the five readings at the lowest flow are too cool, three of them by about 6%. The likely reason is in the test and not in the pins. The heater is a copper block 104 mm tall, which spreads heat toward the cold inlet, and we assume even heat.
For the slim pins it is not the mesh and not the wake, both were tested there (024, 028). But the same block would move the middle flow from +4.9% to about +7%, so it is not the whole story.
A separate calculation puts that at about 7% for the slim pins at the lowest flow and about 1% at the highest. It was worked out after the measurements were seen, so it explains and does not count as a pass (027).

## Why the square pins read much too cool

The model gives every pin the same heat. In the test the pins stand on a deep copper block, and copper carries heat toward the cold inlet. The water in the middle is then warmer than we assume, and the pins look worse than they are.
A separate calculation of that block, with nothing fitted, takes the miss from -32% to between -14 and -7% at 420 kg/m²s, from -50% to between -22 and -12% at 264, and from -64% to between -28 and -15% at 183. The measurement carries 10 to 11%.
It also gives the slower warming along the plate that was measured. So this is most of the gap and not all of it. It was worked out after the miss was seen, and the depth of the slots in the block is read off a drawing (020).

Both labs point the same way: **a model of one pin with even heat reads too cool when the flow is low and the copper under the pins is thick.** That is about the heat in the copper, and it says little about the pins themselves.

## What we ruled out

- **The turbulence model.** Between the slim pins it switches itself off (024).
- **Water properties that change with temperature, and turbulence at the inlet.** Both tested, no effect (023).
- **A cap in the water solve, for the slim pins.** Without it the plate moves by 0.05% at the lowest flow and 0.24% at the highest (030). On the wide pins it may matter more.
- **The heater, sensors and interface as the main cause.** The straight copper plate was measured on the same rig and agrees within 7.4% at all 19 flows (027).

## What is still open

| Question | What could change here | State |
|---|---|---|
| The true shape of the copper block under the square pins (020) | How much of the miss is heat in the copper and how much is the pins | Not known, the thesis gives no depth for its slots |
| Slim pins with the turbulence model, settled (022) | The formal verdict only. The rule lets that run decide, and it has not settled. The model is switched off in it | Closed without a verdict |
| Slim pins, the coarser mesh at the full time step (022) | The formal verdict only. After 160 passes it drifts by 0.45%, with a limit of 0.1%, and reads +2.0% | Closed without a verdict |
| Slim pins on a finer mesh, size 1.4 (022) | The +0.7%, by a percent or so | Running in the cloud until Sunday |
| Wide pins on a good mesh (013) | All the wide rows | Put aside |

## Where the numbers come from

Measurements: Pinkus et al. (2026), Int. J. Heat Mass Transfer 256, 128080, read off figure 12A. Heater 75 x 75 mm, 1 kW, water at 26 °C. All pins are diamonds 4 mm long and 4 mm tall, 1 mm wide (slim) or 2 mm wide (wide), with slots of 0.5 or 1.0 mm.
The square pins are from Siu-Ho (2007). Each number in brackets is a file in [investigations](../investigations/README.md) with the rule, the solves and the checks.
