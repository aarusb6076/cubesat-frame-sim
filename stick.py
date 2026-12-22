"""Stick model: the frame as beams in 3D, held nowhere. Second calculation, independent of hand.py's shapes.

    python stick.py C01 C02        prints the six lowest notes of each frame

The beam element is the one from version 1 (v1/beam_model.py), checked there against known answers.
"""
import sys
from math import sqrt

import numpy as np
from scipy.linalg import eigh

from frame_inputs import load
from hand import rect_j
from shapes import ring_bar, straps

RIGID = 1000.0


def element(p, q, sec, up):
    """12x12 stiffness and mass of a straight beam from p to q; `up` fixes the section's own z."""
    d = q - p
    L = np.linalg.norm(d)
    x = d / L
    y = np.cross(up, x)
    y /= np.linalg.norm(y)
    R = np.array([x, y, np.cross(x, y)])
    K, M = np.zeros((12, 12)), np.zeros((12, 12))
    for (i, j), c, r in (((0, 6), sec['EA'], sec['rA']), ((3, 9), sec['GJ'], sec['rJ'])):
        K[np.ix_((i, j), (i, j))] += c / L * np.array([[1, -1], [-1, 1]])
        M[np.ix_((i, j), (i, j))] += r * L / 6 * np.array([[2, 1], [1, 2]])
    for idx, s, EI in (((1, 5, 7, 11), 1, sec['EIz']), ((2, 4, 8, 10), -1, sec['EIy'])):
        ph = 12 * EI / (sec['GAs'] * L * L)
        k = EI / L**3 / (1 + ph) * np.array([
            [12, 6 * L, -12, 6 * L], [6 * L, (4 + ph) * L * L, -6 * L, (2 - ph) * L * L],
            [-12, -6 * L, 12, -6 * L], [6 * L, (2 - ph) * L * L, -6 * L, (4 + ph) * L * L]])
        m = sec['rA'] * L / 420 * np.array([
            [156, 22 * L, 54, -13 * L], [22 * L, 4 * L * L, 13 * L, -3 * L * L],
            [54, 13 * L, 156, -22 * L], [-13 * L, -3 * L * L, -22 * L, 4 * L * L]])
        sg = np.diag([1, s, 1, s])
        K[np.ix_(idx, idx)] += sg @ k @ sg
        M[np.ix_(idx, idx)] += sg @ m @ sg
    Q = np.kron(np.eye(4), R)
    return Q.T @ K @ Q, Q.T @ M @ Q


def frame(f, grow=0.0, joint=RIGID, upright=1.0, count=6):
    """Notes, shapes, nodes and mass.
    grow: added to every width and thickness, m. upright: stiffness of rails and straps against the ring bars.
    joint: stiffness of the plastic inside a corner, as a multiple of the bar itself."""
    nodes, index, els = [], {}, []

    def node(p):
        key = tuple(np.round(np.asarray(p) * 1e7).astype(int))
        if key not in index:
            index[key] = len(nodes)
            nodes.append(np.asarray(p, float))
        return index[key]

    def section(w, t, e=1.0, stiff=1.0, A=None, I=None):
        """w across, t along the section's own z."""
        w, t = w + grow, t + grow
        E, G, area = f.E * e * stiff, f.E * e * stiff / (2 * (1 + f.NU)), w * t if A is None else A
        Iy, Iz = (w * t**3 / 12, t * w**3 / 12) if I is None else (I, I)
        return dict(EA=E * area, EIy=E * Iy, EIz=E * Iz, GJ=G * rect_j(w, t), GAs=G * area * 5 / 6,
                    rA=f.RHO * area, rJ=f.RHO * area * (w * w + t * t) / 12)

    def light(sec):                                       # plastic already counted in the rail
        return sec | dict(rA=sec['rA'] * 1e-6, rJ=sec['rJ'] * 1e-6)

    def line(p, q, cuts, sec_at, up):
        """Beam from p to q, cut at the given distances; sec_at(s) gives the section at s."""
        p, q = np.asarray(p, float), np.asarray(q, float)
        L = np.linalg.norm(q - p)
        s = sorted({round(c, 9) for c in cuts if 1e-7 < c < L - 1e-7} | {0.0, round(L, 9)})
        for lo, hi in zip(s, s[1:]):
            els.append((node(p + (q - p) * lo / L), node(p + (q - p) * min(hi / L, 1)), sec_at((lo + hi) / 2), np.asarray(up, float)))

    half, zs, lines = f.a / 2, (f.S + f.T / 2, f.H - f.S - f.T / 2), straps(f)
    ends = [(s, e) for s in lines for e in (s.p, s.q)]    # (across, up) from the middle of the opening
    on_bar = {}
    on_rail = {}
    for s, (u, z) in ends:
        at_u, at_z = abs(abs(u) - f.ac / 2) < 1e-9, abs(abs(z) - f.hc / 2) < 1e-9
        if at_z and not at_u:
            on_bar.setdefault((s.side, z > 0), []).append(u)
        elif at_u and not at_z:
            on_rail.setdefault((s.side, u > 0), []).append(z + f.H / 2)

    def place(side, u, out, z):
        return {'y+': (u, out, z), 'y-': (u, -out, z), 'x+': (out, u, z), 'x-': (-out, u, z)}[side]
    # rails
    scale = (1 + grow / f.B)
    rail = section(f.B, f.B, upright, A=f.A_rail * scale**2, I=f.I_rail * scale**4)
    for i in (1, -1):
        for j in (1, -1):
            extra = sum((v for (side, plus), v in on_rail.items() if
                         (side[0] == 'y' and (side[1] == '+') == (j > 0) and plus == (i > 0)) or
                         (side[0] == 'x' and (side[1] == '+') == (i > 0) and plus == (j > 0))), [])
            line((i * half, j * half, 0), (i * half, j * half, f.H),
                 list(np.linspace(*zs, 9)) + extra, lambda s: rail, (1, 0, 0))
    # ring bars
    fine = [f.ac / 2 - f.RC * k / 3 for k in range(4)]
    for side in ('x+', 'x-', 'y+', 'y-'):
        hole = [x + f.HOLE * k / 2 for s, x in f.holes if s == side for k in (-1, -.5, 0, .5, 1)]
        for top, z in enumerate(zs):
            cuts = [half + c for c in fine + [-c for c in fine] + hole + on_bar.get((side, bool(top)), []) + list(np.linspace(-.4, .4, 7) * f.ac)]
            inside = light(section(f.BAR, f.T, stiff=joint))
            line(place(side, -half, half, z), place(side, half, half, z), cuts,
                 lambda s: inside if abs(s - half) > f.ac / 2 else section(*ring_bar(f, side, s - half)), (0, 0, 1))
    # straps
    for s in lines:
        cross = []
        for o in lines:
            if o.side == s.side and o is not s:
                A = np.array([[s.q[0] - s.p[0], o.p[0] - o.q[0]], [s.q[1] - s.p[1], o.p[1] - o.q[1]]])
                if abs(np.linalg.det(A)) > 1e-12:
                    k, m = np.linalg.solve(A, [o.p[0] - s.p[0], o.p[1] - s.p[1]])
                    if 0 < k < 1 and 0 < m < 1:
                        cross.append(k * s.L)
        cuts = cross + list(np.linspace(s.root[0], s.L - s.root[1], 13))
        for k in np.linspace(0, 1, 5):
            cuts += [s.root[0] + k * (s.flare[0] - s.root[0]), s.L - s.root[1] - k * (s.flare[1] - s.root[1])]

        def sec_at(v, s=s):
            w = s.width(v)
            if s.root[0] <= v <= s.L - s.root[1]:
                return section(f.ST, w, upright)
            web = section(f.ST, max(w, f.SW), upright, joint)
            return web | dict(rA=f.RHO * f.ST * w)        # filled corner: moves with the frame
        out = {'x': (1, 0.3, 0.2), 'y': (0.3, 1, 0.2)}[s.side[0]]
        normal = (1.0, 0, 0) if s.side[0] == 'x' else (0, 1.0, 0)
        d = np.subtract(place(s.side, *s.q[:1], f.strap_at, s.q[1]), place(s.side, *s.p[:1], f.strap_at, s.p[1]))
        in_plane = np.cross(normal, d) / np.linalg.norm(d)
        a, b = (place(s.side, u, f.strap_at, z + f.H / 2) for u, z in (s.p, s.q))
        line(a, b, cuts, sec_at, in_plane)
        solid = light(section(f.B, f.B, stiff=RIGID))
        for (u, z), here in ((s.p, a), (s.q, b)):
            uu = np.sign(u) * half if abs(abs(u) - f.ac / 2) < 1e-9 else u
            zz = zs[z > 0] if abs(abs(z) - f.hc / 2) < 1e-9 else z + f.H / 2
            line(here, place(s.side, uu, half, zz), [], lambda _: solid, out)

    n = 6 * len(nodes)
    K, M = np.zeros((n, n)), np.zeros((n, n))
    for a, b, sec, up in els:
        k, m = element(nodes[a], nodes[b], sec, up)
        dof = np.r_[6 * a:6 * a + 6, 6 * b:6 * b + 6]
        K[np.ix_(dof, dof)] += k
        M[np.ix_(dof, dof)] += m
    lift = (2 * np.pi)**2                                 # 1 Hz shift so the free frame can be factorised
    lam, vec = eigh(K + lift * M, M, subset_by_index=[0, 5 + count])
    hz = np.sqrt(np.maximum(lam - lift, 0)) / (2 * np.pi)
    ux = np.zeros(n)
    ux[0::6] = 1
    return hz[6:], vec[:, 6:], np.array(nodes), ux @ M @ ux


def shape(f, v, nodes):
    """Names a mode from the motion of the eight ring corners, by share."""
    u, half = v.reshape(-1, 6)[:, :3], f.a / 2
    parts = {}
    for i in (1, -1):
        for j in (1, -1):
            for t, z in ((1, f.H - f.S - f.T / 2), (-1, f.S + f.T / 2)):
                d = u[np.argmin(np.linalg.norm(nodes - np.array((i * half, j * half, z)), axis=1))]
                for key, val in (('lean along x', t * d[0]), ('lean along y', t * d[1]), ('end-to-end twist', t * (i * d[1] - j * d[0])),
                                 ('rings squash opposite ways', t * (i * d[1] + j * d[0])),
                                 ('diamond, rings squash the same way', i * d[1] + j * d[0]), ('rails slide up and down', i * j * d[2])):
                    parts[key] = parts.get(key, 0) + val / 8
    peak = sqrt((u**2).sum(1).max())
    parts = {k: abs(x) / peak for k, x in parts.items()}
    big = sorted((k for k in parts if parts[k] > 0.15), key=parts.get, reverse=True)
    return ' + '.join(big[:3]) or 'straps buzz, corners almost still'


if __name__ == '__main__':
    for n in sys.argv[1:]:
        f = load(n)
        hz, v, nodes, m = frame(f)
        print(f'{n}: {m * 1e3:.2f} g (CAD {f.cad_mass})')
        for i, x in enumerate(hz):
            print(f'  {x:7.1f} Hz  {shape(f, v[:, i], nodes)}')
