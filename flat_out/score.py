"""FLAT OUT soundtrack: the music changes genre with each dimension and art style.

120 BPM, F minor throughout, so every style change lands on the same grid:
3D cinematic -> the flattening (the sound narrows to mono and a thin band) -> cel synth-pop ->
manga taiko and pentatonic plucks -> blueprint minimal techno -> riso lo-fi -> 8-bit chiptune ->
1D flatline -> 0D silence -> the big bang (everything at once) -> blitzedo.
Built with blitz_cut/synth.py (NumPy + SciPy); master.py sets the final loudness.
"""
import sys, math, wave
from pathlib import Path
import numpy as np
from scipy import signal

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / 'blitz_cut'))
import synth as Y  # noqa: E402
import flat as FL  # noqa: E402

SR = Y.SR; N = int(FL.DURATION * SR)
Y.N = N
rng = np.random.default_rng(45)
B = FL.BEAT; BAR = FL.BAR; NOTE = Y.NOTE; Fn = 29
secs, noise, saw, sine, lp, hp, bp = Y.secs, Y.noise, Y.saw, Y.sine, Y.lp, Y.hp, Y.bp
add, place = Y.add, Y.place


def fresh():
    Y.dry = np.zeros((N, 2)); Y.send = np.zeros((N, 2)); Y.bass_bus = np.zeros((N, 2)); Y.duck = np.ones(N)


L = int(2.8 * SR); tq = np.arange(L) / SR
IR = np.stack([rng.normal(size=L), rng.normal(size=L)], 1) * np.exp(-tq * 2.6)[:, None]
for c in range(2):
    IR[:, c] = lp(IR[:, c], 5000) * .6 + lp(IR[:, c], 1500) * .4
IR[:int(.012 * SR)] = 0; IR /= np.sqrt((IR ** 2).sum(0))


def bus(wet=.5):
    w = np.stack([signal.fftconvolve(Y.send[:, c], IR[:, c])[:N] for c in range(2)], 1)
    return Y.dry + w * wet + Y.bass_bus * Y.duck[:, None]


def win(a, b, fade=.02):
    q = np.arange(N) / SR
    return (np.clip((q - a) / fade, 0, 1) * np.clip((b - q) / fade, 0, 1))[:, None]


def env(d, a=.005, rel=.05):
    q = secs(d); return np.minimum(q / a, 1) * np.minimum((d - q) / rel, 1).clip(0)


def square(hz, d, duty=.5):
    q = secs(d); ph = (np.cumsum(np.broadcast_to(np.asarray(hz, float), q.shape)) / SR) % 1; return np.where(ph < duty, 1., -1.) * .5


def tri(hz, d):
    q = secs(d); ph = (np.cumsum(np.broadcast_to(np.asarray(hz, float), q.shape)) / SR) % 1; return (np.abs(ph - .5) * 4 - 1) * .6


def pluck(t, hz, g=.1, pan=0., d=1.2, bright=.5, rev=.3):
    n = int(d * SR); p = max(2, round(SR / hz)); buf = rng.uniform(-1, 1, p); y = np.empty(n); damp = .5 + .49 * bright
    for i in range(n):
        y[i] = buf[i % p]; buf[i % p] = .995 * (damp * buf[i % p] + (1 - damp) * buf[(i + 1) % p])
    add(t, y * np.minimum(np.arange(n) / 40, 1), g, pan, rev)


def kick(t, g=1., tight=1.):
    Y.kick(t, g)


def chord_pad(t, d, notes, g, cutoff=1200., rev=.5):
    s = sum(saw(NOTE(n), d, det, 24) for n in notes for det in (-.004, .004)); add(t, lp(s, cutoff) * env(d, .4, .5), g / len(notes), 0, rev)


# =================================================================== 0-11 s: 3D cinema, then the flattening
fresh()
chord_pad(0., 11., (Fn + 12, Fn + 15, Fn + 19, Fn + 24), .08, 700., .6)
for b0, a in ((.6, .9), (1.3, 1.), (1.9, 1.1), (2.4, 1.2)):
    Y.heartbeat(b0, a * .7)
q = secs(2.2); x = q / 2.2
add(2.5, Y.sweep_bp(noise(2.2), 400 + 5000 * x, 2.5) * np.sin(np.pi * x), .10, rev=.4)          # the veins flood
for k in range(10):
    pluck(2.5 + k * .2, NOTE(Fn + 48 + (0, 3, 7, 10, 12)[k % 5]), .035, -.5 + k * .1, .8, .8, .6)
add(4.0, lp(noise(.1), 2200) * np.exp(-secs(.1) * 45), .25, rev=.3); Y.taiko(4.0, .3)
for k in range(6):
    Y.tick(4.6 + k * .1, 900 + 80 * (k % 2), .07, -.3 if k % 2 else .3)
for p_, a in zip(FL.POPS, (.6, .8)):
    Y.impact(p_, .45 * a, 0, .5); Y.taiko(p_, .5 * a)
Y.reverse_swell(FL.IGNITION, 1.2, 1.)
Y.braam(FL.IGNITION, Fn, 1.4, 3.0, 2600.); Y.impact(FL.IGNITION, 1.2); Y.sub_drop(FL.IGNITION, 90, 24, 2.2, 1.)
for k in range(8):                                                        # the drive begins
    t = FL.IGNITION + .5 + k * B
    if t < 10.6:
        Y.kick(t, .8); Y.hat(t + B / 2, .5)
t0 = FL.IGNITION - .1; d = 11. - t0; q = secs(d)
bst = np.interp(q, q[::480], [FL.boost(t0 + v) for v in q[::480]])
n = noise(d); roar = lp(n, 240) * 2. + bp(n, 300, 2400) * .4 + np.tanh(2 * saw(46 + 20 * bst, d, 0, 25)) * .4
add(t0, roar * bst, .16, -.1, .1); add(t0 + .013, roar * bst, .15, .1, 0.)
Y.riser(8.6, 10.6, 1.0)
A = bus()
# The flattening: the sound narrows to mono and into a thin band before it snaps into 2D.
i0, i1 = int(8.4 * SR), int(10.6 * SR); seg = A[i0:i1].copy(); k = np.linspace(0, 1, i1 - i0)[:, None] ** 1.6
mono = seg.mean(1, keepdims=True); seg = seg * (1 - k) + mono * k
narrow = np.stack([Y.sweep_bp(seg[:, c], 400 + 2600 * np.linspace(0, 1, len(seg)), 4.) for c in range(2)], 1)
A[i0:i1] = seg * (1 - k * .85) + narrow * k * 1.4
A *= win(0, 10.86, .01)
TRACK = A

# =================================================================== 11-17 s: CEL synth-pop
fresh(); a0, a1 = FL.ACT['anime']
Y.impact(a0, .7, 0, .9); add(a0, hp(noise(1.5), 5000) * np.exp(-secs(1.5) * 2.5), .12, rev=.5)      # crash
prog = [(Fn + 37, Fn + 41, Fn + 44), (Fn + 39, Fn + 43, Fn + 46), (Fn + 36, Fn + 39, Fn + 43), (Fn + 36, Fn + 39, Fn + 43)]   # Db Eb Cm Fm
roots = [Fn + 1 + 12, Fn + 3 + 12, Fn + 12 - 12 + 12, Fn + 12]
t = a0; i = 0
while t < a1 - 1e-3:
    bi = int((t - a0) / BAR) % 4; ch = prog[(int((t - a0) / (BAR / 2))) % 4]
    if i % 4 == 0:
        Y.kick(t, .9)
    if i % 8 == 4:
        Y.clap(t, .7)
    if i % 2 == 1:
        Y.hat(t, .6, .3)
    arp = ch[(i // 1) % 3] + (12 if (i // 3) % 2 else 0)
    add(t, lp(saw(NOTE(arp), B / 4 * .9, .006, 30) + saw(NOTE(arp), B / 4 * .9, -.006, 30), 5000) * env(B / 4 * .9, .002, .03), .045, (-.5 if i % 2 else .5), .3)
    if i % 2 == 0:
        r = roots[(int((t - a0) / (BAR / 2))) % 4] - 12
        place(Y.bass_bus, t, lp(np.tanh(2 * saw(NOTE(r + (12 if i % 4 else 0)), B / 2 * .9, 0, 20)), 900) * env(B / 2 * .9, .004, .03), .14)
    t += B / 4; i += 1
mel = [Fn + 48, Fn + 51, Fn + 53, Fn + 55, Fn + 56, Fn + 55, Fn + 51, Fn + 53]
for k, nn in enumerate(mel * 2):
    tt = a0 + BAR + k * B / 2
    if tt < a1 - .2:
        d = B / 2 * .95; add(tt, (square(NOTE(nn) * (1 + .004 * np.sin(secs(d) * 30)), d, .3) * .6 + sine(NOTE(nn), d) * .5) * env(d, .01, .08), .035, .15, .4)
TRACK = TRACK + bus() * win(a0, a1 + .05)

# =================================================================== 17-23 s: MANGA taiko and plucks
fresh(); m0, m1 = FL.ACT['manga']
penta = [Fn + 36, Fn + 39, Fn + 41, Fn + 43, Fn + 46, Fn + 48]
for k in range(int((m1 - m0) / B)):
    t = m0 + k * B
    Y.taiko(t, .9 if k % 4 == 0 else .5, -.2 if k % 2 else .2)
    if k % 2:
        add(t + B / 2, hp(noise(.08), 2500) * np.exp(-secs(.08) * 50), .14, .3, .2)
    pluck(t, NOTE(penta[(k * 3) % 6]), .07, -.4, .9, .35, .4)
    pluck(t + B / 2, NOTE(penta[(k * 2 + 1) % 6] + 12), .045, .4, .6, .35, .4)
    if (t - m0) % BAR < 1e-6:
        for j in range(3):                                         # panels slapping onto the page
            tp = t + j * B
            if tp < m0 + 2 * BAR:
                add(tp, bp(noise(.06), 800, 4000) * np.exp(-secs(.06) * 60), .3, (-.4, .4, 0)[j], .3)
q = secs(m1 - m0); fl = sine(NOTE(Fn + 60) * (1 + .01 * np.sin(q * 30)), m1 - m0) * (.5 + .5 * np.sin(q * 1.3) ** 2) + bp(noise(m1 - m0), 1500, 3000) * .3
add(m0, fl * win(0, m1 - m0, .3)[:len(q), 0], .02, .3, .6)                 # a breathy flute line
t_s = m0 + 2 * BAR
for j in range(16):                                                       # the splash page: a taiko roll
    Y.taiko(t_s - BAR / 2 + j * B / 8, .25 + .4 * j / 16, (-.3, .3)[j % 2])
Y.impact(t_s, 1.1); Y.sub_drop(t_s, 90, 26, 1.8, .9)
q = secs(BAR * .9); add(t_s + .1, np.tanh(3 * saw(55 + 30 * (q / q[-1]), BAR * .9, 0, 30)) * np.sin(np.pi * q / q[-1]), .1, rev=.2)   # VRRRMMM
TRACK = TRACK + bus() * win(m0, m1 + .05)

# =================================================================== 23-27 s: BLUEPRINT minimal techno
fresh(); b0, b1 = FL.ACT['blueprint']
for k in range(int((b1 - b0) / B)):
    t = b0 + k * B; Y.kick(t, .75)
    add(t + B / 2, hp(noise(.03), 6000) * np.exp(-secs(.03) * 120), .12, .4, .05)
    place(Y.bass_bus, t + B / 2, sine(NOTE(Fn + 12), B / 2 * .9) * env(B / 2 * .9, .003, .05), .2)
    if k % 4 == 2:
        add(t, bp(noise(.05), 1000, 5000) * np.exp(-secs(.05) * 70), .15, -.2, .2)
for k in range(int(1.6 / .045)):                                          # the pen drawing the car: typewriter clicks
    t = b0 + k * .045 + rng.random() * .01
    add(t, bp(noise(.015), 2000, 9000) * np.exp(-secs(.015) * 300), .08, -.6 + 1.2 * k * .045 / 1.6, .1)
for k in range(5):                                                        # dimension lines appear with blips
    t = b0 + (3 + k) * B; add(t, sine(1760 + 220 * k, .12) * np.exp(-secs(.12) * 30), .05, .3, .4)
TRACK = TRACK + bus() * win(b0, b1 + .05)

# =================================================================== 27-31 s: RISO lo-fi
fresh(); r0, r1 = FL.ACT['riso']
for k in range(int((r1 - r0) / B)):
    t = r0 + k * B
    if k % 4 in (0, 3):
        Y.kick(t + (.08 if k % 4 == 3 else 0), .7)
    if k % 4 == 2:
        Y.clap(t, .6)
    Y.hat(t + B / 2 + .03, .3, .2)
rhodes = [(Fn + 24, Fn + 31, Fn + 34, Fn + 39), (Fn + 22, Fn + 29, Fn + 32, Fn + 36)]
for k in range(4):
    t = r0 + k * BAR / 2; d = BAR / 2 * .95; q = secs(d)
    s = sum(sine(NOTE(n), d) * (1 + .3 * np.sin(2 * np.pi * 2 * NOTE(n) * q)) for n in rhodes[k % 2]) * (1 + .15 * np.sin(2 * np.pi * 4.5 * q))
    add(t, lp(s, 2200) * env(d, .02, .4) * np.exp(-q * .9), .05, 0, .4)
q = secs(r1 - r0); cr = (rng.random(len(q)) < .003) * rng.normal(size=len(q)) * 3 + rng.normal(size=len(q)) * .02
add(r0, bp(cr, 800, 8000), .25, 0, 0.)
Rb = bus()
i0, i1 = int(r0 * SR), int(r1 * SR); pos = np.arange(i1 - i0) + 30 * np.sin(np.arange(i1 - i0) / SR * 2 * np.pi * .7)   # tape wow
Rb[i0:i1] = np.stack([np.interp(i0 + pos, np.arange(N), Rb[:, c]) for c in range(2)], 1)
Rb = np.stack([lp(Rb[:, c], 5500) for c in range(2)], 1)
TRACK = TRACK + Rb * win(r0, r1 + .05)

# =================================================================== 31-35 s: 8-BIT chiptune, then 1D and 0D
fresh(); p0, p1 = FL.ACT['pixel']
chip = [Fn + 48, Fn + 51, Fn + 55, Fn + 60, Fn + 55, Fn + 51, Fn + 53, Fn + 56]
for k in range(int((p1 - p0) / (B / 4))):
    t = p0 + k * B / 4; d = B / 4 * .9
    add(t, square(NOTE(chip[k % 8] + (0 if (k // 16) % 2 == 0 else -2)), d, .25) * env(d, .001, .02), .08, .2, .1)
    if k % 2 == 0:
        add(t, tri(NOTE(Fn + 12 + (0, 0, 3, 5)[(k // 16) % 4]), B / 2 * .9) * env(B / 2 * .9, .002, .02), .2, 0, 0.)
    if k % 4 == 0:
        q = secs(.12); add(t, sine(150 * np.exp(-q * 30) + 50, .12) * np.exp(-q * 25), .35, 0, 0.)
    if k % 8 == 4:
        add(t, ((rng.random(int(.1 * SR)) > .5) * 2 - 1.) * np.exp(-secs(.1) * 30), .1, 0, 0.)
for k in range(8):                                                        # coin blips as the score climbs
    t = p0 + .25 + k * B; q = secs(.12); add(t, square(np.where(q < .04, 988, 1319), .12, .5) * np.exp(-q * 18), .04, .4, 0.)
C8 = bus(.2) * win(p0, 36.0, .01)
C8 = np.round(C8 * 24) / 24                                               # a touch of bit crush
i0 = int(35.0 * SR); i1 = int(36.1 * SR); k = np.linspace(0, 1, i1 - i0)[:, None]
C8[i0:i1] = C8[i0:i1] * (1 - k) ** 2                                      # the music collapses...
q = secs(36.95 - 35.0); hz = 2200 * np.exp(-q * .3); fl_ = sine(hz, 36.95 - 35.0) * np.minimum(q / .3, 1) * np.where(q < 1.6, 1., np.clip((1.95 - q) / .35, 0, 1))
line = np.zeros((N, 2)); line[i0:i0 + len(fl_)] = (fl_ * .1)[:, None]          # ...into one flat tone (1D)
q = secs(.05); dot_ = sine(3500, .05) * np.exp(-q * 60); j = int(36.62 * SR); line[j:j + len(dot_)] += (dot_ * .08)[:, None]   # the point (0D)
TRACK = TRACK + C8 + line

# =================================================================== 37-41 s: THE BIG BANG, every dimension at once
fresh(); g0, g1 = FL.ACT['bang']
Y.reverse_swell(g0, .32, 1.3)
Y.braam(g0, Fn, 1.8, 3.8, 3400.); Y.impact(g0, 1.6); Y.sub_drop(g0, 120, 20, 3.0, 1.4)
for k in range(int((g1 - g0) / B)):
    t = g0 + k * B; Y.kick(t, 1.)
    if k % 2:
        Y.clap(t, 1.)
    Y.hat(t + B / 2, .8, .35 if k % 2 else -.35)
    Y.taiko(t, .35, -.3)
    for h in range(2):
        nn = (Fn + 12, Fn + 12, Fn + 24, Fn + 15)[(2 * k + h) % 4]
        b = np.tanh(2. * (saw(NOTE(nn), B / 2 * .9, 0, 25) + saw(NOTE(nn), B / 2 * .9, .008, 25) + 1.3 * sine(NOTE(nn - 12), B / 2 * .9)))
        place(Y.bass_bus, t + h * B / 2, lp(b, 1100) * env(B / 2 * .9, .006, .02), .17)
    for s4 in range(4):
        tt = t + s4 * B / 4; nn = ((Fn + 48, Fn + 51, Fn + 55, Fn + 60)[(k + s4) % 4])
        add(tt, lp(saw(NOTE(nn), B / 4 * .9, .006, 30), 6000) * env(B / 4 * .9, .002, .02), .03, .4 if s4 % 2 else -.4, .3)
        if k % 2:
            add(tt, square(NOTE(nn + 12), B / 4 * .8, .25) * env(B / 4 * .8, .001, .02), .018, 0, .1)
    pluck(t, NOTE(penta[k % 6] + 12), .04, .5, .6, .4, .3)
t0 = g0; d = g1 - g0 + .6; q = secs(d)
bst = np.interp(q, q[::480], [FL.boost(t0 + v) for v in q[::480]])
n = noise(d); roar = lp(n, 240) * 2. + bp(n, 300, 2600) * .5 + np.tanh(2 * saw(50 + 22 * bst, d, 0, 25)) * .45
add(t0, roar * bst, .14, -.1, .1); add(t0 + .013, roar * bst, .13, .1, 0.)
for t in (38.6, 39.8):
    q = secs(.45); x = q / .45; add(t - .2, Y.sweep_bp(noise(.45), 500 + 6000 * x ** 2, 2) * np.sin(np.pi * x) ** 2, .3, .6 if t < 39 else -.6, .25)
TRACK = TRACK + bus() * win(g0 - .9, g1 + .02, .02)

# =================================================================== 41-45 s: blitzedo
fresh(); L0 = FL.LOGO_T; W0, W1 = L0 + FL.T_WRITE0, L0 + FL.T_WRITE1
Y.impact(L0, .8, 0, .7); Y.sub_drop(L0, 80, 26, 1.6, .7); Y.zap(L0, FL.T_WRITE0 + .1, 0., -.3, 1.)
d = W1 - W0; q = secs(d); x = q / d
tone = np.sin(2 * np.pi * np.cumsum(NOTE(Fn + 52) * (1 + .012 * np.sin(2 * np.pi * 11 * q)) * (1 + .06 * x)) / SR)
sizzle = bp(noise(d), 3000, 9000) * (.5 + .5 * np.sin(2 * np.pi * 23 * q) ** 2)
pen = (tone * .5 + sizzle * .35) * np.minimum(x / .05, 1) * np.minimum((1 - x) / .05, 1)
for k in range(8):
    a, b = int(len(q) * k / 8), int(len(q) * (k + 1) / 8); place(Y.dry, W0 + a / SR, pen[a:b] * np.hanning(b - a) * 2, .09, -.7 + 1.4 * (k + .5) / 8)
yaman = [0, 2, 4, 6, 7, 9, 11, 12]
for li in range(8):
    tl = W0 + (W1 - W0) * (li + 1) / 8; Y.pluck_bell(tl, NOTE(Fn + 36 + yaman[li]), .06, -.7 + 1.4 * li / 7); Y.taiko(tl, .2, -.7 + 1.4 * li / 7)
F0 = L0 + FL.T_FILL0
Y.reverse_swell(F0, .9, 1.1); Y.impact(F0, 1.5); Y.sub_drop(F0, 100, 22, 3.0, 1.2); Y.braam(F0, Fn, 1.5, 3.4, 3400., 0, chord=(0, 7, 12, 16, 18, 23))
for k in range(60):
    tk = F0 + (k / 60) ** 1.2 * B * 1.1; hz = 2200 + rng.random() * 6000; qq = secs(.4)
    add(tk, np.sin(2 * np.pi * hz * qq) * np.exp(-qq * (14 + rng.random() * 20)), .026, -.8 + 1.6 * k / 60, .6)
q = secs(1.0); x = np.linspace(0, 1, len(q)); shing = Y.sweep_bp(noise(1.), 2000 + 9000 * x, 4) * np.sin(np.pi * x)
for k in range(6):
    a, b = int(len(q) * k / 6), int(len(q) * (k + 1) / 6); place(Y.dry, L0 + FL.T_SWEEP0 + a / SR, shing[a:b] * np.hanning(b - a) * 2, .13, -.7 + 1.4 * (k + .5) / 6)
th = L0 + FL.T_HEART; Y.heartbeat(th, 1.1)
for iv in (0, 12, 19, 24, 28):
    qd = secs(1.6); add(th + .05, sine(NOTE(Fn + 36 + iv), 1.6) * np.exp(-qd * 1.4) * np.minimum(qd / .05, 1), .025, 0, .8)
TRACK = TRACK + bus() * win(L0 - .9, FL.DURATION, .02)

# =================================================================== master bus
mix = hp(TRACK.T, 22).T
peak = signal.lfilter([1 - .9995], [1, -.9995], np.abs(mix).max(1))
thr = .5; gain = np.where(peak > thr, (thr + (peak - thr) / 3) / np.maximum(peak, 1e-9), 1.)
mix *= gain[:, None]; mix = np.tanh(mix * 1.6) / 1.6
q = np.arange(N) / SR; mix *= (np.minimum(q / .05, 1) * np.clip((FL.DURATION - q) / .6, 0, 1))[:, None]
mix /= max(1e-9, np.abs(mix).max()) / .89
with wave.open(str(ROOT / 'FLAT_score.wav'), 'wb') as f:
    f.setnchannels(2); f.setsampwidth(2); f.setframerate(SR)
    f.writeframes(np.int16(np.clip(mix, -1, 1) * 32767).tobytes())
print('SCORE COMPLETE', ROOT / 'FLAT_score.wav')
