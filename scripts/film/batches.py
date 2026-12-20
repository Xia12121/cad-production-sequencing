"""Reproduce the 56-second, music-only demonstration of multi-batch planning."""
import json
from math import cos, sin, pi
from pathlib import Path
import subprocess
import sys
import os
import numpy as np
import imageio_ffmpeg
from PIL import Image
from direction import Film, shot, sweep, slow, clamp
from film_motion import make_paths
from metal_scene import ROOT, BUILD, Renderer
from titles import enter, INK, SLATE, PAPER, ALU
from explain import Graphics, window

LENGTH, FPS = 56, 60
MOVIE = ROOT/'batches-1080p.mp4'
SCORE = BUILD/'batches-score.wav'
PROGRAM = ROOT/'scripts'/'batches_score.py'
COLOR_AT = 20.5
FIRST_MOVE = 7
STEP = 2.25

def plan():
    script = """const runs=require('./src/runs.js');
const {parts}=require('./samples/demo.json');
process.stdout.write(JSON.stringify(runs.plan(parts,{},6,3).report))"""
    return json.loads(subprocess.check_output(['node','-e',script],cwd=ROOT))

def movement(t):
    u=max(0.,(t-FIRST_MOVE)/STEP)
    return min(6,1+int(u)) if t>=FIRST_MOVE else 0,clamp((u-min(5,int(u)))*STEP/1.53)

class Batches(Film):
    def __init__(self,w,h,ss=2,k=5):
        super().__init__(w,h,ss,k)
        self.result=plan()
        self.history=self.result['trace']
        self.routes=[np.array([int(p[2:])-1 for p in step['order']]) for step in self.history]
        assert np.array_equal(self.routes[-1],self.ids)
        self.schedules=[self.result[k] for k in ('baseline','repeat','best')]
        assert [p['direction'] for p in self.schedules[2]['blocks']]==['Forward','Reverse','Forward']
        self.join=self.schedules[1]['blocks'][1]['boundaryMinutes']
        self.centers=[]
        for row in self.routes:
            y,x=divmod(row.argsort(),7)
            self.centers.append(np.column_stack(((x-3)*2.16,(2-y)*2.10,self.z)))
        self.flights=[None]
        for a,b in zip(self.centers,self.centers[1:]):
            self.flights.append(make_paths(a,b,self.rad,[0,0,1]) if not np.array_equal(a,b) else None)
        self.strips=[]

    def reset(self,dark=1,paint=False):
        self.cam[7]=0
        self.m[:,4,3]=0
        self.m[:,3,3]=3. if paint else -3.
        shot(self.cam,12.,0,0,.035,dark=dark,floor=0,light=(-.56,-.57,.88,.54),exposure=1.14)

    def at(self,i,x,y,width,turn=0,depth=0):
        angle=[26,34,19,45,9][self.rows[i]]
        self.place(i,((x-960)/160.,depth,(540-y)/160.),(angle,0,self.yaw[i]+turn),width/160)

    def grid(self,t):
        n,u=movement(t)
        self.reset(dark=0)
        shot(self.cam,28.35,0,0,.058,dark=0,floor=0,offset=(.196,.004),light=(-.5,-.65,.93,.51))
        points=self.flights[n](u) if self.flights[n] else self.centers[n]
        for i,(x,y,z) in enumerate(points):
            ang=[24,32,19,47,10][self.rows[i]]
            turn=self.yaw[i]+sin(pi*u)*13*(1-2*(i%2)) if self.flights[n] else self.yaw[i]
            self.place(i,(x,.37-z,y),(ang,0,turn))
            when=COLOR_AT+.16*self.rows[i]+.04*self.cols[i]
            if t>=when:self.m[i,3,3]=min(2.5,(t-when)/.45*2.3-1.15)

    def strip(self,row,u):
        self.reset(paint=True)
        # Stagger the half-turn of each pair along nested arcs in depth.
        shot(self.cam,12.,0,0,.08,dark=1,floor=0,offset=(.041,0),
             light=(-.5,-.5,.95,.55),exposure=1.14)
        for j,i in enumerate(self.ids):
            dx=(j-17)*38.4
            theta=pi*sweep(u+.42*(abs(dx)/652.8-.5)*4*u*(1-u))
            x=960+dx*cos(theta)
            y=356+181*row+76*(dx/660)*sin(theta)
            self.at(i,x,y,31.8 if self.rows[i]!=4 else 47.5,13*sin(theta),dx*sin(theta)/160.)
    def prepare(self,renderer):
        for i in range(3):
            self.strip(i,0)
            frame=Image.fromarray(renderer.render(self.cam,self.m))
            r=frame.width/1920.
            top=round((280+181*i)*r)
            self.strips.append((top,frame.crop((0,top,frame.width,top+round(150*r)))))

    def render(self,renderer,t):
        def frame():
            return Image.fromarray(renderer.render(self.cam,self.m)).copy()
        if t<5:
            self.reset()
            k=.7*slow(t/5)+.3*t/5
            self.at(self.ids[-1],1118-16*k,493,804-87*k,40*k-13)
            self.at(self.ids[0],1585-52*k,676,524-74*k,17-40*k,-.26)
            return frame()
        if t<23:
            self.grid(t)
            return frame()
        if t<31 or 39<=t<48:
            self.strip(1,clamp((t-40)/4))
            img=frame()
            for j in (0,2):
                top,pixels=self.strips[j]
                img.paste(pixels,(0,top))
            return img
        if t<39:
            # Two independent instances of the same STEP file share one studio.
            self.reset(dark=0,paint=True)
            self.at(self.ids[-1],550,459,401,-9+3*(t-31))
            img=frame()
            self.reset(dark=0,paint=True)
            out=sweep((t-34.44)/.57)
            back=sweep((t-34.98)/.65)
            if t<35:
                self.at(self.ids[0],1370+888*out,463,448,12+19*out)
            else:
                self.at(self.ids[-1],1370+888*(1-back),459,401,14-20*back)
            right=frame()
            mid=img.width//2
            img.paste(right.crop((mid,0,img.width,img.height)),(mid,0))
            return img
        self.cam[7]=0
        super().scene(28.5+5.5*(t-48)/8)
        return frame()

class Pages(Graphics):
    def draw(self,t,f):
        totals=f.schedules
        a,b,c=[s['minutes'] for s in totals]
        if t<5:
            self.label('CONTINUOUS PRODUCTION',120,224,1)
            self.line('What happens',115,345,99,543,1)
            self.line('after job 35?',115,470,99,543,1)
            self.line('3 batches × 35 parts = 105 jobs',121,669,47,420,enter(t,1.4,.61),ALU,-1.24)
        elif t<23:
            n,u=movement(t)
            self.label('STEP 1    /    ONE BATCH',93,92,enter(t,5,.45),False)
            self.line('Refine the order',89,167,75,554,enter(t,5.11,.52),INK)
            self.line('Keep the lowest setup time found.',95,281,35,438,enter(t,5.56,.51),SLATE,-.96)
            self.line('ROUND',95,377,24,587,enter(t,5.72,.45),SLATE,1.74)
            self.line('SETUP  /  MIN',538,377,24,587,enter(t,5.76,.45),SLATE,1.74)
            labels=['File order','Nearest neighbor','Try all starts','2-opt pass 1','2-opt pass 2','Finish 2-opt','Move one job']
            for j,step in enumerate(f.history):
                y=440+j*68
                start=FIRST_MOVE+STEP*(j-1) if j else 5.87
                k=enter(t,start,.44)
                col=INK if n==j else SLATE
                self.line('–' if not j else str(j),97,y,35,510,k,col,-1)
                self.line(labels[j],191,y,35,563 if n==j else 433,k,col,-1.1)
                self.centered(f"{step['minutes']:.2f}",628,y-2,38,k,col,621 if n==j else 478,-1.)
                self.bar((95,y+46,600*step['minutes']/f.history[0]['minutes']*k,3),col,k*.5)
            self.line('No further gain in round 6.',95,953,35,504,enter(t,19.11,.55),INK,-.8)
            self.centered('35 jobs in every round',1341,949,36,window(t,5.6,20.5),SLATE,448,-.8)
            self.centered('One batch ready to repeat',1341,949,37,enter(t,20.68,.48),INK,542,-.78)
        elif t<31 or 39<=t<48:
            linked=t>=39
            u=t-(39 if linked else 23)
            self.label('STEP 3    /    CONNECT BATCHES' if linked else 'STEP 2    /    THREE BATCHES',95,75,enter(u,0,.38))
            self.line('Reverse the middle batch' if linked else 'Repeat the same order three times',90,150,76,544,enter(u,.07,.45))
            v=sweep((t-40)/4)
            for j in range(3):
                y=356+181*j
                k=enter(u,.4+.35*j,.43)
                self.line('Batch '+str(j+1),94,y-31,38,562,k)
                forward=not (j==1 and v>.5)
                self.line('Forward' if forward else 'Reverse',94,y+25,31,433,k,ALU,-.72)
                # Production always reads left to right, even after a reversal.
                self.arrow(384,1694,y+63,k*(1-.84*sin(pi*v) if j==1 else 1.),ALU,2.3)
                if j:
                    amt=0 if linked and v==1 else f.join
                    z=enter(u,1.8+.45*j,.41) if not linked else enter(t,44,.38)
                    self.centered(f'+{amt:.2f}',1811,y-23,39,z,PAPER,545,-1.2)
                    self.centered('min',1811,y+27,27,z,ALU,452,-.5)
            if not linked:
                self.centered(f'Two restarts add {b-c:.2f} minutes of estimated setup.',960,898,50,enter(u,3.26,.59),PAPER,507,-1.6)
                self.centered('Total setup = setup within batches + setup between batches',960,980,34,enter(u,3.64,.53),ALU,428,-.74)
            else:
                self.centered('Each batch still contains all 35 jobs.',960,901,48,window(u,.71,5.05,.51),ALU,480,-1.2)
                self.centered('Bottle to bottle. Drawer pull to drawer pull.',960,898,50,enter(u,5.08,.5),PAPER,519,-1.35)
                self.centered('With symmetric costs, reversing a batch leaves its internal setup unchanged.',960,982,33,enter(u,5.42,.49),ALU,426,-.58)
        elif t<39:
            u=t-31
            switch=t>=35
            k=enter(u,4,.45) if switch else 1-enter(u,3.38,.5)
            self.label('THE FIRST BATCH BOUNDARY',960,64,enter(u,0,.38),False,True)
            self.centered('Keep the bottle setup' if switch else 'Why does a restart cost time?',960,143,68,enter(u,.11,.42)*k,INK,551)
            self.arrow(846,1074,511,enter(u,.34,.5),SLATE,5)
            self.centered('Job 35  /  Last of batch 1',550,782,36,enter(u,.32,.45),SLATE,453,-1.)
            self.centered('Job 36  /  First of batch 2',1370,782,36,enter(u,.49,.47),SLATE,453,-1.)
            self.centered('P-019',550,708,42,enter(u,.31,.45),INK,558,-1.4)
            self.centered('P-019' if switch else 'P-005',1370,708,42,enter(u,.43,.48)*k,INK,558,-1.4)
            msg='Same design   /   0.00 min' if switch else f'Bottle to drawer pull   /   {f.join:.2f} min'
            self.centered(msg,960,894,53,enter(u,.81,.54)*k,INK,564,-1.4)
            self.centered('This example assumes no setup between identical parts.',960,986,31,enter(u,4.65,.41),SLATE,446,-.73)
        else:
            u=t-48
            self.label('105 JOBS    /    3 BATCHES',112,146,enter(u,0,.43))
            self.line('Estimated setup',107,238,73,552,enter(u,.15,.55))
            for j,(title,value) in enumerate(zip(['File order','Repeat forward','Connected'],[a,b,c])):
                k=enter(u,.63+j*.75,.53)
                y=410+106*j
                self.line(title,111,y,42,450,k,ALU,-1)
                self.line(f'{value:.2f} min',500,y-3,48,582 if j==2 else 484,k,PAPER,-1.7)
            self.bar((111,738,666,2),ALU,enter(u,2.68,.5)*.51)
            self.line(f'{b-c:.2f} min saved at the joins',111,794,48,531,enter(u,3.04,.58),PAPER,-1.48)
            self.line('Synthetic parts · Symmetric setup costs',111,897,32,405,enter(u,3.58,.53),ALU,-.67)


def main():
    if not SCORE.exists() or SCORE.stat().st_mtime < max(
            item.stat().st_mtime for item in (PROGRAM, PROGRAM.with_name('method_score.py'))):
        subprocess.run([sys.executable,str(PROGRAM)],check=True)
    w,h,ss=1920,1080,2
    film=Batches(w,h,ss,6)
    renderer=Renderer(w,h,ss)
    film.prepare(renderer)
    tmp=BUILD/'batches-rendering.mp4'
    exe=os.environ.get('FFMPEG') or imageio_ffmpeg.get_ffmpeg_exe()
    args=[exe,'-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgba',
          '-s',f'{w}x{h}','-r',str(FPS),'-i','pipe:0','-i',str(SCORE),
          '-map','0:v','-map','1:a','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',
          '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',
          '-c:v','libx264','-preset','medium','-crf','20','-g',str(2*FPS),
          '-c:a','aac','-b:a','192k','-movflags','+faststart',
          '-metadata','title=Planning consecutive production batches',str(tmp)]
    with subprocess.Popen(args,stdin=subprocess.PIPE) as encoder:
        for n in range(LENGTH*FPS):
            t=n/FPS
            if n%(2*FPS)==0:
                print(f'Rendering {t:g} / {LENGTH} seconds',flush=True)
            image=film.render(renderer,t)
            Pages(image).draw(t,film)
            encoder.stdin.write(image.tobytes())
    if encoder.returncode:
        raise subprocess.CalledProcessError(encoder.returncode,args)
    tmp.replace(MOVIE)
    print(MOVIE)


if __name__=='__main__':
    main()
