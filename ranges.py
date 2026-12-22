"""Lowest note of each frame with a low and a high, and the ratio between two frames with its own range.

    python ranges.py predict C02 C01     before simulating: from the calculations -> results/prediction_C02_C01.txt
    python ranges.py final   C02 C01     after: from the Fusion readings          -> results/final_C02_C01.txt

Each unknown is put into the stick model on its own. Only the percentage it moves the lowest note by is
used. The low has every unknown at its low limit at once, the high has every one at its high limit.
The root-sum-square of the same limits is the "more likely" band. Reasons for the limits: DECISIONS.md.
"""
import hashlib
import json
import sys
from datetime import datetime
from math import sqrt

import hand
import stick
from frame_inputs import HERE, load

E_LOW, E_HIGH = 1.2e9, 2.1e9
SIZE = 0.2e-3                    # m, on every thickness
E_UPRIGHT = 1.70e9               # rails and straps, against the headline modulus in the ring bars
CALC, FUSION, PRINT = 0.06, 0.02, 0.02


def step_hash(f):
    """Of the text with line endings evened out, so a fresh checkout gives the same."""
    return hashlib.sha256(f.step.read_bytes().replace(b'\r\n', b'\n')).hexdigest()


def fusion(f):
    """The typed readings of one frame, refused if they belong to another shape or material."""
    r = json.loads((HERE / f'results/{f.name}_fusion.json').read_text(encoding='utf-8'))
    want = {'step_sha256': step_hash(f), 'E_GPa': f.E / 1e9, 'nu': f.NU, 'rho_kg_m3': f.RHO}
    wrong = [f'{k} is {r[k]}, now {v}' for k, v in want.items() if r[k] != v]
    if wrong:
        raise SystemExit(f'{f.name}: the Fusion readings are for other inputs, rerun Fusion. ' + '; '.join(wrong))
    if abs(r['mass_g'] / f.cad_mass - 1) > 0.001:
        raise SystemExit(f'{f.name}: Fusion mass {r["mass_g"]} g is not the CAD mass {f.cad_mass} g')
    r['meshes'].sort(key=lambda m: -m['size_mm'])         # coarse first
    if r['first_six_max_Hz'] > 1 or any(len(m['notes_Hz']) < 6 for m in r['meshes']) or len(r['meshes']) < 2:
        raise SystemExit(f'{f.name}: needs two meshes, six free-floating modes near 0 Hz and six real notes')
    return r


def moves(f):
    """{unknown: (low, high)}: the lowest note after the change, over the lowest note before it."""
    low = lambda **c: min(stick.frame(f, **c)[0])
    base = low()
    return {'joints: as soft as the bar itself, or rigid': (low(joint=1.0) / base, 1.0),
            'print size, 0.2 mm off on every thickness': (low(grow=-SIZE) / base, low(grow=SIZE) / base),
            'rails and straps softer than the ring bars': (low(upright=E_UPRIGHT / f.E) / base, 1.0)}


def combine(limits):
    """((low, high), (likely low, likely high)) as multipliers."""
    lo, hi = [min(a, b, 1) for a, b in limits], [max(a, b, 1) for a, b in limits]
    worst = [1.0, 1.0]
    for a, b in zip(lo, hi):
        worst = [worst[0] * a, worst[1] * b]
    return tuple(worst), (1 - sqrt(sum((1 - a)**2 for a in lo)), 1 + sqrt(sum((b - 1)**2 for b in hi)))


def note_limits(f, mv, method, name):
    # softer rails are left out here: the 1.2 GPa limit already softens the whole frame by more
    out = {'stiffness of the plastic, 1.2 to 2.1 GPa': (sqrt(E_LOW / f.E), sqrt(E_HIGH / f.E))}
    out |= {k: v for k, v in mv.items() if not k.startswith('rails')}
    return out | {name: (1 - method, 1 + method)}


def ratio_limits(m2, m1, method):
    """method: (name, low, high)."""
    out = {'stiffness, same everywhere': (1.0, 1.0), 'density': (1.0, 1.0)}
    for k in m1:
        out[k] = tuple(sorted((m2[k][0] / m1[k][0], m2[k][1] / m1[k][1])))
    out[method[0]] = method[1:]
    return out | {'one print against another, 2% each': ((1 - PRINT) / (1 + PRINT), (1 + PRINT) / (1 - PRINT))}


def result(second, first, final):
    """Everything the text file and the report need."""
    F = {n: load(n) for n in (first, second)}
    mv = {n: moves(f) for n, f in F.items()}
    out = {'frames': (first, second), 'notes': {}, 'final': final}
    for n, f in F.items():
        hz, v, nodes, m = stick.frame(f)
        by_hand, hand_mass = hand.solve(f)
        r = dict(stick=list(hz), shapes=[stick.shape(f, v[:, i], nodes) for i in range(len(hz))], hand=by_hand, hand_mass=hand_mass * 1e3, f=f)
        if final:
            r['fusion'] = fusion(f)
            c, x = (m['notes_Hz'][0] for m in (r['fusion']['meshes'][0], r['fusion']['meshes'][-1]))
            r['mesh_move'], r['value'] = x / c - 1, x
            lim = note_limits(f, mv[n], FUSION, 'Fusion itself')
        else:
            r['value'], lim = min(hz), note_limits(f, mv[n], CALC, 'the calculation itself')
        r['limits'], (r['range'], r['likely']) = lim, combine(lim.values())
        out['notes'][n] = r
    a, b = out['notes'][first], out['notes'][second]
    gap = abs(b['mesh_move'] - a['mesh_move']) if final else CALC
    out['ratio'] = b['value'] / a['value']
    out['ratio_hand'] = min(b['hand'].values()) / min(a['hand'].values())
    out['ratio_stick'] = min(b['stick']) / min(a['stick'])
    out['ratio_limits'] = ratio_limits(mv[second], mv[first], ('Fusion, difference in mesh movement' if final else 'the calculation itself', 1 - gap, 1 + gap))
    out['ratio_range'], out['ratio_likely'] = combine(out['ratio_limits'].values())
    return out


def text(r):
    first, second = r['frames']
    tag = 'simulation' if r['final'] else 'stick model'
    out = [f'{"FINAL, FROM FUSION" if r["final"] else "PREDICTION BY CALCULATION, BEFORE ANY SIMULATION OF THESE FRAMES"}. Run {datetime.now():%Y-%m-%d %H:%M:%S}']
    pct = lambda t: f'{100 * t[0] - 100:+6.1f}% to {100 * t[1] - 100:+5.1f}%'
    for n, d in r['notes'].items():
        f, x, side = d['f'], d['value'], sqrt(d['f'].E_side / d['f'].E)
        out += ['', f'{n}   {f.cad_mass:.2f} g, E = {f.E / 1e9} GPa, solid PETG, hanging free, no logger or payload',
                f'  LOWEST NOTE {x:.1f} Hz [{tag}]   range {x * d["range"][0]:.0f} to {x * d["range"][1]:.0f} Hz'
                f'   more likely {x * d["likely"][0]:.0f} to {x * d["likely"][1]:.0f} Hz',
                f'  side figure at {f.E_side / 1e9:.2f} GPa: {x * side:.1f} Hz',
                f'  hand model: {min(d["hand"].values()):.1f} Hz, {min(d["hand"], key=d["hand"].get)}', '  six lowest notes, stick model:']
        out += [f'    {v:7.1f} Hz  {s}' for v, s in zip(d['stick'], d['shapes'])]
        out += ['  what the range is made of:'] + [f'    {k:<50}{pct(v)}' for k, v in d['limits'].items()]
    x = r['ratio']
    out += ['', f'RATIO {second} / {first} = {x:.3f} [{tag}]   range {x * r["ratio_range"][0]:.2f} to {x * r["ratio_range"][1]:.2f}'
            f'   more likely {x * r["ratio_likely"][0]:.2f} to {x * r["ratio_likely"][1]:.2f}',
            f'  stick model {r["ratio_stick"]:.3f}, hand model {r["ratio_hand"]:.3f}', '  what the range is made of (0 = cancels):']
    out += [f'    {k:<50}{pct(v)}' for k, v in r['ratio_limits'].items()]
    return '\n'.join(out) + '\n'


if __name__ == '__main__':
    if len(sys.argv) != 4 or sys.argv[1] not in ('predict', 'final'):
        sys.exit('usage: python ranges.py predict|final SECOND FIRST')
    final = sys.argv[1] == 'final'
    t = text(result(sys.argv[2], sys.argv[3], final))
    print(t)
    (HERE / f'results/{"final" if final else "prediction"}_{sys.argv[2]}_{sys.argv[3]}.txt').write_text(t, encoding='utf-8')
