"""Parametric bottle solids from the project's five-bottle CadQuery study.

Lengths in millimeters. The common Z axis points up, front is -Y. Threads,
gaskets, hinge hardware and ink provide illustrative geometry only.
"""

from math import ceil, cos, sin, tau

import cadquery as cq


def spun(points):
    return cq.Workplane("XZ").polyline(points).close().revolve(360, (0, 0), (0, 1))


def disk(r, a, b, inner=None, rounding=0):
    w = cq.Workplane("XY", origin=(0, 0, a)).circle(r)
    if inner is not None:
        w = w.circle(inner)
    solid = w.extrude(b - a)
    if not rounding:
        return solid
    rims = solid.edges("%Circle")
    return rims.chamfer(rounding) if rounding < 0.45 else rims.fillet(rounding)


def block(size, pos, rad):
    return cq.Workplane("XY").box(*size).edges().fillet(rad).translate(pos)


def body(r, h, p, t):
    # A rolled base, a gently inset foot, two cubic shoulder curves, and the
    # returned inner surface. The body is referenced to the platform port p.
    return (
        cq.Workplane("XZ")
        .moveTo(0, 0.85)
        .lineTo(r - 10, 0.85)
        .lineTo(r - 8, 0)
        .lineTo(r - 6, 0)
        .threePointArc((r - 1.75736, 1.75736), (r, 6))
        .lineTo(r, h - 14)
        .bezier([(r, h - 4), (p, h - 4), (p, h)], includeCurrent=True)
        .lineTo(p - t, h)
        .bezier([(p - t, h - 5), (r - t, h - 5), (r - t, h - 14)], includeCurrent=True)
        .lineTo(r - t, 7)
        .threePointArc((r - t - 1.17, 4.17), (r - t - 4, 3))
        .lineTo(0, 3)
        .close()
        .revolve(360, (0, 0), (0, 1))
    )


def neck(q, p, t):
    # q is the actual neck radius. The three exterior beads show the cap
    # engagement zone. The mating lip remains flat against the gasket.
    profile = [(p, 0), (q, 3)]
    for z in (4, 8, 12):
        profile += [(q, z), (q + 0.65, z + 0.38), (q + 0.65, z + 1), (q, z + 1.45)]
    return spun(profile + [(q, 15.5), (q - 0.35, 16), (q - t, 16), (q - t, 3), (p - t, 0)])


def flutes(r, base, peak, n, a, b):
    # Extrude one continuous corrugated ring, avoiding many touching ribs.
    def xy(i, radius):
        angle = tau * i / n
        return radius * cos(angle), radius * sin(angle)

    ring = cq.Workplane("XY", origin=(0, 0, a)).moveTo(base, 0)
    for i in range(n):
        ring = ring.threePointArc(xy(i + 0.29, peak), xy(i + 0.58, base))
        ring = ring.threePointArc(xy(i + 0.79, base - 0.06), xy(i + 1, base))
    return ring.close().moveTo(0, 0).circle(r).extrude(b - a)


def closure(add, v):
    p = v["target"] / 2
    h = v["height"]
    kind = v["lid"]
    # Keep the original palettes while letting product IDs be arbitrary.
    color, trim, dark = {
        ("straw", "steel"): ("17494b", "46b9a6", "113335"),
        ("screw", "steel"): ("2c3139", "b9c2c9", "171a1e"),
        ("flip", "steel"): ("1f3452", "7eb5f5", "10253f"),
        ("flip", "plastic"): ("fa7142", "ffdc74", "af4221"),
        ("screw", "plastic"): ("275a48", "e5dbb6", "17392f"),
        ("straw", "plastic"): ("17494b", "46b9a6", "113335"),
    }[kind, v["material"]]

    def lid(name, part, paint):
        add("lid", name, part.translate((0, 0, h)), paint)

    # Internal seal seat and two stepped moulding lands.
    shell = (
        cq.Workplane("XZ")
        .moveTo(p + 1, 1)
        .lineTo(p + 2.5, 1)
        .lineTo(p + 3.5, 2)
        .lineTo(p + 3.5, 4)
        .lineTo(p + 3.1, 4)
        .lineTo(p + 3.1, 6.5)
        .lineTo(p + 3.5, 6.5)
        .lineTo(p + 3.5, 21)
        .threePointArc((p + 2.62, 23.12), (p + 0.5, 24))
        .lineTo(0, 24)
        .lineTo(0, 18)
        .lineTo(p + 1, 18)
        .close()
        .revolve(360, (0, 0), (0, 1))
    )
    if kind != "screw":
        shell = shell.cut(disk(4.5, 17, 25).translate((0, -5, 0)))
    if kind == "flip":

        def axle(radius, length):
            return (
                disk(radius, -length / 2, length / 2)
                .rotate((0, 0, 0), (0, 1, 0), 90)
                .translate((0, p + 4.7, 25))
            )

        barrel = axle(4, 22)
        shell = shell.cut(barrel)
    lid(kind + "_cap", shell, color)
    lid("trim", disk(p + 3.75, 4, 6.5, p + 3.1, 0.15), dark if kind == "flip" else trim)
    if kind == "screw":
        lid("knurl", flutes(p + 3.5, p + 3.66, p + 4.04, 72, 8, 20), color)
        lid("plug", disk(p - 1, 24, 25.7, rounding=0.7), color)
        lid("rim", disk(p + 0.25, 24, 25, p - 0.8, 0.3), dark)
    if kind == "straw":
        loop = (
            cq.Workplane("XZ")
            .moveTo(-23, 24)
            .lineTo(-23, 36)
            .threePointArc((-20.364, 42.364), (-14, 45))
            .lineTo(14, 45)
            .threePointArc((20.364, 42.364), (23, 36))
            .lineTo(23, 24)
            .lineTo(18, 24)
            .lineTo(18, 36)
            .threePointArc((16.8284, 38.8284), (14, 40))
            .lineTo(-14, 40)
            .threePointArc((-16.8284, 38.8284), (-18, 36))
            .lineTo(-18, 24)
            .close()
            .extrude(5)
            .edges()
            .fillet(1.5)
        )
        lid("carry_loop", loop.translate((0, 19, 0)), color)
        for i, x in enumerate([-9, 9]):
            lid("pivot_" + str(i), block((4.5, 19, 9), (x, -5, 28.5), 1.8), color)
        nozzle = (
            disk(6.5, -10, 26, 3.9, 1.1)
            .rotate((0, 0, 0), (1, 0, 0), 27)
            .translate((0, -5, 27))
            .cut(disk(p, 0, 24))
        )
        lid("spout", nozzle, trim)
    if kind == "flip":
        seat = disk(p + 1.5, 24, 26, rounding=0.8).cut(barrel)
        flap = disk(p + 2.5, 26, 33, rounding=3).cut(barrel)
        lid("seat", seat, dark)
        lid("flap", flap, color)
        lid("thumb_pad", block((20, 32, 2), (0, 3, 34), 0.85), color)
        pin = axle(1.4, 22.8).edges("%Circle").chamfer(0.3)
        lid("hinge", barrel.cut(pin), dark)
        lid("pin", pin, trim)
        latch = block((23, 6, 18), (0, -p - 4.5, 19), 1.65)
        lid("latch", latch.cut(shell).cut(seat).cut(flap), dark)
        lid("release", block((18, 3, 12), (0, -p - 9, 19), 1.35), trim)


def decoration(add, v):
    """Project planar artwork into a thin cylindrical skin parallel to the body."""
    if v["finish"] not in ("graphic", "logo"):
        return
    r = v["diameter"] / 2
    h = v["height"]
    film = disk(r + 0.16, 7, h - 16, r)

    def apply(name, mask, color):
        add("finish", name, film.intersect(mask), color)

    def circle(x, z, radius, inner=None):
        feature = cq.Workplane("XZ").center(x, z).circle(radius)
        if inner:
            feature = feature.circle(inner)
        return feature.extrude(r + 5)

    def artwork(points):
        return cq.Workplane("XZ").polyline(points).close().extrude(r + 5)

    if v["finish"] == "graphic":
        # Keep the lowest wave above the base on short bottles. Extend the
        # stencil beyond the cylinder on wide bottles to avoid split bands.
        z = max(56, h * 0.42)
        span = max(44, 4 * ceil((r + 4) / 4))

        # Continuous wave bands. Adjacent bands use the very same boundary.
        def wave(i, x):
            return z - 4 - 11 * i - 5 * sin(0.14 * x + 1.15 * i) - 2 * cos(0.07 * x + 0.65 * i)

        limits = []
        for i in range(4):
            points = [(x, wave(i, x)) for x in range(-span, span + 1, 4)]
            limits.append(
                cq.Workplane("XZ")
                .spline(points)
                .lineTo(span, 10)
                .lineTo(-span, 10)
                .close()
                .extrude(r + 5, both=True)
            )
        for i, color in enumerate(["ffefd1", "58c2b6", "1b8485", "11566b"]):
            band = limits[i].cut(limits[i + 1]) if i < 3 else limits[i]
            apply("wave_" + str(i + 1), band, color)
        apply("sun", circle(0, z + 7, 13.5).cut(limits[0]), "ff743d")
        apply("sun_rim", circle(0, z + 7, 16, 13.5).cut(limits[0]), "fff1ad")
        rays = [
            circle(20 * cos(tau * i / 24), z + 7 + 20 * sin(tau * i / 24), 1).val() for i in range(13)
        ]
        apply("rays", cq.Compound.makeCompound(rays), "fff6cb")
        return
    z = 0.56 * h

    def stencil(points):
        return artwork([(x, y + z) for x, y in points])

    mountain = stencil([(-17, -2), (-7, 12), (3, -2)]).cut(stencil([(-13, 0), (-7, 8), (-1, 0)]))
    crest = stencil([(-3, 6), (5, 18), (17, -2), (8, -2), (8, 0), (13, 0), (5, 14), (-2, 4)])
    apply("peaks", mountain.union(crest), "214c41")
    apply("sun", circle(-9, z + 16, 2.4), "e6783d")
    # Stroke outlines keep the exported wordmark independent of installed fonts.
    letters = [
        [
            (-12, -11),
            (-11, -11),
            (-11, -8.5),
            (-9, -8.5),
            (-9, -7.5),
            (-11, -7.5),
            (-11, -6),
            (-8.2, -6),
            (-8.2, -5),
            (-12, -5),
        ],
        [(-7, -11), (-6, -11), (-6, -5), (-7, -5)],
        [
            (-4.5, -11),
            (-0.7, -11),
            (-0.7, -10),
            (-3.5, -10),
            (-3.5, -8.5),
            (-1.5, -8.5),
            (-1.5, -7.5),
            (-3.5, -7.5),
            (-3.5, -6),
            (-0.7, -6),
            (-0.7, -5),
            (-4.5, -5),
        ],
        [(1, -11), (4.8, -11), (4.8, -10), (2, -10), (2, -5), (1, -5)],
        [(6, -11), (9, -11), (10.5, -9.5), (10.5, -6.5), (9, -5), (6, -5)],
    ]
    glyphs = [stencil(points) for points in letters]
    glyphs[-1] = glyphs[-1].cut(
        stencil([(7, -10), (8.5, -10), (9.5, -9), (9.5, -7), (8.5, -6), (7, -6)])
    )
    apply("FIELD", cq.Compound.makeCompound([g.val() for g in glyphs]), "214c41")


def assembly(key, v):
    result = cq.Assembly(name="Bottle_" + key)

    def add(part, name, item, color):
        tint = cq.Color(*(c / 255 for c in bytes.fromhex(color)))
        solids = item.solids().vals()
        if not solids:
            raise ValueError(f"Empty component: {key} {name}")
        for i, solid in enumerate(solids):
            suffix = f"_{i + 1}" if len(solids) > 1 else ""
            result.add(solid, name=f"{part}_{name}{suffix}", color=tint)

    h, r, p = v["height"], v["diameter"] / 2, v["target"] / 2
    steel = v["material"] == "steel"
    t = 1.6 if steel else 2
    metal = "d5dce0" if steel else "f1ecde"
    paint = {"matte": "383d46", "powder": "4f86c9", "graphic": "ffce56"}.get(v["finish"], metal)
    add("body", v["material"], body(r, h, p, t), paint)
    add("neck", "interface", neck(v["neck"] / 2, p, t).translate((0, 0, h)), metal if steel else paint)
    g = v["gasket"] / 2
    add("gasket", "seal", disk(g + 0.55, h + 16, h + 18, g - 3.35, 0.6), "34373f")
    closure(add, v)
    if v["accessory"] == "sleeve":
        add("accessory", "sleeve", disk(r + 2, 6, 96, r, 0.8), "309889")
        add("accessory", "grip", flutes(r + 2, r + 2.35, r + 2.95, 88, 10, 92), "369e91")
        add("accessory", "lower_band", disk(r + 2.7, 7, 10, r + 2, 0.29), "17494b")
        add("accessory", "upper_band", disk(r + 2.6, 92, 95, r + 2, 0.25), "309889")
    decoration(add, v)
    return result
