"""Seven desktop organizer variants. Origin at the centre of the base, units mm."""
import math

import cadquery as cq


NAMES = ["Bento", "Six Pockets", "Twin Orbit", "Pen Rails", "Chevron", "Media Dock", "Wave"]


def _plane(x=0, y=0, z=0):
    return cq.Workplane("XY", origin=(x, y, z))


def _shell(width, depth, height, radius):
    slab = _plane().rect(width, depth).extrude(height).edges("|Z").fillet(radius)
    return slab.faces("<Z").edges().fillet(2.6)


def _pocket(profile, corner=0, base=4, sweep=3):
    """A rounded cutter leaves a flat floor with a smooth transition into the wall."""
    tool = profile.extrude(38)
    if corner:
        tool = tool.edges("|Z").fillet(corner)
    return tool.faces("<Z").edges().fillet(sweep).translate((0, 0, base))


def _well(x, y, width, depth, radius, sweep=3):
    return _pocket(_plane(x, y).rect(width, depth), radius, sweep=sweep)


def _rim(solid):
    return solid.faces(">Z").edges().fillet(1.35)


def _bento():
    tray = _shell(200, 128, 24, 19)
    tray = tray.cut(_well(-36, 17, 118, 84, 14, sweep=5))
    tray = tray.cut(_well(61.5, 17, 67, 84, 14, sweep=5))
    tray = tray.cut(_pocket(_plane(0, -44.5).slot2D(190, 29), sweep=10))
    return _rim(tray)


def _six_pockets():
    tray = _shell(188, 126, 27, 15)
    for x in (-61, 0, 61):
        for y in (-30.25, 30.25):
            tray = tray.cut(_well(x, y, 56, 55.5, 10, sweep=6))
    return _rim(tray)


def _twin_orbit():
    # Two large coin dishes and a pair of small wells for rings or ear studs.
    tray = _plane().slot2D(214, 118).extrude(24).faces("<Z").edges().fillet(3)
    for x in (-53, 53):
        tray = tray.cut(_pocket(_plane(x).circle(49), sweep=15))
    for y in (-41, 41):
        tray = tray.cut(_pocket(_plane(0, y).circle(13), base=10, sweep=9))
    return _rim(tray)


def _pen_rails():
    # Overlap four sleeves to scallop the short ends along the pen cradles.
    rails = [(-43.5, 188), (-14.5, 208), (14.5, 208), (43.5, 188)]
    tray = _plane()
    for y, length in rails:
        tray = tray.union(_plane(0, y).slot2D(length, 34).extrude(20))
    tray = tray.edges("|Z").fillet(7).faces("<Z").edges().fillet(2.6)
    for y, length in rails:
        tray = tray.cut(_pocket(_plane(0, y).slot2D(length - 10, 24), sweep=10))
    return _rim(tray)


def _chevron():
    outline = [(-105, -30), (-70, -65), (70, -65), (105, -30),
               (105, 40), (80, 65), (-80, 65), (-105, 40)]
    tray = _plane().polyline(outline).close().extrude(23).edges("|Z").fillet(11)
    tray = tray.faces("<Z").edges().fillet(2.6)
    wells = [
        [(-100, -28), (-68, -60), (-25, -60), (-61, 60), (-78, 60), (-100, 38)],
        [(-19, -60), (19, -60), (55, 60), (-55, 60)],
        [(25, -60), (68, -60), (100, -28), (100, 38), (78, 60), (61, 60)],
    ]
    for corners in wells:
        tray = tray.cut(_pocket(_plane().polyline(corners).close(), corner=9, sweep=5))
    return _rim(tray)


def _media_dock():
    # The taller rear channel can support a phone on its long edge. The open
    # centre provides clearance for a finger without piercing the tray floor.
    tray = _shell(206, 136, 18, 19)
    tray = _rim(tray.cut(_well(0, -20, 196, 86, 14, sweep=6)))
    stand = _plane(0, 44, 17).rect(188, 34).extrude(13).edges("|Z").fillet(13)
    tray = tray.union(stand)
    slot = _plane(0, 44).slot2D(171, 16)
    tray = tray.cut(_pocket(slot, base=7, sweep=3))
    relief = _plane(0, 32, 12).rect(40, 24).extrude(24).edges("|Z").fillet(7)
    tray = tray.cut(relief)
    return _rim(tray)


def _wave():
    # Two tangent arcs make an S-shaped divider between complementary wells.
    tray = _shell(204, 132, 23, 24)
    radius = (74**2 + 22**2) / (2 * 22)
    mid = 22 - radius + math.sqrt(radius**2 - 37**2)
    profile = (_plane().moveTo(-97, -61).lineTo(97, -61).lineTo(97, 19)
               .lineTo(74, 19).threePointArc((37, mid - 3), (0, -3))
               .threePointArc((-37, -mid - 3), (-74, -25)).lineTo(-97, -25).close())
    pocket = _pocket(profile, corner=15, sweep=6)
    tray = tray.cut(pocket).cut(pocket.rotate((0, 0, 0), (0, 0, 1), 180))
    return _rim(tray)


def build(n):
    builders = (_bento, _six_pockets, _twin_orbit, _pen_rails, _chevron, _media_dock, _wave)
    return builders[n](), 0
