# Decisions, written before any result

Written 2026-12-15, before the first hand calculation or simulation in this folder was run.
If something had to change, it is logged at the bottom with the reason.
The times are self-reported: the repository was uploaded in one commit at the end, so its history cannot prove the order.

## The geometry is a stand-in

Frame 1 and Frame 2 CAD was not on the laptop, in Google Drive, or in the Fusion hub on 15 December 2026.
These frames are built from the numbers in the execution guide, so the method can run now and be rerun on the real STEP files.

| Dimension | Value | Where it comes from |
|---|---|---|
| Outer size | 100.0 x 100.0 x 113.5 mm | Guide, and CubeSat Design Specification |
| Rails | 8.5 x 8.5 mm, full height, 1 mm radius on the outer corner edge | Guide |
| End frames | Square rings, 4 mm thick, one near each end | Guide |
| Rail standoff beyond each ring | 6.75 mm | Worked out: the guide's 92 mm panel fits between the rings, so (113.5 - 92)/2 - 4 = 6.75 |
| Ring bar width | 8.5 mm | **Assumption.** Same as the rail, so the bar end lands on the full rail face |
| Frame 1 | Guide Version A: four rails, two rings, all sides open | My mapping of "baseline" |
| Frame 2 | Guide Version B: Frame 1 plus X braces, 6 x 2.5 mm, on the two opposite faces that carry no panel | My mapping of "improved version" |
| Joints | Fully bonded, no screws or screw holes | **Assumption.** Screw positions are not in the guide |
| Deployable panels | Left out | They are not part of the frame |

## Material numbers (one set, used in hand and simulation alike)

| Property | Value | Why |
|---|---|---|
| Young's modulus E | 1.70 GPa | The rails print upright, so they bend and pull across the layers. Ultimaker measured 1.711 GPa for printed PETG in that direction. It also sits between Overture's printed value (1.47) and Ultimaker's in-layer value (1.94). The guide's 2.0 GPa is about 15% higher. |
| Poisson's ratio | 0.38 | Assumption, typical for PETG. It only affects twisting. |
| Density | 1270 kg/m3 | Ultimaker datasheet, and the guide |
| Strength, squeezing or in-layer | 46 MPa | Ultimaker in-layer yield, 46.2 MPa |
| Strength, pulling layers apart | 19 MPa | Ultimaker upright-sample break, 19.0 +/- 6.4 MPa. Well under half the headline datasheet strength. |

Both methods treat the part as solid plastic. That keeps every gap between them about the method, not the material.
Infill, porosity and print direction enter later, in the ranges, as the same correction to both.

## Hand models

| Model | Picture | Why it is here |
|---|---|---|
| A | The whole frame as one free beam | In the brief |
| B | Two stiff end masses joined by four rails that cannot rotate at their ends | In the brief |
| C | A free open box whose rails **and ring bars** both bend, with the frame free to counter-rotate | Mine. A ring bar bends about its 4 mm thickness, so it is about ten times softer than a rail. Model B's "stiff end frames" looks wrong on paper before any simulation, and this model says by how much. |
| D | One brace as a thin beam held at both ends (Frame 2 only) | Mine. The braces are 124 mm long and 2.5 mm thick, so they may ring on their own. |

**Rail mass in model B.** Each end gets 17/70 (24.3%) of the mass of the clear rail length. When the ends move in opposite directions the middle of each rail stands still, so giving each end a full half of the rail counts mass that barely moves. The 17/70 comes from integrating the bent rail's shape. The half-and-half number is printed next to it for comparison.

## Simulation

| Choice | Value | Why |
|---|---|---|
| Tool | Autodesk Fusion, Modal Frequencies and Static Stress | Available on the Education licence, checked 15 December 2026 |
| Supports, modal | None | The frame hangs on a string |
| Modes requested | At least 12, counting elastic modes from the 7th | Rule 3 |
| Mesh | 3.0 mm parabolic (curved, 10-node) elements | Second-order elements bend correctly even one element thick |
| Mesh check | Halve to 1.5 mm | |
| **Mesh limit** | **First elastic frequency must move by less than 2%** | The guide allows 5%. The two frames may differ by only a few percent in their first frequency, so the mesh error has to be clearly smaller. |
| Beam test limit | 3% | In the brief |
| Beam | 200 x 8.5 x 4 mm, same material | Slender both ways (50:1 and 24:1), same thicknesses as the frame, and it should ring in the same range |

## Landing

| Choice | Value | Why |
|---|---|---|
| Landing speed | 8 m/s | Guide working value, inside the Colorado guide's 4.5 to 15.6 m/s |
| Stopping distance | 0.05 m | Guide working value, about the crush of a foam box |
| Payload mass | 1.0 kg | Guide working value, and the top of the Colorado range |
| Rail-first case | Fix the four bottom pads, push down on the four top pads | Guide |
| Side-first case | Fix the two rails on one side along their length, push on the two rails opposite | Guide |
| Pass mark | Safety factor of 3 | Guide |

## Ranges

Width comes from five things, each given its own low and high: stiffness of the printed plastic, infill and density, joint looseness, print size, and the error in Fusion itself. They were first combined as a root-sum-square. That was replaced after a review (last section). Values are in `ranges.py`, set after both Fusion runs and before the report (see the last section).

Joint looseness only ever lowers a frequency, so the range is lopsided on purpose.

## Changes after the fact

- **16:22, before any frame simulation.** The `fusion/` folder is now `build_studies/` because Fusion wants the folder and the script to share a name. Fusion's simulation API turned out to be switched off, so studies are set up by hand in the Simulation workspace.
- **16:26, beam mesh is 2 mm, not 3 mm.** The beam is only 4 mm thick, so 2 mm puts two elements through it. Set before the beam was solved.
- **16:39, added a clamped-feet folding calculation** to the rail-first case. The simulation clamps the four pads flat; the first hand calculation let the feet rock. Added before any landing or buckling study was solved, so it is still a blind prediction. Both are reported.
- **14 modes instead of 12** for the frames, to be sure five elastic modes are there with some to spare.
- **Frame 1's 3 mm modal study went back to 12 modes.** At 14 modes Fusion stopped with "Internal solver error". 12 is what the brief asks for and it solved. The 1.5 mm study kept 14.
- **`beam_model.py` was added after Frame 1's modal result was known.** It is not a prediction. It names mode shapes from their motion and tests which missing effect explains a gap. Frame 2 was not run in it until Frame 2's hand calculation was saved.
- **Model C's twist was left as it was.** The mode pictures showed it leaves out the rails twisting along their own length. It was not corrected for Frame 1 or Frame 2, because fixing it after seeing the answer would be tuning.
- **16:57, side-first uses a copy of Frame 1 with the rail strips marked off.** Rails and ring bars are flush, so Fusion had merged them into one face and would have put 28% of the push on the ring bars. The copy has the same volume and mass to the last digit, only extra lines on the surface. Changed before the side-first study was solved.
- **Frame 2's 1.5 mm modal study asked for 20 modes.** The braces add modes of their own, so more were needed to find the whole-frame shapes. Its 3 mm study asked for 12. Its file had the rail strips marked off from the start.
- **17:26, two hand numbers were added after the simulation.** Fusion's lowest mode in Frame 1 and mode 8 in Frame 2 are shapes no hand model had. `hand_calcs.py after1` and `after2` work them out from Model C's own stiffnesses with nothing changed. They are tagged "hand, after" and are not predictions.
- **17:27, range values fixed, after both frames were simulated** (all assumptions, in `ranges.py`). None of them was chosen by comparing hand with simulation.

| Unknown | Low | High | Why |
|---|---|---|---|
| Stiffness of the printed plastic | 1.2 GPa | 2.0 GPa | Overture's printed bending value is 1.17. The execution guide uses 2.0, just above Ultimaker's in-layer 1.94. |
| Infill and voids | none (solid) | 4 walls of 0.45 mm, 5 flat layers of 0.2 mm, 40% gyroid, 1150 kg/m3 | Infill removes more weight than stiffness, so it can only raise the note |
| Joints | as soft as the bar itself | rigid | Looseness can only lower the note. Covers a frame printed in one piece, not one held by screws. |
| Print size | -0.2 mm | +0.2 mm | Ordinary desktop-printer accuracy, on every thickness |
| Fusion itself | -2% | +2% | The mesh limit it had to pass. The worst beam miss was 0.7%. |

## After an outside review, 15 December 2026

- **Ranges are wider.** Each unknown has a low and a high limit, and a root-sum-square of limits leaves out prints that are inside all of them. The low is now every unknown at its low limit together, and the high is the same for highs. Frame 1's lowest note goes from 102-150 to 89-169 Hz. The old band is still printed as "more likely". No input limit was changed.
- **1141 Hz is withdrawn as a Frame 2 note.** Model C gives it for the lean along the braced sides, but that motion is shared between several notes. The stick model puts them near 604, 906, 1155 and 1412 Hz, and the review's solid model near 596, 901, 1184 and 1405 Hz. The hand result file still shows 1141.
- **The modulus stays at 1.70 GPa.** The guide's 2.0 would make Frame 1's lowest note 139.4 Hz. Both are inside the range.
- **The two after-the-fact hand numbers moved to their own table.**
- **All inputs now live in `inputs.json`**, read by the hand calculations and the Fusion script. The values did not change. The edited Fusion script was run in Fusion at 22:03 and 22:04 on 15 December, once per frame. It gave the same volumes (55.28007 and 62.35259 cm3) and set all five material properties. The STEP files came out the same apart from timestamps, so the originals are kept.
- **Added:** string swing, cold shrinkage length, brace load share, `test_checks.py`, and errors for a wrong job name or a missing material property.
- **Left alone:** the stick model counts the spot where the braces cross twice (0.46 g too heavy). Only its ratios are used.

## Commit order from here on

Each of these gets its own commit before the next one starts: decisions, then hand results, then Fusion readings. The commit times are then the evidence that the prediction came first. This does not cover any of the work above.

## Decisions from the project lead, 21 December 2026

Written before the new CAD arrived and before any result from it.

- **Modulus stays at 1.70 GPa.** 2.0 GPa is reported beside it as a side figure only. It is not used for the headline numbers or the range.
- **The frames will be printed at 100% infill.** The "infill and voids" line is removed from the error range, and so is the 4-wall, 40% infill mass estimate. Small voids between the printed lines still exist even at 100%. They are not modelled. If the printed mass comes out more than 3% below the CAD mass, this decision needs another look.
- **Frame 2 is being redesigned** because the current braces leave the lowest note unchanged. Nothing is rerun until the new STEP files arrive. Then everything is rerun on them, in the commit order above.

## How the Frame 2 / Frame 1 ratio will be predicted

Fixed now, before any number exists for the new frames.

- **The claim:** Frame 2's lowest elastic frequency divided by Frame 1's. Each frame's own lowest mode is used, whatever its shape. The mode shapes are named beside the ratio, because the tap test may excite a different one.
- **Central value:** from the two Fusion runs, with the same mesh size, mesh settings and material.
- **Range:** each unknown below is applied to both frames at once in the stick model, and the ratio is recomputed. The low uses each unknown at its worst for the ratio, multiplied together, the same rule as the absolute ranges. RSS is printed beside it as the more likely band.

| Unknown | Cancels in the ratio? | Why |
|---|---|---|
| Plastic stiffness E | Fully | Every frequency scales by sqrt(E), so the ratio does not move |
| Density, solid print | Fully | Every frequency scales by 1/sqrt(rho) |
| Print size ±0.2 mm, same printer bias on both | Partly | The same thickness change, but braces and rails respond differently. The size of what is left comes from the stick model. |
| Joint softness | Partly | The same joint stiffness on both, but Frame 2 has more joints (the brace ends). The size of what is left comes from the stick model. |
| Fusion's own error | Mostly | Same mesher and settings. What is left is taken as the difference in mesh convergence between the two frames, 3 mm against 1.5 mm. |
| One print against another (warp, layer bonding) | No | Two separate prints have independent random errors. Kept at ±2% per frame and combined. |
| CAD dimensions against the print | No | Not a printing error. If the frames are not printed from the files analysed, the claim does not hold. |

On the stand-in frames, the joint and size changes kept the ratio between 0.989 and 0.996, against about ±30% for the absolute notes. So the ratio range is expected to be a few percent wide, mostly from print-to-print variation.

# Version 2: the real CAD, 22 December 2026

Everything above this line belongs to version 1, the stand-in frames. Its files are in `v1/`, unchanged, predictions included.
This section was committed before any frequency was worked out for the new frames, by any method.

## CAD check

`python check_cad.py C01 C02` measures each STEP file against its JSON. **No mismatch was found in either frame.** The full lists are in `results/C01_cad_check.txt` and `results/C02_cad_check.txt`. Nothing in the CAD was changed.

Two things to know. Neither is a CAD error.

- The CAD package gives E as 1.70 GPa. The lead's instruction of the same day is 1.94, so 1.94 is used. 1.70 is reported beside it.
- Seen from above, the inside corners of each ring, where two of its bars meet, are square. The 3 mm radius is only where a bar meets the rail face above and below it. The JSON describes it that way, so it is what was asked for.

## The modulus changes from 1.70 to 1.94 GPa (lead's decision)

**Reason:** the lowest notes bend the ring bars. The bars print flat, so they bend along the printed lines, and 1.94 GPa is what Ultimaker measured for PETG in that direction. 1.70 GPa is for parts printed upright, like the rails, and the rails barely bend in these shapes. Version 1 used 1.70 for the rails' sake.

1.70 GPa is the side figure. It needs no second simulation: with one modulus everywhere, every note scales by sqrt(1.70/1.94) = 0.936.

The version 1 predictions stay as they were published (128.6 and 128.3 Hz at 1.70 GPa). They are not rescaled.

## Range limits

| Unknown | Low | High | Why |
|---|---|---|---|
| Stiffness of the printed plastic | 1.2 GPa | 2.1 GPa | Low: Overture's printed bending value is 1.17. High: **my assumption**. 1.94 is the highest value I found for printed PETG, but it comes from a slow pull test, and plastic acts a little stiffer when it vibrates. The old limit of 2.0 would leave almost no room above 1.94. |
| Joints | as soft as the bar itself | rigid | As version 1 |
| Print size | -0.2 mm | +0.2 mm | As version 1, on every thickness |
| Infill and voids | dropped | dropped | Lead's decision of 21 December: 100% infill |
| The method itself, before simulating | -6% | +6% | My calculations missed Fusion by up to 5.4% on the whole-frame shapes of the stand-ins (stick model) |
| The method itself, after simulating | -2% | +2% | The mesh limit Fusion has to pass, as version 1 |

Limits are multiplied together for the low and the high, as in version 1. The root-sum-square band is printed beside them as "more likely".

## One addition to the ratio method

The table of 21 December says stiffness cancels fully in the ratio. That is only true if one modulus holds everywhere. The rails print upright and the straps lean at 48 degrees, so they are probably softer than the ring bars. If the two frames bend those parts by different amounts, part of this error stays in the ratio. So one line is added, before any number exists: **rails and straps at 1.70 GPa, ring bars at 1.94**, applied to both frames at once.

Before simulating, the calculation's own error (6%) stays in the ratio in full. The two frames may have different lowest shapes, so there is no reason for the errors to cancel. After simulating it is replaced by the difference in mesh convergence, as already fixed.

## Calculation models

- **Hand model.** Model C from version 1 (a free box with bending rails and ring bars), with the parts version 1 was known to lack: sliding rails, twisting of rails and bars, the 3 mm corner radii, the holes, and straps on any side. These come from the geometry. None is fitted to a Fusion number.
- **Stick model.** In version 1 it came after Frame 1's simulation. Here both models are run and committed first, so both are predictions.
- Both are first run on the version 1 stand-ins, where the Fusion answer is known. Whatever they miss by is printed, not corrected.
- Models A and B are dropped. Version 1 showed that both describe a different motion from the lowest one.

## Simulation settings

Fusion, modal frequencies, on the supplied STEP files. No supports, no payload, no logger. Parabolic (second-order) elements, 3 mm and then 1.5 mm. 12 modes, of which the first six are the free-floating ones. Mesh limit 2% on the first elastic mode, as version 1.

## Inputs

`frames/<name>.json` is the one input file per frame. It points to the CAD data and lists the straps. A new frame needs its file there and its CAD in `cad/`, and no change to the code. The plastic is the same for every frame, so it is in `material.json`.

## Correction to the landing summary

The hand-in sheet for version 1 said both stand-in frames pass the landing check. That was wrong. It quoted only the stress when landing on the rail ends, about 2 MPa against 46 MPa, which does pass. The report had it right: at the assumed 640 N, **neither frame passes**. Both fall short of the safety factor of 3 for folding sideways, and both fail landing on a side. The sheet also said landing was done by hand only. Fusion landing studies were run too.

## While building the calculations, before any simulation of the new frames

Two mistakes of mine were found and fixed. Neither was found by comparing with a result for the new frames.

- A factor of 2 was missing in the hand model's "opposed" shapes. It showed up on the version 1 stand-ins: with bar twisting left out, the formula has to give the version 1 numbers, and it did not.
- The corner radii of the straps were traced wrongly, which made C02 0.75 g too heavy by hand. With the arcs right, the hand mass is 84.29 g against 84.29 g in the CAD data.

`results/known_answer.txt` shows both models on the stand-ins. Both come out mostly high. That is left as it is.
The stick model is the headline of the prediction, because it was closer on the stand-ins. The hand model is printed beside it.

## While simulating

- **The solver skipped one note of an equal pair, twice.** These frames look the same from the front and the side, so sideways shapes come in pairs. C01 at 1.5 mm and C02 at 3 mm, with 12 modes, each listed only one of a pair. The calculations have both, which is how it was noticed. Both were run again with 16 modes and the missing notes appeared. The lowest note moved by 0.001 Hz or less. The 16-mode runs are the ones used. All the readings are in `results/sim_readings.txt`.
- Fusion had updated itself from 2706.1.17 to 2707.1.38 since version 1. The version 1 frames were not rerun in the new one.

## After simulating

- The reasons for the gaps were tested in the stick model after the Fusion results were known. They are explanations, not predictions, and no model or material number was changed because of them.
- `report.py` holds sentences about C01 and C02. The calculations take any frame, the report's sentences do not.
