"""Build the README loop exclusively from the 1440p60 overview."""
import os
from pathlib import Path
import subprocess

import imageio_ffmpeg
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'overview.mp4'
DEST = ROOT / 'docs' / 'sequence.gif'
FFMPEG = os.getenv('FFMPEG') or imageio_ffmpeg.get_ffmpeg_exe()
SCALE = 'scale=864:486:flags=lanczos'


def palette():
    # Sample the fully painted grid so the relatively short reveal gets
    # all five colors. One shared palette prevents inter-frame color flicker.
    raw = subprocess.check_output([
        FFMPEG, '-v', 'error', '-ss', '21.72', '-i', str(SOURCE),
        '-vf', f'trim=end_frame=1,{SCALE},palettegen=max_colors=256',
        '-pix_fmt', 'rgba', '-f', 'rawvideo', 'pipe:1'])
    paint = np.frombuffer(raw, 'u1').reshape(-1, 4)
    paint = paint[np.ptp(paint[:, :3], axis=1) > 20]
    # Reallocate neutral shades to cover the silver objects and soft shadows.
    levels = [1, 20, 42, 65, 80, 95, 108, *range(120, 196, 7),
              *range(196, 228, 4), 229, 233, 242, 251]
    rgba = np.zeros((256, 4), 'u1')
    rgba[:len(levels)] = [(v-1, v+1, v+3, 255) for v in levels]
    n = min(len(paint), 255-len(levels))
    rgba[len(levels):len(levels)+n] = paint[:n]
    rgba[len(levels)+n:] = (0, 255, 0, 0)
    return rgba.tobytes()


def main():
    # From 12s on, sample every sixth film frame during the two fast
    # passages, thinning only the slow starts and stops. Retain the full
    # 16:9 composition for the upper and lower arcs and the labels at left.
    pick = ('eq(n,0)+eq(n,18)+eq(n,30)+eq(n,39)+'
            'between(n,48,312)*not(mod(n,6))+eq(n,322)+eq(n,333)+'
            'eq(n,345)+eq(n,360)+eq(n,381)+eq(n,402)+'
            'between(n,420,576)*not(mod(n,6))')
    # GIF durations use hundredths of a second. Pause on the unordered batch
    # before moving, then keep the final colored arrangement for 2.4 seconds.
    timing = 'if(eq(N,0),0,42+7*N)'
    graph = (f"[0:v]select='{pick}',{SCALE},settb=1/100,"
             f"setpts='{timing}'[src];[src][1:v]paletteuse=dither=none")
    DEST.parent.mkdir(exist_ok=True)
    subprocess.run([
        FFMPEG, '-v', 'error', '-y', '-ss', '12', '-t', '9.7', '-i', str(SOURCE),
        '-f', 'rawvideo', '-pix_fmt', 'rgba', '-video_size', '16x16', '-i', 'pipe:0',
        '-filter_complex', graph, '-an', '-fps_mode', 'passthrough',
        '-enc_time_base', '1:100', '-loop', '0', '-final_delay', '240', str(DEST)
    ], input=palette(), check=True)
    print(f'{DEST.relative_to(ROOT)}  {DEST.stat().st_size:,} bytes')


if __name__ == '__main__':
    main()
