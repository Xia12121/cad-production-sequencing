"""Seven bottle exterior concepts. Closures are integral for this geometry demo."""
import cadquery as cq

NAMES = ['Classic milk', 'Pump dispenser', 'Sport squeeze', 'Hip flask',
         'Faceted tonic', 'Refill jug', 'Long neck']


def cylinder(r,z,h,x=0,y=0):
    return cq.Workplane('XY',origin=(x,y,z)).circle(r).extrude(h)


def rounded(w,d,z,h,r,x=0,y=0):
    return (cq.Workplane('XY',origin=(x,y,z)).box(w,d,h,centered=(True,True,False))
            .edges('|Z').fillet(r))


def turn(points):
    return cq.Workplane('XZ').polyline([(0,0)]+points+[(0,points[-1][1])]).close().revolve()


def cap(x,z,r,h):
    ring = cylinder(r-2,z-3,h+2,x)
    bottom = cylinder(r,z+1,3,x).edges('%CIRCLE').fillet(.65)
    top = cylinder(r,z+5,h-5,x).edges('%CIRCLE').fillet(1.3)
    return ring.union(bottom).union(top)


def build(n):
    if n==0:
        # Milk bottle with a broad rolled lip and a tapered shoulder.
        body=(cq.Workplane('XZ').moveTo(0,0).lineTo(34,0)
              .threePointArc((38,2),(39,6)).lineTo(39,102)
              .spline([(38,115),(33,127),(24,140),(21,148),(21,159)],includeCurrent=True)
              .lineTo(0,159).close().revolve())
        body=body.union(cylinder(40,5,6).edges('%CIRCLE').fillet(1.8))
        return body.union(cap(0,158,25,14)),0
    if n==1:
        # Rounded rectangular body with a projecting pump and nozzle.
        body=rounded(80,58,0,140,17).edges('>Z').fillet(15).edges('<Z').fillet(5)
        body=body.union(cylinder(16,136,7)).union(cap(0,141,19,16))
        pump=cylinder(6,156,22).union(cylinder(11,175,10).edges('>Z').fillet(2))
        arm=rounded(54,18,181,8,7,-18).edges('>Z').fillet(2)
        nozzle=cylinder(5,174,10,-38).edges('<Z').fillet(1)
        return body.union(pump).union(arm).union(nozzle),0
    if n==2:
        body=turn([(31,0),(35,4),(35,51),(30,68),(28,80),(28,94),
                   (35,116),(35,139),(31,144),(27,144)])
        body=body.edges('%CIRCLE and >Z').fillet(1.4)
        for z in (16,28,40):
            body=body.union(cylinder(37,z,6).edges('%CIRCLE').fillet(2))
        body=body.union(cap(0,143,33,15))
        spout=(cq.Workplane('XZ').polyline([(0,157),(21,157),(16,162),(9,163),(9,173),
                                            (12,174),(12,180),(0,180)]).close().revolve())
        return body.union(spout),0
    if n==3:
        # A broad pocket flask, with rounded shoulders and an off-center stopper.
        body=rounded(101,43,0,147,17).edges('>Z').fillet(17).edges('<Z').fillet(8)
        neck=cylinder(14,143,14,-21)
        return body.union(neck).union(cap(-21,154,17,20)),0
    if n==4:
        body=(cq.Workplane('XY').polygon(8,75).extrude(122)
              .edges('>Z').chamfer(7).edges('<Z').chamfer(4))
        shoulder=(cq.Workplane('XY',origin=(0,0,121.9)).polygon(8,58)
                  .workplane(offset=18).polygon(8,35).loft(ruled=True))
        body=body.union(shoulder).union(cylinder(16,139,17))
        return body.union(cap(0,152,19,18)),0
    if n==5:
        # Offset pouring neck and a molded through-grip.
        body=rounded(104,61,0,159,15).edges('>Z').fillet(16).edges('<Z').fillet(6)
        grip=(cq.Workplane('XZ',origin=(28,40,116)).slot2D(61,24,90).extrude(80))
        body=body.cut(grip)
        body=body.union(cylinder(20,154,10,-19))
        return body.union(cap(-19,163,23,16)),1
    if n==6:
        body=(cq.Workplane('XZ').moveTo(0,0).lineTo(27,0)
              .threePointArc((31,2),(32,6)).lineTo(32,91)
              .spline([(30,108),(25,121),(18,133),(13,150),(12,163)],includeCurrent=True)
              .lineTo(12,189).lineTo(0,189).close().revolve())
        collar=cylinder(16,182,8).edges('%CIRCLE').fillet(1.5)
        return body.union(collar).union(cylinder(13,187,15).edges('>Z').fillet(1.6)),0
    raise IndexError(n)
