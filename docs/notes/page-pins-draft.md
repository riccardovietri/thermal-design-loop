# Draft: what the page says about pins

**For review by Riccardo. Nothing on the page or in the README has been changed.** The wording is meant for `docs/index.html` and `README.md`. The numbers are from [pins.md](../pins.md).

**Why it has to change.** The page says that the pins are being solved again. That is done. It quotes 22.4 mK/W for pins on the 1 kW plate, from a mesh that makes pins look better than they are. And it says that the reason for the miss is not known.

## README, "Pins are still open ..."
> Pins are not settled. The quick model missed them by up to 40%, so I don't use it to rank them. A 3D model that lets the flow behind each pin swing comes within 7% on one pin plate, at the three flows I solved.
> On pins from a second lab the same 3D approach reads 32 to 64% too cool. Two of the nine plates pass, both with straight fins.

## Page, the box "Within 8% of measured"
> Straight fins, on two plates other people built. Pins are not settled, so I don't use the model for them

## Page, "Pins missed by up to 40% ..."
> Pins missed by up to 40%, mostly by reading too hot. In 3D one pin plate comes within 7%, and a second lab's pins miss by 32 to 64%. So pins are not settled, and there are none in the first figure. Two of the nine passed.

## Page, in "what is open on pins", in place of the two paragraphs from "3D explains only part of the miss" to "more than the 3% allowed"
> 3D explains most of the miss on the slim copper pins. At the highest flow the wake behind each pin swings from side to side and carries heat away. A steady solve holds it still and reads 12% too hot. Solved over time, the same pins read 1 to 2% too hot.
> At the lowest and the middle flow the wake stays still, and the model reads 6% too cool and 5% too hot. By my own rule this is not a pass yet: one of the runs at the highest flow still drifted by 0.45%, and I allow 0.1%.
> The wide pins land within 10% in 3D as well, but on a coarse mesh that makes the cooling look better than it is, so they have no verdict.
>
> Then I tried pins from a second lab [Siu-Ho 2007]. The model reads 32, 50 and 64% too cool at three flows, which is a miss. It gives every pin the same heat. In that test the pins stand on a thick copper block, and copper carries heat toward the cold inlet.
> A separate calculation of the block explains most of the gap and leaves 7 to 28%. I made it after seeing the miss, so it doesn't count as a pass.

## Page, in place of the paragraph "Would pins change the pick?"
> Would pins change the pick? I can't say. An earlier version of this page had slim pins level with the best straight fins at the same pressure drop. That number came from a coarse mesh that makes pins look better than they are, so I took it out.

## To check before it goes up
- The reference to Siu-Ho (2007) has to be added to the list of sources.
- The alt text of the figure with the nine plates stays true, it shows the quick model only.
- "Slim pins in 3D" may also stand in the figures or in `docs/CFD.md`. Search for 22.4 before publishing.
