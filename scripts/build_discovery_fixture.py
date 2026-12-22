"""Synthetic stress fixture only. These are not independent user or LLM designs.

Run with CadQuery 2.6.1 and a new destination directory. No agent, role
classifier, external service, or expected-answer file is involved.
"""

import argparse
import random
from pathlib import Path
from tempfile import TemporaryDirectory

import cadquery as cq


def turned(points):
    """Revolve a radial/vertical section, retaining analytic STEP surfaces."""
    return cq.Workplane("XZ").polyline(points).close().revolve(360, (0, 0), (0, 1)).val()


def parts(diameter, variant, style):
    r = diameter / 2
    width = r + (8, 10, 11, 9, 12)[variant]
    h = (148, 162, 175, 189, 202)[variant] + r / 2
    if variant == 4:  # Some individually dimensioned shapes among recurring sizes.
        h += 0.4 * style
    rise = 7 + (variant % 3) * 2
    yield turned(
        [
            (0, 0),
            (width, 0),
            (width, h - rise),
            (r, h),
            (r - 2, h),
            (width - 2, h - rise),
            (width - 2, 2),
            (0, 2),
        ]
    )
    length = 12 + 2 * ((variant + style) % 3)
    yield turned([(r - 2, h), (r, h), (r, h + length), (r - 2, h + length)])
    z = h + length
    ring = [(r - 2, z), (r, z), (r, z + 2)]
    if (style + variant) % 4 == 0:
        # Equal envelope, different section.
        ring += [(r - 0.6, z + 2), (r - 0.6, z + 1.5), (r - 1.4, z + 1.5), (r - 1.4, z + 2)]
    yield turned(ring + [(r - 2, z + 2)])
    roof = z + 5 + style
    lip = r + 2.5 + style * 0.5
    yield turned(
        [
            (0, z + 2),
            (r + 0.3, z + 2),
            (r + 0.3, z - 6),
            (lip, z - 6),
            (lip, roof - 1),
            (lip - 1, roof),
            (0, roof),
        ]
    )
    if (style + variant) % 3 == 0:
        yield turned([(width, 30), (width + 2, 30), (width + 2, 62), (width, 62)])


def build(target, seed):
    rng = random.Random(seed)
    specs = [(d, v, s) for d in (48, 52, 58, 64) for v in range(5) for s in range(5)]
    rng.shuffle(specs)
    if target.exists():
        raise FileExistsError("Use a new directory")
    target.parent.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=target.parent) as root:
        folder = Path(root) / "inputs"
        folder.mkdir()
        count = 0
        for spec in specs:
            shapes = list(parts(*spec))
            rng.shuffle(shapes)
            count += len(shapes)
            shift = tuple(rng.randint(-90, 90) for _ in range(3))
            shape = cq.Compound.makeCompound(shapes).translate(shift)
            path = folder / f"x{rng.getrandbits(80):020x}.step"
            if path.exists() or not shape.isValid() or len(shape.Solids()) != len(shapes):
                raise ValueError("Invalid synthetic example")
            shape.exportStep(str(path))
        folder.rename(target)
    print(f"Synthetic test only: {len(specs)} STEP files, {count} solids in {target}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--seed", type=int, default=20261221)
    args = parser.parse_args()
    build(args.destination, args.seed)
