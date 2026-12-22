# CubeSat frame simulation

Predicts the mass and the ringing notes of two 3D-printed 1U CubeSat frames, once by hand and once in Autodesk Fusion, before either frame is printed and tapped. Frame 1 is four rails and two square rings. Frame 2 adds an X brace to two opposite sides.

![Frame 2 leaning along its open sides, mode 7](modes/frame2_mode7.png)

## Result

| | Frame 1 | Frame 2 |
|---|---|---|
| Mass if solid (simulation) | 70.2 g | 79.2 g |
| Mass with 4 walls and 40% infill (estimate) | 57 g | 66 g |
| Lowest note (simulation) | 128.6 Hz | 128.3 Hz |
| Low to high for a real print | 89 to 169 Hz | 89 to 166 Hz |
| Lean along the braced sides | 133.5 Hz (simulation) | no single note, all above 590 Hz |

Frame 2 is predicted stiffer, but only along its braced sides. The lowest note is too close to tell the frames apart.

**These numbers are for stand-in frames** built from planned dimensions, not the final CAD. The ring bar width is a guess, and a 6 mm bar would put Frame 2's lowest note about 10% above Frame 1's. Nothing has been printed, weighed or tapped yet. The order of the work (hand first, then simulation) is self-reported, because this repo was uploaded in one go. The full list of what is not proven is in the report.

## Read it

Download `report.html` and open it in a browser. It has the comparison table, mode shape pictures, landing check, reasons for every gap, and sources. `DECISIONS.md` lists each choice, why it was made, and what changed along the way.

## Run it

Needs Python 3.11 or later.

```
pip install numpy scipy pillow
python hand_calcs.py frame1
python beam_model.py
python ranges.py
python report.py
python test_checks.py
```

On Windows, set `PYTHONIOENCODING=utf-8` first.

| File | What it does |
|---|---|
| `inputs.json` | Every dimension, material and landing number, in mm, g and GPa. Change the frame here. New dimensions also need new Fusion runs. |
| `cubesat_inputs.py` | Refuses an input that is missing, misspelt, not a number or in the wrong unit, and names it |
| `results/fusion_inputs.json` | The inputs the Fusion studies were run with. `ranges.py` and `report.py` stop if `inputs.json` no longer matches. Update it only when new readings are typed in. |
| `hand_calcs.py` | Hand calculations: `beam`, `frame1`, `frame2`, `after1` and `after2` for the two shapes worked out after the simulation, and `extras` for string swing, cold shrinkage and brace load share |
| `beam_model.py` | Stick model used to test the reasons for the gaps |
| `ranges.py` | Turns each prediction into a low and a high |
| `report.py` | Builds `report.html` from `report_template.html` and `results/` |
| `test_checks.py` | Seven known answers, and a check that the report still matches the code |
| `build_studies/` | Fusion script that builds the geometry, and the STEP files it exports |
| `results/` | Saved output, including every number read off Fusion |

The Fusion studies were set up by hand because its simulation API is switched off, so they do not rerun from this repo.
