"""Tabletop phone cradles. Local XZ is the face of the backrest, in mm."""
from math import cos, sin, pi

import cadquery as cq


NAMES = ["Orbit", "Fork", "Apex", "Ribbon", "Arch", "Honeycomb", "Butterfly"]


def _face(x=0, z=0):
    return cq.Workplane("XZ").center(x, z)


def _soft(part, axis="Y", r=1.35):
    return part.edges("not |" + axis).fillet(r)


def _foot(w, d, radius):
    slab = cq.Workplane("XY").rect(w, d).extrude(6).edges("|Z").fillet(radius)
    return _soft(slab, "Z")


def _cradle(x, width, height=16):
    """J-shaped lip with 16 mm of clear space for a phone and its case."""
    section = [(4, -5), (4, 0), (-16, 0), (-16, 10), (-21, 10), (-21, -5)]
    lip = (cq.Workplane("YZ", origin=(x - width / 2, 0, height))
           .polyline(section).close().extrude(width).edges("|X").fillet(2.1))
    return _soft(lip, "X")


def _lean(part, angle):
    return part.rotate((0, 0, 0), (1, 0, 0), -angle).translate((0, -12, 3.5))


def _orbit():
    # A circular head and a narrow, curved neck above a low oval pedestal.
    back = (_face().moveTo(-18, 0).lineTo(18, 0).lineTo(18, 22)
            .threePointArc((19.5, 28), (24, 32))
            .threePointArc((0, 104), (-24, 32))
            .threePointArc((-19.5, 28), (-18, 22)).close().extrude(-8))
    back = _soft(back.cut(_face(0, 64).circle(23).extrude(-10)))
    back = back.union(_cradle(0, 54))
    foot = _soft(cq.Workplane("XY").ellipse(43, 46).extrude(6), "Z", 2.5)
    return foot.union(_lean(back, 17)), 1


def _fork():
    # The charging cable can pass between the two independent rails.
    slab = (cq.Workplane("XY").moveTo(-40, -44).lineTo(-14, -44).lineTo(-14, 5)
            .threePointArc((0, 19), (14, 5)).lineTo(14, -44).lineTo(40, -44)
            .lineTo(40, 44).lineTo(-40, 44).close().extrude(6).edges("|Z").fillet(10))
    stand = _soft(slab, "Z")
    for x in (-26, 26):
        arm = (_face(x).moveTo(-9, 0).lineTo(9, 0).lineTo(9, 94)
               .threePointArc((0, 103), (-9, 94)).close().extrude(-10))
        stand = stand.union(_lean(_soft(arm, r=2.8).union(_cradle(x, 23, 13)), 21))
    return stand, 0


def _apex():
    back = (_face().polyline([(-41, 0), (41, 0), (7, 106), (-7, 106)])
            .close().extrude(-8).edges("|Y").fillet(7))
    core = (_face().polyline([(-21, 28), (0, 86), (21, 28)])
            .close().extrude(-10).edges("|Y").fillet(4))
    back = _soft(back.cut(core))
    for x in (-20, 20):
        back = back.union(_cradle(x, 25))
    stand = _foot(90, 86, 10).union(_lean(back, 15))
    for x in (-22, 22):
        brace = (cq.Workplane("YZ", origin=(x - 3, 0, 0))
                 .polyline([(-6, 4), (4, 34), (36, 4)]).close().extrude(6)
                 .edges("|X").fillet(2.5))
        stand = stand.union(_soft(brace, "X"))
    return stand, 1


def _ribbon():
    # Continuous folded section, including a raised shelf and a return lip.
    profile = [(-43, 0), (47, 0), (47, 10), (1, 36), (23, 100), (17, 102),
               (-6, 35), (-24, 41), (-21, 51), (-27, 53), (-32, 37),
               (-8, 29), (34, 6), (-43, 6)]
    folded = (cq.Workplane("YZ", origin=(-39, 0, 0)).polyline(profile).close()
              .extrude(78).edges("|X").fillet(2.6))
    return _soft(folded, "X", 1.7), 0


def _arch():
    bow = (_face().moveTo(-42, 0).lineTo(-42, 64)
           .threePointArc((0, 106), (42, 64)).lineTo(42, 0).lineTo(24, 0)
           .lineTo(24, 60).threePointArc((0, 84), (-24, 60))
           .lineTo(-24, 0).close().extrude(-8))
    back = _soft(bow, r=2.2)
    for x in (-29, 29):
        back = back.union(_cradle(x, 24, 19))
    slot = cq.Workplane("XY").center(0, 22).slot2D(40, 12).extrude(6)
    base = cq.Workplane("XY").rect(90, 94).extrude(6).edges("|Z").fillet(30)
    return _soft(base.cut(slot), "Z").union(_lean(back, 13)), 2


def _honeycomb():
    back = _face(0, 54).rect(82, 108).extrude(-6).edges("|Y").fillet(12)
    hexagon = [(9.4 * cos(i * pi / 3), 9.4 * sin(i * pi / 3)) for i in range(6)]
    centers = [(17 * col, z) for col in (-1.5, -.5, .5, 1.5)
               for z in ((32, 52, 72, 92) if col in (-1.5, .5) else (42, 62, 82))]
    for x, z in centers:
        cell = _face(x, z).polyline(hexagon).close().extrude(-8).edges("|Y").fillet(1.5)
        back = back.cut(cell)
    back = _soft(back, r=.65).union(_cradle(0, 70, 14))
    base = cq.Workplane("XY").rect(87, 88).extrude(6).edges("|Z").chamfer(12)
    return _soft(base, "Z").union(_lean(back, 18)), len(centers)


def _butterfly():
    # Four curved lobes around a narrow central spine.
    panel = (_face().moveTo(-17, 0).lineTo(17, 0).lineTo(17, 17)
             .threePointArc((38, 29), (25, 53))
             .threePointArc((44, 78), (43, 104))
             .threePointArc((19, 99), (0, 77))
             .threePointArc((-19, 99), (-43, 104))
             .threePointArc((-44, 78), (-25, 53))
             .threePointArc((-38, 29), (-17, 17)).close().extrude(-7)
             .edges("|Y").fillet(4))
    for side in (-1, 1):
        aperture = (_face().ellipse(9, 18).extrude(-10)
                    .rotate((0, 0, 0), (0, 1, 0), side * 33)
                    .translate((side * 26, 0, 79)))
        panel = panel.cut(aperture)
        panel = panel.cut(_face(side * 21, 37).circle(9).extrude(-9))
    back = _soft(panel).union(_cradle(0, 50, 13))
    return _foot(84, 92, 36).union(_lean(back, 14)), 4


def build(n):
    """Return a fused Z-up solid and the count of through holes, zero based."""
    return (_orbit, _fork, _apex, _ribbon, _arch, _honeycomb, _butterfly)[n]()
