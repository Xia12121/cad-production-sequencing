"""Music-only extensions for the two 80-part films.

Run this script to synthesize the 184 s explanation and 54 s overview.
The original opening arrangements and instrument buses are reused before
mixing so the new phrases share their room, delay and dynamics.
"""
import numpy as np

import film_score as overview
import method_score as method


def chord(at, span, root, notes, level=1.):
    for i, note in enumerate(notes.split()):
        method.bow(at + .019*i, note, span, .0215*level, (i-1.5)*.111)
    method.bass(at, root, span-.26, .195*level)
    method.beat(at+.008, .164*level, .154, 51)


def grouping():
    # Gather the families over a suspended dominant, then open to E-flat.
    for at, span, root, upper in [
        (89, 2, "C2", "G3 Bb3 D4 Eb4"), (91, 2, "Ab1", "G3 C4 Eb4 F4"),
        (93, 2, "F2", "Ab3 C4 Eb4 G4"), (95, .9, "Bb1", "Ab3 C4 D4 F4")
    ]:
        chord(at, span, root, upper, .91)
    for i, notes in enumerate(["G3 C4 D4 Eb4 G4", "Ab3 Eb4 G4 C4 Bb3", "C4 G3 Bb3 C4 F4"]):
        at = 89+2*i
        method.line(at, notes, [.02,.40,.762,1.026,1.50], [76,48,54,44,57], (-1)**i*.31,.38,.42)
        method.beat(at+1, .084,.11,55)
        for j in range(5):
            method.tick(at+.176+.277*j, .016, (-1)**i*(.44-.22*j))
    method.line(95, "Bb3 F4", [.024,.40], [67,44], -.21,.34)
    chord(96.2, 2.3, "Eb2", "G3 Bb3 C4 F4", 1.15)
    for i, name in enumerate(["Eb3", "G3", "Bb3", "C4", "F4"]):
        at = 96.202+.387*i
        pan = -.51+.255*i
        method.key(at, name, .109, pan, .87,.76)
        method.halo(at+.018, name[:-1]+str(int(name[-1])+1), .031, -pan)
        method.silk(at, .008, pan,.121)
    chord(98.5, 2.5, "Ab1", "G3 C4 Eb4 F4", .97)
    method.line(98.5, "Eb4 G4 C4", [.025,.793,1.524], [78,56,47], -.25,.61)


def lid_example():
    # Three candidate starts followed by a mirrored run for the reversal.
    for at, span, root, upper, answer in [
        (101, 3, "G2", "F3 Bb3 C4 D4", "Bb3 D4 G4 F4"),
        (104, 3, "C2", "G3 Bb3 D4 Eb4", "G3 D4 Eb4 Bb3"),
        (107, 4, "F2", "Ab3 C4 Eb4 G4", "Ab3 Eb4 G4 C4")
    ]:
        chord(at, span, root, upper, .85)
        method.line(at, answer, [.014,.534,1.251,2.018], [68,46,56,39], [-.34,-.12,.17,.34],.48,.32)
        for i in range(4):
            method.tick(at+.275+i*.407, .015, -.39+i*.26)
    method.halo(109.54, "G5", .016,.33)
    chord(111, 3, "Bb1", "Ab3 C4 D4 F4", .85)
    method.line(111, "Bb3 F4 D4", [.01,.068,1.571], [65,51,43], -.27,.68)
    chord(114, 4, "Ab1", "G3 C4 Eb4 F4", .88)
    method.line(114, "Ab3 C4 Eb4 G4 Bb4 G4 Eb4 C4 Ab3", np.arange(9)*.5,
                [68,49,51,44,62,44,51,49,68], np.linspace(-.51,.51,9),.41,.44)
    for i in range(8):
        method.tick(114.246+i*.5, .016,.50-i/7)
    chord(118, 3, "G2", "F3 Bb3 D4 Eb4", .80)
    chord(121, 3, "Bb1", "Ab3 C4 D4 F4", .91)
    method.line(118, "Bb3 Eb4 D4 Bb3 F4 C4", [.04,.801,1.538,3.011,3.767,4.53],
                [59,41,47,65,56,45], .26,.62)


def families():
    # A held pair for the file order, four moving notes, then a chord on
    # the settled route. Rotate the voicing and direction with each family.
    for i, (root, upper, tune, chime) in enumerate([
        ("C2", "G3 Bb3 D4 Eb4", "G3 D4 Bb3 C4 Eb4 G4 D4 Eb4", "Eb5"),
        ("Ab1", "G3 Bb3 C4 Eb4", "C4 G4 Eb4 C4 Bb3 G3 C4 Eb4", "C5"),
        ("Eb2", "G3 Bb3 D4 F4", "Bb3 F4 G3 Bb3 D4 F4 G4 D4", "G5"),
        ("F2", "Ab3 C4 Eb4 G4", "Ab3 Eb4 G4 Eb4 C4 Ab3 C4 G4", "G5"),
        ("Bb1", "Ab3 C4 D4 F4", "Bb3 F4 C4 D4 F4 Bb4 F4 D4", "F5")
    ]):
        at = 124+6*i
        side = (-1)**i
        chord(at, 5.7, root, upper, .92)
        method.line(at, tune, [.018,.085,1.244,1.751,2.253,2.758,3.757,3.833],
                    [71,54,51,41,47,49,72,55], side*np.array([-.22,.19,-.44,-.13,.15,.46,.24,-.23]),.59,.46)
        method.pass_by(at+2.51, 1.31, 1.18,.010,side)
        for j in range(6):
            method.tick(at+1.329+.359*j, .017, side*(.46-.184*j))
        method.beat(at+1.51,.085,.12,54)
        method.beat(at+3.756,.124,.16,49)
        method.bass(at+3.748, root, 1.45,.114)
        method.halo(at+3.792, chime,.021,-.37*side)
        method.silk(at+3.74, .006,.2*side,.119)


def totals():
    for at, span, root, upper in [
        (154, 3, "Eb2", "G3 Bb3 D4 F4"), (157, 3, "G2", "F3 Bb3 C4 D4"),
        (160, 4, "Ab1", "G3 Bb3 C4 Eb4"), (164, 3.5, "C2", "G3 Bb3 D4 Eb4"),
        (167.5, 3.5, "Ab1", "G3 C4 Eb4 F4"), (171, 3, "G2", "F3 Bb3 C4 D4"),
        (174, 2, "F2", "Ab3 C4 Eb4 G4"), (176, 2, "Bb1", "Ab3 C4 D4 F4"),
        (178, 2.5, "Eb2", "G3 Bb3 D4 F4"), (180.5, 1.62, "Eb2", "G3 Bb3 C4 Eb4")
    ]:
        chord(at, span, root, upper, 1.11 if at in (154,178) else .91)
    for at, tune in [(154, "Bb3 D4 F4"), (157, "Bb3 D4 G4"), (160, "C4 Eb4 G4"),
                     (164, "C4 G4 Eb4"), (167.5, "C4 G4 Bb3"), (171, "Bb3 F4 D4")]:
        method.line(at, tune, [.02,.794,1.536], [78,51,57], [.22,-.24,.10],.71,.44)
    method.halo(162.06, "Eb5", .019,-.33)
    method.line(174, "Ab3 C4 G4 F4 D4 C4", [.024,.53,1.27,2.01,2.54,3.28], [74,53,61,66,52,47],.26,.43)
    method.line(178, "Bb3 F4 G4 D4 Eb4 G3", [.029,.554,1.271,2.02,2.53,2.61],
                [109,87,79,53,91,66], [-.19,.17,.27,-.24,-.14,.21],.81,.66)
    method.halo(180.55, "Eb5", .022,.34)


def long_score():
    method.LENGTH = 184
    method.OUTPUT = method.OUTPUT.with_name("family-score.wav")
    method.rng = np.random.default_rng(161730)
    method.main = np.zeros((method.LENGTH*method.RATE, 2), np.float32)
    method.space = np.zeros_like(method.main)
    method.delay = np.zeros_like(method.main)
    method.changes()
    method.melody()
    method.movement()
    cut = 89*method.RATE
    fade = method.ramp(1-method.time(.25)/.25)
    for bus in (method.main, method.space, method.delay):
        bus[cut-len(fade):cut] *= fade[:, None]
        bus[cut:] = 0
    grouping()
    lid_example()
    families()
    totals()
    for at, lead, tail, level, side in [
        (89.02,.21,1.17,.010,-1), (93.2,.88,1.16,.009,1), (96.22,.96,1.88,.016,-1),
        (101.01,.74,.86,.008,1), (110.96,.77,.91,.008,-1), (116,1.86,1.92,.011,1),
        (118.01,.45,.68,.006,-1), (123.96,.94,1.21,.010,1), (154,.98,1.51,.012,-1),
        (164,.87,.92,.008,1), (173.97,.86,1.78,.012,-1), (177.96,1.12,1.92,.012,1)
    ]:
        method.pass_by(at, lead, tail, level, side)
    method.render()


def short_score():
    # Retain the original D-major opening through the color reveal. Lengthen
    # the breath at 18 s by 200 ms so the five accents begin at 19.2 s.
    s = overview
    s.OUT = s.OUT.with_name("family-short.wav")
    s.SECONDS = 54
    rate = s.SR
    s.rng = np.random.default_rng(72539)
    for bus in (s.dry, s.strings, s.room, s.echo):
        # place() references the dry bus by default. Preserve that array.
        bus.resize((s.SECONDS*rate, 2), refcheck=False)
        bus.fill(0)
    s.duck = np.ones(len(s.dry))
    s.harmony()
    s.melody()
    s.motion()
    s.light()
    breath, cut, shift = rate*18, rate*24, rate//5
    fade = s.ramp(s.clock(.16)/.16)[:, None]
    for bus in (s.dry, s.strings, s.room, s.echo):
        bus[breath+shift:cut] = bus[breath:cut-shift].copy()
        bus[breath:breath+shift] = 0
        bus[breath-len(fade):breath] *= 1-fade
        bus[breath+shift:breath+shift+len(fade)] *= fade
        bus[cut-len(fade):cut] *= 1-fade
        bus[cut:] = 0
    s.duck[breath+shift:cut] = s.duck[breath:cut-shift].copy()
    s.duck[cut:] = 1

    # Each four-second section has its own bass motion and the same light
    # mechanical accents. Release the high note when the parts settle.
    for i, (root, upper, tune) in enumerate([
        ("B1", "A3 B3 D4 F#4", "F#4 B3 D4 F#4 A4 D5"),
        ("G2", "G3 B3 D4 A4", "B4 A4 F#4 D4 B3 D5"),
        ("D2", "A3 C#4 E4 F#4", "A3 D4 E4 F#4 A4 E5"),
        ("E2", "G3 B3 D4 F#4", "G4 B4 F#4 D4 B3 G4"),
        ("A1", "A3 B3 C#4 E4", "C#4 A3 B3 C#4 E4 A4")
    ]):
        at = 24+4*i
        side = (-1)**i
        s.cloud(at-.19, upper, 3.91,.107,.46,.93)
        s.bass(at, root, 1.84,.234)
        s.bass(at+2.25, root, 1.39,.18)
        for j, (note, dt, gain) in enumerate(zip(tune.split(), [.024,.781,1.259,1.746,2.26,2.78],
                                                 [.121,.078,.089,.069,.084,.109], strict=True)):
            s.key(at+dt, note, gain, side*(-.4+.16*j), .69 if j == 5 else .43, .57)
        s.glide(at+1.79, 1.09, 1.04,.024,side)
        s.pulse(at,.243,50,.165)
        s.pulse(at+1.51,.13,55,.11)
        s.pulse(at+2.76,.174,52,.13)
        for j in range(5):
            s.latch(at+.819+.38*j,.023,side*(.42-.21*j))
        s.brush(at+2.779,.009,side*.21,.12)
    for at, span, root, upper in [(44, 2, "G2", "G3 B3 D4 F#4"), (46, 2.5, "A1", "A3 B3 C#4 E4"),
                                  (48.5, 3.4, "D2", "A3 D4 E4 F#4 A4")]:
        s.cloud(at-.19, upper, span,.111,.42,1.29)
        s.bass(at, root, span-.24,.244)
        s.pulse(at,.282,46,.21)
    s.phrase(44, [(.022,"B3",.114,-.22), (.77,"F#4",.089,.27), (1.29,"D4",.082,-.11),
                  (2.01,"C#4",.112,.19), (2.78,"E4",.088,-.25), (3.56,"B3",.068,.18)])
    s.glide(48.45, 1.04, 1.78,.032,-1)
    s.phrase(48.5, [(.018,"F#4",.144,-.19), (.064,"A3",.117,.18), (.767,"A4",.115,.24),
                    (1.28,"E5",.096,.18), (2.04,"D5",.119,-.11), (2.091,"F#4",.081,.12)],
             decay=.91, glass=.71, repeats=.107)
    s.finish()


if __name__ == "__main__":
    short_score()
    long_score()
