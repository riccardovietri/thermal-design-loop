---
title: Does the pin model hold on a test that needs no interface value?
question: Every pin comparison so far leans on one paper and its stated interface. Does the model match a second lab's pins, with sensors in the copper?
could_change: Whether the pin misses come from the model or from the inputs of one test
status: idea
needs: A rule and a timing run in 3D. The measured points are in validation/square_pins_data.json
elsewhere:
  - {job: "Write the rule from the saved data, build the mesh and time one short solve. No full solve yet. About 2 h", where: Claude cloud, branch: results/square-pins-setup, state: stopped,
     inputs: [validation/square_pins_data.json]}
---

Siu-Ho (2007), master's thesis, University of Hawaii, [record](https://scholarspace.manoa.hawaii.edu/items/545b8e62-40f1-47dc-a9fb-8640f85f570e). Published in part as Qu and Siu-Ho (2008), J. Heat Transfer 130.

- **The plate:** 1,950 staggered square copper pins, 0.2 x 0.2 mm and 0.67 mm tall, 0.4 mm apart both ways, over 10 x 33.8 mm.
- **The test:** water at 30 and 60 °C, Reynolds numbers of 46 to 180. Three sensors sit 2.505 mm below the pins. The pressure drop was measured with and without heat, but between the plenums.
- **Stated errors:** 0.3 °C on temperature and 4% on flow. The heat lost to the room was 3 to 34% and was subtracted.

**What it cannot settle:** these pins are short and square. Ours in 001 to 003 and 013 are 4 mm tall diamonds, and the wide ones shed vortices at high flow.

## Notes
- 2026-12-31: The thesis was read for its geometry, conditions and errors. The data are plotted, not tabulated.
- 2027-01-02: **The cloud job stopped at step 1, with nothing read off and nothing solved.** The university's repository answers a download from the cloud with a bot check, for the PDF and for its text. It was not
  worked around. OpenAlex lists no open copy of the two 2008 papers. So there are no points from figures 3.1 and 3.2, no rule, no mesh and no time estimate. The rule has to come before the first solve, so steps 2 to 4 wait.
  The abstract was readable: six maximum mass velocities at each of the two inlet temperatures, 183 to 420 kg/m²s, Reynolds numbers 45.9 to 179.6. That is below the 200 in `docs/CFD.md`, so steady laminar flow is enough.
  To go on, the job needs the PDF, or the pages with the two figures and the plate's dimensions, from a normal browser.
- 2027-01-01: **The measured points are in the repository now,** in `validation/square_pins_data.json`, with the geometry, the conditions and the stated errors. They were read off figures 3.1 and 3.2 of Riccardo's
  copy of the thesis. The PDF stays out, because this repository is public. Readings that appear in two figures agree within 0.4 °C. The job can go on without the thesis.
- **What the thesis adds to the conditions.** The temperature is given at the foot of the pins, worked out from the sensors with one-dimensional conduction. Three narrow slots were cut into the copper from below, so that little heat
  runs along the plate. The heat flux counts the whole base, 10 x 33.8 mm, after the heat lost to the room. The pressure drop was not read off.

## Cloud job
1. Read `validation/square_pins_data.json`. It holds everything this job needs from the thesis. Do not look for the PDF. If a number is missing, name it in one line and go on.
2. Write the rule and the plan (`docs/CFD.md`) into this file and commit them before any solve: which flows, which temperature is compared, the limit, the meshes.
3. Build the mesh with rows of cells that follow the pins, as in 024, and check a thin slice of water against a second method.
4. Time one short solve on the coarsest mesh. Report how long the full set would take. Do not start it, Riccardo decides.
- 2027-01-01: **The job stopped at its mesh check, as its rule asks. Nothing was solved in 3D.** On a thin slice of water the coarsest mesh reads the pressure gradient 8.1% too high, with a limit of 2%. Size 1.4 is at 3.3% and size 2 at 0.7%. Heat
  transfer is within 1.6% on all three. The rule, the mesh and the table are on `results/square-pins-setup`, not merged. Next is a finer mesh in plan, tested on the slice (2 minutes), then the timing run.
