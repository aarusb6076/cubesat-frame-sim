"""Builds report.html, one self-contained page, from the saved results.   python report.py

The numbers come from the code. The sentences are about C01 and C02, so another pair of frames needs new ones.
"""
import base64
import html
import re
from math import sqrt

from frame_inputs import HERE
from ranges import result

SHAPE = {'C01': ['Saddle: rails slide up and down in diagonal pairs', 'Lean, one direction', 'Lean, the other direction',
                 'Twist: top ring against bottom ring', 'Diamond: both rings squash the same way', 'Rings squash opposite ways'],
         'C02': ['Diamond: both rings squash the same way', 'Rings squash opposite ways, rails slide', 'All four X braces flex',
                 'All four X braces flex, second pattern', 'X braces of one pair of sides flex', 'X braces of the other pair flex']}
# which hand shape describes each Fusion note, in order; None: the hand model has no such shape
HAND = {'C01': ['opposed 1', 'lean along x', 'lean along y', 'opposed 2', 'diamond', 'opposed 3'],
        'C02': ['diamond', 'opposed 1', 'a strap', 'a strap', 'a strap', 'a strap']}
PICTURES = {'C01': {7: 'Two diagonal rails slide up while the other two slide down. The ring bars bend into an S.',
                    8: 'The top ring slides one way and the bottom ring the other. Mode 9 is its twin in the other direction.',
                    10: 'The top ring turns against the bottom ring. The middle of each rail stands still.'},
            'C02': {7: 'Both rings squash into a diamond the same way, and the rails bow outwards in the middle.',
                    8: 'The rings squash opposite ways and the rails slide up and down. The strap crossings stand still.',
                    9: 'The four X braces flex like drum skins. The frame itself hardly moves.'}}
SOURCES = [
    ('https://um-support-files.ultimaker.com/materials/2.85mm/tds/PETG/Ultimaker-PETG-TDS-v1.00.pdf', 'Ultimaker PETG data sheet', 'Stiffness by print direction (1.94 GPa flat, 1.70 upright), density 1270 kg/m³, strengths. Read for version 1.'),
    ('https://cdn.shopify.com/s/files/1/0207/3624/5824/files/OVERTURE_PETG_TDS_EN.pdf', 'Overture PETG data sheet', 'Printed bending stiffness 1.17 GPa, the low end of the range. Read for version 1.'),
    ('https://shop3duniverse.com/collections/all-filaments-single-spools-only/products/ultimaker-nfc-petg-filament-2-85mm-750g', 'Ultimaker PETG, reseller listing', 'Repeats 1939, 1874 and 1711 MPa for the three print directions, and lower values in bending.'),
    ('https://help.autodesk.com/cloudhelp/ENU/Fusion-Simulate/files/SIM-MFA.htm', 'Autodesk: set up a modal study', 'Number of modes, and running with no supports. Read for version 1.'),
    ('https://help.autodesk.com/cloudhelp/ENU/Fusion-Simulate/files/SIM-MODAL-FREQ-RESULTS-CONCEPT.htm', 'Autodesk: reading modal results', 'The colours show the shape, not a real distance. Read for version 1.')]

minus = lambda s: s.replace('-', '−')
pct = lambda a, b: minus(f'{100 * a / b - 100:+.1f}%')
span = lambda x, r, d=0: f'{x * r[0]:.{d}f} to {x * r[1]:.{d}f}'
change = lambda t: '0' if max(abs(100 * v - 100) for v in t) < 0.05 else minus(f'{100 * t[0] - 100:+.1f}% to {100 * t[1] - 100:+.1f}%')


def table(head, rows):
    body = ''.join('<tr>' + ''.join(f'<td data-l="{html.escape(h)}">{c}</td>' for h, c in zip(head, r)) + '</tr>' for r in rows)
    return f'<div class=scroll><table class=stack><thead><tr>{"".join(f"<th>{h}</th>" for h in head)}</tr></thead><tbody>{body}</tbody></table></div>'


def hand_note(d, n, i):
    return next(v for k, v in d['hand'].items() if k.startswith(HAND[n][i]))


def comparison(n, d):
    fine = d['fusion']['meshes'][-1]['notes_Hz']
    return table(['Mode', 'Shape', 'Hand', 'Stick model', 'Fusion', 'Hand gap', 'Stick gap'],
                 [[i + 7, SHAPE[n][i], f'{hand_note(d, n, i):.1f} Hz', f'{d["stick"][i]:.1f} Hz', f'<b>{fine[i]:.1f} Hz</b>',
                   pct(hand_note(d, n, i), fine[i]), pct(d['stick'][i], fine[i])] for i in range(6)])


def mesh(notes):
    rows = []
    for n, d in notes.items():
        c, x = d['fusion']['meshes']
        rows += [[n, f'{m["size_mm"]:g} mm', f'{m["nodes"]:,}', f'{m["elements"]:,}', *(f'{v:.1f}' for v in m['notes_Hz'][:6])] for m in (c, x)]
        rows.append([n, 'change', '', '', *(pct(b, a) for a, b in zip(c['notes_Hz'][:6], x['notes_Hz']))])
    return table(['Frame', 'Mesh', 'Nodes', 'Elements', 'Mode 7, Hz', '8', '9', '10', '11', '12'], rows)


def gallery(n, d):
    def one(m, words):
        img = base64.b64encode((HERE / f'modes/{n}_mode{m}.jpg').read_bytes()).decode()
        hz = d['fusion']['meshes'][-1]['notes_Hz'][m - 7]
        return (f'<figure><div class=crop><img alt="{n} mode {m}: {words}" src="data:image/jpeg;base64,{img}"></div>'
                f'<figcaption><b>Mode {m}, {hz:.1f} Hz</b>{words}</figcaption></figure>')
    return '<div class=gal>' + ''.join(one(m, w) for m, w in PICTURES[n].items()) + '</div>'


def chart(notes):
    lo, hi = 80, 240
    at = lambda x: f'{100 * (x - lo) / (hi - lo):.1f}%'
    out = ''
    for k, (n, d) in enumerate(notes.items(), 1):
        x, r, s = d['value'], d['range'], d['likely']
        w = lambda t: f'left:{at(x * t[0])};width:{100 * x * (t[1] - t[0]) / (hi - lo):.1f}%'
        out += (f'<div class="b f{k}"><em>{n}</em><div class=track><u style="{w(r)}"></u><u style="{w(s)}"></u><q style="left:{at(x)}"></q></div>'
                f'<span><b>{x:.1f} Hz</b> {span(x, r)}</span></div>')
    ticks = ''.join(f'<i style="left:{at(t)}">{t}</i>' for t in range(lo, hi + 1, 40))
    return out + f'<div class=ax>{ticks}</div>'


def build():
    r = result('C02', 'C01', final=True)
    N, x = r['notes'], r['ratio']
    a, b = N['C01'], N['C02']
    side = sqrt(a['f'].E_side / a['f'].E)
    A, B = (d['fusion']['meshes'][-1]['notes_Hz'] for d in (a, b))
    css = re.search(r'<style>(.*?)</style>', (HERE / 'v1/report_template.html').read_text(encoding='utf-8'), re.S)[1]
    logs = ''.join(f'<details><summary>{t}</summary><pre>{html.escape((HERE / "results" / p).read_text(encoding="utf-8"))}</pre></details>' for t, p in (
        ('Prediction saved before simulating', 'prediction_C02_C01.txt'), ('Final ranges', 'final_C02_C01.txt'), ('Every note read from Fusion', 'sim_readings.txt'),
        ('CAD check, C01', 'C01_cad_check.txt'), ('CAD check, C02', 'C02_cad_check.txt'), ('Hand calculation, C01', 'C01_hand.txt'),
        ('Hand calculation, C02', 'C02_hand.txt'), ('Both calculations on the version 1 frames', 'known_answer.txt')))
    labels = list(a['limits'])
    ranges = table(['What is unknown', 'C01', 'C02'], [[k, change(a['limits'][k]), change(b['limits'][k])] for k in labels]
                   + [['<b>All at their limits together</b>', f'<b>{change(a["range"])}</b>', f'<b>{change(b["range"])}</b>'],
                      ['More likely (root-sum-square)', change(a['likely']), change(b['likely'])]])
    verdict = lambda t: 'cancels' if max(abs(v - 1) for v in t) < 0.002 else 'stays, in part' if max(abs(v - 1) for v in t) < 0.03 else 'does not cancel'
    ratio = table(['What is unknown', 'Moves the ratio by', 'Verdict'], [[k, change(t), verdict(t)] for k, t in r['ratio_limits'].items()]
                  + [['<b>All together</b>', f'<b>{change(r["ratio_range"])}</b>', '']])
    page = f'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>CubeSat frame predictions</title>
<meta name="description" content="Predicted vibration notes of the CubeSat frames C01 and C02, by hand calculation and by simulation, with ranges, the ratio between the frames, pictures of the shapes, a mesh check and a list of what is not proven.">
<meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Barlow+Semi+Condensed:wght@600;700&family=Barlow:wght@400;500;600&display=swap">
<style>{css}
.ax{{position:relative;height:24px;margin:4px 164px 0 74px;font-size:14px;color:var(--soft)}}.ax i{{position:absolute;font-style:normal;transform:translateX(-50%)}}
.b{{grid-template-columns:62px minmax(0,1fr) 152px;height:40px}}nav{{flex-wrap:wrap;gap:0 22px}}
.gal{{grid-template-columns:repeat(auto-fit,minmax(240px,1fr))}}.crop{{aspect-ratio:1;overflow:hidden}}.crop img{{height:100%;width:auto;max-width:none}}
@media(max-width:460px){{.b{{grid-template-columns:40px minmax(0,1fr) 128px}}.ax{{margin:4px 136px 0 48px}}.gal{{grid-template-columns:1fr}}}}</style></head><body>
<header><h1>C02 should ring about {100 * (x - 1):.0f}% higher than C01</h1>
<p class=lead>Lowest note, frame hanging free, solid PETG, no logger or payload. The upright line is the simulation. The dark band is where a real print more likely lands, the pale band is every unknown at its limit at once.</p>
{chart(N)}
<div class=sure><div><b>{a['value']:.1f} Hz</b><p>C01, range {span(a['value'], a['range'])} Hz. {a['f'].cad_mass:.1f} g.</p></div>
<div><b>{b['value']:.1f} Hz</b><p>C02, range {span(b['value'], b['range'])} Hz. {b['f'].cad_mass:.1f} g.</p></div>
<div><b>{x:.2f} times</b><p>C02 over C01, range {span(x, r['ratio_range'], 2)}, more likely {span(x, r['ratio_likely'], 2)}.</p></div></div>
<p style="margin-top:22px">At the side figure of 1.70 GPa the notes are {a['value'] * side:.1f} and {b['value'] * side:.1f} Hz. The ratio does not change.</p></header>
<nav><a href="#compare">Comparison</a><a href="#shapes">Shapes</a><a href="#ratio">Ratio</a><a href="#ranges">Ranges</a><a href="#mesh">Mesh</a><a href="#gaps">Gaps</a><a href="#cad">CAD check</a><a href="#landing">Landing</a><a href="#unproven">Not proven</a><a href="#sources">Sources</a></nav>

<section id=compare><h2>Calculation against simulation</h2>
<p>Both calculations were saved and committed before Fusion was run on these frames. The stick model was the headline prediction: {min(a['stick']):.1f} and {min(b['stick']):.1f} Hz, ratio {r['ratio_stick']:.3f}. The hand model gave {min(a['hand'].values()):.1f} and {min(b['hand'].values()):.1f} Hz, ratio {r['ratio_hand']:.3f}. Each row compares the same shape. No material number or model was changed to make them agree.</p>
<h3>C01, four rails and two rings</h3>{comparison('C01', a)}<h3>C02, with an X brace on all four sides</h3>{comparison('C02', b)}
<p>Modes 1 to 6 are the frame floating freely, at 0 Hz, and are skipped. The hand model has one strap note, so it is set against all four.</p></section>

<section id=shapes class=dark><h2>The three lowest shapes of each frame</h2><h3>C01</h3>{gallery('C01', a)}<h3>C02</h3>{gallery('C02', b)}
<p>Movement is exaggerated. Red moves most, blue least.</p></section>

<section id=ratio><h2>The ratio, and what cancels in it</h2>
<p>The same plastic and the same printer make both frames, so an error that hits both equally drops out. That is why the ratio is known to about 6% while each note is only known to about 35% on the low side.</p>{ratio}
<p><b>The two lowest notes are different shapes.</b> C01’s is the saddle, C02’s is the diamond. The X braces stop the saddle and the lean, but not the diamond. They only add weight there: that shape drops from {A[4]:.1f} Hz in C01 to {B[0]:.1f} Hz in C02. In the tap test, check which shape is ringing before dividing two notes. The next note is only {100 * (A[1] / A[0] - 1):.0f}% higher in C01 and {100 * (B[1] / B[0] - 1):.0f}% higher in C02.</p></section>

<section id=ranges><h2>Where the ranges come from</h2>{ranges}
<p>The low and high multiply all the limits together. The root-sum-square treats them as independent. Reasons for each limit are in DECISIONS.md. The high limit for stiffness, 2.1 GPa, is my own assumption. Infill is not in the list because the frames are printed at 100%.</p></section>

<section id=mesh><h2>Mesh check</h2>
<p>Limit: the lowest note may move 2% when the mesh is halved. It moved {pct(1 + a['mesh_move'], 1)} and {pct(1 + b['mesh_move'], 1)}. Both pass.</p>{mesh(N)}
<p><b>The solver skipped a note twice.</b> These frames look the same from the front and the side, so sideways shapes come in equal pairs. With 12 modes, C01 at 1.5 mm and C02 at 3 mm each listed only one of a pair. I ran both again with 16 modes and the missing twins appeared. The lowest note was the same to 0.001 Hz.</p>
<p>Autodesk Fusion {a['fusion']['fusion']}, cloud solver {a['fusion']['solver'].split(',')[0]}, parabolic tetrahedra with curved edges, no supports. Solved {a['fusion']['solved']}. E 1.94 GPa, Poisson’s ratio 0.38, density 1270 kg/m³.</p></section>

<section id=gaps><h2>Why the numbers differ</h2>
<p>I tested these reasons in the stick model after seeing the Fusion results. The predictions were not changed.</p><dl>
<dt>Stick model, 1 to 2% high on most C01 shapes</dt><dd>It treats the plastic inside each corner as rigid. With corners only 10 times stiffer than a bar, the saddle, lean and diamond come out at 142.1, 148.9 and 214.2 Hz, within 0.5% of Fusion.</dd>
<dt>Stick model, 2 to 4% high on the X braces</dt><dd>The same cause explains 50 to 70% of it: with softer corners the four notes come out at 265.6, 281.5, 290.4 and 290.4 Hz. The rest is not traced.</dd>
<dt>Stick model, 0.1% off on C02’s lowest note</dt><dd>Partly luck. Softer corners would move it to 200.3 Hz, 1.4% low.</dd>
<dt>Hand model, 2 to 14% high</dt><dd>It gives every corner the same movement and lets nothing else move. Fusion shows the rails bowing in the diamond, which the hand model leaves out. Rail bowing accounts for about 3 points of the {pct(hand_note(a, 'C01', 4), A[4]).lstrip('+')} diamond gap, shear in the bars about 2 and soft corners about 1. The rest is not traced.</dd></dl></section>

<section id=cad><h2>CAD check: no mismatch found</h2>
<p>Both STEP files were measured against their JSON files: outside size, rails, rings, straps, rounded corners, holes, volume and mass. Everything matched within 0.005 mm. Nothing was changed. Two things to know:</p>
<ul><li>The CAD package lists a stiffness of 1.70 GPa. The newer instruction is 1.94, so 1.94 is used here.</li>
<li>Seen from above, the inside corners of each ring are square. The 3 mm radius is only where a bar meets a rail face above and below it, as the JSON describes.</li></ul></section>

<section id=landing><h2>Correction: neither stand-in frame passes the landing check</h2>
<p>The version 1 hand-in sheet said both stand-in frames pass. <b>That was wrong.</b> The version 1 report had it right. At the assumed 640 N:</p>
<ul><li>Landing on the rail ends, crushing stress: passes, about 2 MPa against 46 MPa.</li>
<li>Landing on the rail ends, folding sideways: fails. The safety factor is 1.5 to 1.6 with the feet held flat and 0.65 with them free. The target is 3.</li>
<li>Landing on a side: fails. 21.7 to 30.7 MPa against a strength of 19 MPa across the layers.</li></ul>
<p>The sheet also said landing was done by hand only. Fusion landing studies were run too. The 640 N is an assumption, and at a gentle 5 g landing (49 N) everything passes. Landing has not been worked out for C01 and C02.</p></section>

<section id=v1><h2>Version 1 is kept as it was</h2>
<p>The stand-in frames and their predictions, 128.6 and 128.3 Hz at 1.70 GPa, are unchanged in the v1 folder. The stiffness went from 1.70 to 1.94 GPa because the lowest shapes bend the ring bars, which are printed flat. 1.94 GPa is the maker’s measured value for that direction, 1.70 for upright parts such as the rails.</p></section>

<section id=unproven><h2>What is not proven</h2><ol>
<li>Any of these notes on a real part. No frame has been weighed or tapped.</li>
<li>The stiffness of the plastic in this print. 1.94 GPa comes from a slow pull test on another printer.</li>
<li>That one stiffness fits the whole frame. Rails and straps are probably softer. The stick model says this moves the ratio by 0.1%.</li>
<li>Frames with a logger, a payload, screws or panels. All were left out.</li>
<li>That a tap will bring out the lowest shape in each frame.</li>
<li>That Fusion is right about its own model. The mesh check shows the answer has settled, not that it is true.</li>
<li>Landing strength of C01 and C02.</li>
<li>The order of the work, to anyone but me, until it is pushed. The commit times come from this computer.</li></ol></section>

<section id=sources><h2>Sources</h2><ul class=src>{''.join(f'<li><span>source</span><div><a href="{html.escape(u)}">{t}</a> {w}</div></li>' for u, t, w in SOURCES)}</ul>
<p>The full version 1 list, with what was and was not opened, is in v1/report.html.</p><h3>Full printouts</h3>{logs}</section>
</body></html>
'''
    (HERE / 'report.html').write_text(page, encoding='utf-8')
    return page


if __name__ == '__main__':
    print(len(build()) // 1024, 'KB')
