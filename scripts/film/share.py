"""Create smaller H.264 versions for sharing."""
import os
import subprocess
import sys

import imageio_ffmpeg

from metal_scene import ROOT


def share(name):
    src=ROOT/f'{name}.mp4'
    dst=ROOT/f'{name}-1080p.mp4'
    tmp=dst.with_suffix('.rendering.mp4')
    ffmpeg=os.environ.get('FFMPEG') or imageio_ffmpeg.get_ffmpeg_exe()
    subprocess.run([ffmpeg,'-hide_banner','-v','error','-y','-i',str(src),
                    '-map','0:v','-map','0:a',
                    '-vf','scale=1920:1080:flags=lanczos,format=yuv420p',
                    '-c:v','libx264','-preset','fast','-crf','21',
                    '-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709',
                    '-c:a','aac','-b:a','160k','-movflags','+faststart',
                    str(tmp)],check=True)
    tmp.replace(dst)
    print(dst.name,dst.stat().st_size)


if __name__=='__main__':
    share('explanation' if '--explain' in sys.argv else 'overview')
