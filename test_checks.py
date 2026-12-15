"""Known answers, and a check that the published numbers still match the code.   python test_checks.py"""
import contextlib
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
from math import isclose, sqrt
from pathlib import Path

import numpy as np

import beam_model
import cubesat_inputs
import hand_calcs as h
import ranges

near = lambda got, want, tol: isclose(got, want, rel_tol=tol)


def test_reference_cases():
    """Seven answers worked out away from this code."""
    b, t, L, E = 0.02, 0.005, 0.2, 2e9
    beam = E * b * t**3 / 12, 1250 * b * t, L
    assert near(h.clamped_beam(*beam), 25.5, 0.005)
    assert near(h.free_beam(*beam), 162.5, 0.005)
    EI = E * 0.005**4 / 12
    k = h.rails_k(EI, 0.1)
    assert near(k, 5000, 0.001) and near(h.two_mass(k, 0.02, 0.02), 112.5, 0.005)
    assert near(h.euler(EI, 0.1), 102.8, 0.005)
    assert h.landing_load(8, 0.05, 1) == (640, 640)
    assert near(h.swing(0.5), 0.705, 0.005)
    assert near(h.free_beam(1.1 * beam[0], *beam[1:]) / h.free_beam(*beam), 1.0488, 0.0001)


def test_mode_shapes_and_limits():
    for module in (h, beam_model, ranges):
        module.self_check()
    # stacking the factors must give what the stick model gives with everything changed at once
    soft = ranges.tracked(False, joint=1.0, **ranges.resized(-ranges.SIZE))[0][0]
    low = soft * sqrt(ranges.E_LOW / h.E) * (1 - ranges.TOOL)
    assert near(ranges.combined(1)[0][0], low, 0.01)


def test_typed_numbers():
    """Fusion readings are typed by hand, so compare the two places they live."""
    log = (h.HERE / 'results/sim_readings.txt').read_text(encoding='utf-8')
    for n in (1, 2):
        part = log[log.index(f'FRAME {n} MODAL'):]
        for mode, f, _ in ranges.SIM[n]:
            found = re.search(rf'\b{mode} ?[=:] ?([\d.]+)', part)
            assert float(found.group(1)) == f, (n, mode)
        assert n == 2 or str(ranges.MASS[n]) in log


def run_copy(script, **changes):
    """Run a script in a copy of the project with some inputs changed. Returns (exit code, output)."""
    with tempfile.TemporaryDirectory() as tmp:
        for p in (*h.HERE.glob('*.py'), h.HERE / 'report_template.html'):
            shutil.copy(p, tmp)
        shutil.copytree(h.HERE / 'results', Path(tmp, 'results'))
        shutil.copytree(h.HERE / 'modes', Path(tmp, 'modes'))
        Path(tmp, 'inputs.json').write_text(json.dumps({**h.IN, **changes}), encoding='utf-8')
        r = subprocess.run([sys.executable, '-X', 'utf8', script], cwd=tmp, capture_output=True, text=True, encoding='utf-8')
        assert r.returncode == 0 or not Path(tmp, 'report.html').exists()
        return r.returncode, r.stdout + r.stderr


def test_changed_input_stops_the_report():
    assert run_copy('report.py')[0] == 0
    assert run_copy('report.py', string_length_mm=600)[0] == 0       # Fusion never used the string
    for script in ('report.py', 'ranges.py'):
        for key, value in (('rail_side_mm', 9.5), ('ring_bar_width_mm', 9.5), ('E_GPa', 2.0)):
            code, text = run_copy(script, **{key: value})
            assert code != 0 and key in text, (script, key, text)


BAD = {'null': ('rail_side_mm', None), 'metres': ('rail_side_mm', 0.0085), 'negative': ('rail_side_mm', -8.5),
       'MPa': ('E_GPa', 1700), 'g/cm3': ('rho_kg_m3', 1.27), 'text': ('nu', '0.38'), 'true': ('payload_g', True),
       'not a number': ('E_GPa', float('nan')), 'misspelt extra key': ('rail_sied_mm', 8.5)}


def refused(values, key):
    try:
        cubesat_inputs.check(values)
    except ValueError as e:
        assert key in str(e), (key, e)
    else:
        raise AssertionError(f'{key} = {values.get(key)!r} was accepted')


def test_bad_inputs_are_refused():
    cubesat_inputs.check(h.IN)
    for key, value in BAD.values():
        refused({**h.IN, key: value}, key)
    for key in h.IN:
        refused({k: v for k, v in h.IN.items() if k != key}, key)
        refused({**h.IN, key: None}, key)
    code, text = run_copy('hand_calcs.py', rail_side_mm=None)        # the scripts do use the check
    assert code != 0 and 'rail_side_mm must be a number' in text


def test_fusion_script_uses_the_same_checks():
    """Loads build_studies.py with a stand-in for Fusion's own modules."""
    code = """
import sys
from unittest.mock import MagicMock
a = MagicMock()
sys.modules.update({'adsk': a, 'adsk.core': a.core, 'adsk.fusion': a.fusion})
sys.path.insert(0, 'build_studies')
import build_studies
print('loaded', build_studies.B)
"""
    for value, want in ((8.5, 'loaded 0.85'), (0.0085, 'rail_side_mm = 0.0085 is outside')):
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copy(h.HERE / 'cubesat_inputs.py', tmp)
            shutil.copytree(h.HERE / 'build_studies', Path(tmp, 'build_studies'))
            Path(tmp, 'inputs.json').write_text(json.dumps({**h.IN, 'rail_side_mm': value}), encoding='utf-8')
            r = subprocess.run([sys.executable, '-c', code], cwd=tmp, capture_output=True, text=True)
            assert want in r.stdout + r.stderr, r.stderr


def test_wrong_mass_stops():
    cad = ranges.MASS[1]
    try:
        ranges.MASS[1] = cad * 1.02
        ranges.check_readings()
    except SystemExit as e:
        assert 'Frame 1' in str(e)
    else:
        raise AssertionError('a 2% mass gap got through')
    finally:
        ranges.MASS[1] = cad


def test_published_numbers():
    got = [ranges.SIM[n][0][1] * x[0] for n in (1, 2) for x in ranges.combined(n)]
    assert [round(x, 1) for x in got] == [88.9, 169.0, 89.2, 165.7], got
    assert [ranges.SIM[n][0][1] for n in (1, 2)] == [128.556, 128.311]
    assert ranges.MASS == {1: 70.2057, 2: 79.1878}


def test_report_text():
    """Figures written into the report's sentences, against a fresh run."""
    with contextlib.redirect_stdout(io.StringIO()):
        one, two, share = h.frame(False), h.frame(True), h.extras()
    text = (h.HERE / 'report_template.html').read_text(encoding='utf-8')
    F = h.landing_load(h.V_LAND, h.STOP, h.M_PAY)[1]
    K = [2 * (r['box']['K_face'] + r['box']['K_X']) for r in (one, two)]
    for figure in (f"{one['A']:,.0f} Hz", f"{two['A']:,.0f} Hz", f"{one['B_y']:.1f} Hz", f"{two['B_x']:.1f} Hz",
                   f"{two['D']:.1f} Hz", f'{K[0]:.0f} N·m', f'{K[1]:,.0f} N·m', f'{K[1] / K[0]:.0f} times',
                   f"{one['side_sigma'] / 1e6:.1f} MPa", f"{one['buckle_clamped']:.0f} N", f"{one['buckle_sway']:.0f} N",
                   f"{one['rail_sigma'] / 1e6:.2f} MPa", f"{one['rail_sigma'] / 1e6 * (1 - share):.2f} MPa",
                   f'about {100 * share:.0f}%', f'{F:.0f} N', f"{one['side_defl'] * 1e3:.2f} mm"):
        assert figure in text, figure
    import report                                        # rebuilds report.html
    for hand, sim, shape in ((report.SADDLE, ranges.SIM[1][0][1], 'Frame 1 saddle'), (report.TURN, ranges.SIM[2][1][1], 'Frame 2 panel turn')):
        gap = f'{100 * hand / sim - 100:+.1f}%'.replace('-', '−')
        assert f'{shape}, {gap} (after)' in text, (shape, gap)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
