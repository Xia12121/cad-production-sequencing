"""The 80-part editions of the overview and the original worked example.

All animation slots are keyed to the measured STEP files. The first pass
keeps file order within each row. The second pass only permutes that row.
"""
import json
from math import sin, pi
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image

from direction import Film, FAMILIES, PAINT, shot, project, clamp, ease, slow, sweep
from explain import Explained, Graphics, stage, shared_time, window
from titles import Titles, INK, SLATE, ALU, PAPER, enter
from metal_scene import ROOT, mesh_cache
from film_motion import make_paths

HERE=Path(__file__).resolve().parent
LONG, SHORT=184, 54
GROUP_START, SETTLED, COLOR=89., 95.6, 96.2
ANGLES=[26,35,18,49,9]
TINT=[(184,39,53),(35,90,185),(10,119,94),(117,57,169),(158,84,12)]

def trace(name):
    flags=[] if name=='family_trace' else ['--eighty']
    data=subprocess.check_output(['node',str(HERE/(name+'.cjs')),*flags],cwd=ROOT)
    return json.loads(data)

def matrix(slots, cols=16, dx=2.25, dy=3.85):
    r,c=divmod(np.asarray(slots),cols)
    return np.column_stack(((c-(cols-1)/2)*dx,((len(slots)/cols-1)/2-r)*dy,np.zeros(len(slots))))

def flight(source,target,radii):
    return make_paths(source,target,radii,[0,0,1])

class Families(Explained):
    def __init__(self,w,h,ss,k,short=False):
        self.short=short
        self.plan=p=trace('family_trace')
        self.trace=trace('trace')
        self.groups=trace('group_trace')
        self.leaves=self.groups['merges'][-1]['leaves']
        self.cut=self.groups['selected']
        self.ids=np.array(p['order'])
        self.grouped=np.array(p['grouped'])
        self.slots=self.ids.argsort()
        self.rows,self.cols=divmod(self.slots,16)
        self.changes=int(np.count_nonzero(np.diff(self.rows)))
        self.final_changes=int(np.count_nonzero(np.diff(self.rows[self.ids])))
        assert sorted(self.ids)==list(range(80)) and self.final_changes==4
        assert [r['label']+'s' for r in p['rows']]==list(FAMILIES)
        assert all(r['after']<r['before'] for r in p['rows'])
        assert p['groupSource']=='geometry' and self.cut['k']==5
        self.pair=[3,6]
        self.near=self.trace['pairs']['near']
        self.similarity=100*self.near['similarity']
        assert [self.near['a'],self.near['b']]==self.pair
        self.names={j:v['variant'] for j,v in enumerate(json.loads(
            (ROOT/'samples'/'eighty'/'demo.json').read_text())['parts'])}
        self.comparison=[3,6,9,18]
        other=self.cut['groups'][self.cut['points'][3]['neighbor']]
        self.names_other=FAMILIES[self.rows[other[0]]].lower()
        self.routes=p['starts']
        self.swap=p['swap']
        assert self.swap['gain']>0
        self.before=self.swap['before']
        self.after=self.swap['after']
        self.cam=np.zeros((16,4),'f')
        self.cam[0]=(w,h,ss,k)
        self.m=np.zeros((80,5,4),'f')
        self.m[:,4,:3]=PAINT[self.rows]
        self.yaw=np.array([-20.,-24.,-28.,-14.,-22.])[self.rows]
        self.yaw[[9,19,23]]=[-16.,-28.,-16.]
        cache=mesh_cache(True)
        self.dim=cache['size']
        v=cache['vertices'][:,:3]
        self.raw_radius=np.maximum.reduceat(np.linalg.norm(v,axis=1),cache['offsets'][:-1])
        self.rad=np.array([.97,.95,.94,.98,.97])[self.rows]
        self.scale=self.rad/self.raw_radius
        lids=self.rows==1
        self.scale[lids]=.95/self.raw_radius[lids].max()
        self.rad=self.scale*self.raw_radius
        self.z=self.dim[:,2]*self.scale*.5+.004
        self.original=matrix(np.arange(80))
        self.grouped_grid=matrix(self.grouped.argsort())
        self.ordered=matrix(self.slots)
        self.motion=flight(self.original,self.grouped_grid,self.rad)
        self.flights=[]
        for row in p['rows']:
            idx=row['input']
            slots=[row['order'].index(i) for i in idx]
            start=matrix(np.arange(16),8,2.52,3.64)
            end=matrix(slots,8,2.52,3.64)
            self.flights.append(flight(start,end,self.rad[idx]))
        self.projected={}
        self.strips=[]
        self.profile=[]
        for ids in [list(range(80)),p['grouped'],p['order']]:
            self.profile.append([self.trace['minutes'][a][b] for a,b in zip(ids,ids[1:])])
        np.testing.assert_allclose(list(map(sum,self.profile)),[p['original'],p['before'],p['after']])

    def reset(self,paint=False):
        self.cam[7]=0
        self.m[:,:3,:3]=np.eye(3)*self.scale[:,None,None]
        self.m[:,3,:3]=0
        self.m[:,4,3]=0
        self.m[:,3,3]=3. if paint else -3.

    def prepare(self,renderer):
        if self.short:return
        # A part can occur on several candidate paths. Render the three lanes
        # independently so no mesh is silently moved to another lane.
        for r,run in enumerate(self.routes):
            self.reset(True)
            self.lighting(True)
            y=403+211*r
            for j,i in enumerate(run['greedy'][:5]):
                self.place(i,((370+226*j-960)/160,0,(540-y)/160),(34,0,self.yaw[i]),.943)
            im=Image.fromarray(renderer.render(self.cam,self.m))
            ratio=im.width/1920
            box=tuple(round(ratio*a) for a in (269,y-93,1373,y+93))
            self.strips.append((box,im.crop(box)))

    def lighting(self,dark=False):
        shot(self.cam,12,0,0,.042,dark=int(dark),floor=0,light=(-.51,-.61,.94,.53),exposure=1.12)

    def opening(self,t):
        self.reset()
        u=(t-3)/5
        v=ease(u/.58)
        k=.87*v+.13*slow(u)
        shot(self.cam,4.1+25.8*k,26.-21*k-3*u,27.+25*k,.20-.14*k,
             at=(0,.4*(1.-v),.57-.21*k),offset=(.129*v,.01),dof=6*(1-v),focus=-.12)
        for i,(x,y,z) in enumerate(matrix(np.arange(80),10,2.13,2.15)):
            self.place(i,(x,y,self.z[i]),(0,0,self.yaw[i]+3*(1-u)))
        return self.cam,self.m

    def fit(self,t):
        self.reset()
        u=t-68.5
        point=self.cut['points'][3]
        own=[i for i in self.cut['groups'][point['group']] if i!=3]
        near=self.cut['groups'][point['neighbor']]
        self.lighting(True)
        self.place(3,((310-960)/160,0,.25),(30+4*slow(u/10),0,16-3*u),1.95)
        for r,row in enumerate([own,near]):
            for j,i in enumerate(row):
                a=slow((u-.58-r*1.68-.052*j)/.57)
                if a<=0:continue
                x=661+j*54
                y=393+226*r+12*(1-a)
                self.place(i,((x-960)/160,0,(540-y)/160),(ANGLES[self.rows[i]],0,self.yaw[i]+5*u/10),.302*a)
        return self.cam,self.m

    def tree(self,t):
        self.reset()
        self.lighting(True)
        for j,i in enumerate(self.leaves):
            a=slow((t-79-.006*j)/.48)
            if a>0:self.place(i,((110+1700*j/79-960)/160,0,-.588),
                                (ANGLES[self.rows[i]],0,self.yaw[i]),.122*a)
        return self.cam,self.m

    def group(self,u,finished=False):
        self.reset(finished)
        # Leave a fixed gap to the right of every family for its setup figures.
        v=clamp((u-.62)/5.98)
        rise=sin(pi*v)
        zoom=1+.065*rise
        shift=-51 if finished else 69
        shot(self.cam,51.2*zoom,0,0,.055,dark=0,floor=0,
             offset=(shift/1920.,-.0140625),light=(-.53,-.65,.96,.49),exposure=1.09)
        points=self.ordered if finished else self.motion(v)
        for i,(x,y,z) in enumerate(points):
            spin=rise*(self.grouped_grid[i,0]-self.original[i,0])*.78
            self.place(i,(x*.914 if finished else x,-z,y),(ANGLES[self.rows[i]],0,self.yaw[i]+spin))
            if not finished and u>=COLOR-GROUP_START:
                when=COLOR-GROUP_START+.34*self.rows[i]+.051*(self.grouped.argsort()[i]%16)
                self.m[i,3,3]=clamp((u-when)/.43)*2.30-1.15
        return self.cam,self.m

    def detail(self,row,u):
        # u always runs from 0 to 6 even in the faster overview cut.
        self.reset(True)
        v=clamp((u-1.20)/2.50)
        k=sin(pi*v)
        shot(self.cam,22.8+1.85*k,0,0,.046,dark=0,floor=0,
             offset=(0,.012),light=(-.53,-.61,.90,.5),exposure=1.08)
        for j,(x,y,z) in enumerate(self.flights[row](v)):
            i=self.plan['rows'][row]['input'][j]
            turn=self.yaw[i]+(u-3)*1.85+k*14*(2*(j%2)-1)
            self.place(i,(x,-z,y),(ANGLES[row],0,turn))
        return self.cam,self.m

    def travel(self,t):
        self.reset(True)
        u=t/4
        v=sweep((u-.12)/.77)
        shot(self.cam,4.55+16.32*v+.48*u,33.-33*v,21+29*v,.205-.155*v,
             at=(-3.41*(1-u)**3+.58*(1-v),0,.25),offset=(0,-.025),dof=6.8*(1.-v),focus=-.03)
        for j,i in enumerate(self.ids[16:32]):
            self.place(i,(((j%8)-3.5)*2.14,(.5-j//8)*2.87,self.z[i]),(0,0,self.yaw[i]))
        return self.cam,self.m

    def scene(self,t):
        self.cam[7]=0
        if self.short:
            if t<3 or 8<=t<12:return Film.scene(self,t)
            if t<8:return self.opening(t)
            if t<24:return self.group(t-12)
            if t<44:return self.detail(int((t-24)//4),((t-24)%4)*1.5)
            if t<48.5:return self.group(12,True)
            return Film.scene(self,t-20)
        if 3.5<=t<11:return self.opening(shared_time(t))
        if t<68.5:return super().scene(t)
        if t<79:return self.fit(t)
        if t<89:return self.tree(t)
        if t<101:return self.group(t-89)
        if t<111:
            self.reset(True)
            self.lighting(True)
        elif t<124:
            super().scene(t-12.5)
            self.m[:,3,3]=3.
        elif t<154:return self.detail(int((t-124)//6),(t-124)%6)
        elif t<164:return self.group(12,True)
        elif t<174:
            self.reset(True)
            self.lighting(True)
        elif t<178:return self.travel(t-174)
        else:return Film.scene(self,28.5+5.5*(t-178)/6)
        return self.cam,self.m


class Captions(Graphics):
    def intro(self,t,f,brief=False):
        a=enter(t,5.39,.47)
        self.line('80',105,174,158,544,a,INK,-9)
        self.line('STEP models',110,331,49,533,enter(t,5.59,.45),INK,-1.62)
        self.line(f'{f.changes} family changes',110,412,36,435,enter(t,5.83,.44),SLATE,-.83)
        a=enter(t,6.25,.51)
        self.bar((110,503,345*a,2),SLATE,a*.45)
        if brief:
            self.line('5 families',110,562,42,519,a,INK,-1.1)
            self.line('16 designs each',110,633,40,449,enter(t,6.47,.49),SLATE,-1.05)
            return
        self.line('79 possible neighbors',110,562,34,475,a,SLATE,-.72)
        self.line('Count each pair once.',110,617,32,475,enter(t,7,.45),SLATE,-.72)
        self.math(r'\frac{80\times79}{2}',197,755,55,enter(t,7.48,.46),INK)
        self.math(r'=\,3160',373,755,57,enter(t,8.21,.54),INK)
        self.line('unique pairs',111,864,38,459,enter(t,8.38,.49),SLATE,-1.)

    def group(self,u,f):
        self.label('ROUND 1    /    GROUP BY FAMILY',96,69,enter(u,0,.4),False)
        self.line('Bring similar designs together',91,134,65,546,enter(u,.13,.45),INK)
        self.line('80 jobs',1614,144,45,500,enter(u,.41,.49),SLATE,-1.15)
        for j,name in enumerate(FAMILIES):
            a=enter(u,7.2+.34*j,.48)
            y=567+(j-2)*144.4
            self.line(f'{1+16*j:02} – {16+16*j:02}',78,y-36,24,502,a,SLATE,1.)
            self.line(name,76,y+3,33,569,a,INK,-1.1)
        self.centered('Keep the original file order inside each family.',960,966,
                      40,window(u,.67,7.52,.47),SLATE,457,-1.1)
        self.centered(f'Family changes drop from {f.changes} to 4     /     {f.plan["before"]:.2f} min of estimated setup',
                      960,965,43,enter(u,7.58,.54),INK,533,-1.18)

    def starts(self,u,f):
        self.label('ROUND 2    /    WITHIN EACH FAMILY',960,54,enter(u,0,.43),True,True)
        self.centered('Which cup lid should go first?',960,124,68,enter(u,.05,.44),PAPER,537)
        self.centered('Try each lid first. Then add the unused lid with the shortest setup time.',
                      960,219,37,enter(u,.26,.51),ALU,417,-.92)
        for x,name in [(162,'START'),(822,'FIRST FIVE LIDS'),(1638,'ALL 16 LIDS')]:
            self.label(name,x,276,enter(u,.58,.48),True,True)
        for r,run in enumerate(f.routes):
            y=403+211*r
            at=.9+1.54*r
            self.centered(f.trace['ids'][run['start']],162,y-18,43,enter(u,at,.51),PAPER,503,-.9)
            box,strip=f.strips[r]
            for j in range(5):
                a=enter(u,at+.24*j,.56)
                left=round((370+226*j-97)*self.r)
                right=round((370+226*j+97)*self.r)
                if a>0:
                    tile=strip.crop((left-box[0],0,right-box[0],strip.height))
                    self.img.paste(tile,(left,box[1]),Image.new('L',tile.size,round(a*255)))
                if j<4:self.arrow(464+226*j,502+226*j,y,enter(u,at+.25+.24*j,.42),ALU,3)
            self.centered('…',1404,y-2,39,enter(u,at+1.41,.42),ALU,500,1)
            self.centered(f"{run['greedyMinutes']:.2f} min",1638,y-20,50,enter(u,at+1.63,.54),PAPER,488,-1.74)
        self.centered('Nearest neighbor search   /   3 of 16 starting points shown',960,952,36,window(u,3.6,7.0),ALU,439,-.77)
        self.centered('Next, try reversing short sections of each order.',960,951,39,enter(u,7.05,.52),PAPER,495,-.84)

    def detail(self,row,u,f):
        info=f.plan['rows'][row]
        tone=TINT[row]
        self.label('ROUND 2    /    WITHIN EACH FAMILY',87,71,1,False)
        self.line(FAMILIES[row],82,144,77,560,enter(u,0,.34),INK)
        self.line(f'{row+1:02}  /  05',1681,75,33,529,1,SLATE,1.)
        self.centered('16 designs   ·   15 changeovers',1490,165,39,enter(u,.06,.43),SLATE,434,-.9)
        self.bar((88,260,1743,2),SLATE,.38)
        # IDs disappear during flight and return attached to the correct part.
        for j,i in enumerate(info['input']):
            x,y=project(f.cam,f.m[i,3,:3])
            a=window(u,.06,1.25,.29)+enter(u,3.69,.36)
            self.centered(f'P-{i+1:03}',x,y+106,29,a,SLATE,469,.37,0)
        self.bar((88,850,1743,2),SLATE,.38)
        a,b=info['before'],info['after']
        self.line('File order',87,888,32,449,1,SLATE,-.81)
        self.line(f'{a:.2f} min',85,946,53,532,1,INK,-1.33)
        self.arrow(428,578,961,enter(u,1.20,2.50),SLATE,3.5)
        self.line('Reordering within this family…',682,936,44,453,window(u,1.04,3.71,.36),SLATE,-1.31)
        v=enter(u,3.70,.45)
        self.line('Refined order',683,888,32,449,v,SLATE,-.81)
        self.line(f'{b:.2f} min',681,946,53,565,v,INK,-1.33)
        self.line('Estimated setup saved',1266,888,32,456,enter(u,3.97,.45),SLATE,-.75)
        self.line(f'{a-b:.2f} min   /   {100*(a-b)/a:.1f}%',1264,946,52,573,enter(u,3.97,.46),tone,-1.44)

    def assembled(self,u,f,brief=False):
        self.label('PRODUCTION SEQUENCE    /    80 JOBS',78,63,enter(u,0,.42),False)
        self.line('Five families in one sequence',73,132,65,550,enter(u,.05,.47),INK)
        self.centered('Setup in minutes',1692,131,32,enter(u,.25,.47),SLATE,470,-.63)
        self.centered('Grouped / Refined',1692,182,28,enter(u,.39,.48),SLATE,476,-.43)
        for j,info in enumerate(f.plan['rows']):
            y=567+(j-2)*144.4
            a=enter(u,.35+(.29 if brief else .59)*j,.44)
            self.line(f'{1+16*j:02} – {16+16*j:02}',69,y-36,24,502,a,SLATE,1)
            self.line(FAMILIES[j],67,y+3,32,563,a,INK,-1.06)
            self.centered(f"{info['before']:.2f}",1608,y-17,36,a,SLATE,453,-.98)
            self.arrow(1670,1711,y,a,SLATE,2.75)
            self.centered(f"{info['after']:.2f}",1776,y-17,37,a,TINT[j],612,-1.1)
        if brief:
            caption=f"Estimated setup   /   {f.plan['before']:.2f} to {f.plan['after']:.2f} min including family changes"
            self.centered(caption,960,965,43,enter(u,1.41,.5),INK,524,-1.26)
        else:
            self.centered('Read each row from left to right, then move to the next family.',960,965,38,
                          window(u,.63,4.72,.45),SLATE,462,-.81)
            self.centered('5 × 15 changes within families   +   4 changes between families   =   79 transitions',
                          960,965,39,enter(u,4.81,.52),INK,497,-.93)

    def compare(self,u,f):
        self.label('ESTIMATED SETUP    /    SAME 80 JOBS',98,75,enter(u,0,.41))
        self.line('What did the second round save?',93,149,72,547,enter(u,.13,.47))
        for x,text in [(203,'SEQUENCE'),(895,'79 TRANSITIONS'),(1500,'SWITCHES'),(1726,'SETUP')]:
            self.label(text,x,304,enter(u,.51,.45),True,True)
        labels=['File order','Grouped','Refined']
        for j,costs in enumerate(f.profile):
            y=440+141*j
            t=.75+j*1.23
            a=enter(u,t,.46)
            self.line(labels[j],94,y-25,44,532,a,PAPER,-1.34)
            self.bar((392,y+34,1000,2),ALU,.47*a)
            idx=[list(range(80)),f.plan['grouped'],f.plan['order']][j]
            for k,v in enumerate(costs):
                col=PAPER if f.rows[idx[k]]!=f.rows[idx[k+1]] else (133,151,177)
                b=enter(u,t+.011*k+.17,.31)
                h=v*b*31.
                self.bar((392+k*12.68,y+33-h,8.8,h),col,b*.96)
            self.centered(str(f.changes if not j else 4),1500,y-19,47,enter(u,t+.43,.42),ALU,466,-1)
            self.centered(f'{sum(costs):.2f} min',1726,y-21,46,enter(u,t+.68,.41),PAPER,576 if j==2 else 474,-1.34)
        self.centered('Taller bars mean longer setups. White bars mark family changes.',960,859,37,
                      window(u,1.12,5.21),ALU,421,-.88)
        p=f.plan
        self.centered(f"{p['withinAfter']:.2f} min within families   +   {p['boundaryAfter']:.2f} min between families   =   {p['after']:.2f} min",
                      960,842,40,enter(u,5.28,.54),ALU,452,-.95)
        self.centered(f"Round 2 saves {p['before']-p['after']:.2f} min with the same four family changes.",
                      960,935,47,enter(u,5.86,.46),PAPER,530,-1.31)

    def finale(self,u,f):
        p=f.plan
        self.label('80 STEP MODELS   /   5 FAMILIES',115,165,enter(u,0,.43))
        self.line('Estimated setup',110,268,68,546,enter(u,.12,.52))
        for j,(name,value) in enumerate([('File order',p['original']),('Grouped',p['before']),('Refined',p['after'])]):
            a=enter(u,.37+.48*j,.53)
            y=417+j*91
            self.line(name,115,y,41,443,a,ALU,-1.13)
            self.line(f'{value:.2f} min',473,y-4,46,581 if j==2 else 460,a,PAPER,-1.38)
        self.bar((115,701,610,2),ALU,enter(u,1.86,.45)*.49)
        self.line(f"{(1-p['after']/p['before'])*100:.1f}% less setup in round 2",114,758,46,540,enter(u,2.2,.58),PAPER,-1.41)
        self.line('Synthetic designs   ·   Illustrative estimates',115,856,30,417,enter(u,2.56,.53),ALU,-.56)

    def compose(self,t,f,c,m):
        if f.short:
            if 3<=t<8:self.intro(t,f,True)
            elif t<12:Titles.compose(self,t,f,c,m)
            elif t<24:self.group(t-12,f)
            elif t<44:self.detail(int((t-24)//4),((t-24)%4)*1.5,f)
            elif t<48.5:self.assembled(t-44,f,True)
            else:self.finale(t-48.5,f)
        elif t<89:super().compose(t,f,c,m)
        elif t<101:self.group(t-89,f)
        elif t<111:self.starts(t-101,f)
        elif t<124:self.improve(stage(t-12.5),f)
        elif t<154:self.detail(int((t-124)//6),(t-124)%6,f)
        elif t<164:self.assembled(t-154,f)
        elif t<174:self.compare(t-164,f)
        elif t<178:
            self.centered('16 cup lids. One continuous run.',960,97,64,enter(t,176.18,.49),INK,545)
            self.centered('Positions 17–32',960,910,43,enter(t,176.51,.45),SLATE,456,-1.22)
        else:self.finale(t-178,f)
