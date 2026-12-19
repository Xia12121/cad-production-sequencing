"""Build 35 synthetic product designs, one watertight solid per STEP file.

The five design modules are grouped for CAD authoring. build.py shuffles them
and replaces their working names with anonymous job IDs before sequencing.
"""
from pathlib import Path
from importlib import import_module
import json
import math

import cadquery as cq

ROOT = Path(__file__).resolve().parents[1]
STEP = ROOT / 'build' / 'raw_step'
GEOMETRY = ROOT / 'build' / 'geometry'
FAMILIES = [
    ('LD', 'Cup lid', 'lids'),
    ('BT', 'Bottle', 'bottles'),
    ('TR', 'Desk tray', 'trays'),
    ('ST', 'Phone stand', 'stands'),
    ('PL', 'Drawer pull', 'pulls'),
]


def export(key, family, variant, model, holes):
    solids = model.solids().vals()
    if len(solids) != 1 or not solids[0].isValid():
        raise ValueError(f'{key} did not produce one valid solid')
    solid = solids[0]
    path = STEP / (key + '.step')
    solid.exportStep(str(path))
    check = cq.importers.importStep(str(path)).solids().vals()
    if len(check) != 1 or not check[0].isValid() or not math.isclose(
            solid.Volume(), check[0].Volume(), rel_tol=1e-4):
        raise ValueError(f'{key} failed STEP round-trip verification')
    box = solid.BoundingBox()
    print(f'{key}  {family} / {variant}', flush=True)
    return dict(id=key, family=family, variant=variant, holes=holes,
                dimensions=[round(x,3) for x in (box.xlen, box.ylen, box.zlen)],
                area=round(solid.Area(),3), volume=round(solid.Volume(),3))


def main():
    STEP.mkdir(parents=True,exist_ok=True)
    GEOMETRY.mkdir(parents=True,exist_ok=True)
    parts = []
    for prefix,family,module in FAMILIES:
        designs = import_module(module)
        assert len(set(designs.NAMES)) == len(designs.NAMES) == 7
        for i,variant in enumerate(designs.NAMES):
            parts.append(export(f'{prefix}-{i+1:02}',family,variant,*designs.build(i)))
    (GEOMETRY/'parts.json').write_text(json.dumps(parts,indent=2)+'\n')


if __name__ == '__main__':
    main()
