"""Additional closure concepts, all using the original 90 mm cup socket."""

import cadquery as cq

from lids import pad, slot, socket, turn

NAMES = ['Wedge sip', 'Tea press', 'Strainer', 'Folding bail', 'Sport valve',
         'Ice funnel', 'Selector', 'Bridge grip', 'Star dial']


def _disk(radius, z, height, x=0, y=0):
    return cq.Workplane('XY', origin=(x, y, z)).circle(radius).extrude(height)


def _spin(piece, angle):
    return piece.rotate((0, 0, 0), (0, 0, 1), angle)


def _wedge():
    # A raised drinking edge falls away to a low, broad deck.
    ramp = (cq.Workplane('YZ', origin=(-22, 0, 0))
            .polyline([(-30, 11), (-30, 32), (-15, 32), (25, 16), (25, 11)])
            .close().extrude(44).edges('|Z').fillet(6).edges('|X and >Z').fillet(2))
    part = socket().union(ramp).cut(slot(24, 7, -22))
    return part.cut(_disk(2, 8, 16, y=19)), 2


def _press():
    spindle = turn([(0, 11), (20, 11), (20, 15), (14, 18), (12, 24),
                    (6, 24), (6, 41), (13, 42), (17, 46), (17, 49),
                    (15, 51), (0, 51)])
    return socket().union(spindle).cut(slot(22, 7, -31)), 1


def _strainer():
    part = socket().union(_disk(34, 11, 6).edges('>Z').fillet(3))
    collar = turn([(31, 16), (34, 16), (36, 19), (36, 23), (33, 23), (31, 21)])
    part = part.union(collar)
    for i in range(10):
        hole = cq.Workplane('XY', origin=(0, 20, 6)).slot2D(16, 6, 90).extrude(14)
        part = part.cut(_spin(hole, 36*i))
    return part.cut(_disk(6, 8, 12)), 11


def _bail():
    axle = (cq.Workplane('YZ', origin=(-36, 0, 17)).circle(6).extrude(72)
            .edges('%CIRCLE').chamfer(1))
    frame = (cq.Workplane('XY', origin=(0, 0, -4))
             .polyline([(-31, -2), (-31, 43), (31, 43), (31, -2),
                        (23, -2), (23, 33), (-23, 33), (-23, -2)])
             .close().extrude(8).edges('|Z and >Y').fillet(8)
             .edges('not |Z').fillet(2).rotate((0, 0, 0), (1, 0, 0), 37)
             .translate((0, 0, 17)))
    return socket().union(axle).union(frame).cut(slot(20, 8, -25)), 2


def _valve():
    spout = turn([(0, 11), (20, 11), (20, 15), (14, 21), (12, 24),
                  (12, 29), (9, 30), (9, 39), (13, 39), (13, 45), (11, 47), (0, 47)])
    spout = spout.cut(_disk(5, 8, 44)).translate((0, -16, 0))
    part = socket().union(spout).cut(_disk(5, 7, 10, y=-16))
    tab = pad(36, 14, 11, 8, 6, y=21).edges('>Z').fillet(2)
    return part.union(tab).cut(slot(21, 6, 21)), 2


def _funnel():
    cone = turn([(10, 11), (16, 11), (16, 17), (36, 35), (39, 35),
                 (39, 39), (35, 39), (10, 17)])
    return socket().cut(_disk(10, 7, 12)).union(cone), 1


def _selector():
    hub = _disk(12, 11, 13).edges('>Z').fillet(2)
    arm = pad(54, 16, 14, 7, 7, x=-9).edges('>Z').fillet(2)
    part = socket().union(hub).union(_spin(arm, -25))
    for x, r in ((-27, 6), (27, 9)):
        collar = _disk(r+3, 11, 5, x).edges('>Z').fillet(1)
        part = part.union(collar).cut(_disk(r, 8, 10, x))
    return part, 2


def _bridge():
    part = socket()
    for x in (-24, 24):
        rail = pad(12, 36, 11, 20, 5, x).edges('>Z').fillet(3)
        part = part.union(rail)
    roof = pad(60, 36, 26, 9, 8).edges('>Z').fillet(3)
    for x in (-12, 0, 12):
        roof = roof.cut(cq.Workplane('XY', origin=(x, 0, 24)).slot2D(22, 6, 90).extrude(14))
    return part.union(roof).cut(slot(24, 7, -28)), 5


def _star():
    part = socket().union(_disk(13, 11, 22).edges('>Z').fillet(3))
    for i in range(3):
        fin = (cq.Workplane('XZ', origin=(0, 5, 0))
               .polyline([(0, 11), (36, 11), (36, 17), (20, 30), (0, 30)])
               .close().extrude(10).edges('not |Y').fillet(2))
        part = part.union(_spin(fin, 120*i))
    return part.cut(_disk(6, 8, 30)), 1


def build(i):
    return (_wedge, _press, _strainer, _bail, _valve, _funnel,
            _selector, _bridge, _star)[i]()
