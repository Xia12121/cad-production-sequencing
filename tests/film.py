"""Check the STEP sequence, animation cues and instrumental soundtrack."""
import csv
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

import imageio_ffmpeg
import numpy as np
from scipy.io import wavfile
from scipy.spatial.distance import pdist

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'/'film'))
from direction import Film, STOP, COLOR, DURATION, project

EXPLAIN='--explain' in sys.argv
SHARE='--share' in sys.argv
if __name__=='__main__' and '--sample35' not in sys.argv:
    # Preserve the old single-cut command line while checking the current films.
    cmd=[sys.executable,str(ROOT/'tests'/'families-film.py'),'--long' if EXPLAIN else '--short']
    if not SHARE: cmd.append('--master')
    sys.exit(subprocess.call(cmd))
if EXPLAIN:
    from explain import Explained, LENGTH
    Film=Explained
    DURATION=LENGTH
    STOP,COLOR=138,139
    FILE='explanation-1080p.mp4' if SHARE else 'explanation.mp4'
else:
    FILE='overview-1080p.mp4' if SHARE else 'overview.mp4'


if '--sample35' in sys.argv:
    FILE='build/film/sample35-'+FILE

FPS=60
W,H=384,216


def check_plan(film):
    with ZipFile(ROOT/'Ordered-STEP.zip') as batch:
        plan=json.loads(batch.read('plan.json'))
        assert film.jobs==list(csv.DictReader(StringIO(batch.read('sequence.csv').decode('utf-8-sig'))))
        for job in film.jobs:
            assert batch.read(job['output_file'])==(ROOT/'samples'/'step'/job['source']).read_bytes()
    old,new=plan['original'],plan['selected']
    assert old['familyChanges']==film.changes==25
    assert new['familyChanges']==film.final_changes==4
    assert round((1-new['cost']/old['cost'])*100,1)==61.7
    assert plan['settings']['rate']==90 and round(film.similarity,1)==96.
    print('Verified all 35 STEP files, sequence positions and title figures.')


def check_motion(film):
    assert COLOR==STOP+1
    a,b=np.triu_indices(35,1)
    span=film.rad[a]+film.rad[b]
    gap=np.inf
    for n in range(int((STOP-6)*FPS),int((STOP+6)*FPS)):
        t=n/FPS
        _,m=film.scene(t)
        assert np.all(m[:,4,3]==1)
        if t<COLOR:
            assert np.all(m[:,3,3]==-3.),t
        if t==STOP-6:
            np.testing.assert_allclose(m[:,3,:3],film.original,atol=1e-6)
        if t>=STOP:
            np.testing.assert_allclose(m[:,3,:3],film.ordered,atol=1e-6)
        gap=min(gap,np.min(pdist(m[:,3,:3])-span))
    assert gap>0
    print(f'All models in place at {STOP:g}s. Minimum 3D sphere separation {gap:.4f}.')


def check_score(track):
    """Compare each second to the original instrumental, allowing AAC loss."""
    score=ROOT/'build'/'film'/'method-score.wav'
    generator=ROOT/'scripts'/'method_score.py'
    if not score.exists() or score.stat().st_mtime<generator.stat().st_mtime:
        subprocess.run([sys.executable,str(generator)],check=True)
    rate,reference=wavfile.read(score,mmap=True)
    assert rate==48000 and reference.shape==(DURATION*rate,2)
    # Ignore the final AAC packet's padding. Checking short intervals catches
    # a spoken line even when most of the track matches the music exactly.
    worst=1.
    for start in range(0,len(reference),rate):
        end=min(start+rate,len(track))
        x=track[start:end]
        y=reference[start:end].astype(np.float32)/32768.
        power=np.sqrt(np.mean(x*x)*np.mean(y*y))
        if power<1e-10:
            assert np.max(abs(x-y))<.001
            continue
        similarity=np.mean(x*y)/power
        assert similarity>.98,(start//rate,similarity)
        worst=min(worst,similarity)
    print(f'Instrumental score confirmed. Lowest one-second correlation {worst:.4f}.')


def check_movie(film):
    exe=os.environ.get('FFMPEG') or imageio_ffmpeg.get_ffmpeg_exe()
    src=str(ROOT/FILE)
    cmd=[exe,'-v','error','-xerror','-i',src,'-vf',f'scale={W}:{H}',
         '-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo','pipe:1']
    count=0
    first=None
    with subprocess.Popen(cmd,stdout=subprocess.PIPE) as dec:
        while block:=dec.stdout.read(W*H*3):
            t=count/FPS
            im=np.frombuffer(block,'u1').reshape(H,W,3)
            # Studio silver can pick up a cool highlight. Group pigments
            # have much stronger chroma, even after H.264 subsampling.
            chroma=im.max(axis=2)-im.min(axis=2)
            if np.count_nonzero(chroma>55)>5 and first is None:
                first=t
            if count==(COLOR+3)*FPS:
                c,m=film.scene(t)
                centers=project(c,m[:,3,:3])*W/1920
                for i,(x,y) in enumerate(np.rint(centers).astype(int)):
                    assert (chroma[y-12:y+13,x-11:x+12]>55).sum()>18,i
            count+=1
        assert dec.wait()==0
    assert count==FPS*DURATION,count
    assert COLOR<=first<COLOR+.25,first
    audio=subprocess.run([exe,'-hide_banner','-xerror','-i',src,
                          '-map','0:a:0','-f','f32le','pipe:1'],check=True,capture_output=True)
    track=np.frombuffer(audio.stdout,'<f4').reshape(-1,2)
    assert abs(len(track)-48000*DURATION)<1024
    assert np.isfinite(track).all() and np.all(track.std(axis=0)>.01)
    if EXPLAIN:
        info=audio.stderr.split(b'Stream mapping:')[0]
        assert info.count(b'Audio:')==1 and b'48000 Hz, stereo' in info
        assert b'Subtitle:' not in info and not Path(src).with_suffix('.srt').exists()
        check_score(track)
    print(f'Checked {count} frames and stereo audio. First visible group color at {first:.3f}s.')


def check_example(film):
    p=film.trace
    assert p['winner']['refined']==list(film.ids)
    assert len(p['runs'])==35 and len({r['start'] for r in p['runs']})==35
    assert p['pairs']['near']['a']==3 and p['nearest'][0]==6
    assert round(film.near['minutes']*60)==14
    assert round(100*film.near['similarity'],2)==96.04
    # Match the numbers printed in the animated equations to the full-
    # precision CAD measurements and planner trace.
    keys=('shape','scale','compactness')
    values=[100*(1-film.near[key]) for key in keys]
    points=[v*p['weights'][key] for v,key in zip(values,keys)]
    assert [round(v,2) for v in values]==[95.37,97.42,96.44]
    assert [round(v,2) for v in points]==[57.22,24.35,14.47]
    assert round(sum(points),2)==96.04 and round(100-sum(points),2)==3.96
    assert p['weights']['minutes']==6
    g=film.groups
    i,j=film.pair
    x,y=sorted(film.dim[i]),sorted(film.dim[j])
    np.testing.assert_allclose([x,y],[[52.99,94.,94.],[54.10,94.,94.]],atol=.005)
    assert round(float(100*(y[0]-x[0])/y[0]),2)==2.05
    assert round(100*g['stock'][i][j],2)==.68
    assert round(100*g['blended'][i][j],1)==2.9
    assert [round(100*g['blended'][n][9],2) for n in (i,j)]==[4.67,3.79]
    assert round(100*g['merges'][3]['height'],2)==4.23
    fit=g['selected']['points'][i]
    assert (round(100*fit['a'],2),round(100*fit['b'],2),round(fit['s'],3))==(10.79,19.30,.441)
    assert [round(v,2) for v in film.swap['oldEdges']+film.swap['newEdges']]==[2.35,1.98,.24,.70]
    assert round(sum(film.costs[1])-sum(film.costs[3]),2)==5.14
    assert film.before==[3,4,5,6,7] and film.after==[3,6,5,4,7]
    for t,expect in [(100.,film.before),(109.,film.after)]:
        c,m=film.scene(t)
        order=sorted(np.where(m[:,4,3]==1.)[0],key=lambda i:project(c,m[i,3,:3])[0])
        assert order==expect
    assert round(film.swap['gain'],2)==3.39
    np.testing.assert_allclose([v.sum() for v in film.costs],[56.96,26.95,23.92,21.81],atol=.005)
    assert film.changes_by_plan==[25,4,5,4]
    assert film.groups['selected']['k']==5
    assert round(film.groups['selected']['score'],3)==.578
    assert abs(film.groups['merges'][3]['height']-.0423)<.00001
    assert all(sorted(route)==list(range(35)) for route in film.total_paths)
    assert sorted(film.leaves)==list(range(35))
    print('Verified the silhouette cut, 35 starts, 2-opt reversal and all four totals.')


if __name__=='__main__':
    film=Film(2560,1440,2,6)
    check_plan(film)
    if EXPLAIN: check_example(film)
    check_motion(film)
    check_movie(film)
