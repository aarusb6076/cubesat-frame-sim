"""Measures a STEP file and compares it with the JSON that came with it. Reports, never repairs.

    python check_cad.py C01 C02        prints and saves results/<frame>_cad_check.txt

Needs gmsh (pip install gmsh), used only here. Sizes are read off the faces of the solid.
"""
import glob
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import gmsh
import numpy as np

HERE = Path(__file__).parent
TOL = 0.005                                               # mm, on any length


def faces(step):
    """(solids, overall numbers, list of faces) read with the OpenCASCADE kernel."""
    gmsh.initialize()
    gmsh.option.setNumber('General.Terminal', 0)
    try:
        gmsh.model.occ.importShapes(str(step))
        gmsh.model.occ.synchronize()
        solids = [t for _, t in gmsh.model.getEntities(3)]
        whole = dict(box=np.round(gmsh.model.occ.getBoundingBox(3, solids[0]), 4),
                     volume=sum(gmsh.model.occ.getMass(3, t) for t in solids),
                     com=np.array(gmsh.model.occ.getCenterOfMass(3, solids[0])))
        out = []
        for _, t in gmsh.model.getEntities(2):
            lo, hi = gmsh.model.getParametrizationBounds(2, t)
            mid = [(a + b) / 2 for a, b in zip(lo, hi)]
            k = max(abs(float(c[0])) for c in gmsh.model.getPrincipalCurvatures(t, mid)[:2])
            out.append(dict(type=gmsh.model.getType(2, t), box=np.array(gmsh.model.getBoundingBox(2, t)),
                            normal=np.array(gmsh.model.getNormal(t, mid), float), point=np.array(gmsh.model.getValue(2, t, mid)),
                            radius=1 / k if k > 1e-6 else None))
        return len(solids), whole, out
    finally:
        gmsh.finalize()


def check(step, spec):
    """[(feature, measured, expected, ok)]"""
    n, whole, fs = faces(step)
    d, der, rows = spec['dimensions_mm'], spec['derived_mm'], []

    def row(what, got, want, tol=TOL):
        got, want = np.atleast_1d(np.asarray(got, float)), np.atleast_1d(np.asarray(want, float))
        ok = got.shape == want.shape and np.allclose(got, want, atol=tol, rtol=0)
        show = lambda v: ' x '.join(f'{x:.6g}' for x in np.round(v, 3) + 0.0) if v.size else 'none found'
        rows.append((what, show(got), show(want), bool(ok)))
    planes = [f for f in fs if f['type'] == 'Plane']
    curved = [f for f in fs if f['radius']]
    axis = lambda f: int(np.argmax(abs(f['normal']))) if abs(f['normal']).max() > 0.9999 else None
    distinct = lambda v: sorted({round(float(x), 3) + 0.0 for x in v})
    side, W, H = d['rail_side_mm'], d['frame_width_mm'], d['rail_length_mm']

    row('solids', n, spec['printed_parts'])
    row('outside size', whole['box'][3:] - whole['box'][:3], spec['outside_size_mm'])
    row('z of the bottom of the rails', whole['box'][2], 0)
    row('volume, mm3', whole['volume'], spec['volume_mm3'], 0.01)
    row('mass at the JSON density, g', whole['volume'] * spec['density_kg_m3'] * 1e-6, spec['mass_g'], 0.001)
    row('centre of mass', whole['com'], spec['centre_of_mass_mm'])
    # rails: their end pads, and their inner faces away from the rings
    pads = [f for f in planes if axis(f) == 2 and abs(f['point'][2]) < TOL]
    row('rail pads touching the bed', len(pads), 4)
    row('rail side, both ways, all pads', distinct(np.concatenate([f['box'][3:5] - f['box'][:2] for f in pads])), side)
    edge = [f for f in curved if f['box'][5] - f['box'][2] > H - TOL]
    row('rounded outer rail edges, radius', distinct(f['radius'] for f in edge), d['rail_edge_radius_mm'])
    row('rounded outer rail edges, count', len(edge), 4)
    # rings
    zs = distinct(f['point'][2] for f in planes if axis(f) == 2)
    row('ring faces, z', [z for z in zs if TOL < z < H - TOL], der['bottom_ring_z_mm'] + der['top_ring_z_mm'])
    bars = [f for f in planes if axis(f) == 2 and TOL < f['point'][2] < H - TOL]
    row('ring bar width, all faces', distinct(min(f['box'][3:5] - f['box'][:2]) for f in bars), d['ring_bar_width_mm'])
    row('ring bar faces, count (2 rings x 4 bars x 2)', len(bars), 16)
    inner = (W - 2 * side) / 2
    row('ring thickness, both rings', np.diff([z for z in zs if TOL < z < H - TOL])[::2], [d['ring_thickness_mm']] * 2)
    row('clear opening width', 2 * min(abs(f['point'][axis(f)]) for f in planes if axis(f) in (0, 1)), der['clear_opening_width_mm'])
    # holes: vertical cylinders through a ring
    holes = [f for f in curved if f['box'][5] - f['box'][2] < d['ring_thickness_mm'] + TOL
             and np.allclose(f['box'][3:5] - f['box'][:2], 2 * f['radius'], atol=TOL)]
    row('hole diameter', distinct(2 * f['radius'] for f in holes), d['hole_diameter_mm'])
    where = lambda pts: np.array(sorted(map(tuple, np.round(pts, 3) + 0.0)))
    for name, z in (('bottom', der['bottom_ring_z_mm']), ('top', der['top_ring_z_mm'])):
        got = [(f['box'][:2] + f['box'][3:5]) / 2 for f in holes if abs(f['box'][2] - z[0]) < TOL and abs(f['box'][5] - z[1]) < TOL]
        want = where(der['ring_hole_centres_xy_mm'])
        good = len(got) == len(want) and np.allclose(where(got), want, atol=TOL)
        rows.append((f'hole centres, {name} ring, right through', f'{len(got)} holes' + ('' if good else f' at {where(got).tolist()}'),
                     f'{len(want)} holes at the listed places', good))
    # rounded inside corners, by radius
    rest = [f for f in curved if not any(f is g for g in edge + holes)]
    radii = Counter(round(f['radius'], 3) for f in rest)
    want = {d['ring_corner_radius_mm']: 'ring bars to rails'}
    slanted = [f for f in planes if axis(f) is None]
    if 'brace_width_mm' in d:
        want |= {d['brace_radius_at_ring_bar_mm']: 'strap to ring bar', d['brace_radius_at_rail_mm']: 'strap to rail',
                 d['brace_radius_at_crossing_mm']: 'straps where they cross'}
        gaps, across = [], 0
        for f in slanted:                                 # nearest face looking the other way, same panel
            k = int(abs(f['normal'][0]) > 1e-6)           # the panel's own axis, 0 = x, 1 = y
            other = [abs(f['normal'] @ (g['point'] - f['point'])) for g in slanted if f['normal'] @ g['normal'] < -0.9999
                     and abs(g['point'][k] - f['point'][k]) < 1]
            gaps.append(min(other))
        row('strap width, all straight faces', distinct(gaps), d['brace_width_mm'])
        flat = [f for f in planes if axis(f) in (0, 1) and inner + TOL < abs(f['point'][axis(f)]) < W / 2 - TOL]
        at = distinct(abs(f['point'][axis(f)]) for f in flat)
        row('strap depth', at[-1] - at[0] if at else [], d['brace_thickness_mm'])
        row('middle of the strap from the frame centre', np.mean(at) if at else [], spec['bracing']['middle_of_strap_from_centre_mm'])
        row('sides that carry straps', len(flat) / 2, 4)
        n1 = abs(slanted[0]['normal'])
        w, h = der['clear_opening_width_mm'], der['clear_opening_height_mm']
        row('strap angle from level, degrees', distinct(np.degrees(np.arctan2(abs(f['normal'][:2]).max(), abs(f['normal'][2]))) for f in slanted),
            round(float(np.degrees(np.arctan2(h, w))), 3))
    else:
        row('slanted faces (this frame has no straps)', len(slanted), 0)
    for r, what in want.items():
        rows.append((f'inside corners, {what}', f'{radii.pop(r, 0)} faces of radius {r:g}', f'radius {r:g}', any(abs(f['radius'] - r) < TOL for f in rest)))
    rows.append(('rounded faces the JSON does not mention', ', '.join(f'{c} of radius {r:g}' for r, c in radii.items()) or 'none', 'none', not radii))
    # the square corners in plan, where two bars of one ring meet
    square = 0
    for sx in (1, -1):
        for sy in (1, -1):
            for z in (np.mean(der['bottom_ring_z_mm']), np.mean(der['top_ring_z_mm'])):
                square += not any(abs(f['normal'][2]) < 1e-6 and abs(f['normal'][0]) > 0.01 and abs(f['normal'][1]) > 0.01
                                  and np.hypot(*(f['point'][:2] - np.array([sx, sy]) * inner)) < 5 and f['box'][2] <= z <= f['box'][5] for f in rest)
    return rows, square


if __name__ == '__main__':
    for name in sys.argv[1:]:
        spec = json.loads(Path(glob.glob(str(HERE / f'cad/{name.lower()}_*.json'))[0]).read_text(encoding='utf-8'))
        step = HERE / 'cad' / Path(spec['step_file']).name
        rows, square = check(step, spec)
        out = [f'{step.name} against its JSON. Lengths in mm, {TOL} mm tolerance.', '']
        out += [f"{'ok ' if ok else 'BAD'}  {what:<50} measured {got:<34} expected {want}" for what, got, want, ok in rows]
        out += ['', f'{sum(not r[3] for r in rows)} problems. Not a mismatch, but worth knowing: seen from above, {square} of the 8 inside '
                'corners of the rings (where two bars of a ring meet) are square, not rounded.']
        print('\n'.join(out) + '\n')
        (HERE / 'results').mkdir(exist_ok=True)
        (HERE / f'results/{name}_cad_check.txt').write_text('\n'.join(out) + '\n', encoding='utf-8')
