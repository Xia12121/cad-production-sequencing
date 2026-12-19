"""Original 34-second product score. Render with Python, NumPy and SciPy.

All voices, mechanical details and room responses are synthesized locally.
Times are in seconds. A quarter note is 0.5 s at 120 BPM.
"""
from pathlib import Path
import numpy as np
from scipy import signal
from scipy.io import wavfile


SR = 48_000
SECONDS = 34
OUT = Path(__file__).resolve().parents[1] / "build" / "film" / "score.wav"
rng = np.random.default_rng(72539)
dry = np.zeros((SR * SECONDS, 2))
strings = np.zeros_like(dry)
room = np.zeros_like(dry)
echo = np.zeros_like(dry)
duck = np.ones(len(dry))


def clock(seconds):
    return np.arange(round(SR * seconds)) / SR


def hz(name):
    semitone = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
    midi = (int(name[-1]) + 1) * 12 + semitone[name[0]] + ("#" in name)
    return 440 * 2 ** ((midi - 69) / 12)


def sine(cycles):
    return np.sin(2 * np.pi * cycles)


def ramp(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def band(samples, lo, hi):
    sos = signal.butter(2, [lo, hi], btype="bandpass", fs=SR, output="sos")
    return signal.sosfilt(sos, samples, axis=0)


def air(t, lo, hi):
    x = band(rng.standard_normal(len(t)), lo, hi)
    return x / np.std(x)


def place(at, x, pan=0, wet=.18, repeats=0, bus=dry):
    a = round(at * SR)
    b = min(a + len(x), len(dry))
    if b <= a:
        return
    angle = (pan + 1) * np.pi / 4
    stereo = np.column_stack((x * np.cos(angle), x * np.sin(angle)))[:b-a]
    bus[a:b] += stereo
    room[a:b] += stereo * wet
    echo[a:b] += stereo * repeats


def cloud(at, chord, length, level, attack=.4, release=1.1):
    """Slow bowed layers with independent phase drift and slight detuning."""
    t = clock(length + release)
    env = ramp(t / attack) * ramp((length + release - t) / release)
    for i, name in enumerate(chord.split()):
        f = hz(name)
        for side in (-1, 1):
            drift = rng.uniform(.25, .44) * t + rng.random()
            phase = f * (1 + side * rng.uniform(.0013, .0030)) * t + rng.random()
            phase += .05 * sine(drift) + .006 * sine(3.7*t)
            shimmer = .83 + .17 * sine(.21*t + rng.random())
            x = sine(phase) + .27*sine(2*phase) + .14*sine(3*phase)
            x += shimmer * (.075*sine(4*phase) + .05*sine(5*phase) + .025*sine(7*phase))
            p = side * rng.uniform(.38, .86)
            place(at + .021*i, level * .23 * env * shimmer * x, p, .34, bus=strings)


def bass(at, note, length, level):
    t = clock(length + .25)
    phase = hz(note)*t + .024 * (1 - np.exp(-t / .04))
    env = ramp(t / .045) * ramp((length + .25 - t) / .3) * (.48 + .52*np.exp(-1.8*t))
    x = sine(phase) + .42*sine(2*phase) + (.13 + .18*np.exp(-4*t))*sine(3*phase)
    place(at, level * env * np.tanh(x), wet=.035)


def key(at, note, level, pan=0, decay=.55, glass=0, repeats=.15):
    """A felt strike, resonant tine, and a quieter beating partner."""
    f = hz(note)
    t = clock(6 * decay)
    phase = f*t + .009*(1 - np.exp(-t/.02)) + .003*sine(4.2*t)
    env = (1 - np.exp(-t / .004)) * np.exp(-t / decay)
    index = .027 + (.105 + glass*.05) * np.exp(-t / .09)
    body = sine(phase + index * sine(phase * 1.001)) + .32*sine(phase * 1.0018)
    body += (.23 + .12*glass) * np.exp(-t/.29) * sine(2.004*phase)
    body += (.10 + .15*glass) * np.exp(-t/.18) * sine(3.015*phase)
    body += .11 * np.exp(-t/.07) * sine((4.13 + .08*glass)*phase)
    body += glass * .11 * np.exp(-t/.39) * sine(5.016*phase)
    n = min(round(.09*SR), len(t))
    body[:n] += .16 * air(t[:n], 330, 3400) * np.exp(-t[:n]/.009)
    x = env * body * level * (360/f)**.24
    place(at, x, pan, .36 + .18*glass, repeats)


def phrase(start, lines, gain=1, decay=.65, glass=.55, repeats=.16):
    for dt, name, strength, pan in lines:
        key(start+dt, name, gain*strength, pan, decay, glass, repeats)


def pulse(at, level=.28, root=52, decay=.13):
    t = clock(7 * decay)
    phase = root*t + 2.2 * (1 - np.exp(-t/.032))
    x = sine(phase) + .21 * sine(2*phase)
    x = np.tanh(x * 1.3) * ramp(t/.005) * np.exp(-t / decay)
    place(at, level*x, wet=.025)
    start = round(at * SR)
    duck[start:start+len(t)] *= 1 - .19 * ramp(t/.01)*np.exp(-t/.17)


def brush(at, level, pan, tail=.04):
    t = clock(tail*7)
    grain = air(t, 4200, 10500) + .36*air(t, 1250, 5200)
    env = ramp(t/.007) * np.exp(-t/tail)
    place(at, level * env*grain, pan, .17)


def latch(at, level, pan):
    """A damped wood click and two small, less synchronous metal contacts."""
    t = clock(.14)
    f = rng.uniform(440, 780)
    x = air(t, 740, 6200)*np.exp(-t/.007)
    for partial, strength, ring in [(1, 1, .025), (2.64, .5, .013), (5.09, .26, .008)]:
        x += strength * sine(f*partial*t) * np.exp(-t/ring)
    place(at, level * ramp(t/.001)*x, pan, .24)
    brush(at+rng.uniform(.011, .027), .34*level, pan, .016)


def glide(peak, lead, tail, level, direction=1):
    """A soft pass across the image with a brighter, narrower middle."""
    t = clock(lead + tail)
    env = ramp(t/lead) * ramp((lead + tail - t)/tail)
    pan = direction * (.62 - 1.24 * ramp(t/(lead+tail)))
    travel = t / (lead + tail)
    x = (.51 + .48 * travel) * air(t, 150, 680)
    x += (.55 - .28 * travel) * air(t, 640, 2020)
    x += .22 * env**3 * air(t, 2800, 8900)
    place(peak-lead, .48*level*env**2*x, pan, .44)


def light():
    """A suspended harmonic swell that opens into the five color accents."""
    t = clock(3.8)
    env = ramp(t/.94)**2 * ramp((3.8-t)/2.83)
    for i, name in enumerate(["A4", "E5", "F#5", "A5"]):
        phase = hz(name)*t
        x = sine(phase + .023*sine(.84*t)) + .62*sine(phase*1.0025)
        place(18.15+.055*i, .014*env*x, (-1)**i*.63, .72)
    # Soft, short octave reflections lift the top of the reveal.
    for i, name in enumerate(["D5", "F#5", "A5", "B5", "E6"]):
        t = clock(1.55)
        f = hz(name)
        env = ramp(t/.038) * np.exp(-t/.292)
        x = sine(f*t) + .52*sine(1.003*f*t) + .19*sine(2.01*f*t)
        place(19.062+.4*i, .032*env*x, .68 - i*.34, .72, .23)


def harmony():
    # Each chord is voiced above the bass to leave room for soft impacts.
    for start, span, notes, level, attack, release in [
        (0, 2.7, "A3 C#4 E4 F#4", .113, .60, 1.05),
        (2.68, 2.1, "A3 B3 D4 F#4", .111, .55, .95),
        (4.74, 1.95, "G3 A3 B3 D4 F#4", .102, .54, 1.03),
        (6.77, 1.09, "A3 B3 D4 E4", .093, .44, .77),
        (7.86, 1.96, "G3 B3 D4 F#4", .081, .42, 1.09),
        (9.74, 1.92, "A3 C#4 E4 F#4", .087, .55, .91),
        (11.8, 1.93, "A3 B3 D4 F#4", .104, .36, .94),
        (13.79, 2.03, "G3 B3 D4 A4", .104, .43, .89),
        (15.81, .94, "G3 B3 D4 F#4", .095, .40, .62),
        (16.76, .89, "G3 A3 B3 E4", .092, .32, .54),
        (18.7, 2.56, "A3 D4 E4 F#4 B4", .135, .60, 1.14),
        (21.24, 2.53, "B3 D4 F#4 A4", .12, .48, 1.00),
        (23.8, 1.92, "G3 B3 D4 F#4", .116, .42, .93),
        (25.74, 1.27, "A3 B3 D4 F#4", .10, .48, .68),
        (26.78, 1.4, "A3 B3 C#4 E4", .109, .47, .71),
        (28.20, 2.53, "A3 C#4 E4 F#4 A4", .12, .53, 1.39),
        (30.30, 1.21, "A3 D4 F#4 B4", .083, .63, 1.76),
    ]:
        cloud(start, notes, span, level, attack, release)

    for at, pitch, span, strength in [
        (.02, "D2", 2.36, .245), (3, "B1", 1.76, .26), (4.73, "F#2", .21, .12),
        (5, "G2", 1.72, .22), (7, "A2", .69, .18), (8, "E2", 1.53, .204),
        (10, "F#2", 1.31, .20), (11.48, "A2", .28, .14),
        (12, "B1", 1.13, .27), (13.25, "F#2", .38, .17), (13.75, "A2", .18, .13),
        (14, "G2", 1.14, .226), (15.25, "D2", .40, .22), (16, "E2", .76, .223),
        (17, "A1", .72, .255), (19, "D2", 1.7, .292), (20.78, "F#2", .43, .17),
        (21.50, "G2", 1.12, .24), (22.75, "D2", .77, .204),
        (24, "E2", 1.16, .257), (25.25, "B1", .51, .22), (26, "G2", .76, .22),
        (27, "A1", .84, .264), (27.96, "A2", .22, .117),
        (28.5, "D2", 2.12, .28), (30.52, "D2", 1.31, .171)
    ]:
        bass(at, pitch, span, strength)


def melody():
    # Open, suspended motif. The upper voice comes back at the end.
    phrase(0, [
        (.052, "F#4", .147, -.21), (.083, "A3", .115, .12), (.805, "A4", .12, .18),
        (1.31, "E5", .114, .35), (2.25, "D5", .083, -.21),
        (3.01, "B3", .136, .12), (3.046, "F#4", .15, -.20),
        (3.761, "D4", .084, .30), (4.51, "A4", .096, .18),
        (5.02, "B4", .136, -.22), (5.76, "A4", .076, .23),
        (6.265, "F#4", .111, .32), (7.01, "E4", .083, -.28)
    ], decay=.76)
    # Two close-up responses, panned to give each object its own space.
    phrase(8, [
        (.027, "D4", .131, -.36), (.077, "G4", .109, -.31),
        (.667, "B4", .091, -.12), (1.27, "F#4", .073, .05),
        (2.016, "C#4", .129, .29), (2.069, "F#4", .118, .35),
        (2.703, "A4", .112, .18), (3.409, "E4", .078, -.13)
    ], decay=.51, glass=.85, repeats=.19)
    # Broken chords under the sorting sequence. Subtle timing offsets keep
    # the smaller subdivisions from falling into a mechanical loop.
    for i, pattern in enumerate([
        "B3 F#4 A4 D4 F#4 B4 A4", "G3 D4 F#4 A4 B3 D4 A4", "E3 B3 D4 F#4 A3 E4 B4"
    ]):
        times = [0, .38, .755, 1.012, 1.27, 1.52, 1.758]
        levels = [.124, .076, .100, .073, .084, .066, .055]
        for j, name in enumerate(pattern.split()):
            key(12 + 2*i + times[j], name, levels[j], .32 * (-1)**(i+j), .307, .23, .11)
    # Color spreads across five families, one harmonic step per wave.
    for i, name in enumerate("D4 F#4 A4 B4 E5".split()):
        key(19.014 + .4*i, name, .146-.006*i, -.52 + .26*i, .89, .91, .142)
        key(19.039 + .4*i, name[:-1] + str(int(name[-1])-1), .079, .11-.05*i, .52, .12, .08)
    phrase(21.5, [
        (.03, "D5", .126, .17), (.069, "G3", .095, -.15),
        (.754, "A4", .088, -.34), (1.29, "B4", .096, .20),
        (2.016, "F#4", .068, .22), (2.52, "G4", .143, -.28),
        (2.914, "D4", .068, .24), (3.25, "B4", .088, .15),
        (3.764, "F#4", .084, .31), (4.52, "D5", .117, -.22),
        (5.021, "B4", .081, .27), (5.513, "A4", .119, .20),
        (6.036, "E4", .076, -.17)
    ], decay=.55, glass=.62)
    phrase(28.5, [
        (.008, "D3", .111, .12), (.025, "F#4", .147, -.19), (.067, "A3", .117, .18),
        (.771, "A4", .115, .24), (1.28, "E5", .096, .18),
        (2.017, "D5", .119, -.11), (2.053, "F#4", .081, .12)
    ], decay=.93, glass=.75, repeats=.105)


def motion():
    for at, amp, pitch, tail in [
        (.01, .24, 48, .28), (3, .27, 51, .15), (4.52, .14, 56, .11),
        (5, .23, 49, .14), (6.26, .15, 49, .11), (7, .17, 55, .15),
        (8, .176, 54, .16), (10, .158, 57, .14),
        (19, .322, 44, .265), (21.5, .248, 49, .159),
        (22.75, .195, 51, .128), (23.5, .141, 55, .103),
        (28.5, .334, 45, .25), (30.51, .16, 48, .22)
    ]:
        pulse(at, amp, pitch, tail)
    for start, bars in [(12, 3), (24, 2)]:
        for bar in range(bars):
            down = start + 2*bar
            pulse(down, .289, 51)
            pulse(down + (.75 if bar % 2 else 1), .193, 54, .115)
            if bar < bars - 1:
                pulse(down + 1.51, .137, 57, .10)
            for j, dt in enumerate([.251, .505, .77, 1.237, 1.52, 1.745]):
                brush(down+dt, [.011, .008, .009, .012, .006, .009][j],
                      (-1)**j*.43, .044 if j in (0, 3) else .022)
            latch(down + .507, .039, -.14)
            latch(down + 1.513, .046, .19)
    for start, count, spacing in [(12.11, 6, .25), (13.84, 6, .189), (15.42, 7, .246), (17.35, 5, .128)]:
        for j in range(count):
            at = start + j*spacing + rng.uniform(-.016, .016)
            latch(at, rng.uniform(.018, .039), (.64 - j/count*1.28) * (-1 if count == 7 else 1))
    for i in range(5):
        brush(19.013 + i*.4, .016, -.5+.25*i, .127)
    for args in [
        (.29, .29, 1.6, .021), (2.93, 1.23, 1.56, .034, -1),
        (5.09, .72, 1.57, .016), (7.94, .83, .65, .024),
        (9.90, .63, .47, .018, -1), (11.97, .95, 1.22, .032, -1),
        (13.661, .65, .55, .021), (14.89, .86, .51, .020, -1),
        (16.65, 1.09, .72, .019), (17.75, .49, .21, .023, -1),
        (19.03, .96, 2.13, .042, -1), (21.31, .71, 1.14, .019),
        (23.99, 1.18, 2.32, .034), (26.15, .88, 1.4, .018, -1),
        (28.44, .93, 1.76, .033), (30.53, .62, 1.81, .012, -1)
    ]:
        glide(*args)


def finish():
    # Early cross-reflections, a filtered stereo halo and darkening late decay.
    mix = dry + strings*duck[:, None]
    delay = band(echo, 300, 3250)
    for i in range(1, 4):
        offset = round(SR * .375*i)
        mix[offset:] += delay[:-offset, ::-1 if i % 2 else 1] * .48**(i-1)
    room[:] = band(room, 186, 7700)
    for sec, gain in [(.027, .25), (.054, .19), (.077, .16), (.121, .109)]:
        k = int(SR*sec)
        mix[k:] += gain * room[:-k, ::-1]
    t = clock(3.8)
    for side in (0, 1):
        source = room[:, side]*.7 + room[:, 1-side]*.45
        for lo, hi, decay, level in [(185, 2800, .465, .82), (2400, 7600, .226, .31)]:
            ir = rng.standard_normal(len(t)) * np.exp(-t/decay) * ramp((t-.019)/.071)
            ir /= np.linalg.norm(ir)
            mix[:, side] += level*signal.fftconvolve(band(source, lo, hi), ir)[:len(mix)]
    mix = band(mix, 27, 16500)
    mix[:960] *= ramp(clock(.02)/.02)[:, None]
    mix[-2*SR:] *= ramp(1 - clock(2)/2)[:, None]
    # Soft-knee peaks retain the contrast between the pause and the reveal.
    mix = .925 * np.tanh(1.52 * mix)
    dither = rng.random(mix.shape) - rng.random(mix.shape)
    samples = np.rint(mix * 32767 + dither).astype("<i2")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    wavfile.write(OUT, SR, samples)
    print(f"{OUT.name}  {len(samples)/SR:.3f} s  {SR} Hz stereo 16-bit")
    print(f"Peak {20*np.log10(np.abs(mix).max()):.2f} dBFS   RMS "
          f"{10*np.log10(np.mean(mix**2)):.2f} dBFS   L/R correlation {np.corrcoef(mix.T)[0,1]:.3f}")


if __name__ == "__main__":
    harmony()
    melody()
    motion()
    light()
    finish()
