"""Family-guided refinement for the upright, revolved synthetic100 template.

Use the recorded body and neck assignments, then measure the joint from CAD.
Only the outer radius where the shoulder meets the neck is editable. Lengths are mm.
"""

from collections import Counter, defaultdict
from dataclasses import dataclass

import cadquery as cq

from .step_geometry import RESIDUAL, Piece, flatten, mass


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def mm(x):
    return round(float(x), 5)


def rings(piece, origin):
    levels = defaultdict(list)
    x0, y0, z0 = origin
    for x, y, z, r, closed in piece.circles:
        require(closed and mm(x - x0) == mm(y - y0) == 0, "Expected coaxial analytic rings")
        levels[mm(z - z0)].append(mm(r))
    return {z: sorted(levels[z]) for z in sorted(levels)}


def body_shape(profile, origin):
    return (
        cq.Workplane("XZ")
        .polyline(profile)
        .close()
        .revolve(360, (0, 0), (0, 1))
        .val()
        .translate(origin)
    )


def same_place(a, b, label):
    """Boolean equality at assembly coordinates. Do not align displaced parts."""
    overlap = a.intersect(b)
    require(overlap.Solids() and overlap.isValid(), f"{label}: invalid intersection")
    x, y, common = [mass(shape).Mass() for shape in (a, b, overlap)]
    error = (abs(x - common) + abs(y - common)) / max(x, y)
    require(error <= RESIDUAL, f"{label}: shape or placement changed")


@dataclass
class Assembly:
    order: str
    part: str
    pieces: dict
    origin: tuple
    profile: list
    neck_od: float

    @classmethod
    def read(cls, path, rows):
        """Use recorded functional assignments only, preserving the STEP occurrence order."""
        pieces = {row["part"]: Piece(s) for row, (_, s) in zip(rows, flatten(path), strict=True)}
        by_role = {row["role"]: row["part"] for row in rows}
        require(len(pieces) == len(by_role) == len(rows), "Expected one part of each role")
        part = by_role["Body"]
        body, neck = pieces[part], pieces[by_role["Neck"]]
        origin = (mm(body.center[0]), mm(body.center[1]), mm(body.lo[2]))
        levels = rings(body, origin)
        require([len(v) for v in levels.values()] == [1, 1, 2, 2], "Unknown body section")
        base, floor, shoulder, top = levels
        inner, outer = levels[shoulder]
        bore, lip = levels[top]
        require(base == 0 and levels[base] == [outer] and levels[floor] == [inner], "Unknown barrel")
        profile = [
            [0, 0], [outer, 0], [outer, shoulder], [lip, top], [bore, top],
            [inner, shoulder], [inner, floor], [0, floor],
        ]
        neck_levels = rings(neck, origin)
        require(len(neck_levels) == 2 and min(neck_levels) == top, "Neck is not seated on body")
        seat = neck_levels[top]
        require(len(seat) == 2 and seat == neck_levels[max(neck_levels)], "Expected straight neck")
        require(bore == seat[0], "Bore mismatch: a shoulder OD edit would be insufficient")
        return cls(rows[0]["order"], part, pieces, origin, profile, mm(2 * seat[1]))

    @property
    def od(self):
        return mm(2 * self.profile[3][0])

    @property
    def land(self):
        return mm(self.profile[3][0] - self.profile[4][0])

    @property
    def platform(self):
        """Match the entire body section except the one editable radius."""
        return self.profile[:3] + self.profile[4:]

    def conforms(self, policy):
        return (
            mm(abs(self.od - self.neck_od)) <= policy["tolerance_mm"]
            and self.land >= policy["minimum_land_mm"]
        )

    def write_variant(self, path, od):
        """Revolve the edited body in its original frame. Copy every other solid."""
        body = self.pieces[self.part].solid
        same_place(body, body_shape(self.profile, self.origin), "Body is outside the supported template")
        profile = self.profile.copy()
        profile[3] = [mm(od / 2), self.profile[3][1]]
        require(profile[4][0] < profile[3][0] < profile[2][0], "Invalid body joint")
        revised = body_shape(profile, self.origin)
        shapes = [revised if pid == self.part else p.solid for pid, p in self.pieces.items()]
        require(not path.exists(), "Refusing to overwrite a STEP file")
        cq.Compound.makeCompound(shapes).exportStep(str(path))

    def verify(self, other, od):
        require(self.origin == other.origin and self.platform == other.platform, "Body platform changed")
        require(other.od == od and self.neck_od == other.neck_od, "Incorrect joint after reload")
        require(self.pieces.keys() == other.pieces.keys(), "Part inventory changed")
        same_place(other.pieces[self.part].solid, body_shape(other.profile, other.origin), self.part)
        for pid, p in self.pieces.items():
            if pid != self.part:
                same_place(p.solid, other.pieces[pid].solid, pid)


def references(a, population, policy):
    """Decide from pre-edit geometry alone. A repaired part cannot bootstrap the next decision."""
    if a.conforms(policy):
        return []
    require("body_joint_od" in policy["editable"], f"{a.order}: edit not authorized")
    require(a.order not in policy["locked_orders"], f"{a.order}: locked")
    peers = [
        b for b in population
        if b.order != a.order and b.platform == a.platform and b.conforms(policy)
    ]
    require(len(peers) >= policy["minimum_peers"], f"{a.order}: insufficient peer evidence")
    require({b.od for b in peers} == {a.neck_od}, f"{a.order}: no consensus with mating neck")
    return peers


def regroup(rows, assemblies, held_out):
    """Recompute membership by geometry. Borrow display IDs only from unchanged parts.

    The original shape and batch columns of the held-out bodies are never consulted.
    Each new shape gets a U label. Any new shared group would need engineering review.
    """
    families = defaultdict(list)
    stats = Counter()
    for row in rows:
        pid = row["part"]
        piece = assemblies[row["order"]].pieces[pid]
        groups = families[row["role"]]
        for representative, members in groups:
            if piece.match(representative, stats) is not None:
                members.append(row)
                break
        else:
            groups.append((piece, [row]))
    require(not stats["boolean_errors"], "Geometry check failed")
    labels, used = {}, set()
    for groups in families.values():
        for _, members in groups:
            names = {(m["shape"], m["batch"]) for m in members if m["part"] not in held_out}
            require(len(names) <= 1, "Inconsistent reference groups")
            if names:
                shape, batch = names.pop()
            else:
                shape, batch = "U" + members[0]["part"][1:].zfill(3), ""
            require(shape not in used, "A reference group split unexpectedly")
            used.add(shape)
            require(len(members) == 1 or batch, "Unrecognized shared group")
            for m in members:
                labels[m["part"]] = dict(shape=shape, batch=batch if len(members) > 1 else "")
    return [row | labels[row["part"]] for row in rows], dict(stats)
