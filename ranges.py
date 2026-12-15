"""Turns each predicted frequency into a low and a high, and shows what the width is made of.

    python ranges.py        prints and saves results/ranges.txt

Each unknown is put into the stick model (beam_model.py) on its own. Only the percentage it moves each
mode by is kept, and that is applied to the Fusion number. The published low has every unknown at its low
limit at once, and the published high has every one at its high limit. The narrower root-sum-square band
is printed beside it: it is where the note more likely lands, not a limit.
"""
import contextlib
import io
import json
from math import sqrt

import numpy as np
from scipy.optimize import linear_sum_assignment

from beam_model import frame
from hand_calcs import B, BR_T, E, HERE, IN, RHO, T
from hand_calcs import frame as hand_frame

# Fusion, 1.5 mm mesh, Hz, with the matching mode number in the stick model
SIM = {1: [(7, 128.556, 0), (8, 133.475, 1), (9, 133.486, 2), (10, 161.006, 3), (11, 196.001, 4)],
       2: [(7, 128.311, 0), (8, 140.408, 1), (9, 190.335, 3), (10, 206.90, 2), (11, 221.292, 4), (12, 240.064, 5)]}
MASS = {1: 70.2057, 2: 79.1878}


def check_readings():
    """Stop if the typed Fusion readings belong to a different frame from the one in inputs.json."""
    ran = json.loads((HERE / 'results/fusion_inputs.json').read_text(encoding='utf-8'))
    changed = [f'{k}: {v} in Fusion, {IN[k]} in inputs.json' for k, v in ran.items() if IN[k] != v]
    if changed:
        raise SystemExit('The Fusion readings are for other inputs. Rerun Fusion, or put back ' + '; '.join(changed))
    with contextlib.redirect_stdout(io.StringIO()):
        hand = {n: hand_frame(n == 2)['mass'] * 1e3 for n in MASS}
    for n, cad in MASS.items():
        if abs(hand[n] / cad - 1) > 0.01:
            raise SystemExit(f'Frame {n}: hand mass {hand[n]:.2f} g is more than 1% from the CAD mass {cad} g')


check_readings()                 # on import, so report.py stops too

# --- assumptions (reasons in DECISIONS.md) ---
E_LOW, E_HIGH = 1.2e9, 2.0e9
RHO_LOW = 1150.0                 # printed plastic with voids between the lines
WALL, SKIN = 1.8e-3, 1.0e-3      # 4 perimeters of 0.45 mm, 5 flat layers of 0.2 mm
D = 0.40                         # gyroid infill
SIZE = 0.2e-3                    # print accuracy on a thickness
TOOL = 0.02                      # Fusion's own error: the mesh limit it had to pass


def printed(w, h, side, top):
    """(stiffness, mass) of a bar with solid walls and a gyroid core, against the same bar solid."""
    core = D - (1 - D)**0.77 * D**1.2                                    # gyroid stiffness law
    cw, ch = w - 2 * side, h - 2 * top
    return 1 - (1 - core) * cw * ch**3 / (w * h**3), 1 - (1 - D) * cw * ch / (w * h)


RAIL_P, BAR_P = printed(B, B, WALL, WALL), printed(B, T, WALL, SKIN)     # braces are all wall


def resized(d):
    r, t, s = 1 + d / B, 1 + d / T, 1 + d / BR_T
    return dict(rail=(r**4, r**2), bar=(t**3, t), brace=(s**3, s))


def tracked(braced, **change):
    """Frequencies after a change, in the order of the unchanged frame's modes (matched by shape)."""
    f0, v0, _, m0, _ = frame(braced)
    f, v, _, m, _ = frame(braced, count=12, **change)            # spare modes, in case a shape moves up the list
    match = np.abs(v0.T @ v / np.linalg.norm(v0, axis=0)[:, None] / np.linalg.norm(v, axis=0))
    row, best = linear_sum_assignment(-match)            # one new mode for each old one
    if match[row, best].min() < 0.7:                     # two leans at one frequency may mix, down to 0.707
        raise ValueError(f'lost track of a mode shape: {best}, overlap {match[row, best].round(2)}')
    return f[best] / f0, m / m0


def spread(n):
    """{name: (low, high)} as fractions per stick mode, plus the same for the mass (last entry)."""
    braced, one = n == 2, np.ones(7)
    pack = lambda c: np.append(*tracked(braced, **c))
    filled = pack(dict(rail=RAIL_P, bar=BAR_P))
    light = np.append(filled[:6] * sqrt(RHO / RHO_LOW), filled[6] * RHO_LOW / RHO)
    stiff = lambda e: np.append(one[:6] * sqrt(e / E), 1)
    soft = pack(dict(joint=1.0))
    return {'stiffness of the printed plastic, 1.2 to 2.0 GPa': (stiff(E_LOW), stiff(E_HIGH)),
            'infill and voids: none, or 40% gyroid at 1150 kg/m3': (np.minimum(one, light), np.maximum(one, light)),
            'joints: rigid, or as soft as the bar itself': (np.minimum(one, soft), one),
            'print size, +/- 0.2 mm on every thickness': (pack(resized(-SIZE)), pack(resized(SIZE))),
            'Fusion itself, +/- 2%': (np.append(one[:6] - TOOL, 1), np.append(one[:6] + TOOL, 1))}


def combined(n):
    """Every unknown at its low limit together, and every one at its high limit together."""
    s = spread(n).values()
    return np.prod([np.minimum(lo, hi) for lo, hi in s], 0), np.prod([np.maximum(lo, hi) for lo, hi in s], 0)


def likely(n):
    s = spread(n).values()
    return (1 - np.sqrt(sum(np.minimum(lo - 1, hi - 1).clip(max=0)**2 for lo, hi in s)),
            1 + np.sqrt(sum(np.maximum(lo - 1, hi - 1).clip(min=0)**2 for lo, hi in s)))


def mass_infill(n):
    """The frame's mass at the assumed print settings, plastic at full density, g."""
    return MASS[n] * tracked(n == 2, rail=RAIL_P, bar=BAR_P)[1]


def self_check():
    assert printed(B, B, B / 2, B / 2) == (1, 1)                         # all wall = solid
    r, m = tracked(True, rail=(2, 2), bar=(2, 2), brace=(2, 2))          # twice of both changes nothing
    assert np.allclose(r, 1, atol=2e-3) and abs(m - 2) < 1e-3
    assert np.allclose(tracked(False)[0], 1)


if __name__ == '__main__':
    self_check()
    out = [f'Printed against solid, (stiffness, mass): rail {RAIL_P[0]:.3f}, {RAIL_P[1]:.3f}; '
           f'ring bar {BAR_P[0]:.3f}, {BAR_P[1]:.3f}; brace 1, 1   [assumption: 4 walls, 5 skins, 40% gyroid]']
    for n in (1, 2):
        (lo, hi), (a, b) = combined(n), likely(n)
        out += ['', f'FRAME {n}   mass {MASS[n]:.1f} g solid, {MASS[n] * lo[6]:.0f} to {MASS[n] * hi[6]:.0f} g printed, '
                f'{mass_infill(n):.1f} g at the assumed walls and infill']
        for mode, f, i in SIM[n]:
            out.append(f'  mode {mode:>2}: {f:6.1f} Hz [simulation]   {f * lo[i]:4.0f} to {f * hi[i]:4.0f} Hz'
                       f'   ({100 * lo[i] - 100:+.0f}% to {100 * hi[i] - 100:+.0f}%)   more likely {f * a[i]:.0f} to {f * b[i]:.0f}')
        out.append('  what the width is made of, low / high in %, per mode:')
        for k, (a, b) in spread(n).items():
            out.append(f'    {k:<54}' + '  '.join(f'{100 * a[i] - 100:+5.1f}/{100 * b[i] - 100:+5.1f}' for _, _, i in SIM[n]))
    out += ['', 'FRAME 2 OVER FRAME 1, same change made to both (stick model)',
            f"  {'':<34}{'lowest mode':>12}{'open lean':>12}{'diamond':>12}"]
    for k, c in {'as built': {}, 'joints as soft as the bar': dict(joint=1.0), 'infill': dict(rail=RAIL_P, bar=BAR_P),
                 'all thicknesses -0.2 mm': resized(-SIZE), 'all thicknesses +0.2 mm': resized(SIZE),
                 'ring bars 6 mm wide, not 8.5': dict(bar_w=0.006), 'ring bars 12 mm wide, not 8.5': dict(bar_w=0.012)}.items():
        one, two = tracked(False, **c)[0] * frame(False)[0], tracked(True, **c)[0] * frame(True)[0]
        out.append(f'  {k:<34}{two.min() / one.min():12.3f}{two[0] / one[1]:12.3f}{two[3] / one[4]:12.3f}'
                   f'     lowest: {one.min():.0f} and {two.min():.0f} Hz')
    print('\n'.join(out))
    (HERE / 'results/ranges.txt').write_text('\n'.join(out) + '\n', encoding='utf-8')
