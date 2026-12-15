"""Builds one model in Fusion and gives it the PETG numbers from hand_calcs.py.

Run inside Fusion (Utilities > Scripts and Add-Ins). It builds whatever job.txt names: beam,
frame1 or frame2, in a new untitled document, and writes a STEP file next to this script.
The studies are set up by hand in the Simulation workspace: Fusion 2706.1.17 ships a simulation
API (adsk.sim), but it is a switched-off preview and returns nothing.

Axes: x and y across the frame, z up the rails, braces on the two y faces. API units: cm, kg.
"""
import importlib
import os
import sys
import traceback

import adsk.core
import adsk.fusion

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, '..', 'results', 'fusion_setup_log.txt')
sys.path.insert(0, os.path.dirname(HERE))
try:
    import cubesat_inputs                   # the same file and the same checks as hand_calcs.py
    importlib.reload(cubesat_inputs)        # Fusion keeps modules between runs
finally:
    sys.path.pop(0)
IN = cubesat_inputs.load()
E, NU, RHO = IN['E_GPa'] * 1e9, IN['nu'], IN['rho_kg_m3']       # Pa, -, kg/m3
W, H, B, T, S, BR_W, BR_T = (IN[k + '_mm'] / 10 for k in (      # cm
    'frame_width', 'rail_length', 'rail_side', 'ring_thickness', 'ring_standoff', 'brace_width', 'brace_thickness'))
if IN['ring_bar_width_mm'] != IN['rail_side_mm']:
    raise ValueError('this script only builds ring bars as wide as the rails')

app = adsk.core.Application.get()


def log(text):
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write(str(text) + '\n')


def box(x0, x1, y0, y1, z0, z1):
    P, V = adsk.core.Point3D.create, adsk.core.Vector3D.create
    return adsk.fusion.TemporaryBRepManager.get().createBox(adsk.core.OrientedBoundingBox3D.create(
        P((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), V(1, 0, 0), V(0, 1, 0), x1 - x0, y1 - y0, z1 - z0))


def diagonal(y0, y1, sign):
    """One brace: corner to corner of the clear opening, trimmed to that opening."""
    tmp = adsk.fusion.TemporaryBRepManager.get()
    V = adsk.core.Vector3D.create
    w, h = W - 2 * B, H - 2 * S - 2 * T
    along = V(w, 0, sign * h)
    along.normalize()
    bar = tmp.createBox(adsk.core.OrientedBoundingBox3D.create(
        adsk.core.Point3D.create(0, (y0 + y1) / 2, H / 2), along, V(0, 1, 0),
        (w * w + h * h)**0.5 + 2 * BR_W, y1 - y0, BR_W))
    opening = box(-w / 2, w / 2, y0, y1, H / 2 - h / 2, H / 2 + h / 2)
    tmp.booleanOperation(bar, opening, adsk.fusion.BooleanTypes.IntersectionBooleanType)
    return bar


def build_body(job, root):
    if job not in ('beam', 'frame1', 'frame2'):
        raise ValueError(f'job.txt says {job!r}: use beam, frame1 or frame2')
    if job == 'beam':
        return root.bRepBodies.add(box(0, 20, -0.425, 0.425, -0.2, 0.2))
    tmp = adsk.fusion.TemporaryBRepManager.get()
    half, ends = W / 2, ((S, S + T), (H - S - T, H - S))
    parts = [box(*sorted((sx * half, sx * (half - B))), *sorted((sy * half, sy * (half - B))), 0, H)
             for sx in (1, -1) for sy in (1, -1)]
    for z0, z1 in ends:
        for s in (1, -1):
            edge = sorted((s * half, s * (half - B)))
            parts += [box(-half + B, half - B, *edge, z0, z1), box(*edge, -half + B, half - B, z0, z1)]
    if job == 'frame2':
        for s in (1, -1):
            y = sorted((s * half, s * (half - BR_T)))
            parts += [diagonal(*y, 1), diagonal(*y, -1)]
    body = parts[0]
    for p in parts[1:]:
        tmp.booleanOperation(body, p, adsk.fusion.BooleanTypes.UnionBooleanType)
    solid = root.bRepBodies.add(body)
    corners = adsk.core.ObjectCollection.create()
    for e in solid.edges:
        a, b = e.startVertex.geometry, e.endVertex.geometry
        if abs(abs(a.x) - half) < 1e-6 and abs(abs(a.y) - half) < 1e-6 and abs(a.z - b.z) > 1:
            corners.add(e)
    f = root.features.filletFeatures.createInput()
    f.addConstantRadiusEdgeSet(corners, adsk.core.ValueInput.createByReal(0.1), False)
    root.features.filletFeatures.add(f)
    log(f'filleted {corners.count} outer corner edges')
    # Rails and ring bars are flush, so Fusion merges them into one face. Mark the rail strips off on
    # the two x faces, so the side-first load can go on the rails alone. Adds lines, not shape.
    for y in (half - B, B - half):
        plane = root.constructionPlanes.createInput()
        plane.setByPlane(adsk.core.Plane.create(adsk.core.Point3D.create(0, y, 0),
                                                adsk.core.Vector3D.create(0, 1, 0)))
        faces = adsk.core.ObjectCollection.create()
        for face in root.bRepBodies.item(0).faces:
            lo, hi = face.boundingBox.minPoint, face.boundingBox.maxPoint
            if hi.x - lo.x < 1e-6 and abs(abs(lo.x) - half) < 1e-6 and lo.y < y - 1e-6 < hi.y - 1e-6:
                faces.add(face)
        split = root.features.splitFaceFeatures
        split.add(split.createInput(faces, root.constructionPlanes.add(plane), True))
        log(f'split {faces.count} side faces at y = {y} cm')
    for plane in list(root.constructionPlanes):
        plane.deleteMe()
    return root.bRepBodies.item(0)


def petg(design):
    # any plastic will do as the template: every number that matters is overwritten below
    base = next(m for lib in app.materialLibraries for m in lib.materials if 'ABS' in m.name)
    mat = design.materials.addByCopy(base, 'PETG printed upright (stand-in)')
    want = {'structural_Young_modulus': E, 'structural_Shear_modulus': E / (2 * (1 + NU)),
            'structural_Poisson_ratio': NU, 'structural_Density': RHO,
            'structural_Minimum_yield_stress': IN['yield_in_layer_MPa'] * 1e6}
    log(f'template material: {base.name}')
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
        job = open(os.path.join(HERE, 'job.txt')).read().strip()
        log(f'\n=== {job} ===')
        app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
        design = adsk.fusion.Design.cast(app.activeProduct)
        design.designType = adsk.fusion.DesignTypes.DirectDesignType
        body = build_body(job, design.rootComponent)
        body.name = job
        body.material = petg(design)
        p = body.getPhysicalProperties(adsk.fusion.CalculationAccuracy.VeryHighCalculationAccuracy)
        log(f'volume {p.volume:.5f} cm3, density {p.density * 1e6:.1f} kg/m3, mass {p.mass * 1e3:.4f} g, '
            f'faces {body.faces.count}')
        out = design.exportManager.createSTEPExportOptions(os.path.join(HERE, job + '.step'))
        design.exportManager.execute(out)
        log('done')
    except Exception:
        log(traceback.format_exc())
        raise
