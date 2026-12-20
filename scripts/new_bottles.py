"""Nine additional bottle silhouettes. All caps show a fixed pose in mm."""
import cadquery as cq

from bottles import cap, cylinder, rounded, turn

NAMES = ['Loop canteen', 'Glass stopper', 'Travel brewer', 'Fluted flask',
         'Dropper', 'Slant shoulder', 'Twin chamber', 'Insulated carafe', 'Trigger spray']


def _frame(x, z, w, h, r, depth):
    return (cq.Workplane('XZ', origin=(x, depth/2, z)).rect(w, h)
            .extrude(depth).edges('|Y').fillet(r))


def _canteen():
    body = rounded(94, 51, 0, 135, 21).edges('>Z').fillet(20).edges('<Z').fillet(8)
    lid = cap(0, 136, 24, 15)
    handle = _frame(0, 163, 48, 41, 14, 12).cut(_frame(0, 164, 32, 23, 8, 16))
    handle = handle.edges('not |Y').fillet(2)
    return body.union(lid).union(handle), 1


def _glass():
    # Two smooth curves create a bulb and a narrow waist below the stopper.
    body = (cq.Workplane('XZ').moveTo(0, 0).lineTo(29, 0)
            .spline([(36, 5), (43, 26), (44, 52), (37, 77), (20, 114),
                     (16, 130), (16, 144)], includeCurrent=True)
            .lineTo(0, 144).close().revolve())
    lip = cylinder(22, 135, 10).edges('%CIRCLE').fillet(3)
    knob = cq.Workplane('XY', origin=(0, 0, 162)).sphere(17)
    return body.union(lip).union(cylinder(10, 142, 16)).union(knob), 0


def _brewer():
    body = turn([(28, 0), (32, 5), (37, 120), (37, 132), (32, 136), (31, 141)])
    handle = _frame(45, 83, 42, 91, 18, 17).cut(_frame(45, 83, 24, 69, 11, 22))
    handle = handle.edges('not |Y').fillet(3)
    sip = rounded(31, 18, 154, 11, 8, -19).edges('>Z').fillet(3)
    return body.union(handle).union(cap(0, 140, 38, 17)).union(sip), 1


def _fluted():
    body = cylinder(39, 0, 143).edges('>Z').fillet(13).edges('<Z').fillet(6)
    # The lobed sleeve terminates in a rounded scallop at each end.
    tool = cylinder(9, 13, 109, 44).edges('%CIRCLE').fillet(8)
    for i in range(12):
        body = body.cut(tool.rotate((0, 0, 0), (0, 0, 1), 30*i))
    return body.union(cylinder(28, 140, 7)).union(cap(0, 146, 32, 19)), 0


def _dropper():
    body = rounded(70, 67, 0, 113, 10).edges('>Z').fillet(12).edges('<Z').fillet(4)
    neck = cylinder(17, 110, 15)
    bulb = cylinder(10, 138, 36).edges('>Z').fillet(9.8)
    return body.union(neck).union(cap(0, 123, 23, 21)).union(bulb), 0


def _slant():
    body = rounded(88, 62, 0, 170, 15).edges('<Z').fillet(6)
    bevel = (cq.Workplane('XZ', origin=(0, 45, 0))
             .polyline([(-60, 172), (60, 84), (60, 190), (-60, 190)]).close().extrude(90))
    body = body.cut(bevel).faces('>Z').edges().fillet(5)
    return body.union(cylinder(15, 124, 38, -21)).union(cap(-21, 160, 19, 17)), 0


def _twin():
    body = rounded(88, 55, 0, 54, 14).edges('<Z').fillet(6)
    for x in (-22, 22):
        lobe = rounded(45, 55, 23, 119, 19, x).edges('>Z').fillet(13)
        body = body.union(lobe).union(cylinder(15, 138, 11, x)).union(cap(x, 147, 18, 17))
    return body, 0


def _carafe():
    body = turn([(33, 0), (36, 3), (36, 14), (33, 17), (33, 117),
                 (36, 121), (35, 127), (26, 141), (26, 152)])
    cup = turn([(19, 0), (19, 145), (31, 145), (38, 191), (37, 195), (29, 195), (27, 192)])
    sleeve = cylinder(36, 25, 78).edges('%CIRCLE').fillet(2.5)
    return body.union(cup).union(sleeve), 0


def _trigger():
    body = turn([(32, 0), (36, 5), (36, 76), (33, 88), (17, 112), (15, 138)])
    head = (cq.Workplane('XZ', origin=(0, 14, 0)).polyline([
        (-46, 174), (-46, 161), (-17, 160), (-10, 147), (10, 147),
        (15, 160), (41, 163), (14, 177)]).close().extrude(28)
        .edges('|Y').fillet(3).edges('not |Y').fillet(3))
    nozzle = cq.Workplane('YZ', origin=(-54, 0, 167)).polygon(8, 22).extrude(12)
    lever = (cq.Workplane('XZ', origin=(0, 6, 0)).polyline([
        (-21, 163), (-29, 163), (-32, 140), (-44, 124), (-38, 124),
        (-24, 138)]).close().extrude(12).edges('not |Y').fillet(1.5))
    return body.union(cap(0, 135, 20, 16)).union(head).union(nozzle).union(lever), 0


def build(i):
    return (_canteen, _glass, _brewer, _fluted, _dropper, _slant, _twin, _carafe, _trigger)[i]()
