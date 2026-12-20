"""Check the 80-model storyboards, both encoded films and their instrumental scores."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

import imageio_ffmpeg
import numpy as np
from PIL import Image
from scipy.io import wavfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts' / 'film'))
from families import Families, Captions, COLOR, GROUP_START, SETTLED, LONG, SHORT
from direction import FAMILIES, PAINT, project
from render import music

W, H, FPS = 384, 216, 60


def check_plan(film):
    """Recompute every displayed total from individual geometric transitions."""
    p, trace = film.plan, film.trace
    sample = ROOT / 'samples' / 'eighty'
    parts = json.loads((sample / 'demo.json').read_text())['parts']
    assert len(parts) == len({part['variant'] for part in parts}) == 80
    assert p['ids'] == trace['ids'] == [f'P-{i:03}' for i in range(1, 81)]
    assert sorted(q.stem for q in (sample / 'step').glob('*.step')) == p['ids']
    assert [part['id'] for part in parts] == p['ids']
    assert p['groupSource'] == 'geometry'
    groups = film.groups
    assert len(groups['merges']) == 79 and sorted(film.leaves) == list(range(80))
    assert film.cut['k'] == 5 and round(film.cut['score'], 3) == .635
    assert film.cut['score'] == max(c['score'] for c in groups['cuts'])
    assert {tuple(sorted(g)) for g in film.cut['groups']} == {tuple(r['input']) for r in p['rows']}
    assert film.changes == 57 and film.final_changes == 4
    costs = np.asarray(trace['minutes'])
    assert costs.shape == (80, 80) and np.count_nonzero(np.triu(costs)) == 3160
    np.testing.assert_allclose(costs, costs.T)
    np.testing.assert_allclose(costs, 6 * np.asarray(groups['geometry']), atol=1e-12)

    def edges(order):
        return costs[order[:-1], order[1:]]

    assert [r['label'] + 's' for r in p['rows']] == list(FAMILIES)
    for row in p['rows']:
        source = [i for i, part in enumerate(parts) if part['label'] == row['label']]
        assert len(source) == 16 and source == row['input'] == sorted(row['order'])
        assert row['before'] > row['after']
        np.testing.assert_allclose([row['before'], row['after']],
                                   [edges(source).sum(), edges(row['order']).sum()])
    for i, (ids, total) in enumerate([(list(range(80)), 'original'), (p['grouped'], 'before'),
                                      (p['order'], 'after')]):
        transitions = edges(ids)
        assert len(transitions) == 79
        np.testing.assert_allclose(film.profile[i], transitions)
        np.testing.assert_allclose(p[total], transitions.sum())
        if i:
            key = 'input' if i == 1 else 'order'
            assert ids == [job for row in p['rows'] for job in row[key]]
            joins = np.diff(film.rows[ids]) != 0
            assert joins.sum() == 4
            for field, mask in [('within', ~joins), ('boundary', joins)]:
                np.testing.assert_allclose(p[field + total.title()], transitions[mask].sum())
    np.testing.assert_allclose([p['original'], p['before'], p['after']],
                               [122.02, 55.02, 35.56], rtol=0, atol=.005)
    assert round(p['before'] - p['after'], 2) == 19.46
    assert round(100 * (1 - p['after'] / p['before']), 1) == 35.4

    # Reproduce the displayed lid calculations, three greedy starts and 2-opt.
    assert film.pair == [3, 6] and trace['nearest'][0] == 6
    assert round(100 * film.near['similarity'], 2) == 96.04 and round(costs[3, 6]*60) == 14
    assert round(100 * groups['stock'][3][6], 2) == .68
    assert round(100 * groups['blended'][3][6], 1) == 2.9
    assert round(100 * np.mean([groups['blended'][i][9] for i in film.pair]), 2) == 4.23
    lids = p['rows'][1]['input']
    assert len({r['start'] for r in film.routes}) == 3
    for route in film.routes:
        greedy = [route['start']]
        while len(greedy) < len(lids):
            available = [i for i in lids if i not in greedy]
            greedy.append(min(available, key=lambda i: costs[greedy[-1], i]))
        assert greedy == route['greedy']
        np.testing.assert_allclose(edges(greedy).sum(), route['greedyMinutes'])
    a, b, c, d, e = film.before
    assert film.after == [a, d, c, b, e]
    pos = lids.index(a)
    assert lids[pos:pos+5] == film.before
    altered = lids[:pos] + film.after + lids[pos+5:]
    np.testing.assert_allclose(edges(altered).sum(), film.swap['afterMinutes'])
    np.testing.assert_allclose(edges(lids).sum() - edges(altered).sum(), film.swap['gain'])
    assert round(film.swap['gain'], 2) == .45
    print('Verified 3,160 pairs, five inferred families and all 79 transitions in each plan.')


def check_layout(film, t, cols, expected, silver=False):
    """Read IDs back from projected geometry in screen order."""
    camera, models = film.scene(t)
    active = np.flatnonzero(models[:, 4, 3] == 1)
    x, y = project(camera, models[active, 3, :3]).T
    rows = y.argsort().reshape(-1, cols)
    actual = [int(active[j]) for row in rows for j in row[x[row].argsort()]]
    assert actual == expected, (t, actual)
    if silver:
        assert np.all(models[active, 3, 3] == -3.), t
    else:
        assert np.all(models[active, 3, 3] >= 1), t
        np.testing.assert_allclose(models[active, 4, :3], PAINT[film.rows[active]])


def check_script(film):
    """Check both ends of every move and collect title pixels for selected frames."""
    start, detail, period, assembled = (12, 24, 4, 44) if film.short else (89, 124, 6, 154)
    assert (SHORT, LONG, GROUP_START, SETTLED, COLOR) == (54, 184, 89, 95.6, 96.2)
    check_layout(film, start, 16, list(range(80)), silver=True)
    check_layout(film, start + 6.62, 16, film.plan['grouped'], silver=True)
    check_layout(film, start + 7.18, 16, film.plan['grouped'], silver=True)
    check_layout(film, start + 11, 16, film.plan['grouped'])
    check_layout(film, assembled + 4, 16, film.plan['order'])
    if not film.short:
        check_layout(film, 112, 5, film.before)
        check_layout(film, 122, 5, film.after)

    # Match actual screen text, including the totals, to this planner run.
    scenes = {7, 23, 48, 53} if film.short else {10, 32, 55, 67, 78, 88, 100, 122, 162, 172, 183}
    paint = {start + 11, 48 if film.short else 162}
    for i, row in enumerate(film.plan['rows']):
        t = detail + i*period
        check_layout(film, t + .6, 8, row['input'])
        check_layout(film, t + period - 1, 8, row['order'])
        scenes.update([t + .6, t + period - 1])
        paint.update([t + .6, t + period - 1])
    frames = {}
    for t in sorted(scenes):
        camera, models = film.scene(t)
        overlay = Image.new('RGBA', (2560, 1440))
        Captions(overlay).compose(t, film, camera, models)
        image = np.asarray(overlay.resize((W, H), Image.Resampling.BOX))
        mask = image[:, :, 3] > 225
        assert mask.sum() > 65, (t, mask.sum())
        visible = np.flatnonzero(models[:, 4, 3] == 1) if t in paint else []
        centers = project(camera, models[visible, 3, :3]) * W / 1920
        frames[round(t*FPS)] = mask, image[mask, :3], centers, film.rows[visible]
    print(f'Checked both passes and {len(frames)} caption samples for the {SHORT if film.short else LONG}s film.')
    return frames


def check_frame(frame, sample, t):
    mask, text, centers, rows = sample
    error = np.abs(frame[mask].astype(float) - text).mean()
    assert error < 29, ('titles', t, error)
    # Neutral reflections mix white into each family paint. Match the hue
    # independently of brightness, using only the colored part of each tile.
    pigment = np.sqrt(PAINT)
    pigment -= pigment.mean(axis=1, keepdims=True)
    pigment /= np.linalg.norm(pigment, axis=1, keepdims=True)
    r = 7 if len(rows) == 80 else 16
    for (x, y), group in zip(np.rint(centers).astype(int), rows):
        tile = frame[y-r:y+r+1, x-r:x+r+1]
        pixels = tile[np.ptp(tile, axis=2) > 38]
        assert len(pixels) > 8, ('no paint', t, x, y)
        assert np.argmax(pigment @ pixels.mean(axis=0)) == group, ('family color', t, x, y)


def check_music(exe, movie, master, short):
    length = SHORT if short else LONG
    score = music(explained=not short)
    assert score.name == ('family-short.wav' if short else 'family-score.wav')
    rate, source = wavfile.read(score, mmap=True)
    assert rate == 48000 and source.shape == (length*rate, 2)
    decoded = subprocess.run([exe, '-hide_banner', '-xerror', '-i', str(movie), '-map', '0:a:0',
                              '-f', 'f32le', 'pipe:1'], capture_output=True, check=True)
    info = decoded.stderr.split(b'Stream mapping:')[0]
    size = b'2560x1440' if master else b'1920x1080'
    assert info.count(b'Video:') == 1 and size in info and b'60 fps' in info
    assert info.count(b'Audio:') == 1 and b'48000 Hz, stereo' in info
    assert b'Subtitle:' not in info and not movie.with_suffix('.srt').exists()
    actual = np.frombuffer(decoded.stdout, '<f4').reshape(-1, 2)
    assert abs(len(actual) - len(source)) <= 1024 and np.isfinite(actual).all()
    worst = 1.
    for second in range(length):
        span = slice(second*rate, min((second + 1)*rate, len(actual)))
        a, b = actual[span], source[span].astype(np.float32) / 32768
        power = np.sqrt(np.mean(a*a) * np.mean(b*b))
        if power < 1e-10:
            assert np.max(abs(a-b)) < .001
            continue
        score = np.mean(a*b) / power
        assert score > .98, ('music match', second, score)
        worst = min(worst, score)
    print(f'{movie.name} matches the instrumental score in every second. Lowest correlation {worst:.4f}.')


def check_movie(film, frames, master):
    exe = os.environ.get('FFMPEG') or imageio_ffmpeg.get_ffmpeg_exe()
    name = 'overview' if film.short else 'explanation'
    movie = ROOT / (name + ('.mp4' if master else '-1080p.mp4'))
    check_music(exe, movie, master, film.short)
    cmd = [exe, '-v', 'error', '-xerror', '-i', str(movie), '-vf', f'scale={W}:{H}',
           '-fps_mode', 'passthrough', '-pix_fmt', 'rgb24', '-f', 'rawvideo', 'pipe:1']
    first, count = None, 0
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as decoder:
        while block := decoder.stdout.read(W*H*3):
            t = count/FPS
            frame = np.frombuffer(block, 'u1').reshape(H, W, 3)
            if first is None and np.count_nonzero(np.ptp(frame, axis=2) > 55) > 5:
                first = t
            if count in frames:
                check_frame(frame, frames[count], t)
            count += 1
        assert decoder.wait() == 0
    assert count == FPS * (SHORT if film.short else LONG), count
    cue = 19.2 if film.short else 96.2
    assert first is not None and cue < first < cue + .5, first
    print(f'Checked {count} frames. First visible family color at {first:.3f}s.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    cut = parser.add_mutually_exclusive_group()
    cut.add_argument('--short', action='store_true', help='Check only the 54-second overview')
    cut.add_argument('--long', action='store_true', help='Check only the 184-second explanation')
    parser.add_argument('--master', action='store_true', help='Check the full-resolution masters')
    parser.add_argument('--data-only', action='store_true', help='Check plans and layouts before encoding')
    args = parser.parse_args()
    for short in ([True] if args.short else [False] if args.long else [True, False]):
        film = Families(2560, 1440, 2, 6, short=short)
        check_plan(film)
        frames = check_script(film)
        if not args.data_only:
            check_movie(film, frames, args.master)
