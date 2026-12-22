# CubeSat frame simulation

Predicts the vibration notes of 3D-printed 1U CubeSat frames, by calculation first and then in Autodesk Fusion, before a frame is printed and tapped. C01 is four rails and two square rings. C02 adds an X brace to all four sides.

![C02, both rings squashing into a diamond, mode 7](modes/C02_mode7.jpg)

## Result

Frame hanging free, solid PETG at 1.94 GPa, no logger or payload.

| | C01 | C02 |
|---|---|---|
| Mass | 70.5 g | 84.3 g |
| Lowest note, calculated before simulating (stick model) | 144.2 Hz | 203.1 Hz |
| **Lowest note, simulation** | **141.4 Hz** | **203.2 Hz** |
| Range for a real print | 91 to 158 Hz | 133 to 223 Hz |
| More likely | 106 to 151 Hz | 153 to 215 Hz |
| Side figure at 1.70 GPa | 132.4 Hz | 190.2 Hz |

**C02 / C01 = 1.44, range 1.36 to 1.53.** Plastic stiffness and density cancel in the ratio, so it is known much better than either note. Differences between one print and another do not cancel.

The two lowest notes are different shapes. In C01 the rails slide up and down in diagonal pairs. In C02 both rings squash into a diamond. Check which shape is ringing before dividing two measured notes.

Nothing has been printed, weighed or tapped yet. The full list of what is not proven is in the report.

## Correction to the version 1 landing summary

The hand-in sheet for version 1 said both stand-in frames pass the landing check. That was wrong. At the assumed 640 N **neither passes**: both fall short of the safety factor of 3 for folding sideways, and both fail landing on a side. Only the crushing stress on the rail ends passes. Landing has not been worked out for C01 and C02.

## Read it

Download `report.html` and open it in a browser. `DECISIONS.md` lists each choice and why it was made. Version 1, the stand-in frames, is unchanged in `v1/`.

## Run it

Needs Python 3.11 or later. On Windows, set `PYTHONIOENCODING=utf-8` first.

```
pip install numpy scipy pillow
python ranges.py predict C02 C01
python ranges.py final C02 C01
python report.py
python test_checks.py
```

`predict` writes over `results/prediction_C02_C01.txt` with a new date. The original is in the git history.
`check_cad.py` also needs `pip install gmsh`.

## Add a frame

1. Put its STEP and JSON files in `cad/`.
2. Write `frames/C03.json`, which points to the CAD data and lists the straps. Copy `frames/C02.json` as a start.
3. Run `python check_cad.py C03`, then `python hand.py C03`, then `python ranges.py predict C03 C01`. Commit the results.
4. Run Fusion on the STEP file at 3 mm and 1.5 mm, with 16 modes. With 12, the solver twice skipped a note.
5. Type the readings into `results/C03_fusion.json` and run `python ranges.py final C03 C01`.

No code changes are needed for any of this. The sentences in `report.py` are about C01 and C02, and need rewriting for another pair. Straps must be straight and end on the edge of the opening.

| File | What it does |
|---|---|
| `frames/`, `material.json`, `cad/` | The inputs |
| `frame_inputs.py` | Reads one frame, and refuses missing, misspelt or wrong-unit values |
| `check_cad.py` | Measures the STEP file against its JSON |
| `shapes.py` | Rounded corners, holes and straps, shared by both calculations |
| `hand.py` | Hand calculation |
| `stick.py` | Stick model, the second calculation |
| `ranges.py` | Low and high for each note and for the ratio |
| `report.py` | Builds `report.html` |
| `build_studies/` | Fusion script that opens a frame and sets its plastic |
| `results/`, `modes/` | Saved output, every reading, and pictures |
| `test_checks.py` | Known answers, refused inputs, a made-up new frame, and the report against the code |
