"""Builds report.html, one self-contained page, from the saved results.   python report.py"""
import base64
import contextlib
import html
import io

from PIL import Image

import hand_calcs as h
from ranges import MASS, SIM, combined, likely, mass_infill, spread

with contextlib.redirect_stdout(io.StringIO()):          # hand numbers come from the code, not from typing
    H1, H2, SADDLE, TURN = h.frame(False), h.frame(True), h.after(False)[1], h.after(True)[0]
R = {n: combined(n) for n in (1, 2)}
F = {n: {m: (f, f * R[n][0][i], f * R[n][1][i], i) for m, f, i in SIM[n]} for n in (1, 2)}
pct = lambda hand, sim: f'{100 * hand / sim - 100:+.1f}%'.replace('-', '−')
esc = html.escape


def span(n, m, hand=None):
    f, lo, hi, _ = F[n][m]
    k = (hand or f) / f
    return f'{lo * k:.0f} to {hi * k:.0f}'


def pic(n, m):
    im = Image.open(f'modes/frame{n}_mode{m}.png').convert('RGB').crop((45, 75, 650, 680) if n == 1 else (0, 0, 680, 680)).resize((520, 520))
    buf = io.BytesIO()
    im.save(buf, 'JPEG', quality=82)
    return 'data:image/jpeg;base64,' + base64.b64encode(buf.getvalue()).decode()


# ---- chart: shape, (frame 1 mode, hand), (frame 2 mode, hand) ----
LO, HI = 80, 290
at = lambda x: 100 * (x - LO) / (HI - LO)


def bar(n, m, hand=None):
    f, lo, hi, _ = F[n][m]
    dot = f'<s style="left:{at(hand):.1f}%"></s>' if hand else ''
    return (f'<div class="b f{n}"><em>Frame {n}</em><div class=track><u style="left:{at(lo):.1f}%;width:{at(hi) - at(lo):.1f}%"></u>'
            f'<q style="left:{at(f):.1f}%"></q>{dot}</div><span><b>{f:.1f}</b> {lo:.0f} to {hi:.0f}</span></div>')


gone = '<div class="b f2"><em>Frame 2</em><div class=track><p>over 590 Hz →</p></div><span>no single note</span></div>'
CHART = [('The frame leans along the braced sides', bar(1, 8, H1['C_y']) + gone),
         ('The frame leans along the open sides', bar(1, 9, H1['C_y']) + bar(2, 7, H2['C_y'])),
         ('Both rings squash into a diamond', bar(1, 11, H1['C_diamond']) + bar(2, 9, H2['C_diamond'])),
         ('Two rails slide up, two slide down', bar(1, 7)),
         ('One end twists against the other', bar(1, 10, H1['C_twist'])),
         ('The two braced panels turn opposite ways', bar(2, 8)),
         ('The X braces flex on their own (two notes)', bar(2, 10, H2['D']) + bar(2, 11, H2['D']))]
chart = ''.join(f'<div class=row><h3>{t}</h3><div>{b}</div></div>' for t, b in CHART)
axis = ''.join(f'<i style="left:{at(x)}%">{x}{" Hz" if x == 250 else ""}</i>' for x in (100, 150, 200, 250))

# ---- comparison table ----
def line(shape, model, hand, n, m):
    f = F[n][m][0]
    return [f'{m}', shape, model, f'{hand:.1f} Hz', span(n, m, hand), f'{f:.1f} Hz', span(n, m), pct(hand, f)]


def missed(shape, n, m):
    return [f'{m}', shape, 'none', 'not predicted', '', f'{F[n][m][0]:.1f} Hz', span(n, m), '']


def mass(n, hand):
    g, lo, hi = hand['mass'] * 1e3, R[n][0][6], R[n][1][6]
    return ['', 'Mass', 'volumes', f'{g:.2f} g', f'{g * lo:.0f} to {g * hi:.0f}', f'{MASS[n]:.2f} g',
            f'{MASS[n] * lo:.0f} to {MASS[n] * hi:.0f}', pct(g, MASS[n])]


T1 = [mass(1, H1), missed('Two rails slide up, two down (saddle)', 1, 7), line('Lean, one direction', 'C', H1['C_y'], 1, 8),
      line('Lean, the other direction', 'C', H1['C_y'], 1, 9), line('End against end twist', 'C', H1['C_twist'], 1, 10),
      line('Rings squash to a diamond', 'C', H1['C_diamond'], 1, 11),
      ['8, 9'] + line('Lean, if the rings were perfectly stiff', 'B', H1['B_y'], 1, 8)[1:],
      ['none', 'Whole frame bends like one beam', 'A', f"{H1['A']:,.0f} Hz", '', 'not seen in modes 7 to 11', '', '']]
T2 = [mass(2, H2), line('Lean along the open sides', 'C', H2['C_y'], 2, 7), missed('Braced panels turn opposite ways', 2, 8),
      line('Rings squash to a diamond', 'C', H2['C_diamond'], 2, 9), line('X braces flex, moving opposite ways', 'D', H2['D'], 2, 10),
      line('X braces flex, moving the same way', 'D', H2['D'], 2, 11),
      line('Rings pinch opposite ways (sixth mode)', 'C', H2['C_twist'], 2, 12),
      line('Lean, if the rings were perfectly stiff', 'B', H2['B_y'], 2, 7),
      ['none', 'Whole frame bends like one beam', 'A', f"{H2['A']:,.0f} Hz", '', 'not seen in modes 7 to 12', '', '']]
T3 = [['1'] + line('Two rails slide up, two down (saddle)', 'C', SADDLE, 1, 7), ['2'] + line('Braced panels turn opposite ways', 'C', TURN, 2, 8)]
T3 = [[r[0], r[1], r[2], r[4], r[6], r[8]] for r in T3]

# ---- ranges, lowest note of each frame ----
change = lambda lo, hi: f'{100 * lo - 100:+.1f}% to {100 * hi - 100:+.1f}%'.replace('-', '−').replace('+0.0%', '0')
WIDTH = [[k] + [change(min(p[0], q[0]), max(p[0], q[0])) for p, q in (a, b)]
         for (k, a), b in zip(spread(1).items(), spread(2).values())]
WIDTH += [['<b>All at their limits together (the low and high used here)</b>'] + [f'<b>{change(*(x[0] for x in R[n]))}</b>' for n in (1, 2)],
          ['Where the note more likely lands'] + [change(*(x[0] for x in likely(n))) for n in (1, 2)]]


def table(head, rows, cls='stack'):
    body = ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>' for r in rows)
    return f'<div class=scroll><table class="{cls}"><thead><tr>' + ''.join(f'<th>{h}</th>' for h in head) + f'</tr></thead><tbody>{body}</tbody></table></div>'


HEAD = ['Mode', 'Shape', 'Hand model', 'Hand', 'Hand, low to high', 'Simulation', 'Simulation, low to high', 'Gap']
CAP = {1: {7: 'Two opposite rails slide up while the other two slide down. The ring bars bend into an S.',
           8: 'The top ring slides one way, the bottom ring the other.', 9: 'The same lean, turned 90 degrees.',
           10: 'The top ring turns against the bottom ring. The middle of each rail stands still.',
           11: 'Both rings squash into a diamond the same way, and the rails bow outward.'},
       2: {7: 'The lean along the open sides. The braces add weight here and nothing else.',
           8: 'Each braced panel turns about the centre of its X, in opposite directions.',
           9: 'Both rings squash into a diamond the same way, as in Frame 1.',
           10: 'The X braces flex like drum skins, in opposite directions. The frame stays still.',
           11: 'The braces flex in the same direction and the frame pushes back a little.',
           12: 'A sixth mode, kept because a hand model describes it. The rings pinch opposite ways.'}}
gallery = lambda n: ''.join(f'<figure><img alt="Frame {n} mode {m}: {esc(CAP[n][m])}" src="{pic(n, m)}"><figcaption><b>Mode {m}, {F[n][m][0]:.1f} Hz</b>'
                            f'{CAP[n][m]}</figcaption></figure>' for m in CAP[n])

# ---- sources ----
SRC = [
 ('How real CubeSat teams do it', [
  ('o', 'ISTSat-1 modal tests, extended abstract', 'https://fenix.tecnico.ulisboa.pt/downloadFile/844820067128119/86651_ExtendedAbstract_LeonardSa.pdf', 'Hung-free tap test of a real CubeSat. Its simulation was mostly 10 to 21% too high.'),
  ('p', 'ISTSat-1 thesis', 'https://fenix.tecnico.ulisboa.pt/downloadFile/844820067128121/86651_Thesis_LeonardSa.pdf', 'Suspension set-up, and errors from 3.9% to 37.7% on single parts.'),
  ('p', 'KiboCUBE Academy lecture 11', 'https://www.unoosa.org/documents/pdf/psa/access2space4all/KiboCUBE/AcademySeason2/On-demand_Pre-recorded_Lectures/KiboCUBE_Academy_2021_OPL11.pdf', 'A first mode near 100 Hz as the usual target, with the satellite held in its launcher.'),
  ('o', 'CubeSat Design Specification, revision 14.1', 'https://www.nasa.gov/wp-content/uploads/2018/01/cubesatdesignspecificationrev14_12022-02-09.pdf', 'Rail width, edge radius and end pads.'),
  ('n', 'Modal study of a 1U CubeSat, UMP journal', 'https://journal.ump.edu.my/jmes/article/download/10678/3467/45873', 'Page not found. Only a search snippet seen. Not used.')]),
 ('Tap testing small parts', [
  ('o', 'Scislo, tapping parts and recording with a smartphone', 'https://pmc.ncbi.nlm.nih.gov/articles/PMC10302485/', 'A phone can pick out a tapped part’s notes.'),
  ('o', 'Impulse excitation technique', 'https://en.wikipedia.org/wiki/Impulse_excitation_technique', 'The method, and the ASTM E1876 standard behind it.'),
  ('p', 'Modal test of a printed ABS cantilever', 'https://pmc.ncbi.nlm.nih.gov/articles/PMC12196737/', 'Skimmed.'),
  ('n', 'Smart Thumper, stiffness from a phone recording', 'https://bioresources.cnr.ncsu.edu/wp-content/uploads/2021/07/BioRes_16_3_5838_Kumar_RLMD_Assesst_Appl_Smart_Thumper_Portable_Device_Stiffness_18683.pdf', 'Snippet only. Not used.')]),
 ('What printing does to the plastic', [
  ('o', 'Ultimaker PETG data sheet', 'https://um-support-files.ultimaker.com/materials/2.85mm/tds/PETG/Ultimaker-PETG-TDS-v1.00.pdf', 'Stiffness in three print directions, strength across layers, density.'),
  ('o', 'Overture PETG data sheet', 'https://cdn.shopify.com/s/files/1/0207/3624/5824/files/OVERTURE_PETG_TDS_EN.pdf', 'The low end of the stiffness range.'),
  ('o', 'Zhang 2025, printed square beams', 'https://pmc.ncbi.nlm.nih.gov/articles/PMC12680227/', 'Simulation against test up to about 15% apart before correction.'),
  ('o', 'PETG porosity study', 'https://pmc.ncbi.nlm.nih.gov/articles/PMC6680790/', 'Printed density 1030 to 1070 kg/m³ with 16 to 19% voids.'),
  ('o', 'Gyroid infill stiffness', 'https://www.mdpi.com/2076-3417/12/4/2180/htm', 'The formula for how stiff 40% gyroid is.'),
  ('p', 'PLA and PETG infill study', 'https://pmc.ncbi.nlm.nih.gov/articles/PMC9230522/', 'Skimmed.'),
  ('p', 'PETG strength paper, Springer', 'https://link.springer.com/article/10.1007/s00170-023-11003-1', 'Abstract only.'),
  ('n', 'Dynamic tests of PETG, KTU', 'https://mechanic.ktu.edu/p-5', 'Snippet only. Not used.'),
  ('n', 'Printed-part preprint', 'https://www.preprints.org/manuscript/202103.0042', 'Not opened. Not used.'),
  ('n', 'arXiv 2004.10764', 'https://arxiv.org/abs/2004.10764', 'Not opened. Not used.')]),
 ('How Fusion’s modal study works', [
  ('o', 'Set up a modal study', 'https://help.autodesk.com/cloudhelp/ENU/Fusion-Simulate/files/SIM-MFA.htm', 'Number of modes, running with no supports.'),
  ('o', 'Modal frequencies overview', 'https://help.autodesk.com/cloudhelp/ENU/Fusion-Simulate/files/SIM-MOD-FREQ-ANALYSIS.htm', 'What the study solves.'),
  ('o', 'Reading modal results', 'https://help.autodesk.com/cloudhelp/ENU/Fusion-Simulate/files/SIM-MODAL-FREQ-RESULTS-CONCEPT.htm', 'Why the colours show shape and not real size.'),
  ('n', 'Fusion personal licence comparison', 'https://www.autodesk.com/products/fusion-360/personal/compare', 'Blocked (403). The licence was checked inside Fusion instead.'),
  ('n', 'Forum: simulation through the API', 'https://forums.autodesk.com/t5/fusion-api-and-scripts-forum/can-the-api-used-for-simulation-features/td-p/11239021', 'Blocked (403). Tested directly: it is switched off.')]),
 ('Formulas and landing', [
  ('o', 'Beam vibration roots, Harvey Mudd College', 'https://pages.hmc.edu/spjut/RocketE80/PDFs/DynamBeamAnalyticalModes.pdf', 'Confirms 4.730 and 1.875.'),
  ('o', 'Irvine, bending frequencies of beams', 'https://blog.vibrationdata.com/wp-content/uploads/2026/03/beam_rev_W.pdf', 'Confirms the same two formulas.'),
  ('o', 'Colorado Space Grant guide', 'https://www.colorado.edu/center/spacegrant/media/342', 'Landing speeds of 4.5 to 15.6 m/s, and a figure of about 5 g.'),
  ('n', 'Evolt PETG sheet', 'https://evolt.pt/wp-content/uploads/2024/09/Filamento-Impressao-3D_PETG_REV01_22-1.pdf', 'Snippet only. Gave the high shrinkage figure for the cold check.'),
  ('n', 'Xometry PETG sheet', 'https://xometry.asia/wp-content/uploads/2021/03/PETG.pdf', 'Snippet only. Gave the low shrinkage figure for the cold check.')])]
WORD = {'o': 'opened', 'p': 'partly read', 'n': 'not opened'}
sources = ''.join(f'<h3>{g}</h3><ul class=src>' + ''.join(f'<li><span class={k}>{WORD[k]}</span><div><a href="{esc(u)}">{t}</a> {w}</div></li>' for k, t, u, w in s) + '</ul>' for g, s in SRC)
count = {k: sum(x[0] == k for _, s in SRC for x in s) for k in WORD}
logs = ''.join(f'<details><summary>{t}</summary><pre>{esc(open("results/" + f, encoding="utf-8").read())}</pre></details>' for t, f in (
    ('Beam, full hand working', 'hand_beam.txt'), ('Frame 1, full hand working', 'hand_frame1.txt'), ('Frame 2, full hand working', 'hand_frame2.txt'),
    ('Frame 1 saddle, worked out after the simulation', 'hand_after1.txt'), ('Frame 2 panel turn, worked out after the simulation', 'hand_after2.txt'),
    ('String swing, cold shrinkage and brace load share', 'hand_extras.txt'), ('Stick model', 'stick_model.txt'),
    ('Every number read off Fusion', 'sim_readings.txt'), ('Ranges, full breakdown', 'ranges.txt')))

page = open('report_template.html', encoding='utf-8').read()
for k, v in dict(chart=chart, axis=axis, t1=table(HEAD, T1), t2=table(HEAD, T2),
                 t3=table(['Frame', 'Mode', 'Shape', 'Hand, worked out afterwards', 'Simulation', 'Gap'], T3),
                 width=table(['What is unknown', 'Frame 1', 'Frame 2'], WIDTH), m1=f'{mass_infill(1):.0f}', m2=f'{mass_infill(2):.0f}',
                 **{f'r{n}': f'{F[n][7][1]:.0f} to {F[n][7][2]:.0f}' for n in (1, 2)},
                 **{f'w{n}': f'{MASS[n] * R[n][0][6]:.0f} to {MASS[n] * R[n][1][6]:.0f}' for n in (1, 2)}, g1=gallery(1), g2=gallery(2), sources=sources, logs=logs,
                 opened=count['o'], partly=count['p'], unopened=count['n']).items():
    page = page.replace('{{' + k + '}}', str(v))
assert '{{' not in page
open('report.html', 'w', encoding='utf-8').write(page)
print(len(page) // 1024, 'KB', count)
