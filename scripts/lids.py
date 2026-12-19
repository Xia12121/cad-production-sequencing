"""Seven illustrative drinkware closures in mm, all on a common 90 mm socket.

Each design is a single solid. Hinges and slides show a fixed pose, without
working joints or assembly clearances. Z is up and the drinking edge faces -Y.
"""
from math import cos, pi, sin

import cadquery as cq


NAMES = ["Sip rim", "Flip top", "Angled straw", "Twist grip", "Carry loop", "Dome", "Slide lock"]


def turn(section):
    """Revolve a radius / height profile, including any hollow interior."""
    return (cq.Workplane("XZ").polyline(section).close()
            .revolve(360, (0, 0), (0, 1)))


def socket():
    # An open underside, 90 ID x 94 OD skirt, chamfered shoulder and 2.5 mm deck.
    return turn([
        (0, 9.5), (40.8, 9.5), (42, 8.3), (42, 4.2), (45, 4.2), (45, .5),
        (45.5, 0), (46.45, 0), (47, .55), (47, 4.9), (46.25, 5.65),
        (44.75, 5.65), (44, 6.4), (44, 11), (43, 12), (40.5, 12),
        (39.75, 11.25), (38.5, 11.25), (37.75, 12), (0, 12)
    ])


def pad(w, d, z, height, radius, x=0, y=0):
    return (cq.Workplane("XY", origin=(x, y, z))
            .rect(w, d).extrude(height).edges("|Z").fillet(radius))


def slot(length, width, y):
    return cq.Workplane("XY", origin=(0, y, 7)).slot2D(length, width).extrude(26)


def sip():
    # The mouth rises toward the front. The dished center remains low.
    crown = turn([
        (24, 10), (42.5, 10), (42.5, 12), (39.5, 25), (27, 25), (24, 12)
    ])
    slope = (cq.Workplane("YZ", origin=(-55, 0, 0))
             .polyline([(-50, 25), (50, 14), (50, 36), (-50, 36)])
             .close().extrude(110))
    crown = crown.cut(slope).faces(">Z").edges().fillet(1.5)
    part = socket().union(crown).cut(slot(20, 6, -33))
    vent = cq.Workplane("XY", origin=(0, 13, 12)).circle(5).extrude(2).edges(">Z").chamfer(.8)
    hole = cq.Workplane("XY", origin=(0, 13, 8)).circle(1.65).extrude(9)
    return part.union(vent).cut(hole), 2


def flip():
    spout = pad(33, 21, 12, 10, 9, y=-19).edges(">Z").fillet(2.3)
    part = socket().union(spout).cut(slot(21, 9, -19))
    # A wide, open paddle pivots from the rear trunnion. The oval underside
    # seal faces the viewer and corresponds to the sip opening.
    barrel = (cq.Workplane("YZ", origin=(-22, 8, 19))
              .circle(5).extrude(44).edges("%CIRCLE").chamfer(.7))
    for x in (-16, 16):
        foot = pad(8, 17, 12, 9.5, 2.8, x=x, y=8).edges(">Z").fillet(1)
        part = part.union(foot)
    paddle = pad(32, 42, 16, 6, 8, y=26).edges("not |Z").fillet(1.3)
    seal = pad(23, 12, 22, 3.4, 5.9, y=35).edges(">Z").fillet(1.25)
    paddle = paddle.union(seal).rotate((0, 8, 19), (1, 8, 19), 61)
    return part.union(barrel).union(paddle), 1


def straw():
    collar = turn([
        (0, 11), (19.5, 11), (19.5, 12.5), (18, 14), (15, 14),
        (15, 17), (13.5, 18.5), (0, 18.5)
    ])
    outer = turn([
        (0, 9), (6.4, 9), (6.4, 56), (7.1, 56.7), (7.1, 59), (6.4, 59.7), (0, 59.7)
    ])
    bore = cq.Workplane("XY").circle(4.55).extrude(65)

    def tilt(piece):
        return piece.rotate((0, 0, 15), (0, 1, 15), 27)
    part = socket().union(collar).union(tilt(outer)).cut(tilt(bore))
    return part, 1


def twist():
    drum = turn([
        (0, 11), (42.9, 11), (42.9, 13.5), (44.8, 15.4), (44.8, 26.5),
        (43.3, 28), (36, 28), (34.5, 26.5), (0, 26.5)
    ])
    # Large scallops remain legible even at thumbnail size.
    points = [(46 * cos(i * pi / 10), 46 * sin(i * pi / 10)) for i in range(20)]
    flutes = cq.Workplane("XY", origin=(0, 0, 13)).pushPoints(points).circle(4.4).extrude(17)
    cavity = cq.Workplane("XY").circle(37).extrude(23.5).edges(">Z").fillet(2)
    wing = pad(59, 13, 26, 10, 6.4).edges(">Z").fillet(2)
    return socket().union(drum.cut(flutes)).cut(cavity).union(wing), 0


def loop():
    # Extruded arch with a large open finger space and radiused edges.
    arch = (cq.Workplane("XZ", origin=(0, 6, 0))
            .moveTo(-31, 12).lineTo(-31, 22)
            .threePointArc((0, 53), (31, 22)).lineTo(31, 12)
            .lineTo(20.5, 12).lineTo(20.5, 22)
            .threePointArc((0, 42.5), (-20.5, 22))
            .lineTo(-20.5, 12).close().extrude(12)
            .edges("not |Y").fillet(2.1))
    part = socket()
    for x in (-25.75, 25.75):
        foot = pad(16, 23, 12, 5, 5, x=x).edges(">Z").fillet(1.6)
        part = part.union(foot)
    return part.union(arch), 1


def dome():
    # A hollow spherical cap with an annular straw socket at the apex.
    cap = (cq.Workplane("XZ")
           .moveTo(38, 10).threePointArc((33, 27.135), (11, 45.2))
           .lineTo(10.5, 47.8).lineTo(9.7, 48.6).lineTo(6.2, 48.6)
           .lineTo(5.5, 47.9).lineTo(5.5, 44.4)
           .threePointArc((30.5, 26.4), (35, 10))
           .close().revolve(360, (0, 0), (0, 1)))
    opening = cq.Workplane("XY").circle(35).extrude(14)
    return socket().cut(opening).union(cap), 1


def slider():
    panel = pad(44, 60, 12, 3.5, 10).edges(">Z").chamfer(1)
    part = socket().union(panel).cut(slot(23, 9, -19))
    for x in (-17, 17):
        guide = pad(6, 46, 15.5, 5.5, 2.75, x=x).edges(">Z").chamfer(.85)
        part = part.union(guide)
    gate = pad(26.5, 34, 15.5, 6, 5, y=8.5).edges(">Z").fillet(1.6)
    grip = pad(24, 9, 21.5, 6, 3, y=16).edges(">Z").fillet(1.6)
    for y in (-2, 3, 8):
        ridge = pad(19, 2.5, 21.5, 1.7, 1.15, y=y).edges(">Z").chamfer(.45)
        gate = gate.union(ridge)
    return part.union(gate).union(grip), 1


def build(n):
    return (sip, flip, straw, twist, loop, dome, slider)[n]()
