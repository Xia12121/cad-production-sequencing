"""Check the six search rounds, three production batches and music-only film."""
import csv
import os
from pathlib import Path
import subprocess
import sys

import imageio_ffmpeg
import numpy as np
from PIL import Image
from scipy.io import wavfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'/'film'))
from batches import Batches, Pages, COLOR_AT, FIRST_MOVE, STEP, FPS, LENGTH, MOVIE, SCORE, PROGRAM
from direction import PAINT, project

W, H = 384, 216


def check_plan(film):
    history = film.history
    assert [s['round'] for s in history] == list(range(7))
    assert [round(s['minutes'], 2) for s in history] == [56.96, 23.92, 23.13, 22.73, 22.45, 21.81, 21.81]
    assert history[5]['minutes'] == history[6]['minutes']
    # Read the projected grid at the end of each move, in screen order.
    for n, step in enumerate(history):
        film.grid(FIRST_MOVE + STEP*n - .25)
        assert np.all(film.m[:, 4, 3] == 1) and np.all(film.m[:, 3, 3] == -3)
        x, y = project(film.cam, film.m[:, 3, :3]).T
        rows = y.argsort().reshape(5, 7)
        ids = [f'P-{i+1:03d}' for row in rows for i in row[x[row].argsort()]]
        assert ids == step['order'], n

    baseline, repeat, best = film.schedules
    assert [round(s['minutes'], 2) for s in film.schedules] == [173.05, 69.14, 65.44]
    assert round(repeat['minutes'] - best['minutes'], 2) == 3.70
    assert round(film.join, 2) == 1.85
    assert [b['boundaryMinutes'] for b in repeat['blocks']] == [0, film.join, film.join]
    assert [b['boundaryMinutes'] for b in best['blocks']] == [0, 0, 0]
    for schedule in (repeat, best):
        np.testing.assert_allclose([b['minutes'] for b in schedule['blocks']], history[-1]['minutes'])
    assert baseline['jobs'] == repeat['jobs'] == best['jobs'] == 105
    with (ROOT/'samples'/'three-batches.csv').open(encoding='utf-8-sig') as stream:
        jobs = list(csv.DictReader(stream))
    assert len(jobs) == len(film.result['parts']) == len({j['occurrence'] for j in jobs}) == 105
    fields = [('setup_min', 'setupMinutes'), ('cumulative_setup_min', 'cumulativeSetupMinutes'),
              ('setup_cost_usd', 'setupCostUSD'), ('cumulative_cost_usd', 'cumulativeCostUSD')]
    for i, (job, part) in enumerate(zip(jobs, film.result['parts'])):
        batch, pos = divmod(i, 35)
        assert (int(job['sequence']), int(job['batch']), int(job['position'])) == (i+1, batch+1, pos+1)
        assert job['id'] == part['id'] and job['occurrence'] == part['occurrence']
        assert job['previous_id'] == (jobs[i-1]['id'] if i else '')
        assert job['previous_occurrence'] == (jobs[i-1]['occurrence'] if i else '')
        assert int(job['rounds']) == int(job['selected_round']) == part['round'] == 6
        assert job['direction'] == part['direction'] == ('Reverse' if batch == 1 else 'Forward')
        assert job['boundary'] == ('true' if i in (35, 70) else 'false')
        for column, field in fields:
            assert abs(float(job[column]) - part[field]) < 5.01e-7, i
    for i, expected in [(35, 'P-019'), (70, 'P-005')]:
        assert jobs[i]['previous_id'] == jobs[i]['id'] == expected and float(jobs[i]['setup_min']) == 0
    for row in range(3):
        for connected in (False, True):
            film.strip(row, 1 if connected and row == 1 else 0)
            x = project(film.cam, film.m[:, 3, :3])[:, 0]
            expected = [j['id'] for j in jobs[row*35:row*35+35]] if connected else history[-1]['order']
            assert [f'P-{i+1:03d}' for i in x.argsort()] == expected
    print('Verified six search rounds, all 105 jobs, both joins and the three setup totals.')


def check_score(exe):
    sources = (PROGRAM, PROGRAM.with_name('method_score.py'))
    if not SCORE.exists() or SCORE.stat().st_mtime < max(s.stat().st_mtime for s in sources):
        subprocess.run([sys.executable, str(PROGRAM)], check=True)
    rate, reference = wavfile.read(SCORE, mmap=True)
    assert rate == 48000 and reference.shape == (LENGTH*rate, 2)
    audio = subprocess.run([exe, '-hide_banner', '-xerror', '-i', str(MOVIE), '-map', '0:a:0',
                            '-f', 'f32le', 'pipe:1'], check=True, capture_output=True)
    info = audio.stderr.split(b'Stream mapping:')[0]
    assert info.count(b'Video:') == 1 and b'1920x1080' in info and b'60 fps' in info
    assert info.count(b'Audio:') == 1 and b'48000 Hz, stereo' in info and b'Subtitle:' not in info
    track = np.frombuffer(audio.stdout, '<f4').reshape(-1, 2)
    assert abs(len(track) - len(reference)) < 1024 and np.isfinite(track).all()
    # Allow AAC padding and quantization, while checking every second separately.
    worst = 1.
    for sec in range(LENGTH):
        span = slice(sec*rate, min((sec+1)*rate, len(track)))
        x, y = track[span], reference[span].astype(np.float32)/32768.
        similarity = np.mean(x*y)/np.sqrt(np.mean(x*x)*np.mean(y*y))
        assert similarity > .98, (sec, similarity)
        worst = min(worst, similarity)
    print(f'Lowest one-second correlation with the instrumental score {worst:.4f}.')


def check_frame(film, t, image):
    # Compare the actual encoded titles with those drawn from today's planner.
    overlay = Image.new('RGBA', (1920, 1080))
    Pages(overlay).draw(t, film)
    titles = np.asarray(overlay.resize((W, H), Image.Resampling.BOX))
    mask = titles[:, :, 3] > 230
    assert mask.sum() > 100 and np.mean(abs(image[mask].astype(float) - titles[mask, :3])) < 25, t

    # Classify the paint hue independently of studio lighting and brightness.
    palette = np.sqrt(PAINT)
    palette -= palette.mean(axis=1, keepdims=True)
    palette /= np.linalg.norm(palette, axis=1, keepdims=True)

    def group(x, y, dx, dy):
        tile = image[round((y-dy)/5):round((y+dy)/5), round((x-dx)/5):round((x+dx)/5)]
        colored = tile[np.ptp(tile, axis=2) > 38]
        assert len(colored) > 18, (t, x, y)
        return np.argmax(palette @ colored.mean(axis=0))

    if t == 22:
        film.grid(t)
        centers = project(film.cam, film.m[:, 3, :3])
        assert [group(x, y, 60, 60) for x, y in centers] == list(film.rows)
    if t in (28, 46):
        for row in range(3):
            strip = [group(501+269*j, 356+181*row, 132, 29) for j in range(5)]
            expected = list(range(5))
            if t == 46 and row == 1:
                expected.reverse()
            assert strip == expected, (t, row, strip)
    if t in (33, 37):
        assert [group(x, 460, 220, 220) for x in (550, 1370)] == [4, 0 if t == 33 else 4]


def check_movie(film):
    exe = os.environ.get('FFMPEG') or imageio_ffmpeg.get_ffmpeg_exe()
    check_score(exe)
    cmd = [exe, '-v', 'error', '-xerror', '-i', str(MOVIE), '-vf', f'scale={W}:{H}',
           '-fps_mode', 'passthrough', '-pix_fmt', 'rgb24', '-f', 'rawvideo', 'pipe:1']
    first = None
    count = 0
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as decoder:
        while block := decoder.stdout.read(W*H*3):
            t = count/FPS
            image = np.frombuffer(block, 'u1').reshape(H, W, 3)
            if first is None and np.count_nonzero(np.ptp(image, axis=2) > 55) > 5:
                first = t
            if t in (22, 28, 33, 37, 46, 53):
                check_frame(film, t, image)
            count += 1
        assert decoder.wait() == 0
    assert count == FPS*LENGTH == 3360, count
    assert COLOR_AT == 20.5 and first is not None and COLOR_AT <= first < COLOR_AT + .5, first
    print(f'Checked {count} frames. First visible group color at {first:.3f}s.')


if __name__ == '__main__':
    film = Batches(1920, 1080, 2, 6)
    check_plan(film)
    check_movie(film)
