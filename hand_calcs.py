"""Hand calculations for the CubeSat frame, SI units throughout, working printed line by line.

python hand_calcs.py beam | frame1 | frame2   -> prints and saves results/hand_<name>.txt
python hand_calcs.py after1 | after2          -> two shapes added after the simulation, not predictions
python hand_calcs.py extras                   -> string swing, cold shrinkage, brace load share (added after a review)
Every printed number carries a tag: [hand] or [assumption].
"""
import json
import sys
from datetime import datetime
from math import pi, sqrt, tan
from pathlib import Path

import numpy as np
from scipy.linalg import eigh

HERE = Path(__file__).parent
IN = json.loads((HERE / 'inputs.json').read_text(encoding='utf-8'))  # a missing name stops the run
mm = lambda name: IN[name + '_mm'] / 1e3

# --- inputs, converted to SI here and nowhere else (reasons in DECISIONS.md) ---------
E, RHO, NU = IN['E_GPa'] * 1e9, IN['rho_kg_m3'], IN['nu']                  # Pa, kg/m3, -
W, H, B = mm('frame_width'), mm('rail_length'), mm('rail_side')            # m
T, S, BAR = mm('ring_thickness'), mm('ring_standoff'), mm('ring_bar_width')
BR_W, BR_T = mm('brace_width'), mm('brace_thickness')
V_LAND, STOP, M_PAY = IN['landing_speed_m_s'], mm('stopping_distance'), IN['payload_g'] / 1e3
SIG_IN, SIG_LAYER = IN['yield_in_layer_MPa'] * 1e6, IN['strength_across_layers_MPa'] * 1e6
STRING = mm('string_length')

out = []


def say(text='', value=None, unit='', tag='hand'):
    line = text if value is None else f'{text:<74} {value:>12.5g} {unit:<8} [{tag}]'
    out.append(line)
    print(line)


def free_beam(EI, m_per_L, L):
    return 4.730**2 / (2 * pi * L**2) * sqrt(EI / m_per_L)


def clamped_beam(EI, m_per_L, L):
    return 1.875**2 / (2 * pi * L**2) * sqrt(EI / m_per_L)


def rails_k(EI, L):
    """Four rails with both ends held square."""
    return 4 * 12 * EI / L**3


def two_mass(k, m1, m2):
    return sqrt(k * (m1 + m2) / (m1 * m2)) / (2 * pi)


def euler(EI, L, K=1.0):
    return pi**2 * EI / (K * L)**2


def landing_load(v, stop, m):
    a = v**2 / (2 * stop)
    return a, m * a


def swing(L):
    return sqrt(9.81 / L) / (2 * pi)


def beam():
    L, b, h = 0.200, 0.0085, 0.004
    A = b * h
    say('BEAM, 200 x 8.5 x 4 mm, the case with a known answer')
    say('A = b h', A, 'm2')
    for name, I in (('bending about the thin side, I = b h^3/12', b * h**3 / 12),
                    ('bending about the wide side, I = h b^3/12', h * b**3 / 12)):
        say(name, I, 'm4')
        say('  free:    f = 4.730^2/(2 pi L^2) sqrt(E I/(rho A))', free_beam(E * I, RHO * A, L), 'Hz')
        say('  clamped: f = 1.875^2/(2 pi L^2) sqrt(E I/(rho A))', clamped_beam(E * I, RHO * A, L), 'Hz')
    say('mass = rho A L', RHO * A * L * 1e3, 'g')


def frame(braced):
    """All hand numbers for one frame. Returns them for the ranges and the self-check."""
    r = {}
    A, I = B * B, B**4 / 12
    a, h = W - B, H - 2 * S - T           # rail axis to rail axis, ring mid-plane to mid-plane
    a_c, h_c = W - 2 * B, H - 2 * S - 2 * T  # clear opening between rails, between rings
    say(f'FRAME {2 if braced else 1}')
    say('\n1. Sizes')
    say('rail area A = b h', A, 'm2')
    say('rail second moment I = b h^3/12', I, 'm4')
    say('rail axis spacing a = W - b', a, 'm')
    say('ring mid-plane spacing h = H - 2 standoff - t', h, 'm')
    say('clear opening, width', a_c, 'm')
    say('clear opening, height', h_c, 'm')

    say('\n2. Mass')
    m_rails = 4 * RHO * A * H
    m_rings = 8 * RHO * a_c * BAR * T
    say('four rails = 4 rho A H', m_rails * 1e3, 'g')
    say('two rings = 8 bars x rho x clear width x bar width x t', m_rings * 1e3, 'g')
    Ld = sqrt(a_c**2 + h_c**2)
    m_br = 0.0
    if braced:
        sin2 = 2 * (a_c / Ld) * (h_c / Ld)              # sine of the angle where the diagonals cross
        # each diagonal's centre line runs corner to corner; its ends are trimmed by the corner
        trim = BR_W**2 / 4 * (a_c / h_c + h_c / a_c)     # area of one diagonal cut off at both ends
        area = 2 * (BR_W * Ld - trim) - BR_W**2 / sin2
        m_br = 2 * RHO * BR_T * area
        say('brace diagonal length', Ld, 'm')
        say('two X braces = 2 rho t x (2 diagonals - corner trims - crossing)', m_br * 1e3, 'g')
    m = m_rails + m_rings + m_br
    say('MASS', m * 1e3, 'g')
    r['mass'] = m

    say('\n3. Model A: the whole frame as one free beam')
    I_all = 4 * (I + A * (a / 2)**2)
    say('four rails about the frame axis, I = 4 (I_rail + A (a/2)^2)', I_all, 'm4')
    r['A'] = free_beam(E * I_all, m / H, H)
    say('FREQUENCY A = 4.730^2/(2 pi H^2) sqrt(E I/(m/H))', r['A'], 'Hz')

    say('\n4. Model B: two stiff ends on four rails')
    k = rails_k(E * I, h_c)
    say('one rail, ends held square, k = 12 E I/L^3, L = clear height', k / 4, 'N/m')
    m_clear = 4 * RHO * A * h_c
    m_end = (m - m_clear) / 2 + m_clear * 17 / 70
    say('mass at each end = half of everything else + 17/70 of the clear rails', m_end * 1e3, 'g')
    k_x = k
    if braced:
        k_d = E * BR_W * BR_T / Ld
        say('one diagonal along its length, k = E A/L', k_d, 'N/m')
        k_x = k + 4 * k_d * (a_c / Ld)**2
        say('sideways stiffness, braced direction = rails + 4 k cos^2', k_x, 'N/m')
    say('sideways stiffness, open direction = 4 k_rail', k, 'N/m')
    f_two = lambda K, M: two_mass(K, M, M)
    r['B_y'], r['B_x'] = f_two(k, m_end), f_two(k_x, m_end)
    say('FREQUENCY B, open direction = 1/(2 pi) sqrt(k (m1+m2)/(m1 m2))', r['B_y'], 'Hz')
    if braced:
        say('FREQUENCY B, braced direction', r['B_x'], 'Hz')
    say('  (for comparison: half of each rail to each end gives)', f_two(k, m / 2), 'Hz')

    say('\n5. Model C: open box, rails and ring bars both bend, free to counter-rotate')
    I_out, I_in = BAR * T**3 / 12, T * BAR**3 / 12
    say('ring bar bending up and down, I = w t^3/12', I_out, 'm4')
    say('ring bar bending in its own plane, I = t w^3/12', I_in, 'm4')
    say('rail I / ring bar I (up and down): the rail is this many times stiffer', I / I_out, 'x')
    p, q, qi = I / h, I_out * a**2 / a_c**3, I_in * a**2 / a_c**3
    say('rail term p = I/h', p, 'm3')
    say('ring term q = I_bar a^2/a_clear^3 (bar is rigid where it meets the rail)', q, 'm3')
    K_face = 24 * E * p * q / (p + q)                    # one open face, per radian of lean
    say('one open face leaning over, K = 24 E p q/(p+q)', K_face, 'N m/rad')
    m_bar = m_rings / 8
    # x across the braced faces' width, y through them, z up the rails
    J_x = m_rails * (a / 2)**2 + 4 * m_bar * (a / 2)**2 + 4 * m_bar * a_c**2 / 12
    J_y = J_x
    J_z = m_rails * H**2 / 12 + m_rings * (h / 2)**2
    if braced:
        J_x += m_br * a_c**2 / 12
        J_y += m_br * (W / 2 - BR_T / 2)**2
        J_z += m_br * h_c**2 / 12
    say('spread of mass along x, sum of m x^2', J_x, 'kg m2')
    say('spread of mass along y, sum of m y^2', J_y, 'kg m2')
    say('spread of mass along z, sum of m z^2', J_z, 'kg m2')
    f_lean = lambda K, J1, J2: sqrt(K * (J1 + J2) / (J1 * J2)) / (2 * pi)
    r['C_y'] = f_lean(2 * K_face, J_y, J_z)
    say('FREQUENCY C, sideways lean, open direction (2 faces)', r['C_y'], 'Hz')
    if braced:
        K_X = 2 * E * BR_W * BR_T / Ld * (h_c * a_c / Ld)**2
        say('one X brace against lean, K = 2 (E A/L)(h a/L)^2', K_X, 'N m/rad')
        r['C_x'] = f_lean(2 * (K_face + K_X), J_x, J_z)
        say('FREQUENCY C, sideways lean, braced direction', r['C_x'], 'Hz')
    K_ring = 12 * E * qi
    say('one ring squashing to a diamond, K = 12 E q_in', K_ring, 'N m/rad')
    if not braced:
        r['C_diamond'] = f_lean(2 * K_ring, J_x, J_y)
        say('FREQUENCY C, both rings squash to a diamond together', r['C_diamond'], 'Hz')
        # twist: ring corners turn in opposite senses, so the bars also twist
        G, Jt = E / (2 * (1 + NU)), 0.235 * BAR * T**3   # 0.235: rectangle 2.1 to 1, Roark
        q_t = q + G * Jt / (3 * E * a_c)
        K_tw = 96 * E * p * q_t / (p + q_t) * (a / (2 * h))**2
        J_tw = ((2 * (J_x + J_y) - 2 * m_rails * a**2 / 2) / 2 / 4 + m_rails * a**2 / 2 * H**2 / 12 / h**2)
        say('end-to-end twist stiffness', K_tw, 'N m/rad')
        say('end-to-end twist inertia', J_tw, 'kg m2')
        r['C_twist'] = sqrt(K_tw / J_tw) / (2 * pi)
        say('FREQUENCY C, one end twists against the other', r['C_twist'], 'Hz')
    else:
        # braced faces cannot lean, so corners move in y only: two open faces lean, rings shear
        v = 1.0
        U2 = 2 * K_face * (2 * v / h)**2 + 2 * K_ring * (2 * v / a)**2
        M2 = (m_rails * H**2 / 12 / (h / 2)**2 + 4 * m_bar + 4 * m_bar * a_c**2 / 12 / (a / 2)**2
              + m_br * (a_c**2 / 12) * (h_c**2 / 12) / (a / 2)**2 / (h / 2)**2)
        r['C_twist'] = sqrt(U2 / M2) / (2 * pi)
        say('FREQUENCY C, twist with the braced faces kept square', r['C_twist'], 'Hz')
        # diamond: braces ride along and bend out of plane a little (ignored)
        r['C_diamond'] = f_lean(2 * K_ring, J_x, J_y)
        say('FREQUENCY C, both rings squash to a diamond together', r['C_diamond'], 'Hz')
        say('\n6. Model D: one brace diagonal on its own, both ends held')
        r['D'] = free_beam(E * BR_W * BR_T**3 / 12, RHO * BR_W * BR_T, Ld)
        say('FREQUENCY D = 4.730^2/(2 pi L^2) sqrt(E I/(rho A))  (held-held = free-free)', r['D'], 'Hz')

    r['box'] = dict(K_face=K_face, K_X=K_X if braced else 0.0, K_ring=K_ring, m_rails=m_rails, m_bar=m_bar,
                    m_br=m_br, a=a, h=h, a_c=a_c, h_c=h_c)
    landing(r, A, I, h, K_face, braced and K_X)
    return r


def after(braced):
    """NOT a prediction: written after Fusion showed two shapes the hand models had missed.

    Same box, same stiffnesses as Model C, no number changed. Corner motion is now u along x, v along y
    and w up and down, with signs that alternate from corner to corner (and from top to bottom for u, v).
    """
    keep = len(out)
    b = frame(braced)['box']
    del out[keep:]
    a, h, m_bar, m_br = b['a'], b['h'], b['m_bar'], b['m_br']
    s = (b['a_c']**2 / 12) / (a / 2)**2                  # a bar swinging about its middle, share of its mass
    sz = (b['h_c']**2 / 12) / (h / 2)**2
    row = lambda *c: np.outer(c, c)
    K = (2 * (b['K_face'] + b['K_X']) * row(2 / h, 0, 2 / a)     # front and back faces, lean angle 2u/h + 2w/a
         + 2 * b['K_face'] * row(0, 2 / h, 2 / a)                # the two open sides
         + 2 * b['K_ring'] * row(2 / a, 2 / a, 0))               # both rings squashing
    side = b['m_rails'] * H**2 / 12 / (h / 2)**2 + 4 * m_bar * (1 + s)
    M = np.diag([side + m_br * sz, side + m_br * s * sz, b['m_rails'] + 8 * m_bar * s + m_br * s])
    lam, vec = eigh(K, M)
    say(f'FRAME {2 if braced else 1}, the missed shapes, worked out AFTER the simulation')
    say('three corner motions: u along x, v along y, w up and down')
    f = np.sqrt(lam) / (2 * pi)
    for i, x in enumerate(f):
        u = vec[:, i] / abs(vec[:, i]).max()
        say(f'FREQUENCY {i + 1}, u : v : w = {u[0]:.2f} : {u[1]:.2f} : {u[2]:.2f}', x, 'Hz', 'hand, after')
    return f


def landing(r, A, I, h, K_face, K_X):
    say('\nLANDING')
    acc, F = landing_load(V_LAND, STOP, M_PAY)
    say('landing speed', V_LAND, 'm/s', 'assumption')
    say('stopping distance', STOP, 'm', 'assumption')
    say('payload mass', M_PAY, 'kg', 'assumption')
    say('deceleration a = v^2/(2 s)', acc, 'm/s2')
    say('LOAD F = m a', F, 'N')
    say('-- rail-first --')
    sig = F / (4 * A)
    say('STRESS end-on = F/(4 A)', sig / 1e6, 'MPa')
    say('safety factor on in-layer yield', SIG_IN / sig, '')
    r['rail_sigma'], r['rail_defl'] = sig, F * H / (4 * E * A)
    say('shortening = F H/(4 E A)', r['rail_defl'] * 1e3, 'mm')
    P1 = euler(E * I, H)
    say('BUCKLING, one rail, ends pinned and held in line (K = 1), pi^2 E I/H^2', P1, 'N')
    say('  four rails together', 4 * P1, 'N')
    say('  factor over the load', 4 * P1 / F, '')
    # Leaning by g drops the load by H g^2/2 and stores 2 K_face g^2/2 -> P = 2 K_face/H
    P_open = 2 * K_face / H
    say('BUCKLING, whole frame folds sideways, open direction, P = 2 K_face/H', P_open, 'N')
    say('  factor over the load', P_open / F, '')
    r['buckle_rail'], r['buckle_sway'] = 4 * P1, P_open
    # Same folding with the pads clamped flat, which is what the simulation does. Rail slope is
    # B sin(kz), ring spring at the top ring, load applied on the stub above it.
    stub, Lr, EI = S + T / 2, H - S - T / 2, E * I
    k_ring = 6 * E * (BAR * T**3 / 12) * (W - B)**2 / (W - 2 * B)**3
    gap = lambda x: x / tan(x) + (k_ring - x * x * EI / Lr**2 * stub) * Lr / EI
    lo, hi = pi / 2, pi - 1e-6                           # gap falls from + to - across this span
    if gap(lo + 1e-9) < 0:
        lo = 1e-6
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if gap(mid) > 0 else (lo, mid)
    r['buckle_clamped'] = 4 * lo**2 * EI / Lr**2
    say('BUCKLING, folds sideways with the pads clamped flat, open direction', r['buckle_clamped'], 'N')
    say('  factor over the load', r['buckle_clamped'] / F, '')
    if K_X:
        say('  braced direction, P = 2 (K_face + K_X)/H', 2 * (K_face + K_X) / H, 'N')
    say('-- side-first --')
    w = F / 2 / H
    c = S + T / 2
    M = w * h**2 / 8 - w * c**2 / 2
    say('push per metre on each of two rails', w, 'N/m')
    say('bending moment at mid-rail = w h^2/8 - w c^2/2 (rail resting on the rings)', M, 'N m')
    sig = M * (B / 2) / I
    say('STRESS side-on = M c/I', sig / 1e6, 'MPa')
    say('safety factor, pulling layers apart', SIG_LAYER / sig, '')
    r['side_sigma'] = sig
    r['side_defl'] = 5 * w * h**4 / (384 * E * I) - w * c**2 * h**2 / (16 * E * I)
    say('mid-rail bend relative to its ends', r['side_defl'] * 1e3, 'mm')
    say('\nCOLD (hand only): steel M3 screw stops the plastic shrinking, 25 to -60 C')
    for cte in (43e-6, 80e-6):
        s = E * (cte - 12e-6) * 85
        say(f'stress = E (alpha - 12e-6) 85 K, alpha = {cte * 1e6:.0f}e-6 /K', s / 1e6, 'MPa')
        say('  safety factor, pulling layers apart', SIG_LAYER / s, '')


def extras():
    """Added after an outside review on 2026-12-15. None of it changes a predicted frequency."""
    say('STRING: the frame swinging like a pendulum, f = sqrt(g/L)/(2 pi)')
    say('string length', STRING, 'm', 'assumption')
    say('FREQUENCY, all the mass at the knot', swing(STRING), 'Hz')
    say('FREQUENCY, length measured to the middle of the frame', swing(STRING + H / 2), 'Hz')
    say('\nCOLD: free shrinkage of one rail, dL = alpha L dT, 25 to -60 C')
    for cte in (43e-6, 80e-6):
        say(f'shrinkage, alpha = {cte * 1e6:.0f}e-6 /K', cte * H * 85 * 1e3, 'mm')
    say('\nBRACES: share of a rail-first landing load, pads pushed straight down')
    a_c, h_c = W - 2 * B, H - 2 * S - 2 * T
    Ld = sqrt(a_c**2 + h_c**2)
    k_br, k_r = 4 * E * BR_W * BR_T / Ld * (h_c / Ld)**2, 4 * E * B * B / h_c
    share = k_br / (k_br + k_r)
    say('share carried by the four diagonals', 100 * share, '%')
    F = landing_load(V_LAND, STOP, M_PAY)[1]
    say('rail stress left', F / (4 * B * B) * (1 - share) / 1e6, 'MPa')
    return share


def self_check():
    """Limits with known answers."""
    I = B**4 / 12
    assert abs(free_beam(E * I, RHO * B * B, 0.2) / clamped_beam(E * I, RHO * B * B, 0.2) - 6.364) < 0.01
    # guided rail shape 1 - 2(3x^2 - 2x^3), squared and averaged, is 17/35, i.e. 17/70 per end
    n = 100000
    avg = sum((1 - 2 * (3 * x * x - 2 * x**3))**2 for x in ((i + .5) / n for i in range(n))) / n
    assert abs(avg - 17 / 35) < 1e-6


if __name__ == '__main__':
    jobs = {'beam': beam, 'frame1': lambda: frame(False), 'frame2': lambda: frame(True),
            'after1': lambda: after(False), 'after2': lambda: after(True), 'extras': extras}
    if len(sys.argv) != 2 or sys.argv[1] not in jobs:
        sys.exit('usage: python hand_calcs.py ' + ' | '.join(jobs))
    self_check()
    what = sys.argv[1]
    say(f'Run {datetime.now():%Y-%m-%d %H:%M:%S}. E = {E / 1e9} GPa, rho = {RHO:.0f} kg/m3, nu = {NU} [assumption]\n')
    jobs[what]()
    (HERE / f'results/hand_{what}.txt').write_text('\n'.join(out) + '\n', encoding='utf-8')
