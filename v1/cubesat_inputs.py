"""Reads inputs.json and refuses anything missing, misspelt or in the wrong unit.

Used by hand_calcs.py and by the Fusion script, so it needs nothing outside plain Python.
"""
import json
import os

# lowest and highest believable value, in the unit the name ends with. The frame limits also
# guarantee the rails and rings leave an opening between them.
LIMITS = {
    'E_GPa': (0.3, 10), 'nu': (0.2, 0.49), 'rho_kg_m3': (500, 3000),
    'yield_in_layer_MPa': (5, 300), 'strength_across_layers_MPa': (2, 300),
    'frame_width_mm': (50, 400), 'rail_length_mm': (50, 500), 'rail_side_mm': (2, 20),
    'ring_thickness_mm': (1, 10), 'ring_standoff_mm': (0, 14), 'ring_bar_width_mm': (2, 20),
    'brace_width_mm': (1, 20), 'brace_thickness_mm': (0.5, 10),
    'landing_speed_m_s': (0.5, 30), 'stopping_distance_mm': (1, 1000), 'payload_g': (10, 10000),
    'string_length_mm': (50, 5000),
}


def check(values):
    wrong = [f'{k} is missing' for k in LIMITS if k not in values]
    wrong += [f'{k} is not a known input' for k in values if k not in LIMITS]
    for k, (lo, hi) in LIMITS.items():
        if k in values:
            v = values[k]
            if type(v) not in (int, float):
                wrong.append(f'{k} must be a number, not {v!r}')
            elif not lo <= v <= hi:                      # also catches NaN
                wrong.append(f'{k} = {v} is outside {lo} to {hi}, check the unit')
    if wrong:
        raise ValueError('inputs.json: ' + '; '.join(wrong))
    return values


def load():
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'inputs.json'), encoding='utf-8') as f:
        return check(json.load(f))
