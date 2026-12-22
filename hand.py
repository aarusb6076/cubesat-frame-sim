"""Hand model: a free box whose rails and ring bars bend and twist, with or without straps. SI units.

    python hand.py C01 C02        prints and saves results/<name>_hand.txt

Every corner of the box moves the same amount, so each shape needs only a few numbers:
  lean      top slides one way, bottom the other
  diamond   both rings squash the same way
  opposed   top and bottom ring move opposite ways: d1 along x and d2 along y (same sense at a corner: rings
            squash; opposite sense: one end twists against the other), and w, neighbouring rails sliding up and down
"""
import sys
from datetime import datetime
from math import pi, sqrt

import numpy as np
from scipy.linalg import eigh

from frame_inputs import HERE, load
from shapes import ring_bar, straps

N = 4000


def rect_j(b, t):
    """Torsion constant of a b x t rectangle (Roark)."""
    b, t = max(b, t), min(b, t)
    return b * t**3 * (1 / 3 - 0.21 * t / b * (1 - t**4 / (12 * b**4)))


def middles(a, b, n=N):
    return [a + (b - a) * (i + .5) / n for i in range(n)], (b - a) / n


def solve(f, say=lambda *a: None):
    G, a, h, ac, hc = f.E / (2 * (1 + f.NU)), f.a, f.h, f.ac, f.hc
    x, dx = middles(-ac / 2, ac / 2)
    side_with_hole = f.holes[0][0] if f.holes else 'y+'
    prof = [ring_bar(f, side_with_hole, u) for u in x]
    lines = straps(f)
    say('\n1. Sizes')
    say('rail axis spacing a', a, 'm')
    say('ring middle to ring middle h', h, 'm')
    say('rail area, outer edge rounded', f.A_rail, 'm2')
    say('rail second moment, outer edge rounded', f.I_rail, 'm4')
    I_out, I_in = f.BAR * f.T**3 / 12, f.T * f.BAR**3 / 12
    say('ring bar bending up and down, w t^3/12', I_out, 'm4')
    say('ring bar bending in its own plane, t w^3/12', I_in, 'm4')
    # an S-bent bar gives by the integral of x^2/I, so radii and holes just change I along the way
    L_out = (12 * dx * sum(u * u * f.BAR * f.T**3 / (w * t**3) for u, (w, t) in zip(x, prof)))**(1 / 3)
    L_in = (12 * dx * sum(u * u * f.T * f.BAR**3 / (t * (f.BAR**3 - (f.BAR - w)**3)) for u, (w, t) in zip(x, prof)))**(1 / 3)
    say('clear length of a ring bar', ac, 'm')
    say('  length of a plain bar that bends as much, up and down', L_out, 'm')
    say('  the same, in its own plane', L_in, 'm')

    say('\n2. Mass')
    m_rails = 4 * f.RHO * f.A_rail * f.H
    m_bar = f.RHO * dx * sum(w * t for w, t in prof)
    say('four rails', m_rails * 1e3, 'g')
    say('eight ring bars, radii and holes included', 8 * m_bar * 1e3, 'g')
    mb = {}                                               # strap mass per side
    for s in lines:
        ss, ds = middles(0, s.L, 2000)
        mb[s.side] = mb.get(s.side, 0) + f.RHO * f.ST * ds * sum(s.width(v) for v in ss)
    for side in mb:                                       # crossing counted once
        n = sum(s.side == side and s.diagonal for s in lines)
        if n == 2:
            mb[side] -= f.RHO * f.ST * f.SW**2 / (2 * (ac / lines[0].L) * (hc / lines[0].L))
    m = m_rails + 8 * m_bar + sum(mb.values())
    if lines:
        say('straps', sum(mb.values()) * 1e3, 'g')
    say('MASS', m * 1e3, 'g')

    say('\n3. Stiffness')
    p, q, qi = f.I_rail / h, I_out * a**2 / L_out**3, I_in * a**2 / L_in**3
    K_face, K_ring = 24 * f.E * p * q / (p + q), 12 * f.E * qi
    say('rail term p = I/h', p, 'm3')
    say('ring term q = I a^2/L^3', q, 'm3')
    say('one side leaning over, rails and bars only, K = 24 E p q/(p+q)', K_face, 'N m/rad')
    say('one ring squashing to a diamond, K = 12 E q_in', K_ring, 'N m/rad')
    GJ_bar, GJ_rail = G * rect_j(f.BAR, f.T), G * rect_j(f.B, f.B)
    say('twisting one ring bar, G J/L', GJ_bar / ac, 'N m/rad')
    say('twisting one rail, G J/h', GJ_rail / h, 'N m/rad')
    K_X = dict.fromkeys(('x+', 'x-', 'y+', 'y-'), 0.0)
    drum = []
    for s in lines:
        lo, hi = s.root[0], s.L - s.root[1]
        ss, ds = middles(lo, hi, 2000)
        w = [s.width(v) for v in ss]
        if s.diagonal:
            k = f.E * f.ST / (ds * sum(1 / v for v in w))
            K_X[s.side] += k * (hc * ac / s.L)**2
        # on its own, both ends held: energy method with the shape 1 - cos, exact mass and stiffness along it
        L, c = hi - lo, 2 * pi / (hi - lo)
        up = sum(f.E * v * f.ST**3 / 12 * (c * c * np.cos(c * (z - lo)))**2 for v, z in zip(w, ss))
        dn = sum(f.RHO * v * f.ST * (1 - np.cos(c * (z - lo)))**2 for v, z in zip(w, ss))
        # 1 - cos is 1.9% high on a plain bar (22.79 against 22.37)
        drum.append(sqrt(up / dn) / (2 * pi) * 22.373 / 22.793)
    left_out = sum(not s.diagonal for s in lines)
    if lines:
        say('one strap: free length between its corner radii', hi - lo, 'm')
        for side, k in K_X.items():
            say(f'straps on side {side} against lean, sum of (E A/L)(h a/L)^2', k, 'N m/rad')
    if left_out:
        say(f'  {left_out} straps do not run corner to corner. Their stiffness is NOT in this hand model.')

    # --- the shapes ---
    sx, sy = K_X['y+'] + K_X['y-'], K_X['x+'] + K_X['x-']    # sides y+, y- resist a lean along x
    my, mx = mb.get('y+', 0) + mb.get('y-', 0), mb.get('x+', 0) + mb.get('x-', 0)
    third = ac**2 / 12
    J_x = m_rails * (a / 2)**2 + 4 * m_bar * ((a / 2)**2 + third) + my * third + mx * f.strap_at**2
    J_y = m_rails * (a / 2)**2 + 4 * m_bar * ((a / 2)**2 + third) + mx * third + my * f.strap_at**2
    J_z = m_rails * f.H**2 / 12 + 8 * m_bar * (h / 2)**2 + (mx + my) * hc**2 / 12
    two = lambda K, A, B: sqrt(K * (A + B) / (A * B)) / (2 * pi)
    out = {'lean along x': two(2 * K_face + sx, J_x, J_z), 'lean along y': two(2 * K_face + sy, J_y, J_z),
           'diamond, both rings the same way': two(2 * K_ring, J_x, J_y)}

    # opposed family: d1, d2, w, then the turning of the corners: about y, about x, about z
    row = lambda *c: np.outer(c, c)
    K = (48 * f.E * (p * row(2 / h, 0, 0, -1, 0, 0) + q * row(0, 0, 2 / a, 1, 0, 0))      # sides y+ and y-
         + 48 * f.E * (p * row(0, 2 / h, 0, 0, -1, 0) + q * row(0, 0, 2 / a, 0, 1, 0))    # sides x+ and x-
         + sx * row(2 / h, 0, 2 / a, 0, 0, 0) + sy * row(0, 2 / h, 2 / a, 0, 0, 0)
         + 4 * GJ_bar / ac * (row(0, 0, 0, 2, 0, 0) + row(0, 0, 0, 0, 2, 0))
         + 48 * f.E * qi * (row(0, 2 / a, 0, 0, 0, -1) + row(-2 / a, 0, 0, 0, 0, -1))     # bars in the ring's plane
         + 4 * GJ_rail / h * row(0, 0, 0, 0, 0, 2))
    K = K[:3, :3] - K[:3, 3:] @ np.linalg.solve(K[3:, 3:], K[3:, :3])
    s, sz = third / (a / 2)**2, hc**2 / 12 / (h / 2)**2
    both = ac**2 * hc**2 / 80 / (a / 2)**2 / (h / 2)**2       # a strap lies on the diagonal, so x and z grow together
    side = m_rails * f.H**2 / 12 / (h / 2)**2 + 4 * m_bar * (1 + s)
    M = np.diag([side + my * sz + mx * both, side + mx * sz + my * both, m_rails + 8 * m_bar * s + (mx + my) * s])
    lam, vec = eigh(K, M)
    for i in range(3):
        v = vec[:, i] / vec[abs(vec[:, i]).argmax(), i]
        out[f'opposed {i + 1}, d1 : d2 : w = ' + ' : '.join(f'{c + 0:.2f}' for c in np.round(v, 2))] = sqrt(lam[i]) / (2 * pi)
    if drum:
        out['a strap buzzing like a drum skin, corners still'] = min(drum)
    say('\n4. Notes, lowest first')
    for k, v in sorted(out.items(), key=lambda kv: kv[1]):
        say('FREQUENCY ' + k, v, 'Hz')
    return out, m


def standin(n):
    """The version 1 stand-in frames, where the Fusion answer is known. E 1.70 GPa."""
    from frame_inputs import build
    mm = dict(frame_width_mm=100, rail_length_mm=113.5, rail_side_mm=8.5, rail_edge_radius_mm=1, ring_thickness_mm=4, ring_standoff_mm=6.75,
              ring_bar_width_mm=8.5, ring_corner_radius_mm=0, hole_diameter_mm=0, brace_width_mm=6, brace_thickness_mm=2.5)
    lines = [(s, *ln) for s in ('y+', 'y-') for ln in ((0, 0, 1, 1), (0, 1, 1, 0))] if n == 2 else []
    return build(f'stand-in {n}', mm, lines, {'E_GPa': 1.70, 'nu': 0.38, 'rho_kg_m3': 1270}, strap_from_centre=0.04875)


def main(name):
    out = []

    def say(text='', value=None, unit=''):
        out.append(text if value is None else f'{text:<74} {value:>12.5g} {unit:<8} [hand]')
    f = load(name)
    say(f'FRAME {name}, by hand. Run {datetime.now():%Y-%m-%d %H:%M:%S}.')
    say(f'E = {f.E / 1e9} GPa, rho = {f.RHO} kg/m3, nu = {f.NU}, solid plastic, hanging free [assumption]')
    notes, m = solve(f, say)
    low = min(notes.values())
    say(f'\nLOWEST NOTE {low:.1f} Hz at {f.E / 1e9:.2f} GPa, {low * sqrt(f.E_side / f.E):.1f} Hz at {f.E_side / 1e9:.2f} GPa [hand]')
    say(f'Mass {m * 1e3:.2f} g by hand, {f.cad_mass:.2f} g in the CAD data')
    (HERE / f'results/{name}_hand.txt').write_text('\n'.join(out) + '\n', encoding='utf-8')
    print('\n'.join(out) + '\n')


if __name__ == '__main__':
    for n in sys.argv[1:]:
        main(n)
