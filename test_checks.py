"""Known answers, refused inputs, a made-up new frame, and the report against the code.   python test_checks.py

Version 1 has its own tests: cd v1, then python test_checks.py
"""
import json
import shutil
import subprocess
import sys
import tempfile
from math import isclose
from pathlib import Path

import hand
import report
import stick
from frame_inputs import HERE, LIMITS, check, load, read_straps
from ranges import combine, fusion

near = lambda a, b, tol: isclose(a, b, rel_tol=tol)


def test_known_answers():
    """Version 1's stand-in frame. With bar and rail twisting left out, the hand model must give version 1's own three numbers."""
    f, real = hand.standin(1), hand.rect_j
    try:
        hand.rect_j = lambda b, t: 1e-30
        got = sorted(v for k, v in hand.solve(f)[0].items() if k.startswith('opposed'))
    finally:
        hand.rect_j = real
    assert all(near(a, b, 0.002) for a, b in zip(got, (117.4, 136.98, 310.9))), got
    # Fusion had already answered this frame: 128.556 Hz. The limit is the 6% the prediction range allows.
    assert near(min(stick.frame(f)[0]), 128.556, 0.06)


def test_masses():
    for n in ('C01', 'C02'):
        f = load(n)
        assert near(hand.solve(f)[1] * 1e3, f.cad_mass, 0.002), n


def test_ranges_stack():
    (lo, hi), (a, b) = combine([(0.9, 1.1), (0.8, 1.0)])
    assert near(lo, 0.72, 1e-9) and near(hi, 1.1, 1e-9) and near(a, 1 - 0.05**0.5, 1e-9) and near(b, 1.1, 1e-9)


def refused(call, word):
    try:
        call()
    except (ValueError, SystemExit) as e:
        assert word in str(e), (word, e)
    else:
        raise AssertionError(f'accepted, but should be refused for {word}')


def test_bad_inputs_are_refused():
    mm = json.loads((HERE / json.loads((HERE / 'frames/C01.json').read_text())['cad']).read_text(encoding='utf-8'))['dimensions_mm']
    check('CAD', mm, LIMITS)
    for value in (None, 0.0085, -8.5, '8.5', True, float('nan')):
        refused(lambda: check('CAD', {**mm, 'rail_side_mm': value}, LIMITS), 'rail_side_mm')
    refused(lambda: check('CAD', {k: v for k, v in mm.items() if k != 'rail_side_mm'}, LIMITS), 'rail_side_mm is missing')
    refused(lambda: read_straps('x', {'z+': [[0, 0, 1, 1]]}), 'not a side')
    refused(lambda: read_straps('x', {'x+': [[0, 0, .5, .5]]}), 'mid air')
    refused(lambda: load('C99'), 'no input file')


def test_wrong_readings_are_refused():
    f = load('C01')
    fusion(f)
    f.E = 1.70e9
    refused(lambda: fusion(f), 'E_GPa')
    f = load('C01')
    f.step = load('C02').step
    refused(lambda: fusion(f), 'step_sha256')
    f = load('C01')
    f.cad_mass *= 1.01
    refused(lambda: fusion(f), 'mass')


def test_new_frame_needs_no_code():
    """C03 made up here: C02 with one slanted strap a side. Only its two input files are written."""
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copytree(HERE, tmp, dirs_exist_ok=True, ignore=shutil.ignore_patterns('.git', 'v1', 'modes', '__pycache__'))
        own = json.loads(Path(tmp, 'frames/C02.json').read_text(encoding='utf-8'))
        cad = json.loads(Path(tmp, own['cad']).read_text(encoding='utf-8')) | {'frame': 'C03'}
        Path(tmp, 'cad/C03.json').write_text(json.dumps(cad), encoding='utf-8')
        straps = {side: lines[:1] for side, lines in own['straps'].items()}
        Path(tmp, 'frames/C03.json').write_text(json.dumps({'cad': 'cad/C03.json', 'straps': straps}), encoding='utf-8')
        run = lambda *a: subprocess.run([sys.executable, '-X', 'utf8', 'ranges.py', *a], cwd=tmp, capture_output=True, text=True, encoding='utf-8')
        r = run('predict', 'C03', 'C01')
        assert r.returncode == 0 and 'RATIO C03 / C01' in r.stdout, r.stderr
        assert run('final', 'C03', 'C01').returncode != 0        # no Fusion readings, so no final answer


def test_report():
    page = report.build()                                        # rebuilds report.html
    readme = (HERE / 'README.md').read_text(encoding='utf-8')
    for figure in ('141.4', '203.2', '91 to 158', '133 to 223', '1.36 to 1.53', '132.4', '190.2'):
        assert figure in page and figure in readme, figure
    # the figures typed into the "why the numbers differ" sentences
    soft = {n: stick.frame(load(n), joint=10.0)[0] for n in ('C01', 'C02')}
    for v in (*soft['C01'][[0, 1, 4]], *soft['C02'][[0, 2, 3, 4, 5]]):
        assert f'{v:.1f}' in page, v


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
