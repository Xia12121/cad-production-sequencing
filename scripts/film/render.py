"""Render the product animation using the bundled synthetic STEP surfaces."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic

import imageio_ffmpeg
from PIL import Image

from direction import DURATION, Film
from metal_scene import BUILD, ROOT, Renderer
from titles import Titles


def music(explained=False):
    score=ROOT/'scripts'/('method_score.py' if explained else 'film_score.py')
    wav=BUILD/('method-score.wav' if explained else 'score.wav')
    if not wav.exists() or wav.stat().st_mtime<score.stat().st_mtime:
        subprocess.run([sys.executable,str(score)],check=True)
    return wav


def encoder(w,h,fps,output,explained=False):
    ffmpeg=os.environ.get('FFMPEG') or imageio_ffmpeg.get_ffmpeg_exe()
    soundtrack=music(explained)
    title="How to sequence 35 STEP models" if explained else "From CAD to production"
    cmd=[ffmpeg,'-hide_banner','-loglevel','warning','-y',
         '-f','rawvideo','-pixel_format','rgba','-video_size',f'{w}x{h}',
         '-framerate',str(fps),'-i','pipe:0','-i',str(soundtrack),'-map','0:v','-map','1:a',
         '-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',
         '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',
         '-c:v','libx264','-crf','15','-preset','fast','-g',str(fps*2),
         '-c:a','aac','-b:a','256k','-movflags','+faststart',
         '-metadata','title='+title,
         '-metadata','comment=35 synthetic STEP models. Setup cost is illustrative.',
         str(output)]
    return subprocess.Popen(cmd,stdin=subprocess.PIPE)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path)
    parser.add_argument('--explain',action='store_true',help='Render the 154-second visual walkthrough')
    parser.add_argument('--width',type=int,default=2560)
    parser.add_argument('--fps',type=int,default=60)
    parser.add_argument('--ss',type=int,choices=(1,2),default=2,help='Linear sample multiplier')
    parser.add_argument('--samples',type=int,default=6,help='Visibility samples per primary ray')
    parser.add_argument('--still',type=float,help='Render one time in seconds to a PNG')
    args=parser.parse_args()
    if args.explain:
        from explain import Explained, Graphics, LENGTH
        movie,typesetter,seconds=Explained,Graphics,LENGTH
        default='explanation.mp4'
    else:
        movie,typesetter,seconds=Film,Titles,DURATION
        default='overview.mp4'
    if args.output is None:
        args.output=ROOT/default
    w,h=args.width,args.width*9//16
    if w%32 or w<320 or min(args.samples,args.fps)<1:
        parser.error('Use positive settings and a width divisible by 32 (at least 320).')
    if args.still is not None and (not 0<=args.still<seconds or args.output.suffix.lower()!='.png'):
        parser.error('A still needs a time within the film and a PNG output path.')
    if args.still is None and args.output.suffix.lower()!='.mp4':
        parser.error('Use an MP4 output path for the film.')
    args.output.parent.mkdir(parents=True,exist_ok=True)
    film=movie(w,h,args.ss,args.samples)
    renderer=Renderer(w,h,args.ss)

    if args.explain: film.prepare(renderer)

    def draw(t):
        c,m=film.scene(t)
        frame=Image.fromarray(renderer.render(c,m))
        typesetter(frame).compose(t,film,c,m)
        return frame

    if args.still is not None:
        draw(args.still).convert('RGB').save(args.output)
        return

    # Never leave an incomplete movie at the destination if rendering fails.
    work=args.output.with_suffix('.rendering.mp4')
    proc=encoder(w,h,args.fps,work,args.explain)
    length=args.fps*seconds
    start=monotonic()
    try:
        for n in range(length):
            frame=draw(n/args.fps)
            proc.stdin.write(frame.tobytes())
            if (n+1)%args.fps==0:
                elapsed=monotonic()-start
                print(f'{n+1:4}/{length}  GPU {renderer.msec:5.1f} ms   '
                      f'{elapsed:.1f}s elapsed   {elapsed*(length/(n+1)-1):.0f}s remaining',flush=True)
    finally:
        proc.stdin.close()
        code=proc.wait()
    if code:
        raise RuntimeError(f'FFmpeg exited with status {code}')
    work.replace(args.output)
    print(args.output)


if __name__=='__main__':
    main()
