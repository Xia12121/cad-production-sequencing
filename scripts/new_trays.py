"""Additional catchalls with molded dividers, coin wells and cable channels."""

from trays import _plane, _pocket, _rim, _shell, _well

NAMES = ['Beehive', 'Racetrack', 'Pinwheel', 'Pebble', 'Valet',
         'Cable caddy', 'Terraces', 'Kite', 'Compass']


def _beehive():
    # Interlocking hex cups define both the outer silhouette and the wells.
    centers = [(x, y) for x in (-74, 0, 74) for y in (-22, 22)]
    centers += [(x, y) for x in (-37, 37) for y in (-44, 0, 44)]
    slab = _plane()
    for x, y in centers:
        slab = slab.union(_plane(x, y).polygon(6, 54).extrude(22))
    slab = slab.edges('|Z').fillet(4).faces('<Z').edges().fillet(2)
    for x, y in centers:
        slab = slab.cut(_pocket(_plane(x, y).polygon(6, 44), corner=5))
    return _rim(slab), 0


def _racetrack():
    tray = _plane().slot2D(212, 124).extrude(23).faces('<Z').edges().fillet(2)
    # Two concentric channels with a continuous raised oval divider.
    tray = tray.cut(_pocket(_plane().slot2D(202, 114), sweep=7))
    island = _plane().slot2D(154, 66).extrude(20)
    island = _rim(island.cut(_pocket(_plane().slot2D(144, 56), sweep=8)))
    return _rim(tray).union(island), 0


def _pinwheel():
    tray = _shell(202, 134, 23, 14)
    pockets = [((-33, 42), (126, 40)), ((66, 14), (60, 96))]
    for s in (-1, 1):
        for (x, y), (w, h) in pockets:
            tray = tray.cut(_well(s*x, s*y, w, h, 10, 5))
    tray = tray.cut(_well(0, 0, 60, 32, 12, 7))
    return _rim(tray), 0


def _pebble():
    # A large bowl with two lobes for coins and keys.
    circles = [(-31, 0, 65), (48, 25, 43), (45, -32, 35)]
    body = _plane()
    for x, y, r in circles:
        body = body.union(_plane(x, y).circle(r).extrude(25))
    body = body.edges('|Z').fillet(7).faces('<Z').edges().fillet(3)
    for x, y, r in circles:
        body = body.cut(_pocket(_plane(x, y).circle(r - 14), sweep=12))
    return _rim(body), 0


def _valet():
    tray = _shell(210, 128, 25, 25)
    tray = tray.cut(_well(0, 0, 165, 117, 21, 9))
    for x in (-94, 94):
        tray = tray.cut(_plane(x).slot2D(66, 11, 90).extrude(26))
    return _rim(tray), 2


def _caddy():
    tray = _shell(198, 125, 24, 20)
    for x in (-64, 0, 64):
        tray = tray.cut(_well(x, 15, 58, 84, 13, 5))
        # Open the back of each pocket for a cable.
        tray = tray.cut(_plane(x, 57, 10).rect(14, 24).extrude(19))
    tray = tray.cut(_pocket(_plane(0, -45).slot2D(181, 23), sweep=8))
    return _rim(tray), 0


def _terraces():
    tray = _plane()
    for i, x in enumerate((-72, -24, 24, 72)):
        height = 14 + 5*i
        step = _plane(x).rect(53, 128).extrude(height).edges('|Z').fillet(11)
        step = _rim(step.cut(_well(x, 0, 40, 116, 9)))
        tray = tray.union(step.faces('<Z').edges().fillet(1.6))
    return tray, 0


def _kite():
    tray = _shell(206, 130, 21, 16)
    for s in (-1, 1):
        for v in (-1, 1):
            tri = [(s*x, v*y) for x, y in [(97, 59), (10, 59), (97, 7)]]
            tray = tray.cut(_pocket(_plane().polyline(tri).close(), corner=7))
    diamond = [(-97, 0), (0, -58), (97, 0), (0, 58)]
    return _rim(tray.cut(_pocket(_plane().polyline(diamond).close(), corner=8))), 0


def _compass():
    tray = _shell(198, 130, 22, 13)
    tray = tray.cut(_pocket(_plane().circle(44), sweep=10))
    profile = (_plane().moveTo(31, 60).lineTo(94, 60).lineTo(94, 3)
               .lineTo(49, 3).threePointArc((44, 22), (31, 38)).close())
    tool = _pocket(profile, corner=8, sweep=4)
    for side in (tool, tool.mirror('YZ')):
        tray = tray.cut(side).cut(side.mirror('XZ'))
    return _rim(tray), 0


def build(i):
    return (_beehive, _racetrack, _pinwheel, _pebble, _valet,
            _caddy, _terraces, _kite, _compass)[i]()
