# CubeSat frame simulation

Predicts the mass and the ringing notes of two 3D-printed 1U CubeSat frames, once by hand and once in Autodesk Fusion, before either frame is printed and tapped. Frame 1 is four rails and two square rings. Frame 2 adds an X brace to two opposite sides.

![Frame 2 leaning along its open sides, mode 7](modes/frame2_mode7.png)

## Result

| | Frame 1 | Frame 2 |
|---|---|---|
| Mass if solid (simulation) | 70.2 g | 79.2 g |
| Lowest note (simulation) | 128.6 Hz | 128.3 Hz |
| Low to high for a real print | 102 to 150 Hz | 102 to 148 Hz |
| Lean along the braced sides | 133.5 Hz (simulation) | 1141 Hz (hand only) |

Frame 2 is predicted stiffer, but only along its braced sides. The lowest note is too close to tell the frames apart.

The frames here are stand-ins built from planned dimensions, not the final CAD. Nothing has been printed, weighed or tapped yet. The full list of what is not proven is in the report.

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
```

On Windows, set `PYTHONIOENCODING=utf-8` first.

| File | What it does |
|---|---|
| `hand_calcs.py` | Hand calculations: `beam`, `frame1`, `frame2`, and `after1`, `after2` for the two shapes worked out after the simulation |
| `beam_model.py` | Stick model used to test the reasons for the gaps |
| `ranges.py` | Turns each prediction into a low and a high |
| `report.py` | Builds `report.html` from `report_template.html` and `results/` |
| `build_studies/` | Fusion script that builds the geometry, and the STEP files it exports |
| `results/` | Saved output, including every number read off Fusion |

The Fusion studies were set up by hand because its simulation API is switched off, so they do not rerun from this repo.
