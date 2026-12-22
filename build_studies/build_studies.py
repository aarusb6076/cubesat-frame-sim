"""Opens the supplied STEP file of one frame in Fusion and gives it the PETG numbers from material.json.

Run inside Fusion (Utilities > Scripts and Add-Ins). job.txt names the frame, e.g. C01. The shape is not
touched. The studies are then set up by hand in the Simulation workspace: Fusion 2706.1.17 has a
simulation API (adsk.sim), but it is a switched-off preview.
"""
import importlib
import os
import sys
import traceback

import adsk.core
import adsk.fusion

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
try:
    import frame_inputs                     # the same file and the same checks as the calculations
    importlib.reload(frame_inputs)          # Fusion keeps modules between runs
finally:
    sys.path.pop(0)
app = adsk.core.Application.get()


def log(text):
    with open(os.path.join(HERE, '..', 'results', 'fusion_setup_log.txt'), 'a', encoding='utf-8') as f:
        f.write(str(text) + '\n')


def petg(design, f):
    # any plastic will do as the template: every number that matters is overwritten below
    base = next(m for lib in app.materialLibraries for m in lib.materials if 'ABS' in m.name)
    mat = design.materials.addByCopy(base, f'PETG {f.E / 1e9:.2f} GPa')
    want = {'structural_Young_modulus': f.E, 'structural_Shear_modulus': f.E / (2 * (1 + f.NU)),
            'structural_Poisson_ratio': f.NU, 'structural_Density': f.RHO}
    missing = set(want) - {p.id for p in mat.materialProperties}
    if missing:
        raise ValueError(f'the template material has no {missing}: it would keep its ABS values')
    for prop in mat.materialProperties:
        if prop.id in want:
            units, before = prop.units, prop.value
            # KeyError on an unknown unit is deliberate: a silent factor of 1000 here ruins every result
            prop.value = want[prop.id] * {'Kilopascal': 1e-3, 'KilogramPerCubicMeter': 1, 'Unitless': 1}[units]
            log(f'material {prop.id}: {before} -> {prop.value} {units}')
    return mat


def run(context):
    try:
        with open(os.path.join(HERE, 'job.txt')) as j:
            f = frame_inputs.load(j.read().strip())
        log(f'\n=== {f.name}, {f.step.name} ===')
        doc = app.importManager.importToNewDocument(app.importManager.createSTEPImportOptions(str(f.step)))
        doc.activate()
        design = adsk.fusion.Design.cast(app.activeProduct)
        bodies = [b for c in design.allComponents for b in c.bRepBodies]
        if len(bodies) != 1 or not bodies[0].isSolid:
            raise ValueError(f'expected one solid, found {len(bodies)} bodies')
        bodies[0].material = petg(design, f)
        p = bodies[0].getPhysicalProperties(adsk.fusion.CalculationAccuracy.VeryHighCalculationAccuracy)
        log(f'volume {p.volume:.5f} cm3, density {p.density * 1e6:.1f} kg/m3, mass {p.mass * 1e3:.4f} g, faces {bodies[0].faces.count}')
        if abs(p.mass * 1e3 / f.cad_mass - 1) > 0.001:
            raise ValueError(f'mass is not the {f.cad_mass} g in the CAD data')
        log('done')
    except Exception:
        log(traceback.format_exc())
        raise
