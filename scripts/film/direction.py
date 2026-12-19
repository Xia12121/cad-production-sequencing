"""Shot layout, timing, studio lights and physical product transforms.

Coordinates are right handed. Each model keeps its original aspect ratio.
Only rotation, translation and uniform framing scale are animated.
"""
import csv
import sys
from math import sin, cos, pi
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

from metal_scene import ROOT, mesh_cache

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from film_motion import make_paths

DURATION = 34
STOP = 18.
COLOR = 19.
FAMILIES = ('Drawer pulls', 'Cup lids', 'Phone stands', 'Desk trays', 'Bottles')
# Linear light paint colors, in order of appearance in the output.
PAINT = np.array([[.885,.085,.13], [.018,.184,.943], [.012,.54,.374],
                  [.335,.103,.844], [.99,.356,.018]])

def clamp(t):
    return min(1.,max(0.,t))

def ease(t):
    t=clamp(t)
    return t*t*(3.-2.*t)

def sweep(t):
    t=clamp(t)
    return t*t*t*(10+t*(-15+6*t))

def slow(t):
    return 1-(1-clamp(t))**3

def orientation(x,y,z):
    return Rotation.from_euler('xyz',[x,y,z],degrees=True).as_matrix().T

def shot(camera,width,az,el,view=.16,at=(0,0,0),offset=(0,0),dark=0,
         floor=1,dof=0.,focus=0.,light=(-.53,-.58,.87,.51),exposure=1.):
    az,el=np.deg2rad([az,el])
    c,s,u,v=cos(az),sin(az),cos(el),sin(el)
    dist=width/(2*view)
    camera[1]=(c,s,0,view)
    camera[2]=(-s*v,c*v,u,dof*camera[0,0]/1920.)
    camera[3]=(-s*u,c*u,-v,dist+focus)
    camera[4,:3]=(np.asarray(at) - camera[3,:3]*dist
                  - width*(camera[1,:3]*offset[0]+camera[2,:3]*offset[1]))
    camera[4,3]=dark
    camera[5]=0,floor,exposure,0
    camera[6]=light

def project(cam,pts):
    """World points to the 1920 by 1080 title design space."""
    v=np.asarray(pts)-cam[4,:3]
    return (v@cam[1:3,:3].T)/((v@cam[3,:3])[...,None]*cam[1,3])*[960,-960]+[960,540]

class Film:
    def __init__(self,width,height,ss,samples):
        with (ROOT/'sequence.csv').open() as f:
            self.jobs=list(csv.DictReader(f))
        self.ids=np.array([int(j['original_position'])-1 for j in self.jobs])
        assert sorted(self.ids)==list(range(35))
        assert [int(j['id'][2:])-1 for j in self.jobs]==list(self.ids)
        self.slots=self.ids.argsort()
        self.rows,self.cols=divmod(self.slots,7)
        assert [j['display_group']+'s' for j in self.jobs]==[f for f in FAMILIES for _ in range(7)]
        self.pair=[self.ids[9], self.ids[10]]
        self.similarity=float(self.jobs[10]['similarity_pct'])
        inputs=self.rows
        self.changes=int(np.count_nonzero(np.diff(inputs)))
        self.final_changes=int(np.count_nonzero(np.diff(inputs[self.ids])))
        cache=mesh_cache()
        self.dim=cache['size']
        v=cache['vertices'][:,:3]
        r=np.sqrt(np.add.reduce(v*v,axis=1))
        self.raw_radius=np.maximum.reduceat(r,cache['offsets'][:-1])
        self.rad=np.array([.90,.88,.87,.91,.87])[self.rows]
        self.scale=self.rad/self.raw_radius
        self.scale[self.rows==1]=.88/self.raw_radius[self.rows==1].max()
        self.rad=self.scale*self.raw_radius
        self.z=self.dim[:,2]*self.scale*.5+.004
        def grid(slot):
            row,col=divmod(slot,7)
            return np.stack(((col-3)*2.08,(2-row)*2.01,self.z),axis=1)
        self.original=grid(np.arange(35))
        self.original[:,1]*=1.083
        self.ordered=grid(self.slots)
        self.ordered[:,1]+=(.29-self.z)*.46 + np.array([.34,.355,.00,-.01,-.29])[self.rows]
        self.cam=np.zeros((16,4),'f')
        self.cam[0]=(width,height,ss,samples)
        self.m=np.zeros((35,5,4),'f')
        self.m[:,4,:3]=PAINT[self.rows]
        self.yaw=np.array([-20.,-24.,-28.,-14.,-22.])[self.rows]
        self.yaw[[9,19,23]]=[-16.,-28.,-16.]
        self.motion=make_paths(self.original,self.ordered,self.rad,[.12,-.62,.78])

    def place(self,i,pos,angles=(0,0,0),size=None):
        m=self.m[i]
        m[:3,:3]=orientation(*angles)*(self.scale[i] if size is None else size/max(self.dim[i]))
        m[3,:3]=pos
        m[4,3]=1.

    def scene(self,t):
        c,m=self.cam,self.m
        m[:,:3,:3]=np.eye(3)*self.scale[:,None,None]
        m[:,3,:3]=0
        m[:,4,3]=0
        m[:,3,3]=-3. if t<COLOR else 3.
        # Prologue. A single machined lid in free space.
        if t<3:
            u=t/3
            v=.72*slow(u)+.28*u
            shot(c,1.77+2.37*v,0,29+4*u,.19,offset=(.186,.037),dark=1,
                 floor=0,dof=4.8-3.8*v,focus=-.21,light=(-.8+u*.56,-.72,1,.48))
            self.place(6,(0,0,0),(-17+24*v,-25+24*v,34-78*v),1.94)
        # A moving macro glance becomes a view of the whole unsorted batch.
        elif t<8:
            u=(t-3)/5
            v=ease(u/.58)
            k=.87*v+.13*slow(u)
            shot(c,4.38+16.8*k,26.-21*k-3*u,27.+23*k,.24-.135*k,
                 at=(-.31*(1.-v),.4*(1.-v),.57-.21*k),
                 offset=(.119*v,.007),dof=6*(1-v),focus=-.12)
            for i in range(35):
                self.place(i,self.original[i],(0,0,self.yaw[i]+3*(1-u)))
        # A matched pair turns from their common underside to two different tops.
        elif t<12:
            u=(t-8)/4
            v=sweep((u-.305)/.365)
            shot(c,7.04+.31*slow(u)-.24*u,0,0,.096,offset=(.127,0),
                 dark=1,floor=0,dof=1.15,light=(-.57,-.6,.75,.51))
            for j,i in enumerate(self.pair):
                sign=2*j-1
                ang=-78-7*u+128*v
                self.place(i,(sign*1.154,0,.05-sign*.19*v),
                           (ang,sign*(1-v)*4+sign*v*9,sign*(8-31*v-u*6)),2.)
        # Simultaneous transfers. All 35 parts remain in the same silver.
        elif t<24:
            u=(t-12)/(STOP-12)
            q=ease(u)
            v=sweep((t-15.8)/3.8)
            h=ease((t-18.)/6)
            a=sin(pi*clamp(u))**1.32 if u<1 else 0.
            shot(c,20.89+2.46*a-3.14*q+1.15*v-.18*h,12*(1-q),46+6*a+4*q-2*h,
                 .103-.049*v,at=(0,0,.32+.52*a),offset=(.066*v,.003+.004*a))
            pos=self.motion(u)
            for i,p in enumerate(pos):
                spin=a*(self.ordered[i,0]-self.original[i,0])
                self.place(i,p,(0,0,self.yaw[i]+spin*2.8))
            if t>=COLOR:
                # A spatial sweep across each model; every row starts on a note.
                when=COLOR+.40*self.rows+.078*self.cols
                m[:,3,3]=np.clip((t-when)/.44,0.,1.)*2.22-1.11
        # Travel down one finished run and widen to show all seven silhouettes.
        elif t<28.5:
            u=(t-24)/4.5
            v=sweep((u-.12)/.77)
            width=4.33+12.13*v+.48*u
            shot(c,width,33.-34*v+1*u,21+13*v,.205-.12*v,at=(-3.74*(1-u)**3+.59*(1-v),0,.25),
                 offset=(0,-.055-.027*v),dof=6.8*(1.-v),focus=-.03,exposure=1.)
            for j,i in enumerate(self.ids[7:14]):
                self.place(i,((j-3)*2.08,0,self.z[i]),(0,0,self.yaw[i]))
        # Closing still life. One representative of each finished family.
        else:
            u=(t-28.5)/5.5
            v=slow(u)
            delta=1-v
            shot(c,9.86-.61*v,0,0,.14,offset=(.161,.006),dark=1,floor=0,
                 light=(-.60,-.72,.89,.55),exposure=1.15)
            # i, center, angles at rest, maximum extent
            pieces=[
                (19,(1.813,.82,.165),(13,-12,-26),2.55),
                (16,(-.32,-.52,-1.285),(48,-14,-20),2.36),
                (33,(-1.838,.45,.075),(14,-12,-19),1.415),
                (6,(-.17,-1.83,.265),(30,9,-28),1.51),
                (7,(-.76,.32,1.69),(28,12,15),2.25),
            ]
            for j,(i,p,r,s) in enumerate(pieces):
                a,b,d=p
                self.place(i,(a*(1+.054*delta),b,d*(1+.105*delta)+.044*sin(4*u+j*1.7)),
                           (r[0]+3.*delta,r[1]-5*delta,r[2]+(-1)**j*(16*delta-9*u)),s)
        return c,m
