"""Third opinion: the frames as a 3D stick model, every bar a beam, held nowhere.

Written AFTER the Fusion run of Frame 1, so it is not a prediction. It is here to do two jobs the
hand models and Fusion cannot do cheaply: name each mode shape by its motion, and show how far each
unknown (plastic, infill, joints) moves each frequency. ranges.py uses it for that.

    python beam_model.py        prints both frames and checks itself against known answers
"""
import numpy as np
from scipy.linalg import eigh

from hand_calcs import B, BAR, BR_T, BR_W, E, H, NU, RHO, S, T, W, free_beam

SQUARE_J, BRACE_J = 0.1406, 0.249                     # torsion constants for b/t = 1, 2.4 (Roark)


def rect_j(b, t):
    """Torsion constant of any b x t rectangle, b >= t (Roark)."""
    return 1 / 3 - 0.21 * t / b * (1 - t**4 / (12 * b**4))


def section(w, t, j, e=1.0, m=1.0):
    """w across, t along the section's own z. e and m scale stiffness and mass (infill, modulus)."""
    G = E / (2 * (1 + NU))
    return dict(EA=e * E * w * t, EIy=e * E * w * t**3 / 12, EIz=e * E * t * w**3 / 12,
                GJ=e * G * j * max(w, t) * min(w, t)**3, rA=m * RHO * w * t,
                rJ=m * RHO * w * t * (w * w + t * t) / 12, GAs=e * G * w * t * 5 / 6)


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


def solve(parts, n=6):
    """parts: list of (p, q, section, up, pieces). Returns elastic frequencies, shapes, nodes, mass, mass matrix."""
    nodes, index, els = [], {}, []

    def node(p):
        key = tuple(np.round(np.asarray(p) * 1e6).astype(int))
        if key not in index:
            index[key] = len(nodes)
            nodes.append(np.asarray(p, float))
        return index[key]
    for p, q, sec, up, pieces in parts:
        p, q = np.asarray(p, float), np.asarray(q, float)
        pts = [p + (q - p) * i / pieces for i in range(pieces + 1)]
        els += [(node(a), node(b), sec, up) for a, b in zip(pts, pts[1:])]
    N = 6 * len(nodes)
    K, M = np.zeros((N, N)), np.zeros((N, N))
    for a, b, sec, up in els:
        k, m = element(nodes[a], nodes[b], sec, np.asarray(up, float))
        dof = np.r_[6 * a:6 * a + 6, 6 * b:6 * b + 6]
        K[np.ix_(dof, dof)] += k
        M[np.ix_(dof, dof)] += m
    lift = np.trace(K) / np.trace(M) * 1e-9              # shift so the free frame can be factorised
    lam, vec = eigh(K + lift * M, M, subset_by_index=[0, 5 + n])
    f = np.sqrt(np.maximum(lam - lift, 0)) / (2 * np.pi)
    ux = np.zeros(N)
    ux[0::6] = 1
    return f[6:], vec[:, 6:], np.array(nodes), ux @ M @ ux, M


def frame(braced, rail=(1, 1), bar=(1, 1), brace=(1, 1), joint=1000.0, bar_w=BAR, rail_twist=True, count=6):
    """rail, bar, brace: (stiffness, mass) multipliers. joint: stiffness of the bit of ring bar inside
    the rail, as a multiple of the bar itself (1000 = rigid, as in the hand models)."""
    a, zs = (W - B) / 2, (S + T / 2, H - S - T / 2)
    rs = section(B, B, SQUARE_J, *rail)
    if not rail_twist:
        rs['GJ'] *= 1e-3
    bs, up = section(bar_w, T, rect_j(bar_w, T), *bar), (0, 0, 1)
    stiff = {k: v * joint for k, v in bs.items()}
    stiff.update(rA=bs['rA'] * 1e-6, rJ=bs['rJ'] * 1e-6)  # that plastic is already in the rail
    parts = []
    for sx in (1, -1):
        for sy in (1, -1):
            for z0, z1, n in ((0, zs[0], 1), (zs[0], zs[1], 8), (zs[1], H, 1)):
                parts.append(((sx * a, sy * a, z0), (sx * a, sy * a, z1), rs, (1, 0, 0), n))
    for z in zs:
        for s in (1, -1):
            for turn in (lambda u, v: (u, v, z), lambda u, v: (v, u, z)):
                i = a - B / 2
                parts += [(turn(-a, s * a), turn(-i, s * a), stiff, up, 1),
                          (turn(-i, s * a), turn(i, s * a), bs, up, 8),
                          (turn(i, s * a), turn(a, s * a), stiff, up, 1)]
    if braced:
        cs = section(BR_T, BR_W, BRACE_J, *brace)
        link = {k: v * 1e3 for k, v in section(B, B, SQUARE_J).items()}
        link.update(rA=1e-9, rJ=1e-15)
        for s in (1, -1):
            yb, xc, mid = s * (W / 2 - BR_T / 2), W / 2 - B, H / 2
            for sx in (1, -1):
                for zr, zc in ((zs[0], S + T), (zs[1], H - S - T)):
                    parts.append(((sx * xc, yb, zc), (0, yb, mid), cs, (0.3, 0, 1), 8))
                    parts.append(((sx * xc, yb, zc), (sx * a, s * a, zr), link, (0.3, 0, 1), 1))
    return solve(parts, count)


def name(v, nodes):
    """Reads the motion of the eight ring corners and says which shape it is."""
    a, u = (W - B) / 2, v.reshape(-1, 6)
    def at(p):
        return u[np.argmin(np.linalg.norm(nodes - np.array(p), axis=1))]
    parts = {}
    for sx in (1, -1):
        for sy in (1, -1):
            for t, z in ((1, H - S - T / 2), (-1, S + T / 2)):
                d = at((sx * a, sy * a, z))
                for key, val in (('lean x', t * d[0]), ('lean y', t * d[1]),
                                 ('twist', t * (sx * d[1] - sy * d[0])),
                                 ('saddle', t * (sx * d[1] + sy * d[0])),
                                 ('diamond', sx * d[1] + sy * d[0]), ('vertical', sx * sy * d[2])):
                    parts[key] = parts.get(key, 0) + val / 8
    total = np.sqrt((u[:, :3]**2).sum(1).max())
    parts = {k: abs(x) / total for k, x in parts.items()}
    best = max(('lean x', 'lean y', 'twist', 'saddle', 'diamond'), key=parts.get)
    return best if parts[best] > 0.15 else 'local (corners still)'


def lean_carriers(braced):
    """Which modes carry a lean along the braced sides: [(Hz, share)], biggest first."""
    f, v, nodes, _, M = frame(braced, count=60)
    x, y, z = (nodes - nodes.mean(0)).T
    zero, one = np.zeros_like(x), np.ones_like(x)
    motion = lambda *c: np.column_stack(c).ravel()       # ux uy uz rx ry rz at every node
    rigid = np.column_stack([
        motion(one, zero, zero, zero, zero, zero), motion(zero, one, zero, zero, zero, zero),
        motion(zero, zero, one, zero, zero, zero), motion(zero, -z, y, one, zero, zero),
        motion(z, zero, -x, zero, one, zero), motion(-y, x, zero, zero, zero, one)])
    lean = motion(z, zero, zero, zero, zero, zero)       # the top slides one way, the bottom the other
    lean -= rigid @ np.linalg.solve(rigid.T @ M @ rigid, rigid.T @ M @ lean)
    share = (v.T @ M @ lean)**2 / np.sum(v * (M @ v), 0) / (lean @ M @ lean)
    return [(f[i], share[i]) for i in np.argsort(-share)]


def self_check():
    sec = section(B, T, rect_j(B, T))
    f, _, _, m, _ = solve([((0, 0, 0), (0.4, 0, 0), sec, (0, 0, 1), 16)])
    assert abs(f[0] / free_beam(E * B * T**3 / 12, RHO * B * T, 0.4) - 1) < 0.002, f
    assert abs(m - RHO * B * T * 0.4) < 1e-9


if __name__ == '__main__':
    self_check()
    for braced in (False, True):
        f, v, nodes, m, _ = frame(braced)
        print(f'\nFrame {2 if braced else 1}: {m * 1e3:.2f} g')
        for i in range(6):
            print(f'  mode {7 + i}: {f[i]:7.1f} Hz  {name(v[:, i], nodes)}')
        if not braced:
            g, w, nodes, _, _ = frame(False, rail_twist=False)
            print('  with the rails free to twist along their length:',
                  ', '.join(f'{x:.1f} {name(w[:, i], nodes)}' for i, x in enumerate(g[:5])))
            g, w, nodes, _, _ = frame(False, joint=1)
            print('  with joints as soft as the bar itself:',
                  ', '.join(f'{x:.1f} {name(w[:, i], nodes)}' for i, x in enumerate(g[:5])))
        print('  a lean along the braced sides is carried by:',
              ', '.join(f'{x:.0f} Hz ({100 * c:.0f}%)' for x, c in lean_carriers(braced) if c > 0.04))
