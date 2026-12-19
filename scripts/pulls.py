"""Cabinet pulls with a common two-point mounting footprint."""
import cadquery as cq

NAMES = ['T-bar', 'Soft arch', 'Square bridge', 'Twin rail',
         'Scallop', 'Scoop', 'Folded rail']


def col(x,r,h,z=0):
    return cq.Workplane('XY',origin=(x,0,z)).circle(r).extrude(h)


def bar(length,r,z,y=0):
    return (cq.Workplane('YZ',origin=(-length/2,y,z)).circle(r)
            .extrude(length).edges('%CIRCLE').fillet(1))


def block(x,w,d,h,r=0,z=0):
    b=cq.Workplane('XY',origin=(x,0,z)).box(w,d,h,centered=(True,True,False))
    return b.edges('|Z').fillet(r) if r else b


def both(pair,make):
    return make(-pair).union(make(pair))


def build(n):
    if n==0:
        part=bar(157,8.8,32).union(both(55,lambda x:col(x,6.1,30)))
        part=part.union(both(55,lambda x:col(x,10.7,5).edges('>Z').fillet(1.4)))
        for x in (-72,72):
            part=part.union(cq.Workplane('YZ',origin=(x-2,0,32)).circle(10.5).extrude(4).edges('%CIRCLE').fillet(.8))
    elif n==1:
        arch=(cq.Workplane('XZ',origin=(0,9,0)).moveTo(-72,0)
              .threePointArc((0,42),(72,0)).lineTo(57,0)
              .threePointArc((0,29),(-57,0)).close().extrude(18))
        part=arch.edges('not |Y').fillet(3.2)
    elif n==2:
        part=(cq.Workplane('XZ',origin=(0,11,0)).polyline([
            (-66,0),(-66,40),(66,40),(66,0),(53,0),(53,26),(-53,26),(-53,0)])
            .close().extrude(22))
        part=part.edges('|Y and >Z').fillet(5).edges('not |Y').fillet(1.5)
    elif n==3:
        legs=both(54,lambda x:block(x,15,36,35,5).edges('>Z').fillet(2))
        part=legs.union(bar(141,5.8,31,-10)).union(bar(141,5.8,31,10))
    elif n==4:
        rail=(cq.Workplane('XZ',origin=(0,11,0)).moveTo(-69,33)
              .threePointArc((-61,45),(-42,42)).threePointArc((0,37),(42,42))
              .threePointArc((61,45),(69,33)).lineTo(60,26)
              .threePointArc((46,20),(30,25)).threePointArc((14,20),(0,25))
              .threePointArc((-14,20),(-30,25)).threePointArc((-46,20),(-60,26))
              .close().extrude(22))
        part=rail.union(both(55,lambda x:col(x,8,28))).union(both(55,lambda x:col(x,13,4).edges('>Z').fillet(1.5)))
    elif n==5:
        # A wide recessed finger scoop with an open front.
        outer=block(0,138,34,38,12).edges('>Z').fillet(12)
        hollow=block(0,114,45,53,10,z=-22).translate((0,-13,0)).edges('>Z').fillet(9)
        part=outer.cut(hollow)
    elif n==6:
        # Folded ribbon surmounting a pair of rectangular feet.
        body=(cq.Workplane('XZ',origin=(0,10,0)).polyline([
              (-72,0),(-52,35),(-22,44),(22,44),(52,35),(72,0),
              (57,0),(42,25),(20,31),(-20,31),(-42,25),(-57,0)])
              .close().extrude(20).edges('not |Y').chamfer(1.4))
        part=body.cut(cq.Workplane('XY',origin=(0,0,26)).slot2D(52,8).extrude(25))
    else:
        raise IndexError(n)
    x=(55,64,59,54,55,63,64)[n]
    return part.cut(both(x,lambda x:col(x,2.2,8,-1))), (1 if n==6 else 0)
