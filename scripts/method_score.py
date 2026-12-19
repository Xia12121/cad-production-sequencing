"""Original 154-second instrumental underscore for the sequencing walkthrough.

All sound is generated here with NumPy and SciPy. The arrangement uses
seconds from picture start, with a half-second quarter note and loose timing
inside each phrase. Run this file directly to regenerate the stereo WAV.
"""
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.io import wavfile


PROJECT = next(p.parent for p in Path(__file__).resolve().parents if p.name == "scripts")
OUTPUT = PROJECT / "build" / "film" / "method-score.wav"
RATE, LENGTH = 48_000, 154
rng = np.random.default_rng(161730)
main = np.zeros((LENGTH * RATE, 2), dtype=np.float32)
space = np.zeros_like(main)
delay = np.zeros_like(main)


def time(seconds):
    return np.arange(round(seconds * RATE)) / RATE


def pitch(name):
    step = dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)[name[0]] - ("b" in name)
    return 440 * 2**((step + int(name[-1]) * 12 - 57) / 12)


def tone(cycles):
    return np.sin(2 * np.pi * cycles)


def ramp(x):
    x = np.clip(x, 0, 1)
    return x*x*(3 - 2*x)


def band(x, lo, hi):
    filt = signal.butter(2, (lo, hi), "bandpass", fs=RATE, output="sos")
    return signal.sosfilt(filt, x, axis=0)


def grain(t, lo, hi):
    x = band(rng.standard_normal(len(t)), lo, hi)
    return x / x.std()


def voice(at, x, pan=0, room=.24, repeat=0):
    """Equal-power stereo placement with separate reflection and delay sends."""
    i = round(at*RATE)
    stop = min(len(main), i + len(x))
    angle = (pan+1) * np.pi/4
    pair = np.column_stack((x*np.cos(angle), x*np.sin(angle)))[:stop-i]
    main[i:stop] += pair
    space[i:stop] += pair*room
    delay[i:stop] += pair*repeat


def bow(at, name, span, gain, position):
    """A pair of gently beating voices, each with its own drift and bow speed."""
    advance = min(at, .32)
    t = time(advance+span+1.1)
    env = ramp(t/(advance+.55)) * ramp((span+advance+.96-t)/1.27)
    for sign in (-1, 1):
        phase = pitch(name) * t * (1 + sign*rng.uniform(.0012,.0027)) + rng.random()
        phase += .053*tone(t*rng.uniform(.17,.36)+rng.random()) + .005*tone(4.1*t)
        bow_speed = .83 + .17*tone(.23*t+rng.random())
        x = tone(phase) + .215*tone(2*phase) + .114*tone(3*phase)
        x += bow_speed * (.067*tone(4*phase) + .040*tone(5*phase) + .023*tone(7*phase))
        pan = sign*(.59+.056*tone(.16*t+position)) + position
        voice(at-advance, gain*env*bow_speed*x, pan, .43)


def bass(at, name, span, strength):
    t = time(span+.31)
    phase = pitch(name)*t + .018*(1-np.exp(-t/.035))
    touch = .53 + .41*np.exp(-t/.72) + .096*np.cos(2*np.pi*t)
    env = ramp(t/.055) * ramp((span+.31-t)/.44)
    x = np.tanh(tone(phase)+.39*tone(2*phase)+.16*tone(3*phase)+.065*tone(4*phase))
    voice(at, strength*env*touch*x, room=.032)


def key(at, name, gain, pan, tau=.56, color=.41):
    """Damped electric piano with a felt attack and an inharmonic upper bar."""
    f = pitch(name)
    t = time(tau*6.5)
    phase = f*t + .011*(1-np.exp(-t/.025)) + .004*tone(4*t)
    strike = np.exp(-t/.082)
    env = ramp(t/.010)*np.exp(-t/tau)*ramp((tau*6.5-t)/.08)
    x = tone(phase + (.013+.088*strike)*tone(1.004*phase))
    x += .31*tone(phase*.9983) + .29*tone(2.005*phase)*np.exp(-t/.33)
    x += (.076+.129*color)*tone(3.024*phase)*np.exp(-t/.16)
    x += color*strike*(.182*tone(4.068*phase)+.082*tone(5.11*phase))
    n = min(len(t), 4200)
    x[:n] += .19*grain(t[:n], 410, 2900)*np.exp(-t[:n]/.011)
    voice(at, gain*(345/f)**.235*env*x, pan, .35+.16*color, .145)


def halo(at, name, gain, pan):
    t = time(2.4)
    phase = pitch(name)*t
    x = tone(phase)+.57*tone(phase*1.0031)+.14*tone(2.006*phase)
    voice(at, gain*x*ramp(t/.117)*np.exp(-t/.52)*ramp((2.4-t)/.29), pan, .78, .13)


def beat(at, gain, width=.14, fundamental=51):
    t = time(width*7)
    p = fundamental*t + 1.94*(1-np.exp(-t/.038))
    x = np.tanh(1.21*(tone(p)+.18*tone(2*p)))
    voice(at, gain*x*ramp(t/.009)*np.exp(-t/width), room=.037)


def tick(at, level, pan):
    t = time(.135)
    p = rng.uniform(460, 710)*t
    x = .68*grain(t, 850, 4500)*np.exp(-t/.008)
    x += (tone(p)+.39*tone(2.56*p)+.156*tone(4.1*p))*np.exp(-t/.019)
    voice(at, level*x*ramp(t/.0019), pan, .25)


def silk(at, level, pan, tau=.047):
    t = time(7*tau)
    x = grain(t, 4300, 9900)+.48*grain(t, 900, 3200)
    voice(at, level*x*ramp(t/.012)*np.exp(-t/tau), pan, .29)


def pass_by(at, rise, tail, level, direction):
    t = time(rise+tail)
    env = ramp(t/rise)*ramp((rise+tail-t)/tail)
    travel = ramp(t/(rise+tail))
    x = (.48+.36*travel)*grain(t, 177, 650)
    x += (.63-.39*travel)*grain(t, 630, 1680)
    x += .22*env*grain(t, 2900, 8100)
    voice(at-rise, level*x*env**2, direction*(1.32*travel-.66), .5)


def changes():
    # Bass movement carries the long explanation. Keep the upper notes sparse.
    for at, span, root, notes, level in [
        (0, 3.5, "Eb2", "G3 Bb3 D4 F4", 1.10),
        (3.5, 3.5, "G2", "F3 Bb3 C4 D4", .95),
        (7, 4, "Ab1", "G3 Bb3 C4 Eb4", .90),
        (11, 3.5, "C2", "G3 Bb3 D4 Eb4", .81),
        (14.5, 3.5, "F2", "Ab3 C4 Eb4 G4", .78),
        # One phrase for each component, then the weighted match.
        (18, 4, "Eb2", "G3 Bb3 C4 F4", .84),
        (22, 4, "C2", "G3 Bb3 D4 Eb4", .84),
        (26, 3.5, "Ab1", "G3 C4 Eb4 F4", .84),
        (29.5, 3.5, "Bb1", "Ab3 C4 Eb4 F4", .80),
        (33, 3, "G2", "F3 Bb3 D4", .83),
        (36, 3, "C2", "G3 Bb3 Eb4", .85),
        (39, 4, "F2", "Ab3 C4 Eb4 G4", .80),
        (43, 3.5, "Bb1", "G3 Bb3 D4 Eb4", .85),
        (46.5, 3.5, "Ab1", "G3 C4 Eb4 F4", .85),
        (50, 3.5, "G2", "F3 Bb3 D4 Eb4", .82),
        (53.5, 3.5, "C2", "G3 Bb3 D4 Eb4", .81),
        (57, 4, "F2", "Ab3 C4 Eb4 G4", .77),
        (61, 4, "Bb1", "Ab3 C4 D4 F4", .82),
        (65, 3.5, "C2", "G3 Bb3 Eb4 F4", .82),
        # A quieter passage under the worked example, before the tree opens.
        (68.5, 3.5, "Eb2", "G3 Bb3 D4 F4", .80),
        (72, 3.5, "F2", "Ab3 C4 Eb4 G4", .78),
        (75.5, 3.5, "G2", "F3 Bb3 D4 F4", .80),
        (79, 2.5, "Ab1", "G3 C4 Eb4", .88),
        (81.5, 2.5, "G2", "F3 Bb3 D4", .84),
        (84, 2, "C2", "G3 Bb3 D4 Eb4", .86),
        (86, 3, "Bb1", "Ab3 C4 Eb4 F4", .81),
        (89, 4, "G2", "G3 Bb3 D4 Eb4", .92),
        (93, 4, "Ab1", "G3 Bb3 C4 Eb4", .88),
        (97, 1.5, "Bb1", "Ab3 C4 D4 F4", .83),
        (98.5, 3.5, "C2", "G3 Bb3 D4 Eb4", .86),
        (102, 3.5, "F2", "Ab3 C4 Eb4 G4", .89),
        (105.5, 3.5, "Ab1", "G3 C4 Eb4 F4", .83),
        (109, 2.5, "G2", "F3 Bb3 C4 D4", .81),
        (111.5, 4, "C2", "G3 Bb3 D4 Eb4", .79),
        (115.5, 4.5, "D2", "F3 Bb3 C4 F4", .78),
        (120, 3, "Ab1", "G3 C4 Eb4", .82),
        (123, 3, "G2", "G3 Bb3 Eb4", .85),
        (126, 3, "F2", "Ab3 C4 Eb4 G4", .83),
        (129, 3, "Bb1", "Ab3 C4 D4 F4", .85),
        (132, 2, "C2", "G3 Bb3 D4 Eb4", .99),
        (134, 2, "Ab1", "G3 Bb3 C4 Eb4", .98),
        (136, 1.69, "Bb1", "Ab3 C4 D4 F4", .93),
        (139, 2.5, "Eb2", "G3 Bb3 C4 F4", 1.17),
        (141.5, 2.5, "Ab1", "G3 Bb3 C4 Eb4", 1.00),
        (144, 2, "F2", "Ab3 C4 Eb4 G4", .98),
        (146, 2, "Bb1", "Ab3 C4 Eb4 F4", .98),
        (148, 2.5, "Eb2", "G3 Bb3 D4 F4", 1.12),
        (150.5, 1.72, "Eb2", "G3 Bb3 C4 Eb4", .77)
    ]:
        for i, note in enumerate(notes.split()):
            bow(at + i*.019, note, span, .0215*level, (i-1.5)*.111)
        bass(at, root, span-.26, .195*level)
    for at, name in [(6.51, "D2"), (17.52, "C2"), (25.5, "Bb1"), (32.5, "F2"),
                     (42.51, "C2"), (53.01, "G2"), (64.5, "G2"), (75.01, "F2"),
                     (85.51, "G2"), (92.52, "Eb2"), (98.01, "Bb1"), (110.99, "D2"),
                     (131.52, "G2"), (133.34, "G2"), (135.30, "Eb2")]:
        bass(at, name, .26, .072)


def line(start, notes, offsets, accents, pan=.27, sustain=.57, color=.38):
    for i, (note, dt, amp) in enumerate(zip(notes.split(), offsets, accents, strict=True)):
        side = pan*(-1)**i if np.isscalar(pan) else pan[i]
        key(start+dt+.016, note, amp/1000, side, sustain, color)


def melody():
    # A rising fifth followed by a soft descending answer.
    line(0, "Bb3 F4 G4 D4 Eb4", [.018,.54,1.28,2.03,2.74], [113,91,86,59,48],
         [-.18,.22,.12,-.25,.11], .78, .66)
    line(3.5, "Bb3 D4 F4 G4 Eb4 C4", [0,.76,2.22,3.5,4.27,5.54], [71,59,52,78,57,49], .29,.70)
    halo(9.75, "Eb5", .014, .34)
    # Inspection and pair comparison, in a narrower register.
    line(11, "G3 D4 Bb3 Ab3 Eb4 C4", [0,1.02,2.51,3.5,4.53,5.98], [70,52,41,69,53,48], -.33,.49,.24)
    for at, side, notes in [(18,-1,"G3 Bb3 F4"), (22,1,"G3 Bb3 Eb4"), (26,-1,"Ab3 C4 G4")]:
        line(at, notes, [0,.78,1.56], [71,43,61], [side*.41,side*.25,side*.12], .71,.40)
    line(29.5, "C4 F4 Eb4", [0,1.25,2.45], [64,50,43], -.23,.63)
    halo(30.81, "F5", .016, .24)
    # Three candidates and a gentler pair of slow chords under the distance formula.
    for at, pattern in [(33, "G3 D4 F4"), (36, "G3 Eb4 D4"), (39, "Ab3 C4 G4")]:
        line(at, pattern, [.03,.52,1.25], [65,43,48], [.28,-.31,.16], .38,.20)
    line(41, "Eb4 C4", [.012,.75], [48,39], -.23,.44)
    for at, notes in [(43, "Bb3 D4 Eb4 C4 Eb4 F4"), (50, "Bb3 D4 G4 G3 Bb3 Eb4")]:
        line(at, notes, [0,.076,2.26,3.50,3.59,5.52], [64,58,47,66,54,44], .28,.84)
    halo(43.04, "Bb4", .014, -.59)
    halo(46.60, "C5", .014, .56)
    halo(53.61, "Eb5", .015, .16)
    # Merge illustrations converge in the stereo field.
    for at, notes in [(57, "Ab3 C4 G4"), (61, "Bb3 D4 F4"), (65, "G3 Bb3 Eb4")]:
        line(at, notes, [.032,.83,1.51], [64,48,48], [-.5,.45,.03], .54,.24)
    for at, notes in [(68.5, "Bb3 F4 D4"), (72, "Ab3 Eb4 C4"), (75.5, "G3 D4 Bb3")]:
        line(at, notes, [0,.86,2.01], [61,48,45], [-.29,.17,-.04], .78,.43)
    halo(77.55, "D5", .012, .34)
    for at, notes in [(79, "Ab3 Eb4 C4"), (81.5, "G3 D4 Bb3"), (84, "C4 G4 Eb4")]:
        line(at, notes, [.02,.638,1.027], [66,43,53], [.10,-.34,.32], .41,.27)
    line(86, "Bb3 C4 F4", [.013,.51,1.506], [65,45,56], .21,.63)
    # Traveling counterpoint under the route selection.
    for at, side, notes in [(89,-1,"Bb3 D4 G4"), (91,1,"G3 Bb3 Eb4"),
                            (93,-1,"Ab3 C4 G4"), (95,1,"C4 Eb4 Bb3")]:
        line(at, notes, [0,.381,1.016], [67,48,41], [side*.40,side*.1,-side*.25], .40,.32)
    line(97, "Bb3 F4", [.025,.52], [60,43], .28,.54)
    line(98.5, "G3 C4 D4", [0,.751,1.528], [71,47,42], -.25,.62)
    # Reverse the pitch contour and pan as the three jobs exchange positions.
    line(101.75, "Ab3 C4 Eb4 G4 Eb4 C4 Ab3", [0,.625,1.25,1.875,2.50,3.125,3.75],
         [70,51,49,64,49,51,70], [-.50,-.32,-.17,0,.17,.32,.50], .41,.46)
    line(105.5, "Eb4 F4 C4 D4 Bb3", [.81,1.54,2.52,3.54,4.27], [53,44,39,65,46], -.30,.61)
    line(111.5, "G3 D4 Bb3 F3 C4 Bb3", [0,.061,2.22,4,4.12,6.51], [68,54,39,56,51,43], .20,.73)
    halo(118.04, "Bb4", .016, -.30)
    # One figure over four different bass notes for the four possible routes.
    for at, notes in [(120, "C4 G4 Eb4"), (123, "Bb3 F4 Eb4"),
                      (126, "Ab3 Eb4 C4"), (129, "Bb3 F4 D4")]:
        line(at, notes, [.01,.753,1.505], [67,52,54], [.26,-.24,.12], .64,.33)
    for at, notes in [(132, "C4 G3 D4 Eb4 G4"), (134, "C4 Eb4 Bb3 C4 G4"), (136,"Bb3 F4 C4 D4 F4")]:
        line(at, notes, [.01,.52,.779,1.259,1.517], [79,48,43,58,46], .30,.30,.49)
    # Five color families, with a softer octave reflection moving the other way.
    for i, name in enumerate(["Eb3", "G3", "Bb3", "C4", "F4"]):
        at = 139.01 + .4*i
        key(at, name, .108, -.51 + .255*i, .84,.77)
        halo(at+.013, name[:-1]+str(1+int(name[-1])), .035, .52-.26*i)
        silk(at, .0068, -.55+.275*i, .116)
    line(141.5, "Eb4 C4 G4", [.035,.81,1.563], [86,59,53], .29,.70)
    line(144, "Ab3 C4 G4 F4 C4", [.023,.781,1.278,2.04,2.84], [72,56,69,73,57], -.25,.53)
    # The opening fifth now falls to the tonic and dissolves into room tone.
    line(148, "Bb3 F4 G4 D4 Eb4 G3", [.031,.56,1.29,2.02,2.53,2.59],
         [108,87,79,53,90,66], [-.19,.17,.27,-.24,-.14,.21], .81,.66)
    halo(150.54, "Eb5", .022, .34)


def movement():
    for at, gain, width, hz in [
        (.012,.213,.24,47), (3.5,.184,.16,50), (7,.163,.15,53),
        (11,.145,.16,51), (14.5,.134,.13,54), (18,.139,.17,49), (22,.134,.16,52),
        (26,.122,.16,54), (29.5,.118,.15,54), (33,.154,.14,50), (36,.142,.13,53),
        (39,.138,.14,54), (43,.15,.19,49), (46.5,.133,.17,53), (50,.14,.16,50),
        (53.5,.131,.17,52), (57,.135,.16,51), (61,.121,.13,54), (65,.14,.14,52),
        (68.5,.136,.15,51), (72,.132,.16,49), (75.5,.139,.14,53),
        (79,.158,.16,55), (81.5,.143,.14,49), (84,.149,.15,51),
        (86,.146,.17,55), (97,.121,.15,54), (98.5,.151,.16,50), (102,.124,.13,54),
        (105.5,.143,.17,51), (109,.113,.15,49), (111.5,.141,.16,51), (115.5,.128,.16,54),
        (120,.14,.16,53), (123,.15,.15,50), (126,.15,.15,53), (129,.15,.15,50),
        (139,.262,.24,45), (141.5,.169,.15,53), (144,.186,.14,55), (146,.176,.14,53),
        (148,.223,.25,46), (150.5,.128,.16,49)
    ]:
        beat(at, gain, width, hz)
    for at in [33,36,39,79,81.5,84,86,89,91,93,95,132,134,136,144,146]:
        level = 1.22 if at >= 132 else .87
        if 89 <= at < 97 or 132 <= at < 138:
            beat(at, .165*level)
        beat(at+1.01, .083*level, .11)
        for j, dt in enumerate([.26,.76,1.27,1.76]):
            silk(at+dt, .0058*level, (-1)**j*.39)
        tick(at+.51, .018*level, -.26)
        tick(at+1.516, .020*level, .24)
    for start, count, dt, side in [
        (11.6,4,.271,1), (13.89,3,.192,-1), (15.83,5,.223,1),
        (19.7,2,.215,-1), (23.2,2,.215,1), (27.2,2,.215,-1),
        (57.14,3,.39,1), (61.13,3,.39,-1), (65.15,3,.39,1),
        (79.21,4,.273,-1), (81.71,5,.225,1), (84.22,6,.188,-1), (87.21,5,.154,1),
        (101.79,4,.313,-1), (104.53,4,.313,1),
        (114.72,5,.331,1), (116.79,6,.277,-1),
        (132.14,6,.245,-1), (134.12,7,.204,1), (136.62,8,.165,-1)
    ]:
        for i in range(count):
            gain = rng.uniform(.011,.021)*(1.34 if start >= 132 else 1)
            tick(start+i*dt+rng.uniform(-.012,.012), gain, side*(i/(count-1)-.5))
    for cue in [
        (.32,.31,1.28,.005,1), (3.44,1.02,1.34,.011,-1), (10.95,.92,1.37,.009,1),
        (17.94,.78,.83,.008,-1), (21.91,.59,.71,.005,1), (29.48,.91,.74,.006,1),
        (32.91,.92,.92,.009,-1), (42.93,.98,1.20,.010,1), (49.98,.92,.88,.006,-1),
        (56.94,.81,.94,.007,1), (65.02,.72,.81,.006,-1), (68.44,.83,.95,.007,1),
        (78.97,1.03,1.18,.009,-1), (87.84,.69,.57,.007,1), (88.97,.76,.95,.008,-1),
        (98.42,.68,.94,.007,1), (103.63,1.82,1.95,.010,-1), (105.52,.73,.95,.006,1),
        (111.42,.64,.75,.007,-1), (119.91,.79,.88,.008,1), (131.93,.93,1.43,.012,-1),
        (134.82,.79,.93,.009,1), (137.83,.56,.18,.009,-1), (139.04,.95,1.96,.017,1),
        (141.42,.75,.86,.007,-1), (143.97,.82,1.87,.012,1), (147.96,1.12,1.92,.012,-1)
    ]:
        pass_by(*cue)


def render():
    # Dark, alternating reflections and a short synthetic diffuse room.
    wet = band(delay, 310, 3100).astype(np.float32)
    for i in range(1, 4):
        offset = round(i*.375*RATE)
        main[offset:] += wet[:-offset, ::-1 if i%2 else 1] * .44**(i-1)
    del wet
    space[:] = band(space, 186, 7900)
    for k, gain in [(.024,.19),(.052,.17),(.083,.14),(.119,.093)]:
        offset = round(k*RATE)
        main[offset:] += space[:-offset, ::-1]*gain
    t = time(4)
    for side in (0, 1):
        source = .69*space[:, side]+.43*space[:, 1-side]
        for lo, hi, tau, level in [(186,2480,.50,.84), (2260,7450,.25,.28)]:
            impulse = rng.normal(size=len(t))*np.exp(-t/tau)*ramp((t-.016)/.086)
            impulse /= np.linalg.norm(impulse)
            wet = signal.oaconvolve(band(source,lo,hi), impulse)
            main[:,side] += level*wet[:len(main)]
    # Keep full midrange detail in the instrumental master, with gentle bass
    # control so the piano and the cue notes translate to laptop speakers.
    main[:] = band(main, 33, 15000)
    bass_filter = signal.butter(2, 104, "lowpass", fs=RATE, output="sos")
    main[:] -= .085*signal.sosfiltfilt(bass_filter, main.mean(axis=1))[:,None]
    main[:960] *= ramp(time(.02)/.02)[:,None]
    main[-2*RATE:] *= ramp(1-time(2)/2)[:,None]
    mix = .876*np.tanh(2.24*main)
    dither = rng.random(mix.shape, dtype=np.float32)-rng.random(mix.shape, dtype=np.float32)
    pcm = np.rint(32767*mix+dither).astype("<i2")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    wavfile.write(OUTPUT, RATE, pcm)
    print(f"{OUTPUT.name}  {len(pcm)/RATE:.3f} s  {RATE} Hz stereo PCM16")
    print(f"Peak {20*np.log10(abs(mix).max()):.2f} dBFS, RMS {10*np.log10(np.mean(mix**2)):.2f} dBFS")


if __name__ == "__main__":
    changes()
    melody()
    movement()
    render()
