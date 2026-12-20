"""Nine cabinet pulls. Mounting screws enter blind bores from the underside."""
import cadquery as cq

from pulls import bar, block, both, col

NAMES = ['Spindle', 'Oval loop', 'Bow tie', 'Port rail', 'Serpentine',
         'Ribbed grip', 'Wing tips', 'Drop handle', 'Keystone']


def _feet(rail, spacing=53, height=31):
    feet = both(spacing, lambda x: col(x, 7, height))
    roses = both(spacing, lambda x: col(x, 11, 4).edges('>Z').fillet(1.4))
    return rail.union(feet).union(roses)


def _spindle():
    # The hand grip and shoulders share a turned axis.
    shoulder = [(78, 0), (78, 4), (74, 8), (68, 8), (66, 6), (62, 6),
                (61, 10), (46, 10), (44, 6), (39, 6), (37, 9), (31, 9)]
    points = [(-x, r) for x, r in shoulder] + list(reversed(shoulder))
    rail = (cq.Workplane('XZ', origin=(0, 0, 32)).polyline(points).close()
            .revolve(360, (0, 0), (1, 0)))
    return _feet(rail), 53, 0


def _oval():
    rail = cq.Workplane('XY', origin=(0, 0, 24)).slot2D(149, 36).extrude(12)
    hole = cq.Workplane('XY', origin=(0, 0, 20)).slot2D(105, 17).extrude(20)
    rail = rail.cut(hole).edges('not |Z').fillet(2.8)
    return _feet(rail, 62), 62, 1


def _bow():
    rail = (cq.Workplane('XY', origin=(0, 0, 24)).moveTo(-68, -17)
            .threePointArc((0, -7), (68, -17)).lineTo(68, 17)
            .threePointArc((0, 7), (-68, 17)).close().extrude(15)
            .edges('|Z').fillet(6).edges('not |Z').fillet(3))
    legs = both(56, lambda x: block(x, 14, 20, 30, 4))
    return rail.union(legs), 56, 0


def _ports():
    rail = block(0, 144, 20, 20, 6, z=23).edges('not |Z').chamfer(2)
    for x in (-36, -18, 0, 18, 36):
        rail = rail.cut(cq.Workplane('XZ', origin=(x, 14, 33)).circle(6).extrude(28))
    return _feet(rail), 53, 5


def _serpentine():
    rail = (cq.Workplane('XY', origin=(0, 0, 26)).moveTo(-60, -8)
            .threePointArc((-30, 2), (0, -8)).threePointArc((30, -18), (60, -8))
            .lineTo(60, 8).threePointArc((30, -2), (0, 8))
            .threePointArc((-30, 18), (-60, 8))
            .close().extrude(14).edges('|Z').fillet(4).edges('not |Z').fillet(2))
    return _feet(rail, 55), 55, 0


def _ribbed():
    rail = bar(141, 7, 32)
    for x in range(-36, 37, 9):
        ring = (cq.Workplane('YZ', origin=(x-3, 0, 32)).circle(11)
                .extrude(6).edges('%CIRCLE').fillet(2.5))
        rail = rail.union(ring)
    legs = both(54, lambda x: block(x, 18, 22, 41, 5).edges('>Z').fillet(3))
    return legs.union(rail), 54, 0


def _wings():
    rail = (cq.Workplane('XZ', origin=(0, 10, 0))
            .polyline([(-77, 45), (-46, 32), (46, 32), (77, 45), (68, 28),
                       (44, 20), (-44, 20), (-68, 28)])
            .close().extrude(20).edges('|Y').fillet(3).edges('not |Y').fillet(1.8))
    return _feet(rail, 54), 54, 0


def _drop():
    # A curved swing handle in a fixed raised position.
    rail = (cq.Workplane('XZ', origin=(0, 6, 0)).moveTo(-62, 14)
            .threePointArc((0, 49), (62, 14)).lineTo(49, 14)
            .threePointArc((0, 37), (-49, 14)).close().extrude(12)
            .edges('not |Y').fillet(2.2))
    for x in (-55, 55):
        pivot = (cq.Workplane('XZ', origin=(x, 14, 16)).circle(11).extrude(28)
                 .edges('%CIRCLE').fillet(2))
        rail = rail.union(pivot)
    return _feet(rail, 55, 16), 55, 0


def _keystone():
    rail = (cq.Workplane('XY', origin=(0, 0, 22)).rect(115, 14)
            .workplane(offset=16).rect(152, 30).loft(ruled=True))
    recess = block(0, 122, 13, 10, 5, z=33)
    rail = rail.cut(recess).edges('>Z').chamfer(1.3)
    legs = both(49, lambda x: block(x, 15, 16, 26, 3))
    return rail.union(legs), 49, 0


def build(i):
    part, spacing, holes = (_spindle, _oval, _bow, _ports, _serpentine,
                            _ribbed, _wings, _drop, _keystone)[i]()
    return part.cut(both(spacing, lambda x: col(x, 2.2, 8, -1))), holes
