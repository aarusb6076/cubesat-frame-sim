"""Known answers, and a check that the published numbers still match the code.   python test_checks.py"""
import contextlib
import io
import re
from math import isclose, sqrt

import numpy as np

import beam_model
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
