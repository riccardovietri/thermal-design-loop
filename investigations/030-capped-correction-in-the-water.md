---
title: Does a cap in the water solve shift the 3D results of the pins?
question: Every pin solve so far caps the correction for cells that lean. On a thin slice the cap costs 9% in heat transfer on the wide pins and about 1% on the slim ones. What does it do on a whole pin in 3D?
could_change: Every 3D number of the pins, the settled 7.65 K/kW of 022 included, and the setting for all later pin solves
status: idea
needs: The cloud run that started on 2 January
rule_set: 2027-01-02
rule: >-
  The steady slim pin of 024 on size 1, no turbulence model, solved again without the cap in the water at 0.962 and 3.847 L/min, everything else the same. Both solves have to meet the checks of 024. If the plate resistance moves by less than 1% at both flows,
  the cap stays in the slim pin runs and the shift is stated next to their results. If it moves by 1% or more at either flow, the cap goes, and the runs of 022 and 028 have to be repeated before any verdict.
plan:
  decides: Whether the pin solves have to be repeated without the cap. Below 1% on the plate they stay and the shift is stated. Above 1% the setting changes, and 022 needs its settled size again
  hand: The slice says 1.2% more heat transfer for the slim pins at 3.847 L/min. The water film is most of the plate resistance, so the plate would read up to about 1% lower there
  flow: Steady, no turbulence model, the mirrored cell of 024, at 0.962 and 3.847 L/min, where it settles
  mesh: Size 1 of the mesh of 024, the same cells with and without the cap. The capped solves are already saved
  known: The capped solves of 024 at the same two flows, and the thin slice of 013 and 024 against finite elements
elsewhere:
  - {job: "The steady slim pin without the cap in the water, size 1, both flows", where: Claude cloud, branch: results/pin-no-cap, state: running,
     cmd: uv run python validation/level3_pin_aligned.py --run no_cap --size 1, results: [validation/level3_pin_aligned.json], inputs: [], hours: 1, docker: true}
---

The correction is needed where the line between two cell centres is not square to the face between them. `limited corrected 0.5` caps it at the size of the uncorrected part. Beside a wall that leans against the rows the cap is reached at every mesh size, so the error does not shrink
with the cells, and three sizes can agree with each other and still share it.

| Thin slice, against finite elements | With the cap | Without |
|---|---|---|
| Wide pins, 1.0 mm slots, 0.962 L/min, sizes 1 to 2 | +9.1 to +9.3% | +0.1 to +0.3% |
| Wide pins, 0.5 mm slots, lowest flow, sizes 1 to 2 | -1.3 to -2.1% | +0.2 to +1.1% |
| Slim pins, 3.847 L/min, size 1, one test | -0.8% | +0.4% |

## Notes
- 2027-01-01, 23:45: Found in the cloud job of 013. Written down here because it touches every pin solve. Nothing runs yet.
- **A first hint in 3D, not a result:** two of the tests of 029 differ only in this cap, on a whole slim pin at 0.962 L/min. After 4 passes, 0.26 s, the hottest copper differs by less than 0.001 K. That is too short for the copper to settle, so it does not answer the question.
- 2027-01-02: **Riccardo gave the go-ahead, and this one goes first.** The two hours per solve named before were a poor estimate: the same solves with the cap took 12 minutes each on the Mac. Limits written before the run: see the rule.
