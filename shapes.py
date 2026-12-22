"""How wide and how thick each bar is along its length. Used by both calculation models."""
from math import atan2, pi, sqrt, tan


def ring_bar(f, side, u):
    """(width, thickness) of the ring bar on one side, at u from its middle: corner radii and hole included."""
    d = f.ac / 2 - abs(u)                                 # distance from the rail face
    t = f.T + (2 * (f.RC - sqrt(f.RC**2 - (f.RC - d)**2)) if d < f.RC else 0)
    cut = sum(2 * sqrt(max((f.HOLE / 2)**2 - (u - x)**2, 0)) for s, x in f.holes if s == side)
    return f.BAR - cut, t


class Strap:
    """One straight strap in the plane of its side. p, q: its ends, from the middle of the opening."""

    def __init__(self, f, side, u0, z0, u1, z1):
        self.f, self.side = f, side
        self.p, self.q = ((u0 - .5) * f.ac, (z0 - .5) * f.hc), ((u1 - .5) * f.ac, (z1 - .5) * f.hc)
        du, dz = self.q[0] - self.p[0], self.q[1] - self.p[1]
        self.L, up = sqrt(du * du + dz * dz), atan2(abs(dz), abs(du))
        self.ends = [((up, f.R_RING), (pi / 2 - up, f.R_RAIL)) if {u, z} <= {0, 1} else None for u, z in ((u0, z0), (u1, z1))]
        self.diagonal = None not in self.ends and u0 != u1 and z0 != z1
        self.root = [self._root(e) for e in self.ends]     # where the strap comes free of its corner
        self.flare = [max([0] + [self._touch(th, r) for th, r in e]) if e else 0.0 for e in self.ends]

    def _touch(self, th, r):
        """Along the strap, where a corner radius r runs into the strap's straight edge."""
        return self.f.SW / 2 / tan(th) + r / tan(th / 2) if th > 1e-6 else 0.0

    def _root(self, end):
        return sum(self._touch(th, r) - r for th, r in end) / 2 if end else 0.0

    def _half(self, s, th, r):
        far, c = self._touch(th, r), self.f.SW / 2
        if s >= far:
            return c
        if far - s >= r:
            return s * tan(th)                            # solid all the way to the rail or ring bar
        dip = sqrt(r * r - (far - s)**2)                  # the round's hollow, between strap and wall
        return min(c + r - dip, s * tan(th))

    def width(self, s):
        near = 0 if s <= self.L / 2 else 1
        d = s if near == 0 else self.L - s
        return sum(self._half(d, th, r) for th, r in self.ends[near]) if self.ends[near] else self.f.SW


def straps(f):
    return [Strap(f, *s) for s in f.straps]
