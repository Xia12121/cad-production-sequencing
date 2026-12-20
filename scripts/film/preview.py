"""Build the two-round README loop from the updated overview movie."""
import os
from pathlib import Path
import subprocess
import imageio_ffmpeg

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'overview.mp4'
DEST = ROOT / 'docs' / 'sequence.gif'


def main():
    # Cover both passes, then pause on the complete 80-job schedule.
    # Thinning the stationary portions keeps the animated preview lightweight.
    pick = ('eq(n,0)+between(n,36,396)*not(mod(n,10))+'
            'between(n,432,586)*not(mod(n,10))+eq(n,687)+'
            'between(n,720,1919)*lt(mod(n,240),190)*not(mod(n,12))+'
            'between(n,1920,2070)*not(mod(n,12))')
    graph = (f"[0:v]select='{pick}',scale=800:450:flags=lanczos,settb=1/100,"
             "setpts='if(eq(N,0),0,30+10*N)',split[a][b];"
             "[a]palettegen=max_colors=256[p];[b][p]paletteuse=dither=none")
    DEST.parent.mkdir(exist_ok=True)
    subprocess.run([os.getenv('FFMPEG') or imageio_ffmpeg.get_ffmpeg_exe(),
        '-v','error','-y','-ss','12','-t','36','-i',str(SOURCE),
        '-filter_complex',graph,'-an','-fps_mode','passthrough','-enc_time_base','1:100',
        '-loop','0','-final_delay','185',str(DEST)],check=True)
    print(f'{DEST.relative_to(ROOT)}  {DEST.stat().st_size:,} bytes')


if __name__ == '__main__':
    main()
