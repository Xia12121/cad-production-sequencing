"""Add 45 original STEP models to the 35-design demonstration.

Run with Python 3.12 and CadQuery 2.6.1. The original sample stays unchanged.
The generator verifies each added solid before and after its STEP round trip.
"""
from collections import Counter
from importlib import import_module
import json
import random
import shutil

from generate_parts import FAMILIES, ROOT, STEP, export


SAMPLE = ROOT / 'samples'
OUT = SAMPLE / 'eighty'


def main():
    base = json.loads((SAMPLE / 'batch.json').read_text())
    assert [p['id'] for p in base] == [f'P-{i:03}' for i in range(1, 36)]
    STEP.mkdir(parents=True, exist_ok=True)
    additions = []
    for prefix, family, module in FAMILIES:
        designs = import_module('new_' + module)
        assert len(set(designs.NAMES)) == len(designs.NAMES) == 9
        # Reuse illustrative process data from the original family. Geometry
        # comparisons in the movie ignore these fields and the family labels.
        plans = [p for p in base if p['family'] == family]
        assert len(plans) == 7
        for i, name in enumerate(designs.NAMES):
            part = export(f'{prefix}-{i+8:02}', family, name, *designs.build(i))
            plan = plans[i % len(plans)]
            for field in ('material', 'fixture', 'tools'):
                part[field] = plan[field]
            additions.append(part)

    random.Random(83).shuffle(additions)
    combined = base + additions
    assert Counter(p['family'] for p in combined) == {family: 16 for _, family, _ in FAMILIES}
    assert len({p['variant'] for p in combined}) == len(combined) == 80
    folder = OUT / 'step'
    folder.mkdir(parents=True, exist_ok=True)
    for i, part in enumerate(combined, 1):
        source = SAMPLE / 'step' if i <= len(base) else STEP
        original = source / (part['id'] + '.step')
        part['id'] = f'P-{i:03}'
        shutil.copyfile(original, folder / (part['id'] + '.step'))
    (OUT / 'batch.json').write_text(json.dumps(combined, indent=2) + '\n')
    print('Wrote 80 STEP files and batch.json to', OUT)


if __name__ == '__main__':
    main()
