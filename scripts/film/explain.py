"""A 154-second music-only worked example of the production planner, using its actual trace."""
import json
from math import cos, sin, pi
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image, ImageDraw

from direction import Film, shot, project, ease, sweep, slow, clamp
from titles import Titles, enter, ALU, INK, PAPER, SLATE
from metal_scene import ROOT

LENGTH=154
HERE=Path(__file__).resolve().parent


from functools import lru_cache
import os
os.environ.setdefault("MPLCONFIGDIR",str(ROOT/'build'/'mpl'))
from matplotlib.mathtext import MathTextParser
from matplotlib.font_manager import FontProperties

MATH=MathTextParser('agg')

@lru_cache(maxsize=256)
def expression(tex,sz,r):
    prop=FontProperties(size=sz,math_fontfamily="stix")
    parsed=MATH.parse('$'+tex+'$',dpi=144*r,prop=prop)
    src=Image.fromarray(np.asarray(parsed.image))
    src=src.crop(src.getbbox())
    return src.resize((max(1,round(src.width/2)),max(1,round(src.height/2))),Image.Resampling.LANCZOS)

def tween(a,b,u):
    return a+(b-a)*u

def window(t,a,b,d=.4):
    return enter(t,a,d)*(1-enter(t,b-d,d))

def shared_time(t):
    # Map the shared shots to the camera path in the 34-second overview.
    if t<3.5:return t*3/3.5
    if t<11:
        u=(t-3.5)/7.5
        return 3+5*(.69*min(1.,u*2.55)+.31*u)
    if 18<=t<33:return 8+4*(t-18)/15
    if 132<=t<144:return t-120
    if 144<=t<148:return 24+4.5*(t-144)/4
    if t>=148:return 28.5+5.5*(t-148)/6
    return None

def stage(t):
    if 11<=t<18:return 9+(t-11)*8/7
    if 33<=t<43:return 24+(t-33)*8/10
    if 89<=t<98.5:return 32+(t-89)*7/9.5
    if 98.5<=t<111.5:return 39+(t-98.5)*9/13
    return None

class Explained(Film):
    def __init__(self,w,h,ss,k):
        super().__init__(w,h,ss,k)
        self.trace=json.loads(subprocess.check_output(['node',str(HERE/'trace.cjs')],cwd=ROOT))
        p=self.trace
        self.near=p['pairs']['near']
        self.names={int(j['original_position'])-1:j['design'] for j in self.jobs}
        self.comparison=[self.near['a'],*p['nearest'][:2],p['pairs']['far']['b']]
        self.routes=[p['from4'],p['runs'][0],p['winner']]
        assert len(set(j for run in self.routes for j in run['greedy'][:5]))==15
        self.swap=p['example']
        assert (self.swap['lo'],self.swap['hi'])==(4,6)
        assert list(self.ids)==p['winner']['refined']
        self.before=self.swap['before'][3:8]
        self.after=self.swap['after'][3:8]

        self.groups=g=json.loads(subprocess.check_output(['node',str(HERE/'group_trace.cjs')],cwd=ROOT))
        assert g['selected']['k']==5
        # Preserve the input order both between clusters and within each cluster.
        families=sorted((sorted(ids) for ids in g['selected']['groups']),key=lambda ids:ids[0])
        label={i:j for j,ids in enumerate(families) for i in ids}
        assert all(len(set(self.rows[i] for i in ids))==1 for ids in families)
        grouped=[i for ids in families for i in ids]
        self.total_paths=[p['original']['greedy'],grouped,p['runs'][0]['greedy'],p['winner']['refined']]
        self.changes_by_plan=[sum(label[i]!=label[j] for i,j in zip(path,path[1:])) for path in self.total_paths]
        self.leaves=g['merges'][-1]['leaves']
        self.costs=[np.array([p['minutes'][i][j] for i,j in zip(r,r[1:])]) for r in self.total_paths]
        self.projected={}
        self.strips=[]

    def strip(self,r):
        """Render one complete candidate as a row of 35 real, silver CAD solids."""
        self.m[:,4,3]=0
        self.m[:,3,3]=-3.
        self.cam[7]=0
        shot(self.cam,12,0,0,.024,dark=1,floor=0,light=(-.44,-.63,.91,.53),exposure=1.17)
        for j,i in enumerate(self.total_paths[r]):
            self.place(i,((410+28*j-960)/160,0,(540-(298+183*r))/160.),
                       ([26,33,24,48,14][self.rows[i]],0,self.yaw[i]),.153)
        return self.cam,self.m

    def prepare(self,renderer):
        # Render each alternative independently so one solid can appear in four
        # different positions. Cache only the horizontal region that changes.
        for row in range(4):
            im=Image.fromarray(renderer.render(*self.strip(row)))
            r=im.width/1920
            top=round((266+row*183)*r)
            self.strips.append((top,im.crop((0,top,im.width,top+round(64*r)))))
    def studio(self,i,x,diameter,yaw=0,rise=0.,travel=0.):
        # Place an object on the light studio floor. The front and back lanes of
        # the 2-opt shot are separated in depth as well as screen space.
        z=diameter*.5*self.dim[i,2]/max(self.dim[i])
        self.place(i,((x-960)/160,travel,z+rise+.005),(0,0,yaw),diameter)
        self.projected[i]=project(self.cam,self.m[i,3,:3])

    def scene(self,t):
        c,m=self.cam,self.m
        c[7]=0

        real=t
        shared=shared_time(real)
        if shared is not None:
            c,m=super().scene(shared)
            if 18<=real<33:
                shot(c,9.5,0,0,.09,offset=(.222,.025),dark=1,floor=0,
                     dof=.78,light=(-.57,-.6,.75,.51))
            return c,m
        t=stage(real)
        if t is None:t=49.
        m[:,:3,:3]=np.eye(3)*self.scale[:,None,None]
        m[:,3,:3]=0
        m[:,4,3]=0
        m[:,3,3]=-3.
        self.projected={}
        if t<17:
            u=(t-9)/8
            v=.7*slow(u)+.3*u
            shot(c,3.48+.69*v,0,32+6*u,.174,offset=(.195,.026),
                 dark=1,floor=0,dof=.92,light=(-.62,-.63,.92,.47))
            self.place(3,(0,0,0),(-10+18*v,-18+24*v,-58+98*u),1.92)
            c[7,0]=window(t,9.5,15.89,.88)
            c[7,1]=-1.24+2.45*ease((t-9.74)/2.55)
        elif t<32:
            u=(t-24)/8
            choose=sweep((t-28.75)/1.38)
            shot(c,12.,0,27+4*u,.052,at=(0,0,.48),offset=(0,.019),light=(-.6,-.62,.96,.49))
            for j,i in enumerate(self.comparison):
                x=[279,763,1200,1630][j]+[32,-28,2,0][j]*choose
                width=[1.87,1.87,1.87,2.02][j]
                yaw=[34,-28,-24,-28][j]+(9+3*j)*(u-.5)
                self.studio(i,x,width,yaw)
        elif t<39:
            u=(t-32)/7
            shot(c,12.,0,0,.045,dark=1,floor=0,light=(-.52,-.62,.87,.55),exposure=1.04)
            for r,run in enumerate(self.routes):
                for j,i in enumerate(run['greedy'][:5]):
                    a=slow((t-32.12-r*1.11-j*.242)/.74)
                    if not a: continue
                    x=370+226*j+58*(1-a)
                    y=400+217*r+25*(1-a)
                    angles=[(22,-8,-23),(36,3,-28),(14,-11,-27)][[1,0,2][r]]
                    rot=(angles[0],angles[1],angles[2]+11*u-15*(1-a))
                    self.place(i,((x-960)/160.,0,(540-y)/160.),rot,.959*a)
        elif t<48:
            u=(t-39)/9
            turn=sweep((t-41.17)/2.76)
            self.turn=turn
            theta=pi*turn
            shot(c,12.,0,32+2*u,.048,at=(0,0,.42),offset=(0,.003),light=(-.48,-.55,.90,.46))
            for j,i in enumerate(self.before):
                width=[1.56,1.69,1.67,1.56,1.67][j]
                yaw=[26,-17,-16,-23,-15][j]+10*(u-.5)
                x=(j-2)*352
                if j in (1,3):
                    direction=2-j
                    self.studio(i,960+x*cos(theta),width,yaw+direction*sin(theta)*18,
                                sin(theta)*(.39+.304*direction),direction*(2.05-.17*direction)*sin(theta))
                else:
                    self.studio(i,960+x,width,yaw)

        elif real<57:
            u=(real-43)/14
            v=sweep((real-53.1)/1.98)
            shot(c,12,0,0,.081,floor=0,dark=1,light=(-.55,-.63,.97,.47))
            for j,i in enumerate(self.pair):
                sign=2*j-1
                x=507+sign*(224-36*v)
                self.place(i,((x-960)/160,0,.13),(27+9*u,-sign*8*(1-v),sign*(31-17*u)),2.04)
        elif real<68.5:
            u=(real-57)/11.5
            v=sweep((real-64.55)/1.94)
            shot(c,12,0,0,.067,floor=0,dark=1,light=(-.48,-.64,.86,.51))
            for j,i in enumerate([3,6,9]):
                x=tween([343,791,1534][j],[559,960,1361][j],v)
                self.place(i,((x-960)/160,0,.105),(28+6*u,-3+j*2,(1-j)*16-13+16*u),1.82)
        elif real<79:
            # For this candidate cut, compare the carry loop to the six
            # remaining lids, then the nearest other cluster of seven stands.
            u=real-68.5
            cut=self.groups['selected']
            point=cut['points'][3]
            own=[i for i in cut['groups'][point['group']] if i!=3]
            near=cut['groups'][point['neighbor']]
            assert len(own)==6 and all(self.rows[i]==1 for i in own)
            assert len(near)==7 and all(self.rows[i]==2 for i in near)
            shot(c,12.,0,0,.037,dark=1,floor=0,exposure=1.13)
            self.place(3,((310-960)/160,0,.25),(30+4*slow(u/10),0,16-3*u),1.95)
            for r,group in enumerate((own,near)):
                for col,i in enumerate(group):
                    a=slow((u-.58-r*1.68-.085*col)/.63)
                    if not a:continue
                    x=655+col*126
                    y=393+226*r+14*(1-a)
                    self.place(i,((x-960)/160,0,(540-y)/160),
                               (33 if not r else 24,0,self.yaw[i]+4*u/10),.665*a)
        elif real<89:
            shot(c,12.,0,0,.024,dark=1,floor=0,exposure=1.12)
            for j,i in enumerate(self.leaves):
                fade=slow((real-79.-.009*j)/.42)
                if fade>0:
                    self.place(i,((110+50*j-960)/160,0,-.603),
                               ([24,34,25,52,14][self.rows[i]],0,self.yaw[i]),.274*fade)
        elif real<120:
            u=(real-111.5)/8.5
            shot(c,12,0,0,.035,dark=1,floor=0,exposure=1.12)
            for j,i in enumerate(self.ids):
                a=slow((real-111.76-j*.061)/.52)
                if not a:continue
                xx=960+(j%7-3)*222
                yy=405+(j//7)*111
                self.place(i,((xx-960)/160,0,(540-yy)/160),
                          ([19,33,17,42,12][self.rows[i]],0,self.yaw[i]+7*u),.537*a)
        else:
            shot(c,12,0,0,.024,dark=1,floor=0,light=(-.44,-.63,.91,.53),exposure=1.17)
        return c,m

class Graphics(Titles):
    def bar(self,box,color,alpha=1.):
        x,y,w,h=box
        if w<.1 or h<.1 or alpha<=0:return
        mask=Image.new('L',(max(1,round(w*self.r)),max(1,round(h*self.r))),round(255*alpha))
        self.stamp(mask,x,y,1,color)

    def centered(self,txt,x,y,sz,opacity,color=INK,weight=510,space=None,rise=12):
        self.line(txt,x,y,sz,weight,opacity,color,space,True,rise)

    def arrow(self,x1,x2,y,a,color=INK,weight=3.5):
        if a<=0 or x2-x1<6:return
        x=x1+(x2-x1)*a
        h=min((x-x1)*.38,3.3*weight)
        scale=self.r*3
        left,top=x1-6,y-h-6
        mask=Image.new('L',(int((x-x1+12)*scale),int((h*2+12)*scale)))
        pen=ImageDraw.Draw(mask)
        for pts in [[(x1,y),(x,y)],[(x-h,y-h),(x,y),(x-h,y+h)]]:
            pen.line([((i-left)*scale,(j-top)*scale) for i,j in pts],
                     fill=255,width=max(1,round(scale*weight)),joint='curve')
        self.stamp(mask.resize((max(1,round(mask.width/3)),max(1,round(mask.height/3))),
                               Image.Resampling.LANCZOS),left,top,a,color)

    def label(self,text,x,y,op,dark=True,center=False):
        self.line(text,x,y,28,581,op,ALU if dark else SLATE,3.75,center,rise=10)

    def math(self,tex,x,y,size,opacity=1.,color=PAPER):
        if opacity<=.001:return
        glyphs=expression(tex,size,self.r)
        self.stamp(glyphs,x,y-glyphs.height/(2*self.r)+12*(1-opacity),opacity,color,True)

    def intro(self,t,f):
        self.line('35',105,175,158,530,enter(t,5.42,.45),INK,-9.)
        self.line('STEP models',110,331,49,533,enter(t,5.61,.45),INK,-1.62)
        self.line('25 family changes',110,412,36,435,enter(t,5.84,.45),SLATE,-.83)
        a=enter(t,6.34,.55)
        self.bar((110,503,345*a,2),SLATE,a*.45)
        self.line('Each part has 34 partners.',110,562,32,475,a,SLATE,-.72)
        self.line('Count each pair once.',110,617,32,475,enter(t,7,.45),SLATE,-.72)
        self.math(r'\frac{35\times34}{2}',203,755,58,enter(t,7.48,.46),INK)
        self.math(r'=\,595',381,755,62,enter(t,8.21,.54),INK)
        self.line('unique pairs',111,864,38,459,enter(t,8.38,.49),SLATE,-1.)

    def geometry(self,t,f):
        p=f.trace['features'][f.near['a']]
        self.label('P-004.STEP     /     CARRY LOOP LID',107,108,enter(t,9,.4))
        self.line('Measure each part',103,190,73,543,enter(t,9.17,.52))
        self.line('Turn the surface into triangles.',106,301,40,416,enter(t,9.55,.58),ALU,-.96)
        self.bar((107,397,671,2),ALU,.43*enter(t,9.89,.66))
        for j,(label,value) in enumerate([('Surface area',f"{p['area']/100:.1f} cm²"),
                                          ('Volume',f"{p['volume']/1000:.1f} cm³")]):
            y=451+72*j
            a=enter(t,10.32+.38*j,.52)
            self.line(label,107,y,38,425,a,ALU,-1)
            self.line(value,468,y,38,545,a,PAPER,-1)
        self.line('21 shape features',107,674,38,453,enter(t,11.6,.45),PAPER,-1.)
        self.line('Each bar shows one surface measurement.',107,749,32,419,enter(t,12.25,.45),ALU,-.7)
        vals=p['signature']
        for j,v in enumerate(vals):
            a=enter(t,11.87+j*.065,.68)
            h=3+119*v/max(vals)
            self.bar((107+j*31.9,956-a*h,21,a*h),PAPER,a*.92)

    def similarity(self,t,f,c,m):
        self.socket(c,m,f,shared_time(t))
        u=t-18
        self.label('GEOMETRIC SIMILARITY',95,92,enter(u,0,.4))
        self.line('How similar are the lids?',91,162,65,533,enter(u,.15,.47))
        self.line('Multiply each match by its weight.',94,268,39,415,enter(u,.65,.45),ALU,-1.)
        self.bar((94,364,757,2),ALU,.47*enter(u,1.12,.47))
        for label,x in [('Feature',94),('Match',444),('Weight',634),('Points',790)]:
            self.line(label,x,412,32,452,enter(u,1.3,.51),ALU,-.76,x!=94)
        w=f.trace['weights']
        scores=[]
        for i,(key,name) in enumerate([('shape','Shape'),('scale','Size'),('compactness','Compactness')]):
            y=496+85*i
            a=enter(u,1.88+.72*i,.5)
            b=enter(u,4.11+1.28*i,.48)
            d=enter(u,4.65+1.28*i,.54)
            match=(1-f.near[key])*100
            scores.append(match*w[key])
            self.line(name,94,y,36,447,a,PAPER,-1.)
            self.centered(f'{match:.2f}%',444,y,36,a,PAPER,474,-1.)
            self.centered('×',546,y+2,33,b,ALU)
            self.centered(f'{w[key]*100:.0f}%',634,y,36,b,PAPER,491,-.88)
            self.math(r'\approx',713,y+14,31,d,ALU)
            self.centered(f'{scores[-1]:.2f}',790,y,37,d,PAPER,580,-.86)
        end=enter(u,7.85,.58)
        self.bar((94,756,757*end,2),ALU,.5*end)
        for i,val in enumerate(scores):
            b=enter(u,8.05+.46*i,.31)
            k=ease((u-8.05-.46*i)/.76)
            self.bar((727,538+85*i,124,2.6),PAPER,window(u,7.94+.46*i,8.82+.46*i,.24)*.85)
            self.centered(f'{val:.2f}',155+i*177,tween(850,823,k),39,b,PAPER,486,-.91,rise=0)
            if i:self.centered('+',63+i*177,824,34,b*k,ALU)
        self.math(r'=',610,838,41,enter(u,9.74,.43))
        self.centered(f"{100*f.near['similarity']:.2f}%",747,815,53,enter(u,9.97,.58),PAPER,586,-1.84)
        self.line('A perfect match scores 100%.',94,927,36,423,enter(u,10.72,.49),ALU,-.82)
        self.centered('Both fit a 90 mm opening.',1385,854,39,window(u,.62,5.88,.53),ALU,428,-.92)
        self.math(r'\mathrm{Size}=\sqrt{\mathrm{surface\ area}}',1385,853,45,window(u,5.96,11.22,.42),ALU)
        self.math(r'\mathrm{Compactness}=\mathrm{volume}\div\mathrm{size}^3',1385,940,45,window(u,6.35,11.22,.42),ALU)
        for i in f.pair:
            x=project(c,m[i,3,:3])[0]
            self.centered(f.names[i],x,858,39,enter(u,11.26,.46),ALU,450,-.94)

    def choice(self,t,f):
        u=t-33
        self.centered('How long does a changeover take?',960,67,69,enter(u,0,.41),INK,548)
        self.centered('The demo assumes 6 minutes for a 0% match.',960,177,39,enter(u,.49,.55),SLATE,431,-.87)
        ids=f.comparison
        for j,i in enumerate(ids):
            x=f.projected[i][0]
            self.centered(f.names[i],x,679,43,enter(u,.37+.18*j,.52),INK,541,-1.5)
            cost=f.trace['minutes'][ids[0]][i]
            sim=1-cost/f.trace['weights']['minutes']
            desc='Current part' if not j else f'{sim*100:.2f}% match'
            self.centered(desc,x,747,34,enter(u,.94+.23*j,.54),SLATE,428,-.79)
            if j:
                desc=f'{round(cost*60)} s' if cost<1 else f'{cost:.2f} min'
                self.centered(desc,x,819,57,enter(u,4.7+.66*j,.51),INK,590 if j==1 else 456,-2)
        a=enter(u,6.75,.5)
        x=(f.projected[ids[0]][0]+f.projected[ids[1]][0])*.5
        self.arrow(x-34,x+34,494,a,INK,4)
        self.centered('Shortest setup',f.projected[ids[1]][0],288,34,enter(u,6.91,.48),INK,546,-.89)
        self.centered('Setup time = 6 min × (100% − match)',960,944,48,window(u,1.83,4.6,.44),INK,491,-1.23)
        self.centered('Flip top',370,944,43,enter(u,4.67,.48),SLATE,448,-1.02)
        self.math(r'6\ \mathrm{min}\times(100\%-96.04\%)=6\ \mathrm{min}\times3.96\%\approx14\ \mathrm{s}',
                  1117,962,48,enter(u,4.72,.55),INK)

    def distance(self,t,f,c,m):
        u=t-43
        self.label('HIERARCHICAL CLUSTERING',964,91,enter(u,0,.42))
        self.line('How close are these lids?' if len(f.ids)>35 else 'Which pair merges first?',960,165,71,530,enter(u,.15,.55))
        self.line('Smaller distances mean closer matches.',964,272,39,429,enter(u,.61,.47),ALU,-.87)
        i,j=f.pair
        g=f.groups
        self.line('Geometry gap',964,395,38,463,enter(u,1.07,.5),ALU,-1.05)
        self.line('100% − 96.04% = 3.96%',1310,395,38,513,enter(u,1.51,.49),PAPER,-1.12)
        self.line('Box gap',964,496,38,463,enter(u,3.78,.48),ALU,-1.05)
        self.math(r'\frac{0\%+0\%+2.05\%}{3}\approx0.68\%',1534,515,43,enter(u,4.45,.54))
        self.bar((965,614,811,2),ALU,.5*enter(u,5.9,.41))
        self.line('Give geometry twice the weight.',965,667,39,430,enter(u,6.1,.54),ALU,-.85)
        self.math(r'\mathrm{Distance}=\frac{2\times\mathrm{geometry\ gap}+\mathrm{box\ gap}}{3}',
                  1372,828,50,window(u,6.58,9.17,.48))
        self.math(r'\mathrm{Distance}=\frac{2\times3.96\%+0.68\%}{3}',1293,829,51,enter(u,9.24,.52))
        self.math(r'\approx%.1f\%%'%(100*g['blended'][i][j]),1691,829,63,enter(u,10.16,.52))
        self.centered('Compare the three outer dimensions.',504,118,38,enter(u,2.52,.45),PAPER,468,-.87)
        self.math(r'\mathrm{Height\ gap}=\frac{54.10-52.99}{54.10}\approx2.05\%',506,232,46,enter(u,3.15,.49),ALU)
        for i in f.pair:
            x=project(c,m[i,3,:3])[0]
            dims=sorted(f.dim[i],reverse=True)
            self.centered(f.names[i],x,745,40,enter(u,.22,.5),PAPER,491)
            self.centered(f'{dims[0]:.0f} × {dims[1]:.0f} × {dims[2]:.2f} mm',x,810,31,
                          enter(u,1.92,.49),ALU,415,-.68)
        b=enter(u,10.49,.58)
        self.bar((507-394*b,897,788*b,2),ALU,b*.65)
        self.centered('Smaller gaps bring designs together.' if len(f.ids)>35 else 'These two are closest out of 595 pairs.',507,935,37,b,PAPER,496,-.9)

    def linkage(self,t,f,c,m):
        u=t-57
        self.centered('Should the straw lid join the pair?',960,50,66,enter(u,0,.45),PAPER,531)
        ids=[3,6,9]
        xs=[project(c,m[i,3,:3])[0] for i in ids]
        a=window(u,.31,8.15,.54)
        grow=sweep((u-7.55)/1.94)
        for j,i in enumerate(ids):
            self.centered('ABC'[j]+'   '+f.names[i],xs[j],680,35,enter(u,.16,.41),PAPER,454,-.87)
        # Trace both distances from the current cluster to the straw lid.
        distances=[f.groups['blended'][i][9] for i in ids[:2]]
        for j,val in enumerate(distances):
            h=152-103*j
            portion=np.linspace(0,slow((u-.47-j*.85)/1.24),64)
            start=xs[j]
            arc=np.stack([start+(xs[-1]-start)*portion,374-h*4*portion*(1-portion)],1)
            if a>.01:self.paths([(arc,2.8,a*.82)])
            self.centered(f'{val:.2%}',(start+xs[-1])/2,305-h,41,
                          window(u,1.02+.92*j,7.99,.48),PAPER,543,-.95)
        for j in range(2):
            x1,x2=xs[j],xs[j+1]
            self.bar((x1,750,x2-x1,3),PAPER,enter(u,.16,.43) if j==0 else grow)
        for i,x in enumerate(xs):
            self.bar((x-1,733,3,20),PAPER,enter(u,.16,.42) if i<2 else grow)
        height=sum(distances)/2
        self.centered('Average the distances from C to both lids in the group.',960,804,40,enter(u,1.26,.45),ALU,427,-.83)
        self.math(r'\mathrm{Group\ distance}=\frac{\mathrm{A\ to\ C}+\mathrm{B\ to\ C}}{2}',960,955,57,window(u,2.92,5.14,.43))
        self.math(r'\mathrm{Group\ distance}=\frac{4.67\%+3.79\%}{2}',838,954,59,enter(u,5.15,.49))
        self.math(r'=%.2f\%%'%(100*height),1370,951,65,enter(u,6.28,.51))
        self.centered('Merge the closest groups, then update the averages.' if len(f.ids)>35 else 'At step 4, this is the smallest average. The three lids merge.',960,230,43,enter(u,8.11,.56),PAPER,456,-1.06)

    def fit(self,t,f):
        u=t-68.5
        cut=f.groups['selected']
        point=cut['points'][3]
        self.line('Does this lid fit its group?',93,68,72,531,enter(u,0,.42))
        self.line('Try five groups. Compare the lid to its own group and the nearest other group.',97,180,38,418,enter(u,.22,.44),ALU,-.86)
        self.centered('Carry loop',310,686,39,enter(u,.26,.46),PAPER,492,-.89)
        self.bar((542,283,2,440),ALU,.37*enter(u,.48,.48))
        for row,(caption,measure) in enumerate([(f'{len(cut["groups"][point["group"]])-1} other lids','a'),(f'{len(cut["groups"][point["neighbor"]])} '+f.names_other if hasattr(f,'names_other') else '7 phone stands','b')]):
            y=393+row*226
            a=enter(u,.55+1.68*row,.42)
            self.line(('Own group' if not row else 'Nearest other group')+'  /  '+caption,643,y-111,34,491,a,PAPER,-.63)
            self.line('Mean distance',1553,y-95,32,430,a,ALU,-.85)
            self.line(f"{point[measure]:.2%}",1550,y-5,56,551,enter(u,1.34+1.68*row,.55),PAPER,-1.98)
        self.bar((98,767,1717,2),ALU,.37*enter(u,3.44,.45))
        self.line('Silhouette score',97,826,43,526,enter(u,3.59,.43),PAPER,-1.11)
        self.line('Higher means a better fit.',98,909,34,435,enter(u,4.05,.45),ALU,-.64)
        self.math(r'\frac{\mathrm{other\ distance}-\mathrm{own\ distance}}{\mathrm{larger\ distance}}',
                  899,891,55,enter(u,4.71,.52))
        self.math(r'\approx\frac{%.2f\%%-%.2f\%%}{%.2f\%%}'%(100*point['b'],100*point['a'],100*max(point['a'],point['b'])),1386,891,57,enter(u,6.08,.51))
        self.math(r'\approx%.3f'%point['s'],1682,888,64,enter(u,7.26,.48))

    def tree(self,t,f):
        u=t-79
        self.line('How many groups?',96,66,70,543,enter(u,0,.38))
        self.line('Each branch crossing the line forms one group.',100,179,36,416,enter(u,.58,.5),ALU,-.68)
        self.line(f'Average the {len(f.ids)} silhouette scores for each cut.',100,236,36,416,enter(u,1.71,.52),ALU,-.68)
        self.math(r'\mathrm{Mean\ score}=\frac{\mathrm{sum\ of\ %d\ scores}}{%d}'%(len(f.ids),len(f.ids)),1448,173,54,enter(u,2.37,.55))
        merges=f.groups['merges']
        cuts=f.groups['cuts']
        def y_at(d):
            return 596-702*d
        n=len(f.ids)
        nodes={p:(110+1700*j/(n-1),596) for j,p in enumerate(f.leaves)}
        # Compare neighboring cuts before settling on the highest silhouette.
        selected=6 if u<5.57 else (4 if u<6.94 else 5)
        levels={k:.5*(merges[n-1-k]['height']+merges[n-k]['height']) for k in (4,5,6)}
        y=tween(y_at(levels[6]),y_at(levels[4]),ease((u-5.4)/.4))
        y=tween(y,y_at(levels[5]),ease((u-6.8)/.48))
        for j,merge in enumerate(merges):
            l,r=nodes[merge['leftNode']],nodes[merge['rightNode']]
            z=y_at(merge['height'])
            x=(l[0]+r[0])/2
            nodes[merge['node']]=(x,z)
            a=ease((u-.35-3.1*j/(n-1))/.46)
            k=.38 if z<y and u>4.08 else .9
            if a<=0:continue
            for bx,by in [l,r]:
                vis=min(a*1.45,1.)
                ht=(by-z)*vis
                self.bar((bx-1.6,by-ht,3.2,ht+1),PAPER,k*vis)
                if z<y and by>y and u>4.08:
                    self.bar((bx-1.6,y,3.2,by-y+1),PAPER,.84)
            self.bar((l[0]-1.5,z-1.5,r[0]-l[0]+3,3.3),PAPER,k*ease((a-.58)/.42))
        onset=enter(u,3.74,.46)
        if onset>0:
            for x in range(80,1844,26): self.bar((x,y-1.5,16,3),PAPER,.9*onset)
        self.centered('Mean silhouette score',960,709,37,enter(u,2.86,.5),ALU,418,-.87)
        for j,cut in enumerate(cuts):
            x=960+(j-(len(cuts)-1)*.5)*249
            emph=cut['k']==selected and u>4.06
            a=enter(u,3.21+.092*j,.38)
            self.centered(str(cut['k'])+' groups',x,795,33,a,PAPER if emph else ALU,587 if emph else 423,-.55)
            self.centered(f"{cut['score']:.3f}",x,859,55,a,PAPER if emph else ALU,618 if emph else 392,-1.68)
            if emph:self.bar((x-84,938,168,4),PAPER,a)
        self.centered('Five groups give the highest average score.',960,968,37,enter(u,7.28,.46),PAPER,521,-.52)

    def starts(self,t,f):
        self.centered('Which part should go first?',960,66,72,enter(t,32,.4),PAPER,537)
        self.centered('Try every start. At each step, add the unused part with the shortest setup time.',
                      960,175,38,enter(t,32.18,.45),ALU,429,-.84)
        for x,name in [(162,'START'),(822,'FIRST FIVE JOBS'),(1638,'ALL 35 JOBS')]:
            self.label(name,x,272,enter(t,32.31,.42),True,True)
        for r,run in enumerate(f.routes):
            y=400+r*217
            at=32.12+1.11*r
            self.centered(f.trace['ids'][run['start']],162,y-18,43,enter(t,at,.51),PAPER,503,-.9)
            for j in range(4):
                self.arrow(471+226*j,495+226*j,y,enter(t,at+.29+.242*j,.4),ALU,2.8)
            self.centered('…',1404,y-4,38,enter(t,at+1.42,.41),ALU,500,1)
            self.centered(f"{run['greedyMinutes']:.2f} min",1638,y-20,50,enter(t,at+1.64,.5),PAPER,479,-1.78)
        self.centered('Nearest neighbor search   /   3 of 35 starting points shown',960,960,36,enter(t,35.21,.53),ALU,441,-.79)

    def improve(self,t,f):
        self.label('ROUND 2     /     2-OPT INSIDE THE CUP LID FAMILY' if len(f.ids)>35 else '2-OPT     /     EXAMPLE FROM THE ORIGINAL ORDER',960,65,enter(t,39,.35),False,True)
        a=window(t,39.07,42.73,.43)
        self.centered('Reverse the middle three jobs',960,150,74,a,INK,544)
        self.centered('Only the two outer links change cost',960,150,72,enter(t,42.75,.55),INK,544)
        k=window(t,39.17,41.57,.37)
        n=enter(t,43.73,.41)
        for j,i in enumerate(f.before):
            x,y=f.projected[i]
            label=f.trace['ids'][i]
            self.centered(label,x,691,38,enter(t,39.13,.45) if j in (0,4) else k+n,INK,540,-.83)
        move=f.swap
        for j in range(4):
            x=432+352*j
            outside=j in (0,3)
            self.arrow(x-26,x+26,538,k+n,INK if outside else (149,155,165),4.1 if outside else 2.9)
            if outside:
                i=0 if j==0 else 1
                for state,opacity in [('oldEdges',k),('newEdges',n)]:
                    self.centered(f'{move[state][i]:.2f} min',x,336,40,opacity,INK,530,-1.)
        self.centered('In this model, switching from A to B costs the same as switching from B to A.',960,802,36,window(t,39.26,43.74,.44),SLATE,423,-.79)
        self.centered('Time saved',336,796,39,enter(t,43.76,.42),SLATE,472,-.91)
        self.math(r'(%.2f+%.2f)-(%.2f+%.2f)\approx%.2f\ \mathrm{min}'%(*move['oldEdges'],*move['newEdges'],move['gain']),1100,814,54,enter(t,43.86,.55),INK)
        self.line('All 16 lids' if len(f.ids)>35 else 'Total for 35 jobs',368,946,39,467,enter(t,39.53,.45),SLATE,-.88)
        self.centered(f"{move['beforeMinutes']:.2f} min",895,930,62,enter(t,39.67,.52),SLATE,475,-2.1)
        self.arrow(1093,1163,953,enter(t,44.71,.43),INK,4.55)
        self.centered(f"{move['afterMinutes']:.2f} min",1363,930,62,enter(t,44.95,.57),INK,582,-2.1)

    def sum_route(self,t,f):
        t=83+(t-111.5)*7/8.5
        self.line('35 jobs, 34 changeovers',104,68,73,537,enter(t,83,.37))
        self.line('Add every setup time, including the move from one row to the next.',107,183,39,424,enter(t,83.32,.47),ALU,-.87)
        self.math(r'\mathrm{Total}=t_{1,2}+t_{2,3}+\cdots+t_{34,35}',1455,105,49,enter(t,83.71,.49))
        costs=f.costs[-1]
        cursor=clamp((t-85.29)/3.04)*34
        step=int(cursor)
        for i in range(35):
            x=960+(i%7-3)*222
            y=405+(i//7)*111
            if i%7<6:
                self.arrow(x+76,x+145,y,enter(t,83.58+i*.061,.38),
                           PAPER if i<step else (120,131,145),3.4)
            if i%7==0:
                self.line(f'{i+1:02} – {i+7:02}',110,y-11,28,467,enter(t,83.27+i*.061,.48),ALU,.2)
            if i%7==6:
                self.centered(f'{sum(costs[:i]):.2f} min',1771,y-13,30,enter(t,85.24+i*.089,.27),PAPER,476,-.61)
        self.line('Running total',1669,326,28,462,enter(t,84.88,.42),ALU,-.58)
        self.bar((113,299,1697,3),ALU,.35*enter(t,83.24,.47))
        self.bar((113,299,1697*cursor/34,3),PAPER)
        self.line('Total setup',111,981,34,428,enter(t,85.15,.39),ALU,-1.)
        self.line(f"{sum(costs[:step]):.2f} min",336,963,58,575,enter(t,85.18,.39),PAPER,-1.79)
        self.centered('Keep the order with the lowest total found.',1348,975,39,enter(t,87.13,.51),PAPER,487,-.9)

    def compare(self,t,f):
        t-=30
        self.line('Same 35 parts. Four ways to run them.',100,72,71,528,enter(t,90,.38))
        for x,txt in [(197,'ORDER'),(880,'34 CHANGEOVERS'),(1499,'SWITCHES'),(1727,'SETUP')]:
            self.line(txt,x,193,25,572,enter(t,90.13,.38),ALU,2.18,True,9)
        labels=['File order','Groups only','Nearest neighbor','35 starts + 2-opt']
        notes=['P-001 to P-035','File order in each group','Start at P-001','Lowest total found']
        for j,(top,strip) in enumerate(f.strips):
            y=298+183*j
            at=90.11+[0,.95,3.16,5.98][j]
            a=enter(t,at,.52)
            if a<=0:continue
            self.line(labels[j],84,y-11,34,564,a,PAPER,-1.22)
            self.line(notes[j],85,y+44,25,398,a,ALU,-.51)
            sweep_amount=slow((t-at)/1.38)
            w=int((391+1005*sweep_amount)*self.r)
            # Restore the original pixels from the pass dedicated to this order.
            start=round(391*self.r)
            if w>start:self.img.paste(strip.crop((start,0,w,strip.height)),(start,top))
            for k,value in enumerate(f.costs[j]):
                b=enter(t,at+.024*k+.17,.33)
                height=b*float(value)*27
                self.bar((417+k*28,y+106-height,17.5,height),PAPER,.83*b)
            self.bar((400,y+109,975,1.9),ALU,.63*a)
            q=enter(t,at+.48,.49)
            self.centered(str(f.changes_by_plan[j]),1499,y+17,53,q,ALU,442,-1.46)
            self.centered(f'{sum(f.costs[j]):.2f} min',1727,y+20,48,q,PAPER,593 if j==3 else 464,-1.38)
        self.centered('Taller bars mean longer setup times. A switch means changing product families.',
                      960,989,33,window(t,90.54,97.56,.48),ALU,423,-.61)
        saved=sum(f.costs[1])-sum(f.costs[-1])
        self.centered(f'With the same 4 family switches, the last plan saves {saved:.2f} min over grouping alone.',
                      960,986,36,enter(t,97.59,.54),PAPER,488,-.74)

    def compose(self,t,f,c,m):
        if t<3.5:super().compose(shared_time(t),f,c,m)
        elif t<11:self.intro(t,f)
        elif t<18:self.geometry(stage(t),f)
        elif t<33:self.similarity(t,f,c,m)
        elif t<43:self.choice(t,f)
        elif t<57:self.distance(t,f,c,m)
        elif t<68.5:self.linkage(t,f,c,m)
        elif t<79:self.fit(t,f)
        elif t<89:self.tree(t,f)
        elif t<98.5:self.starts(stage(t),f)
        elif t<111.5:self.improve(stage(t),f)
        elif t<120:self.sum_route(t,f)
        elif t<132:self.compare(t,f)
        else:super().compose(shared_time(t),f,c,m)
