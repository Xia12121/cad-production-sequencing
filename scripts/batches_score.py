"""Instrumental score for the 56-second animation of rounds and batches.

Run this script directly to reuse the walkthrough's instruments, reverb and
mastering with a new arrangement. Cue times are in seconds from picture start.
"""
import numpy as np

import method_score as audio


LENGTH = 56
OUTPUT = audio.PROJECT / "build" / "film" / "batches-score.wav"


def harmony():
    # Bass descends as the setup time drops. The final suspended chord leaves
    # a brief breath before the five groups are revealed at 20.5 seconds.
    for at, span, bass, upper, gain in [
        (0, 2.5, "D2", "F3 A3 C4 E4", 1.06),
        (2.5, 2.5, "C2", "F3 A3 C4 G4", .94),
        (5, 2, "Bb1", "F3 A3 C4 D4", .89),
        (7, 2.25, "D2", "F3 A3 C4 E4", .99),
        (9.25, 2.25, "C2", "E3 G3 A3 D4", .95),
        (11.5, 2.25, "Bb1", "F3 A3 C4 D4", .91),
        (13.75, 2.25, "A1", "F3 A3 C4 E4", .91),
        (16, 2.25, "G1", "F3 A3 Bb3 D4", .93),
        (18.25, 1.63, "C2", "G3 Bb3 D4 F4", .80),
        (20.5, 2.5, "F2", "A3 C4 D4 G4", 1.12),
        (23, 2.5, "D2", "F3 A3 C4 E4", .94),
        (25.5, 2.5, "Bb1", "F3 A3 C4 D4", .93),
        (28, 3, "F2", "A3 C4 D4 G4", .90),
        (31, 4, "G2", "F3 Bb3 D4 A4", .77),
        (35, 4, "C2", "G3 Bb3 D4 F4", .81),
        (39, 1, "C2", "G3 Bb3 D4 E4", .83),
        (40, 2, "D2", "F3 A3 C4 F4", 1.02),
        (42, 2, "Bb1", "F3 A3 C4 D4", .97),
        (44, 2, "G2", "F3 A3 Bb3 D4", .91),
        (46, 2, "C2", "G3 Bb3 D4 E4", .86),
        (48, 2.5, "F2", "A3 C4 E4 G4", 1.08),
        (50.5, 1.5, "A1", "F3 A3 C4 D4", .85),
        (52, 2.05, "F2", "A3 C4 D4 F4", .91)
    ]:
        for i, note in enumerate(upper.split()):
            audio.bow(at + i*.022, note, span, .021*gain, (i-1.5)*.12)
        audio.bass(at, bass, span-.24, .19*gain)
        if at in (0, 20.5, 48):
            audio.beat(at+.007, .224, .225, 46)
        else:
            audio.beat(at+.007, .148*gain, .15, 52)


def melody():
    # The opening piano figure returns in the relative major at the end.
    audio.line(0, "A3 E4 F4 C4 D4", [.024,.62,1.24,1.88,2.50],
               [108,83,77,51,72], [-.23,.17,.31,-.17,.14], .77,.63)
    audio.line(2.5, "A3 G4 F4 D4 C4", [.11,.97,1.57,2.51,3.46],
               [56,68,53,70,45], .27,.66)
    audio.halo(5.03, "A4", .021, -.42)

    # One short, syncopated figure per round, with a softer final pass.
    for i, notes in enumerate(["D4 A3 E4 F4", "C4 G3 D4 E4", "Bb3 F3 C4 D4",
                               "A3 F3 C4 E4", "G3 D4 F4 A4", "C4 G3 D4 F4"]):
        at = 7 + 2.25*i
        side = (-1)**i
        audio.line(at, notes, [.007,.383,.755,1.49],
                   [83,48,57,52] if i < 5 else [69,42,49,36],
                   [-.35*side,.14*side,.33*side,-.12*side], .38,.43)
        audio.beat(at+1.124, .079,.12,55)
        for j in range(3):
            audio.tick(at+.19+j*.377, .014, side*(.42-.38*j))
        if i < 5:
            audio.silk(at+1.685, .005, -.33*side)

    for i, note in enumerate(["F3", "A3", "C4", "D4", "G4"]):
        at = 20.505 + i*.39
        side = -.51 + .255*i
        audio.key(at, note, .103, side, .82,.74)
        audio.halo(at+.017, note[:-1]+str(1+int(note[-1])), .028, -side)
        audio.silk(at, .006, side,.12)

    # Three batches enter with the same contour over different bass notes.
    for i, notes in enumerate(["A3 C4 E4 D4", "A3 C4 D4 Bb3", "A3 C4 G4 F4"]):
        at = 23 + i*2.5
        audio.line(at, notes, [.018,.512,.77,1.51], [76,49,58,50], (i-1)*.31,.51,.37)
        audio.tick(at+.266, .016,-.20)
        audio.tick(at+1.25, .013,.17)
    # Different parts answer at different pitches, matching parts in unison.
    audio.line(31, "D4 A4 Bb3 F4", [.07,.56,2.04,2.53], [70,46,65,48],
               [-.40,-.23,.38,.22], .74,.33)
    for at, side in [(35,-.34), (37,.34)]:
        audio.line(at, "C4 G4", [.06,.56], [73,53], [side,side*.7], .78,.44)
    audio.halo(37.60, "G5", .015,.27)

    # Reflect the melody about 42 s as the second route reverses.
    audio.line(39, "G3 D4", [.01,.49], [58,40], .27,.52)
    audio.line(40, "A3 C4 D4 F4 A4 F4 D4 C4 A3",
               np.arange(9)*.5, [83,45,58,48,71,48,58,45,83],
               np.linspace(-.52,.52,9), .44,.46)
    for i in range(8):
        audio.tick(40.247+i*.5, .016, .51-i*.146)
    audio.line(44, "D4 F4 G4 E4 D4", [.09,.79,2.02,2.52,3.28],
               [55,48,63,52,40], -.21,.64)
    audio.line(48, "C4 G4 A4 E4 F4 D4 C4 F4 A3",
               [.024,.62,1.24,1.88,2.50,3.27,4.01,4.08,4.14],
               [109,82,79,52,73,52,78,84,58], .22,.86,.63)
    audio.halo(52.10, "F5", .022,.34)


def render():
    audio.LENGTH = LENGTH
    audio.OUTPUT = OUTPUT
    audio.rng = np.random.default_rng(350612)
    audio.main = np.zeros((LENGTH * audio.RATE, 2), dtype=np.float32)
    audio.space = np.zeros_like(audio.main)
    audio.delay = np.zeros_like(audio.main)
    harmony()
    melody()
    for cue in [
        (.28,.26,1.08,.006,1), (4.94,.94,1.14,.011,-1),
        (7.13,.74,1.45,.013,1), (11.54,.71,1.10,.007,-1),
        (16.08,.67,1.08,.007,1), (20.56,.95,1.65,.016,-1),
        (22.93,.71,1.52,.009,1), (30.96,1.04,1.44,.011,-1),
        (35.04,.72,1.09,.009,1), (39.02,.65,.92,.007,-1),
        (42.01,1.91,1.94,.013,-1), (44.02,.42,1.13,.008,1),
        (47.98,1.03,1.39,.012,-1)
    ]:
        audio.pass_by(*cue)
    audio.render()


if __name__ == "__main__":
    render()
