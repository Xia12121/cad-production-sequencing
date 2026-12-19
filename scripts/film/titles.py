"""Typesetting and motion graphics for the CAD animation, with no browser dependencies."""
from functools import lru_cache
from math import pi
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont

from direction import FAMILIES, COLOR, project, ease, slow
from metal_scene import BUILD, ROOT

PAPER=(249,251,255)
ALU=(189,197,209)
INK=(22,27,36)
SLATE=(69,78,92)

def fontfile():
    source=ROOT/'vendor'/'inter.woff2'
    out=BUILD/'inter.ttf'
    if not out.exists() or out.stat().st_mtime<source.stat().st_mtime:
        ttf=TTFont(str(source))
        ttf.flavor=None
        ttf.save(str(out))
    return out

@lru_cache(None)
def letterforms(value,sz,weight,tracking,scale):
    # Extra samples preserve subpixel letter spacing during the title animation.
    factor=3
    k=scale*factor
    font=ImageFont.truetype(str(fontfile()),round(sz*k))
    font.set_variation_by_axes([weight])
    w=round(1.6*font.getlength(value)+2*sz*k)
    h=round(2*sz*k)
    mask=Image.new('L',(w,h))
    draw=ImageDraw.Draw(mask)
    p=sz*k/3.
    for i,ch in enumerate(value):
        draw.text((p,h*.68),ch,fill=255,font=font,anchor='ls')
        next_ch=value[i+1:i+2]
        p+=font.getlength(ch+next_ch)-font.getlength(next_ch)+tracking*k
    a,b,c,d=mask.getbbox()
    rect=mask.crop((a,b,c,d))
    return rect.resize((round(rect.width/factor),round(rect.height/factor)),Image.Resampling.LANCZOS)

def enter(t,at,dur=.55):
    return ease((t-at)/dur)

class Titles:
    def __init__(self,img):
        self.img=img
        self.r=img.width/1920.

    def stamp(self,mask,x,y,alpha,color=PAPER,center=False):
        if alpha<=0:return
        where=(round(x*self.r-(mask.width/2 if center else 0)),round(y*self.r))
        if alpha<.999:
            mask=mask.point(lambda i: round(i*alpha))
        self.img.paste(color+(255,),where+(where[0]+mask.width,where[1]+mask.height),mask)

    def line(self,txt,x,y,sz,weight,alpha,color=PAPER,spacing=None,center=False,rise=18):
        if alpha<=0:return
        space=-.045*sz if spacing is None else spacing
        shape=letterforms(txt,sz,weight,space,self.r)
        self.stamp(shape,x,y+rise*(1-alpha),alpha,color,center)

    def paths(self,strokes):
        # Local antialiasing on slender dimension lines and the result arrow.
        s=self.r*3
        pts=np.concatenate([p for p,_,_ in strokes])
        lower=pts.min(0)-14
        side=np.ceil((pts.max(0)+14-lower)*s).astype(int)
        layer=Image.new('L',tuple(side))
        d=ImageDraw.Draw(layer)
        for p,w,op in strokes:
            d.line([tuple(v) for v in ((p-lower)*s)],fill=round(255*op),width=max(1,round(s*w)),joint='curve')
        self.stamp(layer.resize(tuple(np.ceil(side/3).astype(int)),Image.Resampling.LANCZOS),*lower,1)

    def socket(self,c,m,film,t):
        # These lines track the underside of the actual rotating CAD part.
        a=enter(t,8,.36)*(1-enter(t,9.24,.34))
        if a<=0:return
        for i in film.pair:
            def rim(angle,r=45):
                theta=np.atleast_1d(angle)
                z=np.full(theta.shape,-film.dim[i,2]*.5+1.0)
                p=np.stack((np.cos(theta)*r,np.sin(theta)*r,z),1)
                return project(c,p@m[i,:3,:3]+m[i,3,:3])
            phase=slow((t-8.025)/.94)
            arcs=[(rim(np.linspace(-pi/2,-pi/2+phase*2*pi,320)),2,a*.92)]
            for j in range(24):
                theta=-pi/2+2*pi*j/24
                if j/24>phase:break
                arcs.append((np.vstack((rim(theta,46.7),rim(theta,50.2 if j%6==0 else 48.3))),
                             1.7 if j%6==0 else 1.1,a*.9))
            d=enter(t,8.24,.41)
            line=rim([0,pi],44.8*d)
            arcs.append((line,1.5,a*.82))
            if d>.99:
                for j in range(2):
                    b=line[j]
                    direction=(line[1-j]-b)
                    direction/=np.linalg.norm(direction)
                    n=np.array([-direction[1],direction[0]])
                    arcs.append((np.stack([b+direction*13+n*5,b,b+direction*13-n*5]),1.85,a))
            self.paths(arcs)

    def compose(self,t,film,c,m):
        line=self.line
        if t<3:
            line('What should',121,386,101,559,enter(t,.24,.59))
            line('we make next?',121,509,101,559,enter(t,.47,.57))
        elif t<8:
            a=enter(t,5.16,.58)
            line('35',119,277,206,532,a,INK,-13)
            line('STEP models',124,472,50,495,enter(t,5.38,.55),INK,-1.7)
            b=enter(t,6.03,.57)
            line(f'{film.changes} family changes',124,661,36,446,b,SLATE,-1.)
            if b>0:
                self.stamp(Image.new('L',(max(1,round(308*b*self.r)),max(1,round(1.7*self.r))),130),124,590,b,SLATE)
        elif t<12:
            self.socket(c,m,film,t)
            a=enter(t,8,.37)*(1-enter(t,9.48,.35))
            line('90 mm',113,428,119,510,a,spacing=-6.3)
            line('Shared socket',117,581,42,432,a,ALU,-1.)
            b=enter(t,9.82,.54)
            line(f'{film.similarity:.1f}%',109,428,128,493,b,spacing=-7.8)
            line('Geometric similarity',117,581,41,432,enter(t,10.03,.48),ALU,-1.25)
        elif t<24:
            if t<COLOR:return
            for j,name in enumerate(FAMILIES):
                starts=COLOR+.40*j
                ids=film.ids[7*j:7*(j+1)]
                y=project(c,film.ordered[ids]).mean(0)[1]
                a=enter(t,starts,.43)
                line(f'{1+7*j:02} — {7+7*j:02}',95,y-40,24,524,a,SLATE,2.,rise=8)
                line(name,94,y+1,38,580,enter(t,starts+.08,.44),INK,-1.28,rise=12)
        elif t<28.5:
            a=enter(t,24.75,.68)
            line('Seven designs. One run.',960,187,85,536,a,INK,-4.3,True)
            b=enter(t,25.25,.6)
            line('Cup lids in positions 08–14',960,315,42,411,b,SLATE,-1.17,True)
            if t>=26.5:
                for j,i in enumerate(film.ids[7:14]):
                    x=project(c,m[i,3,:3])[0]
                    name=film.jobs[7+j]['design']
                    line(name,x,858,31,480,enter(t,26.5+.073*j,.47),SLATE,-.89,True,12)
        else:
            line('35 STEP MODELS',136,185,31,557,enter(t,28.51,.5),ALU,4.3)
            a=enter(t,28.87,.58)
            line('Family changes',135,378,50,445,a,ALU,-1.32)
            line(str(film.changes),127,478,205,513,a,spacing=-13)
            b=enter(t,29.35,.6)
            if b>0:
                x=418+137*b
                self.paths([(np.array([[411.,551.],[x,551.]]),9.,b),
                            (np.array([[x-45.*b,551.-45*b],[x,551.],[x-45.*b,551.+45*b]]),9.,b)])
            line(str(film.final_changes),610,478,205,513,enter(t,29.71,.6))
            line('61.7% lower estimated setup cost',136,766,39,480,enter(t,30.44,.54),PAPER,-1.3)
            line('Illustrative model at $90 per hour',137,843,30,410,enter(t,30.77,.56),ALU,-.63)
