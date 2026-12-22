"""Blind geometry inference for upright multi-solid STEP bottle assemblies.

Only files passed as inputs are read. Identifiers are retained solely for traceability.
No BOM, product labels, colors, dimensions from templates, or known group count.
"""

import json
import math
import sys
from collections import Counter
from pathlib import Path

import cadquery as cq
import numpy as np
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepGProp import BRepGProp
from OCP.gp import gp_Trsf
from OCP.GProp import GProp_GProps

VERSION = "upright-step-v2"
MAX_SOLIDS = 2500
# Numerical comparison limits, not factory tolerances. All lengths are in mm.
DIM_EPS = 1e-4
FEATURE_REL = 2e-6
RESIDUAL = 1e-6


def bounds(s):
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(s.wrapped, box, False, False)
    return np.asarray(box.Get()).reshape(2, 3)


def mass(s):
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(s.wrapped, props, 1e-8, True, False)
    return props


def horizontal_circles(s):
    """Centres and radii of circular edges perpendicular to the bottle axis."""
    for edge in s.Edges():
        if edge.geomType() != "CIRCLE":
            continue
        circle = edge._geomAdaptor().Circle()
        if abs(circle.Axis().Direction().Z()) > 0.999999:
            pt = circle.Location()
            yield (pt.X(), pt.Y(), pt.Z(), circle.Radius(), edge.IsClosed())


def flatten(file):
    """Keep every assembly occurrence and placement, splitting multi-solid leaves."""
    try:
        assembly = cq.Assembly.load(str(file), importType="STEP")
    except ValueError as exc:
        # A valid Part 21 solid exported without an XCAF assembly has no
        # instance names. Preserve each top-level shape as an anonymous leaf.
        if "does not contain an assembly" not in str(exc):
            raise
        roots = cq.importers.importStep(str(file)).vals()
        assembly = ((shape, f"root_{i}", cq.Location(), None) for i, shape in enumerate(roots, 1))
    refs = Counter()
    for obj, path, loc, _ in assembly:
        shapes = obj.moved(loc).Solids()
        if not shapes:
            raise ValueError(f"Non-solid leaf in {file.name}: {path}")
        for s in shapes:
            ref = path.split("/")[-1]
            refs[ref] += 1
            if refs[ref] > 1:
                ref += "#" + str(refs[ref])
            if not s.isValid():
                raise ValueError(f"Invalid STEP solid in {file.name}: {ref}")
            yield ref, s


class Piece:
    def __init__(self, solid):
        self.solid = solid
        vol = mass(solid)
        self.volume = vol.Mass()
        if not math.isfinite(self.volume) or self.volume <= 0:
            raise ValueError("STEP solid has non-positive volume")
        center = vol.CentreOfMass()
        self.center = np.array([center.X(), center.Y(), center.Z()])
        inertia = vol.MatrixOfInertia()
        tensor = [[inertia.Value(i, j) for j in range(1, 4)] for i in range(1, 4)]
        self.moments = np.linalg.eigvalsh(tensor) / self.volume
        props = GProp_GProps()
        BRepGProp.SurfaceProperties_s(solid.wrapped, props, 1e-8)
        self.area = props.Mass()
        self.lo, self.hi = bounds(solid)
        self.h = self.hi[2] - self.lo[2]
        self.circles = list(horizontal_circles(solid))
        self.points = np.asarray([v.toTuple() for v in solid.Vertices()]).reshape(-1, 3) - self.center
        self.filter = np.r_[self.volume, self.area, self.moments]
        self.face_count = len(solid.Faces())
        # Centroid-relative radial envelope, sampled for freeform faces.
        # Only complete circles can contribute their full radius analytically.
        vertices, _ = solid.tessellate(0.1, 0.20)
        points = np.array([v.toTuple() for v in vertices]) - self.center
        self.radius = max(
            [np.linalg.norm(points[:, :2], axis=1).max(initial=0)]
            + [
                r + math.hypot(x - self.center[0], y - self.center[1])
                for x, y, z, r, closed in self.circles
                if closed
            ]
        )
        self.error = 0.0
        self.reason = ""
        self.role = "unknown"

    def pose_key(self):
        # Rigid-motion invariant order. No filenames, labels or input offsets.
        return tuple(round(v, 5) for v in [self.h, self.volume, self.area, *self.moments])

    def match(self, other, stats):
        """Match a proper rigid placement, never a reflection or a scale change."""
        if abs(self.h - other.h) > DIM_EPS or not np.allclose(
            self.filter, other.filter, rtol=FEATURE_REL, atol=1e-6
        ):
            return None
        stats["candidates"] += 1
        # The farthest radial vertex provides an angle witness. Symmetric
        # shapes have several witnesses; accept only after solid intersection.
        src, dst = self.points, other.points
        radial = np.linalg.norm(src[:, :2], axis=1)
        p = src[radial.argmax()] if len(src) else np.zeros(3)
        r = math.hypot(*p[:2])
        target_radial = np.linalg.norm(dst[:, :2], axis=1)
        possible = dst[(abs(target_radial - r) < DIM_EPS) & (abs(dst[:, 2] - p[2]) < DIM_EPS)]
        angles = [math.atan2(q[1], q[0]) - math.atan2(p[1], p[0]) for q in possible] if r > 1e-6 else []
        # Covers concentric smooth surfaces and reparameterized seams.
        angles.append(0.0)
        seen = set()
        for angle in angles:
            c, s = math.cos(angle), math.sin(angle)
            rot_key = round(c, 8), round(s, 8)
            if rot_key in seen:
                continue
            seen.add(rot_key)
            rotation = np.array(((c, -s, 0), (s, c, 0), (0, 0, 1)))
            shift = other.center - rotation @ self.center
            tr = gp_Trsf()
            tr.SetValues(*np.column_stack((rotation, shift)).ravel().tolist())
            placed = self.solid.moved(cq.Location(tr))
            # Filter obviously incompatible rotations before the costly Boolean.
            if np.max(abs(bounds(placed) - [other.lo, other.hi])) > DIM_EPS:
                continue
            stats["solid_intersections"] += 1
            try:
                common = placed.intersect(other.solid)
                if not common.Solids() or not common.isValid():
                    continue
                overlap = mass(common).Mass()
                # Combined unmatched volume relative to the larger solid.
                residual = (abs(self.volume - overlap) + abs(other.volume - overlap)) / max(
                    self.volume, other.volume
                )
                if residual <= RESIDUAL:
                    return float(residual)
            except Exception:
                # Never infer a positive match from matching dimensions alone.
                stats["boolean_errors"] += 1
        return None

    def features(self):
        return dict(
            height=round(self.h, 5),
            diameter=round(self.radius * 2, 5),
            volume=round(self.volume, 5),
            area=round(self.area, 5),
            inertia=np.round(self.moments, 6).tolist(),
            faces=self.face_count,
            radii=sorted(set(round(r, 4) for *_, r, closed in self.circles if closed)),
        )


def roles(parts):
    """Infer broad functional families for upright bottle assemblies.

    This inference is independent of the strict geometry groups. A role is a
    heuristic hypothesis, never a requirement or proof of interchangeability.
    """
    z0 = min(p.lo[2] for p in parts)
    z1 = max(p.hi[2] for p in parts)
    # A tall closed-bottom vessel contains material on the axis near the floor,
    # while an open grip sleeve has a through hole and can surround the vessel.
    for p in parts:
        p.axial_fill = any(
            p.solid.isInside((*p.center[:2], p.lo[2] + p.h * f), 1e-6)
            for f in (0.002, 0.008, 0.016, 0.03, 0.06, 0.5, 0.95, 0.99)
        )
    body = max(parts, key=lambda p: (p.axial_fill + 0.75) * p.h * p.radius)
    # Only label bottle-like assemblies with a closed base and open cavity.
    # Other geometries may still be compared, with their function unknown.
    if (
        len(parts) < 2
        or body.h < 0.32 * (z1 - z0)
        or body.h < 1.5 * body.radius
        or not body.circles
        or not body.axial_fill
        or body.solid.isInside((*body.center[:2], body.lo[2] + 0.5 * body.h), 1e-6)
        or body.solid.isInside((*body.center[:2], body.lo[2] + 0.99 * body.h), 1e-6)
    ):
        return
    body.role, body.reason = "body", "vessel"
    top = body.hi[2]
    d = 2 * body.radius
    # When there is an open collar on the shoulder, its top gives the seal
    # seat. This helps distinguish a real gasket from a thin decorative band.
    collars = [
        p
        for p in parts
        if p is not body
        and abs(p.lo[2] - top) < 0.04 * d
        and not p.axial_fill
        and p.h > 0.045 * d
        and p.radius > 0.28 * body.radius
    ]
    for p in parts:
        if p is body:
            continue
        if p.hi[2] < top - 0.025 * d or p.center[2] < top - 0.12 * body.h:
            p.role, p.reason = "accessory", "overlaps_body"
            continue
        if p in collars:
            p.role, p.reason = "neck", "at_shoulder"
        elif (
            not p.axial_fill
            and p.h / (2 * p.radius) < 0.09
            and p.radius > 0.32 * body.radius
            and p.hi[2] < z1 - 0.007 * d
            and (not collars or any(abs(p.lo[2] - neck.hi[2]) < 0.025 * d for neck in collars))
        ):
            p.role, p.reason = "gasket", "thin_ring"
        else:
            p.role, p.reason = "lid", "upper_closure"


def placement(p, items):
    """Assembly-relative evidence only. No product axis or functional classification required."""
    origin = np.min([part.lo for part in items], axis=0)
    levels = sorted({(round(z - p.lo[2], 4), round(r, 4)) for _, _, z, r, closed in p.circles if closed})
    return {
        "bbox_mm": np.round([p.lo - origin, p.hi - origin], 5).tolist(),
        "surface_counts": dict(Counter(face.geomType() for face in p.solid.Faces())),
        "horizontal_rings_z_r_mm": levels[:24],
        "rings_truncated": len(levels) > 24,
    }


def analyze(files, *, evidence_only=False):
    """Run on a snapshot with opaque filenames. Return serializable measurements."""
    parts = []
    stats = Counter(candidates=0, solid_intersections=0, boolean_errors=0)
    for index, file in enumerate(files):
        items = []
        for offset, (ref, shape) in enumerate(flatten(file)):
            if len(parts) + offset >= MAX_SOLIDS:
                raise ValueError(f"Limit of {MAX_SOLIDS} STEP solids exceeded")
            piece = Piece(shape)
            piece.ref = ref
            piece.id = f"P{index + 1:03d}-{offset + 1:02d}"
            piece.index = index
            items.append(piece)
        if not items:
            raise ValueError(f"No closed solids found in input {index + 1}")
        if evidence_only:
            for item in items:
                item.placement = placement(item, items)
        else:
            roles(items)
        parts.extend(items)

    clusters = []
    for piece in sorted(parts, key=Piece.pose_key):
        for cluster in clusters:
            err = piece.match(cluster[0], stats)
            if err is not None:
                piece.error = err
                cluster.append(piece)
                break
        else:
            clusters.append([piece])

    clusters.sort(key=lambda c: (-len({p.index for p in c}), -len(c), c[0].pose_key()))
    for n, cluster in enumerate(clusters, 1):
        for piece in cluster:
            piece.group = f"G{n:03d}"
            piece.representative = cluster[0].id

    records = [
        dict(
            id=p.id,
            index=p.index,
            source_reference=p.ref,
            group=p.group,
            representative=p.representative,
            **(p.placement if evidence_only else dict(role=p.role, reason=p.reason)),
            residual=p.error,
            **p.features(),
        )
        for p in parts
    ]
    return dict(
        version=VERSION,
        components=records,
        stats=stats,
        policy=dict(
            axis="+Z",
            dimensions_mm=DIM_EPS,
            relative_features=FEATURE_REL,
            max_unmatched_fraction=RESIDUAL,
        ),
    )


if __name__ == "__main__":
    # Native libraries sometimes write to stdout. The result uses a private file.
    try:
        files = sorted(Path("inputs").glob("*.step"))
        result = analyze(files, evidence_only="--evidence-only" in sys.argv)
        Path("measurement.json").write_text(json.dumps(result, allow_nan=False))
    except Exception as exc:
        Path("error.txt").write_text(f"{type(exc).__name__}: {str(exc)[:250]}")
        sys.exit(1)
