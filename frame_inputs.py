"""Reads one frame. Everything that differs between frames lives in frames/<name>.json and the CAD
JSON it points to; the plastic, the same for every frame, is in material.json.

"straps" lists straight straps per side of the frame, each as [across0, up0, across1, up1] in
fractions of the clear opening: 0,0 is the bottom corner at the low end of x or y, 1,1 the top corner
at the high end. Every end must touch the edge of the opening. {} means no straps.
"""
import json
from math import pi
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).parent
SIDES = ('x+', 'x-', 'y+', 'y-')
# lowest and highest believable value, in the unit the name ends with
LIMITS = {
    'frame_width_mm': (50, 400), 'rail_length_mm': (50, 500), 'rail_side_mm': (2, 20), 'rail_edge_radius_mm': (0, 4),
    'ring_thickness_mm': (1, 10), 'ring_standoff_mm': (0, 14), 'ring_bar_width_mm': (2, 20),
    'ring_corner_radius_mm': (0, 10), 'hole_diameter_mm': (0, 10)}
STRAP_LIMITS = {
    'brace_width_mm': (1, 20), 'brace_thickness_mm': (0.5, 10), 'brace_radius_at_ring_bar_mm': (0, 15),
    'brace_radius_at_rail_mm': (0, 15)}
MATERIAL_LIMITS = {'E_GPa': (0.3, 10), 'E_side_figure_GPa': (0.3, 10), 'nu': (0.2, 0.49), 'rho_kg_m3': (500, 3000)}


def check(where, values, limits):
    wrong = [f'{k} is missing' for k in limits if k not in values]
    for k, (lo, hi) in limits.items():
        if k in values:
            v = values[k]
            if type(v) not in (int, float):
                wrong.append(f'{k} must be a number, not {v!r}')
            elif not lo <= v <= hi:                      # also catches NaN
                wrong.append(f'{k} = {v} is outside {lo} to {hi}, check the unit')
    if wrong:
        raise ValueError(f'{where}: ' + '; '.join(wrong))


def read_straps(where, given):
    out = []
    for sides, lines in given.items():
        for side in sides.split():
            if side not in SIDES:
                raise ValueError(f'{where}: {side!r} is not a side, use {", ".join(SIDES)}')
            for ln in lines:
                if len(ln) != 4 or not all(type(v) in (int, float) and 0 <= v <= 1 for v in ln) or ln[:2] == ln[2:]:
                    raise ValueError(f'{where}: strap {ln} needs four different-ended fractions from 0 to 1')
                if any(0 < u < 1 and 0 < z < 1 for u, z in (ln[:2], ln[2:])):
                    raise ValueError(f'{where}: strap {ln} ends in mid air')
                out.append((side, *ln))
    if len(set(out)) != len(out):
        raise ValueError(f'{where}: the same strap is listed twice')
    return out


def build(name, mm, straps, material, holes=(), strap_from_centre=None):
    """SI values. Lengths in m, angles in rad."""
    d = {k[:-3]: v / 1e3 for k, v in mm.items() if k.endswith('_mm') and isinstance(v, (int, float))}
    f = SimpleNamespace(
        name=name, W=d['frame_width'], H=d['rail_length'], B=d['rail_side'], RE=d['rail_edge_radius'], T=d['ring_thickness'],
        S=d['ring_standoff'], BAR=d['ring_bar_width'], RC=d['ring_corner_radius'], HOLE=d['hole_diameter'], straps=straps,
        SW=d.get('brace_width', 0.0), ST=d.get('brace_thickness', 0.0), R_RING=d.get('brace_radius_at_ring_bar', 0.0),
        R_RAIL=d.get('brace_radius_at_rail', 0.0), E=material['E_GPa'] * 1e9, NU=material['nu'], RHO=material['rho_kg_m3'])
    f.a, f.h = f.W - f.B, f.H - 2 * f.S - f.T             # rail axis to rail axis, ring middle to ring middle
    f.ac, f.hc = f.W - 2 * f.B, f.H - 2 * f.S - 2 * f.T   # clear opening
    f.strap_at = strap_from_centre if strap_from_centre is not None else f.a / 2
    # each hole as (side, distance along that side)
    f.holes = [(('y+' if y > 0 else 'y-', x / 1e3) if abs(y) > abs(x) else ('x+' if x > 0 else 'x-', y / 1e3)) for x, y in holes]
    f.A_rail = f.B**2 - (1 - pi / 4) * f.RE**2
    f.I_rail = f.B**4 / 12 - (1 - pi / 4) * f.RE**2 * (f.B / 2 - 0.223 * f.RE)**2   # 0.223 r: middle of the cut-off corner
    return f


def load(name):
    path = HERE / f'frames/{name}.json'
    if not path.exists():
        raise ValueError(f'no input file {path.name}; there are: ' + ', '.join(sorted(p.stem for p in path.parent.glob('*.json'))))
    own = json.loads(path.read_text(encoding='utf-8'))
    if set(own) != {'cad', 'straps'}:
        raise ValueError(f'{path.name} needs exactly "cad" and "straps"')
    cad = json.loads((HERE / own['cad']).read_text(encoding='utf-8'))
    material = json.loads((HERE / 'material.json').read_text(encoding='utf-8'))
    mm, straps = cad['dimensions_mm'], read_straps(path.name, own['straps'])
    check('material.json', material, MATERIAL_LIMITS)
    check(own['cad'], mm, LIMITS | (STRAP_LIMITS if straps else {}))
    if cad['frame'] != name:
        raise ValueError(f'{path.name} points to the CAD data of {cad["frame"]}')
    if not straps and 'brace_width_mm' in mm:
        raise ValueError(f'{path.name} lists no straps, but the CAD data gives a strap width')
    middle = cad['bracing']['middle_of_strap_from_centre_mm'] / 1e3 if straps else None
    f = build(name, mm, straps, material, cad['derived_mm']['ring_hole_centres_xy_mm'], middle)
    f.E_side, f.cad_mass, f.step = material['E_side_figure_GPa'] * 1e9, cad['mass_g'], HERE / 'cad' / Path(cad['step_file']).name
    return f
