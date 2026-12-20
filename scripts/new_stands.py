"""Nine phone cradles with a common 16 mm clear shelf, expressed in mm."""

from stands import _cradle, _face, _foot, _lean, _soft

NAMES = ['Louvers', 'Fan', 'Ladder', 'Gateway', 'Switchback',
         'Diamond', 'Clover', 'Sail', 'Crossed arms']


def _panel(vertices, radius, depth=8):
    return (_face().polyline(vertices).close().extrude(-depth)
            .edges('|Y').fillet(radius))


def _rest(panel, angle, lips, holes, corners=15, radius=1.5):
    back = _soft(panel, r=radius) if radius else panel
    for x, width in lips:
        back = back.union(_cradle(x, width))
    return _foot(88, 90, corners).union(_lean(back, angle)), holes


def _louvers():
    panel = _face(0, 51).rect(78, 102).extrude(-7).edges('|Y').fillet(10)
    for x in (-24, -8, 8, 24):
        panel = panel.cut(_face(x, 60).slot2D(67, 9, 75).extrude(-9))
    return _rest(panel, 21, [(-23, 23), (23, 23)], 4, corners=8, radius=1)


def _fan():
    fan = (_face().moveTo(-15, 0).lineTo(15, 0).lineTo(15, 29)
           .lineTo(46, 77).threePointArc((0, 106), (-46, 77)).lineTo(-15, 29)
           .close().extrude(-8).edges('|Y').fillet(5))
    for angle in (-34, -17, 0, 17, 34):
        slot = _face(0, 78).slot2D(32, 7, 90).extrude(-12)
        fan = fan.cut(slot.rotate((0, 0, 31), (0, 1, 31), angle))
    return _rest(fan, 16, [(0, 59)], 5, corners=34, radius=.95)


def _ladder():
    panel = _panel([(-43, 0), (43, 0), (28, 103), (-28, 103)], 7)
    for z, length in ((34, 58), (59, 50), (84, 42)):
        panel = panel.cut(_face(0, z).slot2D(length, 16).extrude(-12))
    return _rest(panel, 12, [(-27, 26), (27, 26)], 3, corners=19)


def _gateway():
    # Two posts are tied by a low bar and a sweeping roof.
    top = (_face().moveTo(-44, 95).threePointArc((0, 87), (44, 95))
           .lineTo(44, 107).threePointArc((0, 99), (-44, 107)).close().extrude(-9))
    beam = _face(0, 67).rect(78, 12).extrude(-9)
    panel = top.union(beam)
    for x in (-25, 25):
        panel = panel.union(_face(x, 48).rect(13, 96).extrude(-9))
    return _rest(panel, 18, [(-25, 20), (25, 20)], 1, corners=7)


def _switchback():
    panel = _panel([(-36, 0), (36, 0), (36, 19), (-12, 41), (36, 67),
                    (36, 102), (-36, 102), (-36, 84), (17, 84), (17, 78),
                    (-36, 51), (-36, 30), (0, 16), (-36, 16)], 2)
    return _rest(panel, 15, [(0, 67)], 0, corners=22)


def _diamond():
    panel = _panel([(-18, 0), (18, 0), (18, 17), (46, 57),
                    (0, 110), (-46, 57), (-18, 17)], 6)
    hole = _panel([(0, 29), (25, 57), (0, 89), (-25, 57)], 6, 12)
    return _rest(panel.cut(hole), 17, [(0, 56)], 1, corners=30, radius=2)


def _clover():
    panel = _soft(_face(0, 32).rect(20, 64).extrude(-8))
    for x, z in [(0, 84), (21, 52), (-21, 52)]:
        panel = panel.union(_soft(_face(x, z).circle(23).extrude(-8)))
    for x, z in [(0, 84), (21, 52), (-21, 52)]:
        panel = panel.cut(_face(x, z).circle(11).extrude(-9))
    return _rest(panel, 14, [(0, 51)], 3, corners=40, radius=0)


def _sail():
    panel = (_face().moveTo(-38, 0).lineTo(38, 0).lineTo(38, 25)
             .threePointArc((23, 76), (-28, 110))
             .threePointArc((-25, 69), (-38, 28)).close().extrude(-8)
             .edges('|Y').fillet(5))
    vent = (_face().moveTo(-16, 30).lineTo(23, 30)
            .threePointArc((13, 61), (-10, 84)).close().extrude(-11)
            .edges('|Y').fillet(4))
    return _rest(panel.cut(vent), 21, [(-23, 24), (23, 24)], 1, corners=26)


def _crossed():
    panel = _face(0, 54).slot2D(128, 19, 57).extrude(-8)
    panel = panel.union(panel.mirror('YZ'))
    return _rest(panel, 15, [(-23, 25), (23, 25)], 0, corners=14, radius=2)


def build(i):
    return (_louvers, _fan, _ladder, _gateway, _switchback, _diamond,
            _clover, _sail, _crossed)[i]()
