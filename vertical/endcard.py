"""The BLITZEDO end card, animated from the studio's own logo (blitzedo_website/public/blitzedo-logo-original.jpeg).

Beat-synced to the logo cues in each film's score:
  launch   a comet leaves the bottom of the frame (the cars' booster comet)
  write    the comet traces the red orbit crescent, which draws on behind it
  circles  the two white circles pop in
  slam     BLIT (from the left) and ZEDO (from the right) slam together on the bar downbeat
  settle   the reflection fades in, the tagline types on, blitzedo.com, a heartbeat pulse
Brand colours from the website's CSS: red #ED1C24, dark red #A00E15, paper #F3F0E9, night #111212.
The logo file is read from the sibling blitzedo_website checkout (pass --logo to point elsewhere);
it is not copied into this repository.
"""
import math, os
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as nd

ROOT = Path(__file__).resolve().parent
LOGO = os.environ.get('BLITZEDO_LOGO', str(ROOT.parents[1] / 'blitzedo_website' / 'public' / 'blitzedo-logo-original.jpeg'))
FONT = str(ROOT.parent / 'afterlight' / 'fonts' / 'BarlowCondensed-Bold.ttf')
RED = np.array([237, 28, 36], np.float32) / 255.; RED_DARK = np.array([160, 14, 21], np.float32) / 255.
PAPER = np.array([243, 240, 233], np.float32) / 255.; NIGHT = np.array([17, 18, 18], np.float32) / 255.
TAGLINE = 'WE BUILD WORLDS, ONE PIXEL AT A TIME.'; URL = 'BLITZEDO.COM'


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def ease_back(q):
    q = min(1., max(0., q)); return 0. if q <= 0 else 1 + 2.2 * (q - 1) ** 3 + 1.2 * (q - 1) ** 2


class EndCard:
    def __init__(self, W, H, cues, logo=LOGO):
        """cues: dict(write0, write1, slam, settle, type0, type1, heart, beat, length)."""
        self.W, self.H, self.c = W, H, cues
        src = np.asarray(Image.open(logo).convert('RGB')).astype(np.float32) / 255.
        r, g, b = src[..., 0], src[..., 1], src[..., 2]
        red = (r > .62) & (g < .35) & (b < .35) & (r - g > .45)
        white = (r > .80) & (g > .80) & (b > .80)
        yy, xx = np.mgrid[0:src.shape[0], 0:src.shape[1]]
        top = yy < 575; word = (yy > 585) & (yy < 765)
        self.lay = {k: m.astype(np.float32) for k, m in
                    dict(crescent=red & top, circles=white & top, blit=white & word, zedo=red & word).items()}
        for k in self.lay:                                      # soften the hard thresholds back into anti-aliased edges
            self.lay[k] = np.clip(nd.gaussian_filter(self.lay[k], .6) * 1.4, 0, 1)
        refl = src * (yy >= 765)[..., None]; self.refl = refl
        # Crescent drawing order: angle around the orbit centre, from its lower-right tip over the top to the left tip.
        cy, cx = 395., 530.; ang = np.arctan2(yy - cy, xx - cx)            # image y points down
        sweep = (np.where(ang > 1.4, ang - 2 * math.pi, ang) - 1.4) / (-2 * math.pi * .72)
        self.sweep = np.clip(sweep, 0, 1)
        cm = self.lay['crescent'] > .5; self.cres_pts = np.column_stack([xx[cm], yy[cm], self.sweep[cm]])
        lab, n = nd.label(self.lay['circles'] > .5); sizes = nd.sum(np.ones_like(lab), lab, range(1, n + 1))
        order = np.argsort(sizes)[::-1][:2]; self.circles = []
        for k in order:
            m = lab == (k + 1); y, x = np.nonzero(m); self.circles.append((m.astype(np.float32), x.mean(), y.mean()))
        # Placement of the 1024 px logo in the frame.
        mn = min(W, H); self.scale = (W * .92 if H > W else H * .78) / 1024.; self.ox = W / 2 - 512 * self.scale
        self.oy = (H * .40 if H > W else H * .46) - 470 * self.scale
        self.rng = np.random.default_rng(7)

    def place(self, layer, dx=0., sc=1., about=None):
        """Scale and position a logo-space layer into the frame (returns frame-sized array)."""
        W, H, s = self.W, self.H, self.scale * sc
        img = Image.fromarray((np.clip(layer, 0, 1) * 255).astype(np.uint8))
        if about is not None and sc != 1.:
            ax, ay = about; size = int(1024 * s)
            img = img.resize((size, size), Image.BICUBIC); ox = self.ox + ax * self.scale - ax * s + dx; oy = self.oy + ay * self.scale - ay * s
        else:
            img = img.resize((int(1024 * s), int(1024 * s)), Image.BICUBIC); ox = self.ox + dx; oy = self.oy
        canvas = Image.new(img.mode, (W, H)); canvas.paste(img, (int(round(ox)), int(round(oy))))
        return np.asarray(canvas).astype(np.float32) / 255.

    def frame(self, t, beat_phase=None):
        c = self.c; W, H = self.W, self.H; S = min(W, H) / 1080.
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        v = np.sqrt(((xx - W / 2) / W) ** 2 + ((yy - H * .45) / H) ** 2)
        out = NIGHT * (1.15 - .55 * v)[..., None]
        hz = H * (.62 if H > W else .70)                                   # the website's red horizon line
        out += RED * (np.exp(-((yy - hz) / (2.2 * S)) ** 2) * .9 + np.exp(-((yy - hz) / (26 * S)) ** 2) * .18)[..., None] * sstep(c['slam'] - .2, c['settle'], t)
        glow = np.zeros((H, W), np.float32); col = out
        # crescent: drawn on by the comet
        prog = sstep(c['write0'], c['write1'], t) * 1.02
        cres = self.lay['crescent'] * (self.sweep <= prog)
        cres_f = self.place(cres); col = col * (1 - cres_f[..., None]) + RED * cres_f[..., None]; glow += cres_f
        if c['write0'] - .45 < t < c['write1'] + .05:                     # the comet: rises from below, then rides the crescent
            if t < c['write0']:
                q = (t - c['write0'] + .45) / .45; hx, hy = W * .5 + W * .18 * (1 - q), H * (1 - q * .5) + (self.oy + 545 * self.scale) * q * 0
                end = self.cres_pts[self.cres_pts[:, 2].argmin()]; hx = W * .55 * (1 - q) + (self.ox + end[0] * self.scale) * q; hy = H * (1.02 - q * .02) * (1 - q) + (self.oy + end[1] * self.scale) * q
            else:
                p = self.cres_pts; k = np.argmin(np.abs(p[:, 2] - min(prog, 1.))); hx, hy = self.ox + p[k, 0] * self.scale, self.oy + p[k, 1] * self.scale
            d2 = (xx - hx) ** 2 + (yy - hy) ** 2
            head = np.exp(-d2 / (14 * S) ** 2) * 1.6 + np.exp(-d2 / (60 * S) ** 2) * .5
            col = col + (np.array([1., .85, .85]) * head[..., None]); glow += head * .5
            for _ in range(14):                                         # sparks shed by the comet
                a = self.rng.uniform(0, 2 * math.pi); r = self.rng.uniform(8, 70) * S
                sx, sy = hx + math.cos(a) * r, hy + math.sin(a) * r + self.rng.uniform(0, 30) * S
                col = col + RED * (np.exp(-((xx - sx) ** 2 + (yy - sy) ** 2) / (2.5 * S) ** 2) * .9)[..., None]
        # circles pop on the beats inside the write
        for k, (m, cx, cy) in enumerate(self.circles):
            tp = c['write0'] + (c['write1'] - c['write0']) * (.55 + .3 * k)
            s = ease_back((t - tp) / .28)
            if s > 0:
                f = self.place(m, sc=max(.01, s), about=(cx, cy)); col = col * (1 - f[..., None]) + f[..., None]; glow += f * .8
        # the wordmark slams together on the downbeat
        q = (t - (c['slam'] - .22)) / .22
        if q > 0:
            e = 1 - (1 - min(1., q)) ** 3; off = (1 - e) * W * .7
            for key, sgn, colr in (('blit', -1, np.ones(3)), ('zedo', 1, RED)):
                f = self.place(self.lay[key], dx=sgn * off)
                if q < 1:                                               # horizontal smear while it flies
                    f = nd.uniform_filter1d(f, size=max(1, int(off * .25) + 1), axis=1)
                col = col * (1 - f[..., None]) + colr * f[..., None]; glow += f * (.9 if key == 'zedo' else .7)
            flash = math.exp(-max(0., t - c['slam']) * 9) * (t >= c['slam'])
            col = col + flash * .10
            ring_r = max(0., t - c['slam']) * 2400 * S; d = np.sqrt((xx - W / 2) ** 2 + (yy - (self.oy + 680 * self.scale)) ** 2)
            col = col + RED * (np.exp(-((d - ring_r) / (10 * S)) ** 2) * math.exp(-max(0., t - c['slam']) * 4) * (t >= c['slam']))[..., None]
        rf = sstep(c['slam'], c['settle'], t)
        if rf > 0:
            col = col + np.stack([self.place(self.refl[..., i]) for i in range(3)], -1) * rf
        # glow pulses on the beat after the slam, and the heartbeat
        bp = beat_phase if beat_phase is not None else ((t - c['slam']) % c['beat']) / c['beat']
        pulse = .55 + (.35 * math.exp(-bp * 6) if t > c['slam'] else 0) + 1.2 * math.exp(-((t - c['heart']) / .09) ** 2) + .6 * math.exp(-((t - c['heart'] - .17) / .08) ** 2)
        g = nd.gaussian_filter(glow, 18 * S) * 1.0 + nd.gaussian_filter(glow, 60 * S) * .8
        col = col + RED * (g * pulse)[..., None]
        img = Image.fromarray((np.clip(col, 0, 1) * 255).astype(np.uint8)); dr = ImageDraw.Draw(img)
        n_chars = int(len(TAGLINE) * sstep(c['type0'], c['type1'], t) + .999 * (t > c['type0']))
        if n_chars:
            f1 = ImageFont.truetype(FONT, int((44 if H > W else 40) * S)); y1 = hz + 70 * S
            dr.text((W / 2, y1), ' '.join(TAGLINE[:n_chars]).replace('   ', '  '), font=f1, fill=tuple(int(x * 255) for x in PAPER), anchor='mm')
            if t > c['type1']:
                a = sstep(c['type1'], c['type1'] + .25, t); f2 = ImageFont.truetype(FONT, int(58 * S))
                dr.text((W / 2, y1 + 92 * S), URL, font=f2, fill=(int(237 * a + 17 * (1 - a)), int(28 * a + 18 * (1 - a)), int(36 * a + 18 * (1 - a))), anchor='mm')
                bx = W / 2 - 230 * S; dr.polygon([(bx, y1 + 92 * S + 3 * S), (bx + 30 * S, y1 + 92 * S + 3 * S), (bx + 26 * S, y1 + 92 * S - 3 * S), (bx - 4 * S, y1 + 92 * S - 3 * S)], fill=(237, 28, 36))
        if t > c['length'] - .35:
            a = sstep(c['length'] - .35, c['length'], t)
            img = Image.blend(img, Image.new('RGB', img.size, (4, 2, 10)), a)
        return np.asarray(img)


def cues_for(beat, length=None):
    """Logo cue times for a film at this beat length (the same structure in both films' scores)."""
    return dict(write0=beat, write1=4 * beat - .07, slam=4 * beat, settle=5 * beat, type0=5.4 * beat, type1=7.0 * beat,
                heart=6.6 * beat if beat == .5 else 6.5 * beat, beat=beat, length=length or 8 * beat)
