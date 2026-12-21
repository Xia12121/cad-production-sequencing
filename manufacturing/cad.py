"""Build, re-import and check the named, upright STEP bottle template.

All lengths are mm. A valid shape can still have mismatched nominal interfaces:
the agent decides whether to repair or review those separately. The checks here
cannot certify pressure, thread engagement, compliance or leak resistance.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import cadquery as cq
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps

from .bottle import assembly

_EPS = 1e-4  # STEP numerical tolerance only, independent of drawing tolerances
_LID_PARTS = {
    "straw": ("carry_loop", "pivot_0", "pivot_1", "spout"),
    "screw": ("knurl", "plug", "rim"),
    "flip": ("seat", "flap", "thumb_pad", "hinge", "pin", "latch", "release"),
}


def _parts(product: dict) -> set[str]:
    """Expected component inventory for the supported parametric template."""
    for field, choices in {
        "material": ("steel", "plastic"),
        "lid": _LID_PARTS,
        "finish": ("none", "matte", "powder", "graphic", "logo"),
        "accessory": ("none", "sleeve"),
    }.items():
        if product.get(field) not in choices:
            raise ValueError(f"Unsupported bottle {field}: {product.get(field)!r}")
    for field in ("diameter", "height", "neck", "gasket", "target"):
        value = product.get(field)
        if type(value) not in (float, int) or not math.isfinite(value) or value <= 0:
            raise ValueError(f"Invalid bottle dimension: {field}")
    lid = product["lid"]
    names = {
        "body_" + product["material"],
        "neck_interface",
        "gasket_seal",
        "lid_" + lid + "_cap",
        "lid_trim",
    }
    names.update("lid_" + part for part in _LID_PARTS[lid])
    if product["accessory"] == "sleeve":
        names.update(
            {"accessory_sleeve", "accessory_grip", "accessory_lower_band", "accessory_upper_band"}
        )
    if product["finish"] == "graphic":
        names.update({"finish_sun", "finish_sun_rim"})
        names.update(f"finish_wave_{i}" for i in range(1, 5))
        names.update(f"finish_rays_{i}" for i in range(1, 14))
    elif product["finish"] == "logo":
        names.update({"finish_sun", "finish_peaks"})
        names.update(f"finish_FIELD_{i}" for i in range(1, 6))
    return names


def _round(value: float) -> float:
    if not math.isfinite(value):
        raise ValueError("Non-finite STEP measurement")
    return round(value, 5) or 0.0  # canonicalize negative zero


def _component(name, solid, color) -> dict:
    properties = GProp_GProps()
    BRepGProp.VolumeProperties_s(solid.wrapped, properties)
    if not solid.isValid() or properties.Mass() <= 0:
        raise ValueError(f"Invalid or empty STEP solid: {name}")
    b = solid.BoundingBox()
    inertia = properties.MatrixOfInertia()
    data = {
        "bounds_mm": [_round(x) for x in (b.xmin, b.ymin, b.zmin, b.xmax, b.ymax, b.zmax)],
        "volume_mm3": _round(properties.Mass()),
        "area_mm2": _round(solid.Area()),
        "centroid_mm": [_round(x) for x in properties.CentreOfMass().Coord()],
    }
    # A position-sensitive regression signature for this template, not a general
    # proof of B-rep equality. Include internal features even at equal box size.
    signature = [
        data,
        len(solid.Faces()),
        len(solid.Edges()),
        [_round(inertia.Value(i, j)) for i in range(1, 4) for j in range(i, 4)],
        sorted(tuple(_round(x) for x in v.toTuple()) for v in solid.Vertices()),
    ]
    data.update(
        name=name,
        role=name.split("_", 1)[0],
        rgba=[_round(x) for x in color.toTuple()] if color else None,
        fingerprint=hashlib.sha256(json.dumps(signature, sort_keys=True).encode()).hexdigest(),
    )
    return data


def _radii(solid: cq.Solid, z: float, count: int) -> list[float]:
    radii = []
    for e in solid.Edges():
        if e.geomType() != "CIRCLE" or not e.IsClosed():
            continue
        p = e.arcCenter()
        if max(abs(p.x), abs(p.y), abs(p.z - z), e.BoundingBox().zlen) < _EPS:
            radii.append(e.radius())
    if len(radii) != count:
        raise ValueError(f"Expected {count} coaxial circle(s) at z={z:g} mm, found {len(radii)}")
    return sorted(radii)


def _check(actual: float, expected: float, label: str) -> None:
    if not math.isfinite(actual) or abs(actual - expected) > _EPS:
        raise ValueError(f"STEP {label}: measured {actual:g}, expected {expected:g} mm")


def _read(product, model, names):
    solids, components = {}, {}
    for obj, fullname, loc, color in model:
        name = fullname.rsplit("/", 1)[-1]
        if name not in names or name in solids:
            raise ValueError(f"Unexpected or duplicate STEP component: {name}")
        parts = obj.moved(loc).Solids()
        if len(parts) != 1:
            raise ValueError(f"Expected one solid for {name}")
        solids[name] = parts[0]
        components[name] = _component(name, parts[0], color)
    if missing := names - solids.keys():
        raise ValueError(f"Missing STEP components: {sorted(missing)}")

    body = "body_" + product["material"]
    lid = "lid_" + product["lid"] + "_cap"
    h = components[body]["bounds_mm"][5]
    _check(h, product["height"], "body height")
    for name, low, high in (
        (body, 0, h),
        ("neck_interface", h, h + 16),
        ("gasket_seal", h + 16, h + 18),
        (lid, h + 1, h + 24),
    ):
        bounds = components[name]["bounds_mm"]
        _check(bounds[2], low, f"{name} base")
        _check(bounds[5], high, f"{name} top")
    if "accessory_sleeve" in solids:
        top = components["accessory_sleeve"]["bounds_mm"][5]
        if top > h - 14 + _EPS:
            raise ValueError("Sleeve reaches the bottle shoulder")
        if any(c["role"] == "finish" and c["bounds_mm"][2] < top - _EPS for c in components.values()):
            raise ValueError("Printed artwork overlaps the sleeve")

    (barrel,) = _radii(solids[body], 6, 1)
    _check(2 * barrel, product["diameter"], "body diameter")
    ports = _radii(solids[body], h, 2)
    wall = 1.6 if product["material"] == "steel" else 2.0
    _check(ports[1] - ports[0], wall, "body wall at neck joint")
    for x, y in zip(ports, _radii(solids["neck_interface"], h, 2), strict=True):
        _check(x, y, "neck-to-body joint radius")
    # Measure the neck land below the chamfer. Measuring the bead crests
    # would overestimate the diameter by 1.3 mm.
    (neck,) = _radii(solids["neck_interface"], h + 15.5, 1)
    (land,) = _radii(solids["neck_interface"], h + 8, 1)
    _check(land, neck, "neck land radius")
    inside, lip = _radii(solids["neck_interface"], h + 16, 2)
    _check(neck - inside, wall, "neck wall")
    _check(neck - lip, 0.35, "neck chamfer")
    (crest,) = _radii(solids["neck_interface"], h + 8.38, 1)
    _check(crest, neck + 0.65, "neck bead radius")
    # The 0.6 mm fillet finishes 0.6 mm above the bottom of the seal.
    inner, outer = _radii(solids["gasket_seal"], h + 16.6, 2)
    _check(outer - inner, 3.9, "seal width")
    bore, rim = _radii(solids[lid], h + 1, 2)
    _check(rim - bore, 1.5, "lid rim width")
    (seat,) = _radii(solids[lid], h + 18, 1)
    _check(seat, bore, "lid seat radius")
    return {
        "valid": True,
        "solid_count": len(solids),
        "components": [components[k] for k in sorted(components)],
        "body_diameter_mm": _round(2 * barrel),
        "body_height_mm": h,
        "body_port_mm": _round(2 * ports[-1]),
        "neck_mm": _round(2 * neck),
        "gasket_mm": _round(2 * (outer - 0.55)),
        "lid_mm": _round(2 * (bore - 1)),
        "neck_to_lid_radial_gap_mm": _round(bore - crest),
        "gasket_to_lid_radial_gap_mm": _round(bore - outer),
    }


class _Readback(dict):
    """JSON values plus a local STEP reference, kept out of exported reports."""

    source: Path


def measure(product: dict, path: Path) -> dict:
    """Read a named bottle STEP. Neck, seal and lid readings come from geometry."""
    names = _parts(product)
    path = Path(path)
    if not path.is_file():
        raise ValueError(f"Missing STEP file: {path}")
    try:
        result = _Readback(_read(product, cq.Assembly.load(str(path), importType="STEP"), names))
        result.source = path.resolve()
        return result
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"Cannot measure {path.name}: {exc}") from exc


def build_and_measure(product: dict, path: Path) -> dict:
    """Publish the generated STEP at a new path only after a successful round trip."""
    path = Path(path)
    if path.exists() or path.is_symlink():
        raise FileExistsError(path)
    _parts(product)
    path.parent.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=path.parent) as work:
        trial = Path(work) / "assembly.step"
        try:
            assembly(str(product["id"]), product).export(str(trial))
        except Exception as exc:
            raise ValueError(f"Cannot build bottle {product.get('id')}: {exc}") from exc
        result = measure(product, trial)
        for key, param in [
            ("body_port", "target"),
            ("lid", "target"),
            ("neck", "neck"),
            ("gasket", "gasket"),
        ]:
            _check(result[key + "_mm"], product[param], key)
        os.link(trial, path)  # Atomic publication without replacing an existing source.
        result.source = path.resolve()
    return result


def _reload(rec, names, components):
    # Re-read only on a fingerprint mismatch. A saved dict or stale file must
    # never be able to vouch for geometry without the original STEP evidence.
    if not isinstance(rec, _Readback) or not rec.source.is_file():
        raise ValueError("STEP source unavailable for comparison")
    checked = {}
    for obj, fullname, loc, color in cq.Assembly.load(str(rec.source), importType="STEP"):
        name = fullname.rsplit("/", 1)[-1]
        if name not in names:
            continue
        solids = obj.moved(loc).Solids()
        if name in checked or len(solids) != 1 or _component(name, solids[0], color) != components[name]:
            raise ValueError(f"STEP no longer matches recorded component {name}")
        checked[name] = solids[0]
    if checked.keys() != names:
        raise ValueError("STEP comparison inventory changed")
    return checked


def _same_volume(a, b):
    # Cross-platform spline integration can differ by a few millionths of
    # a cubic mm. Require *both* Boolean cuts to succeed with no solid left.
    for left, right in ((a, b), (b, a)):
        cut = BRepAlgoAPI_Cut(left.wrapped, right.wrapped)
        if not cut.IsDone() or cut.Shape().IsNull():
            return False
        remainder = cq.Shape.cast(cut.Shape())
        if not remainder.isValid() or remainder.Solids():
            return False
    return True


def verify_change(before: dict, after: dict, allowed: set[str]) -> None:
    """Reject edits to unapproved geometry, component inventory and artwork."""
    if not allowed <= {"neck", "gasket"}:
        raise ValueError("Only neck and gasket edits are supported")

    def index(rec):
        inventory = {p["name"]: p for p in rec["components"]}
        if (
            not rec["valid"]
            or not inventory
            or len(inventory) != rec["solid_count"]
            or len(inventory) != len(rec["components"])
        ):
            raise ValueError("Invalid STEP component inventory")
        return inventory

    old, new = index(before), index(after)
    if old.keys() != new.keys():
        raise ValueError("STEP component inventory changed")
    for role in {"body_port", "body_diameter", "body_height", "lid", "neck", "gasket"} - allowed:
        if before[role + "_mm"] != after[role + "_mm"]:
            raise ValueError(f"Unexpected STEP change to {role}")
    # OCCT can enumerate otherwise identical artwork fragments in a different
    # order. Align the repeated pieces by physical location before a strict
    # check. Every fragment still has to pass the same colour and shape checks.
    match = {n: n for n in old}
    for prefix in ("finish_rays_", "finish_FIELD_"):
        names = [n for n in old if n.startswith(prefix)]

        def ordered(parts, names=names):
            return sorted(names, key=lambda key: tuple(parts[key]["centroid_mm"]))

        match.update(zip(ordered(old), ordered(new), strict=True))
    compare = set()
    for name, part in old.items():
        other = new[match[name]]
        if part["role"] != other["role"] or part["rgba"] != other["rgba"]:
            raise ValueError(f"Unexpected role or color change to {name}")
        if part["role"] not in allowed and part != (other | {"name": name}):
            compare.add(name)
    if not compare:
        return
    try:
        original = _reload(before, compare, old)
        revised = _reload(after, {match[n] for n in compare}, new)
        for name in sorted(compare):
            if not _same_volume(original[name], revised[match[name]]):
                raise ValueError(f"Unexpected STEP change to {name}")
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"STEP comparison failed for {sorted(compare)}: {exc}") from exc
