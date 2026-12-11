"""FLAT OUT - a 45-second film in 3, 2, 1, 0... and 3 dimensions.

Vesper goes flat out, and flattens: 3D cinematic -> the flattening (a dolly zoom into a true
orthographic view) -> anime cel -> manga -> blueprint -> risograph -> pixel art -> a CRT line (1D)
-> a point (0D) -> a big bang back into 3D -> blitzedo in red.

The 3D frames come from the story film's renderer (hijack_film/film.py) with one car. The 2D
styles are built in styles2d.py from each frame's colour plus a G-buffer (normals, depth,
emissive flag) rendered alongside it.
"""
import sys, math, argparse, subprocess, time
import ctypes as C
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / 'hijack_film')); sys.path.insert(0, str(ROOT.parent / 'blitz_cut'))
import film as F  # noqa: E402
from engine import trans, rot, scale, smooth, lookat, perspective, ortho, normalize  # noqa: E402

F.ROOT = ROOT
FPS = 30; DURATION = 45.0
LETTERBOX = .045                     # 0 for the vertical cutdowns
BPM = 120.; BEAT = 60 / BPM; BAR = 4 * BEAT
VESPER = F.VESPER
FONT = F.FONT
LOGO_IMG = str(ROOT.parents[1] / 'blitzedo_website' / 'public' / 'blitzedo-logo-original.jpeg')
MARK_W = 11.0                        # width of the traced BLITZEDO mark in metres


def sm(t, a, b):
    return smooth((t - a) / (b - a))


def gauss(t, c, w):
    return math.exp(-((t - c) / w) ** 2)


# ------------------------------------------------------------------ the acts (seconds)
ACT = dict(cine=(0., 8.), flatten=(8., 11.), anime=(11., 17.), manga=(17., 23.), blueprint=(23., 27.),
           riso=(27., 31.), pixel=(31., 35.), line=(35., 37.), bang=(37., 41.), logo=(41., 45.))


def act_of(t):
    for k, (a, b) in ACT.items():
        if a <= t < b:
            return k
    return 'logo'


IGNITION = 6.0; POPS = (5.3, 5.6); BANG = ACT['bang'][0]; LOGO_T = ACT['logo'][0]


def speed(s):
    v = 30. * sm(s, IGNITION + .1, 8.2)
    v += 15. * sm(s, BANG, BANG + .6)
    return v * (1 - sm(s, LOGO_T - .4, LOGO_T + .4))


def boost(s):
    b = sum(a * gauss(s, p, .06) for p, a in zip(POPS, (.35, .5)))
    full = sm(s, IGNITION - .05, IGNITION + .5) * (1 - sm(s, LOGO_T - .2, LOGO_T + .6))
    return max(b, full)


_S = np.linspace(0, DURATION + 1, 46001); _DS = _S[1] - _S[0]
_TRAVEL = np.cumsum([speed(x) for x in _S]) * _DS
_FLOW = np.cumsum([.74 + .9 * boost(x) for x in _S]) * _DS


def travel(s):
    return float(np.interp(s, _S, _TRAVEL))


def flow_phase(s):
    return float(np.interp(s, _S, _FLOW))


def beat_pulse(t):
    return math.exp(-((t % BEAT)) * 9.)


def car_state(v, s):
    prism = sm(s, BANG, BANG + .4)
    st = dict(boost=boost(s), deploy=.05 + .95 * sm(s, 4.6, 5.2), dissolve=0., cool=0., drain=99., alive=1., desat=0.,
              fronts=(-99., 99.), mixW=(1., prism, prism))
    st['fill'] = 0. if s < 2.5 else 3.6 * (1 - (1 - min(1., (s - 2.5) / 2.0)) ** 2)
    beats = sum(a * gauss(s, b, .07) + .5 * a * gauss(s, b + .17, .06) for b, a in ((.6, .9), (1.3, 1.), (1.9, 1.1), (2.4, 1.2)))
    st['heart'] = .06 + beats + .55 * sm(s, 2.4, 3.0) + .25 * st['boost'] + .9 * gauss(s, BANG, .2) + .3 * beat_pulse(s) * (s > IGNITION)
    st['charge'] = .08 + .92 * sm(s, 0.3, 4.5)
    st['lamp'] = 0. if s < 4.0 else (.5 if s < 4.07 else 1.)
    st['flash'] = gauss(s, IGNITION, .07) + .35 * sum(gauss(s, p, .04) for p in POPS) + gauss(s, BANG, .08)
    sp = speed(s); vib = .004 * (sp / 40) * math.sin(s * 61) + .003 * st['boost'] * math.sin(s * 15)
    accel = (speed(s + .05) - speed(s - .05)) / .1
    st['pose'] = trans(-.06 * gauss(s, IGNITION, .16), -.035 * st['boost'] + vib, 0) @ rot(.0016 * accel + .012 * st['boost'], 'z')
    st['spin'] = -travel(s) / .435
    return st


# ------------------------------------------------------------------ the logo (one comet, Vesper's)
T_WRITE0, T_WRITE1 = BEAT, 4 * BEAT - .07
T_FILL0, T_FILL1 = 4 * BEAT, 5 * BEAT
T_RED0, T_RED1 = 4.6 * BEAT, 5.6 * BEAT
T_SWEEP0, T_SWEEP1 = 5.4 * BEAT, 6.6 * BEAT
T_HEART = 6.6 * BEAT
WALL = [0.]


def logo_clock():
    return WALL[0] - LOGO_T


def logo_state(s):
    tn = logo_clock()
    I = (.45 * sm(tn, 0., T_WRITE1) + 1.1 * sm(tn, T_FILL0, T_FILL1)) if tn > 0 else 0.
    return dict(time=-1., I=I, settle=0., sweep=0.)


F.car_state = car_state; F.flow_phase = flow_phase; F.logo_state = logo_state
F.beams = lambda t, p: []; F.streams = lambda t: []; F.ring_n = lambda t: 0.
F.flood = lambda t: (0., 0., 0. if t < BANG else 70. * sm(t, BANG, BANG + 1.2))
F.shock_rings = lambda t: [(-2.95, 0., t - e) for e in (IGNITION, BANG) if 0 <= t - e < 1.6][:4]


# ------------------------------------------------------------------ renderer: one car, any projection, plus a G-buffer
class Renderer(F.Renderer):
    def __init__(self, w, h):
        import logo_vec as LV
        super().__init__(w, h)
        self.world.burst.count = 0
        g = self.g; P = lambda vs, fs: g.program(F.shader(vs), F.shader(fs))
        self.gbufp = P('object.vert', 'gbuf.frag')
        self.gfb, self.gtex = g.framebuffer(w, h, True)
        self.gpix = np.empty((h, w, 4), np.float32)
        self.glassp = P('object.vert', 'glasslogo.frag'); self.strokep = P('stroke.vert', 'stroke.frag'); self.lsparkp = P('lspark.vert', 'lspark.frag')
        if Path(LOGO_IMG).exists():                            # the studio's own mark, traced; Vesper's comet draws all of it
            parts, groups = LV.logo_glyphs(LOGO_IMG, MARK_W)
            letters, gl, info = LV.build(None, F.LOGO_X, width=MARK_W, gl=parts); width = MARK_W
            LV.COMETS = {0: tuple(groups['orbit'] + groups['blit'] + groups['zedo'])}
        else:                                                  # fallback without the blitzedo_website checkout
            LV.COMETS = {0: tuple(range(8))}
            letters, gl, info = LV.build(FONT, F.LOGO_X); width = 14.
        nz = (car_state(VESPER, LOGO_T + 5)['pose'] @ np.array([-2.75, .48, 0, 1.]))[:3]
        paths = LV.comet_paths(gl, F.LOGO_X, {0: nz}, 0., T_WRITE0, T_WRITE1, width=width)
        self.letters = letters; self.strokes = LV.stroke_mesh(paths); self.lsparks = LV.spark_mesh(paths, 1800); self.logo_info = info
        for m in (self.letters, self.strokes, self.lsparks):
            m.upload(g)
        self.extra = {}

    def uniforms(self, p, t, eye, st, reflection=0.):
        F.Renderer.uniforms(self, p, t, self.shade_eye if hasattr(self, 'shade_eye') else eye, st, reflection)
        w = WALL[0]; tn = w - LOGO_T
        base = dict(travel=travel(t), speed=speed(t), beatPulse=beat_pulse(w) * (w > IGNITION) * .6, ringOn=0., cutFlash=0., glitch=0.,
                    zoomBlur=0., pump=.3 * beat_pulse(w) * (w > IGNITION), flashTint=(1., .8, 1.), brandRed=sm(tn, T_RED0, T_RED1) if tn > 0 else 0.)
        base.update(self.extra)
        for k, v in base.items():
            self.g.u(p, k, v)

    def scene(self, t, states, objs, vp, eye, view, reflection):
        mirror = scale(1, -1, 1) if reflection else np.eye(4, dtype=np.float32); ref = float(reflection); st = states[VESPER]
        self.opaque(t, VESPER, st, objs[VESPER], vp, eye, mirror, ref)
        self.transparent(t, VESPER, st, objs[VESPER], vp, eye, view, mirror, ref)
        tn = logo_clock()
        if tn < 0:
            return
        g = self.g; beatP = beat_pulse(tn)
        common = (('tnow', tn), ('beatP', beatP), ('solid', sm(tn, T_FILL0 - .05, T_FILL1)))
        if tn > T_FILL0 - .02:
            p = self.glassp; self.uniforms(p, t, eye, st, ref); g.u(p, 'vp', vp); g.u(p, 'lightvp', self.lv)
            for k, v in common + (('glassFill', sm(tn, T_FILL0, T_FILL1)), ('sweepPos', -2. + 18. * sm(tn, T_SWEEP0, T_SWEEP1)), ('heartWave', 1. if tn > T_HEART else 0.)):
                g.u(p, k, v)
            bw = [(u, vv - self.logo_info['base_y'], 0, 1.) for _, u, vv in self.logo_info['bowls']][:4]
            self.arr(p, 'bowls', bw + [(0, 0, 0, 0)] * (4 - len(bw)), 4)
            self.letters.draw(p, mirror)
        g.glEnable(0x0BE2); g.glBlendFunc(0x0302, 1); g.glDepthMask(0)
        for p, m in ((self.strokep, self.strokes), (self.lsparkp, self.lsparks)):
            self.uniforms(p, t, eye, st, ref); g.u(p, 'vp', vp); g.u(p, 'cameraRight', view[0, :3]); g.u(p, 'cameraUp', view[1, :3])
            for k, v in common:
                g.u(p, k, v)
            m.draw(p, np.eye(4, dtype=np.float32))
        g.glDepthMask(1); g.glDisable(0x0BE2)

    def view_proj(self, cam, jitter=(0., 0.)):
        """cam: dict(tgt, az, el, roll, fov or ortho half-height 'oh', dist) or dict(eye, tgt, fov, roll)."""
        tgt = np.asarray(cam['tgt'], float); aspect = self.w / self.h
        if 'eye' in cam:
            v = np.asarray(cam['eye'], float) - tgt; cam = dict(cam, dist=float(np.linalg.norm(v)))
            d = v / cam['dist']
        else:
            az, el = math.radians(cam['az']), math.radians(cam['el'])
            d = np.array([math.cos(az) * math.cos(el), math.sin(el), math.sin(az) * math.cos(el)])
        if cam.get('oh'):
            dist = 80.; eye = tgt + d * dist
            proj = ortho(-cam['oh'] * aspect, cam['oh'] * aspect, -cam['oh'], cam['oh'], dist - 40., dist + 60.)
        else:
            dist = cam['dist']; eye = tgt + d * dist
            proj = perspective(cam['fov'], aspect, max(.12, dist - 25.), dist + 80.)
        if abs(d[1]) > .995:                                   # straight down: lookat needs another up
            view = lookat(eye, tgt + np.array([.001, 0, 0]), cam.get('roll', 0.))
        else:
            view = lookat(eye, tgt, cam.get('roll', 0.))
        self.shade_eye = tgt + d * min(dist, cam.get('shade', 12.))
        J = np.eye(4, dtype=np.float32); J[0, 3] = jitter[0] * 2 / self.w; J[1, 3] = jitter[1] * 2 / self.h
        return eye, view, J @ proj @ view

    def render_view(self, t, cam, gbuf=False, seed=0., floor=True, jitter=(0., 0.)):
        g = self.g; s = t
        eye, view, vp = self.view_proj(cam, jitter); seye = self.shade_eye
        self.lightdir = normalize((.24 + .06 * math.sin(t * .16), .85, .48 + .07 * math.cos(t * .2)))
        c = np.array([cam['tgt'][0], 0, cam['tgt'][2]])
        self.lv = ortho(-14, 14, -12, 12, .1, 70) @ lookat(c + self.lightdir * 30, c)
        st = car_state(VESPER, s); states = {VESPER: st}; objs = {VESPER: self.world.objects(VESPER, st)}
        self.pulse_list = self.world.pulses(s, st)
        g.glEnable(0x0B71); g.glBindFramebuffer(0x8D40, self.sf); g.glViewport(0, 0, 3072, 3072); g.glClear(0x100)
        self.uniforms(self.shadow, s, seye, st); g.u(self.shadow, 'vp', self.lv); g.u(self.shadow, 'lightvp', self.lv)
        for m, M in objs[VESPER]:
            if m.name not in ('glass', 'veins'):
                m.draw(self.shadow, M)
        g.glBindFramebuffer(0x8D40, self.rf); g.glViewport(0, 0, self.w // 3, self.h // 3); g.glClearColor(0, 0, 0, 0); g.glClear(0x4000 | 0x100)
        if floor:
            self.scene(s, states, objs, vp, seye, view, True)
        g.glBindFramebuffer(0x8D40, self.fb); g.glViewport(0, 0, self.w, self.h); g.glClear(0x4000 | 0x100)
        self.uniforms(self.sky, s, seye, st); self.fs(self.sky, self.fb, self.w, self.h); g.glEnable(0x0B71)
        f = self.floor; self.uniforms(f, s, seye, st); g.u(f, 'vp', vp); g.u(f, 'lightvp', self.lv)
        g.u(f, 'boardSpacing', F.S); g.u(f, 'ringN', 0.); g.u(f, 'ringFlash', 0.); g.u(f, 'vBoost', st['boost']); g.u(f, 'vesperW', st['mixW'])
        self.arr(f, 'cars', [(0, 0, 0, 0.), (0, 0, 0, 1.), (0., 0., 1., 2.)], 4)
        self.arr(f, 'streamA', [(0, 0, 0, 0)] * 4, 4); self.arr(f, 'streamB', [(0, 0, 0, 0)] * 4, 4); self.arr(f, 'streamC', [(0, 0, 0, 0)] * 4, 4)
        g.u(f, 'flood', F.flood(s))
        rings = [(x, 0, z, a) for x, z, a in F.shock_rings(s)]; rings = [((st['pose'] @ np.array([x, 0, z, 1.]))[0], 0, z, a) for x, _, z, a in rings]
        rings += [(0, 0, 0, -1)] * (4 - len(rings)); self.arr(f, 'rings', rings[:4], 4)
        self.arr(f, 'nozzle', [(-2.75, 0., -1., 0.)], 4)
        self.bindtex(0, self.sd); self.bindtex(2, self.rt); self.sampler(f, 'shadowmap', 0); self.sampler(f, 'reflectionMap', 2)
        if floor:
            self.world.floor.draw(f, np.eye(4, dtype=np.float32))
        self.scene(s, states, objs, vp, seye, view, False)
        b = self.bloom; g.glUseProgram(b); self.sampler(b, 'src', 0)

        def blur(srcTex, dst, w, h, ext, step):
            self.bindtex(0, srcTex); g.glUseProgram(b); g.u(b, 'extract', ext); g.u(b, 'stepv', step); self.fs(b, dst, w, h)
        blur(self.tex, self.q1[0], self.qw, self.qh, 1., (1 / self.qw, 0)); blur(self.q1[1], self.q2[0], self.qw, self.qh, 0., (0, 1 / self.qh))
        blur(self.q2[1], self.q1[0], self.qw, self.qh, 0., (3 / self.qw, 0)); blur(self.q1[1], self.q2[0], self.qw, self.qh, 0., (0, 3 / self.qh))
        blur(self.tex, self.e1[0], self.ew, self.eh, 1.4, (2 / self.ew, 0)); blur(self.e1[1], self.e2[0], self.ew, self.eh, 0., (0, 2 / self.eh))
        blur(self.e2[1], self.e1[0], self.ew, self.eh, 0., (5 / self.ew, 0)); blur(self.e1[1], self.e2[0], self.ew, self.eh, 0., (0, 5 / self.eh))
        blur(self.tex, self.s1[0], self.qw, self.qh, 2.4, (1.5 / self.qw, 0))
        src, dst = self.s1, self.s2
        for k in (4., 9., 18., 30.):
            blur(src[1], dst[0], self.qw, self.qh, 0., (k / self.qw, 0)); src, dst = dst, src
        cp = self.comp; self.uniforms(cp, s, seye, st)
        self.bindtex(0, self.tex); self.bindtex(1, self.q2[1]); self.bindtex(3, self.e2[1]); self.bindtex(4, src[1])
        self.sampler(cp, 'src', 0); self.sampler(cp, 'glowA', 1); self.sampler(cp, 'glowB', 3); self.sampler(cp, 'streak', 4)
        g.u(cp, 'pixel', (1 / self.w, 1 / self.h)); g.u(cp, 'shake', cam.get('shake', 0.)); g.u(cp, 'frameSeed', seed); g.u(cp, 'fade', 1.)
        L = .2 + st['boost'] * 3.6
        for i, side in enumerate((-1, 1)):
            for key, x in [('heatA', -2.75), ('heatB', -2.75 - L)]:
                p = vp @ st['pose'] @ np.array([x, .48, side * .53, 1]); uv = p[:2] / p[3] * .5 + .5; g.u(cp, key + str(i), uv)
        self.fs(cp, 0, self.w, self.h)
        g.glReadPixels(0, 0, self.w, self.h, 0x1907, 0x1401, self.pixels.ctypes.data_as(C.c_void_p))
        col = self.pixels[::-1].copy()
        if not gbuf:
            return col, None, vp
        # G-buffer: normals and depth of the car (emissive parts flagged), background = 0.
        g.glBindFramebuffer(0x8D40, self.gfb); g.glViewport(0, 0, self.w, self.h); g.glClearColor(0, 0, 0, 0); g.glClear(0x4000 | 0x100); g.glEnable(0x0B71)
        p = self.gbufp; g.glUseProgram(p); g.u(p, 'vp', vp); g.u(p, 'view', view); g.u(p, 'reflectionPass', 0.)
        emissive = ('veins', 'plasma', 'frontlava', 'taillava', 'lavachannels', 'boostercore', 'filament')
        for m, M in objs[VESPER]:
            g.u(p, 'isEmissive', 1. if m.name in emissive else 0.); m.draw(p, M)
        g.glReadPixels(0, 0, self.w, self.h, 0x1908, 0x1406, self.gpix.ctypes.data_as(C.c_void_p))
        return col, self.gpix[::-1].copy(), vp

    def project(self, vp, p):
        q = vp @ np.array([*p, 1.]); q = q[:3] / q[3]
        return ((q[0] * .5 + .5) * self.w, (1 - (q[1] * .5 + .5)) * self.h)


# ================================================================== the director
import styles2d as S2  # noqa: E402
from PIL import ImageDraw, ImageFont  # noqa: E402


def q_of(t, a, b):
    return min(1., max(0., (t - a) / (b - a)))


def orbit_eye(tgt, dist, az, el):
    az, el = math.radians(az), math.radians(el)
    return np.asarray(tgt, float) + dist * np.array([math.cos(az) * math.cos(el), math.sin(el), math.sin(az) * math.cos(el)])


def cine_cam(t):
    if t < 2.5:
        q = smooth(q_of(t, 0, 2.5)); return dict(tgt=(-.24, 1.18, 0), az=62 - 10 * q, el=22 - 4 * q, dist=3.0 - .5 * q, fov=26)
    if t < 4.5:
        q = smooth(q_of(t, 2.5, 4.5)); return dict(tgt=(1.1 + .25 * q, .88, .05), az=20 + 50 * q, el=48 - 12 * q, dist=4.4 - .4 * q, fov=32)
    if t < 6.5:
        q = smooth(q_of(t, 4.5, 6.5)); return dict(tgt=(-2.15, .64, 0), az=142 + 14 * q, el=9 + 3 * q, dist=6.3 - .8 * q, fov=30,
                                                   shake=.6 * math.exp(-max(0, t - IGNITION) / .25) * (t > IGNITION))
    q = smooth(q_of(t, 6.5, 8.0)); return dict(tgt=(.4, .75, 0), az=25 + 30 * q, el=6 + 1 * q, dist=8.0 - 1.5 * q, fov=34)


def flatten_cam(t):
    """A dolly zoom that kills perspective: same framing, field of view to ~0, then a true orthographic camera."""
    q = smooth(q_of(t, 8.0, 10.6)); Hv = 3.8; tgt = (-.6 * q + .4 * (1 - q), 1.05 * q + .75 * (1 - q), 0)
    if t >= 10.6:
        return dict(tgt=(-.6, 1.05, 0), az=90, el=3, oh=Hv / 2)
    fov = 34. * (.8 / 34.) ** q; dist = Hv / (2 * math.tan(math.radians(fov) / 2))
    return dict(tgt=tgt, az=55 + 35 * q, el=7 - 4 * q, dist=dist, fov=fov)


ANIME_CAMS = [(11., 13., dict(tgt=(-.6, 1.05, 0), az=90, el=3, oh=1.9)), (13., 15., dict(tgt=(-.2, .85, 0), az=32, el=8, oh=2.25)),
              (15., 17., dict(tgt=(-2.9, .72, 0), az=90, el=3, oh=1.15))]
RISO_CAMS = [(27., 29., dict(tgt=(-.5, 1.55, 0), az=90, el=2, oh=2.2)), (29., 31., dict(tgt=(-.1, 1.4, 0), az=35, el=9, oh=2.45))]
PIXEL_CAM = dict(tgt=(-.6, 1.05, 0), az=90, el=3, oh=1.9)
BP_MAIN = dict(tgt=(1.0, 1.05, 0), az=90, el=0, oh=2.6)
BP_TOP = dict(tgt=(-.4, 0, 0), az=90, el=89.9, oh=3.0)
BP_FRONT = dict(tgt=(0, .95, 0), az=0, el=0, oh=1.45)


def cam_at(table, t):
    for a, b, c in table:
        if a <= t < b:
            return c
    return table[-1][2]


def manga_layout(t):
    k = int((t - ACT['manga'][0]) // BAR)
    if k == 0:
        cams = [dict(tgt=(0, .8, 0), az=100, el=4, dist=9., fov=30), dict(tgt=(1.38, .44, 1.0), eye=(2.9, .62, 3.0), fov=36),
                dict(tgt=(-.24, 1.18, 0), az=60, el=25, dist=2.8, fov=30)]
        boxes = [(.03, .04, .97, .55, .0), (.03, .58, .49, .96, .02), (.51, .58, .97, .96, .02)]
        return cams, boxes, 'speed'
    if k == 1:
        cams = [dict(tgt=(-2.4, .6, 0), az=150, el=10, dist=6., fov=34), dict(tgt=(1.8, .7, 0), az=20, el=4, dist=5.5, fov=34),
                dict(tgt=(0, 0, 0), az=90, el=89.9, dist=9., fov=40)]
        boxes = [(.03, .04, .6, .96, .03), (.62, .04, .97, .49, .0), (.62, .52, .97, .96, .0)]
        return cams, boxes, 'speed'
    return [dict(tgt=(1.0, .8, 0), az=15, el=5, dist=7.0 - 1.2 * q_of(t, 21., 23.), fov=48)], [(.0, .0, 1., 1., 0.)], 'focus'


def bang_cam(t):
    if t < 38.6:
        q = smooth(q_of(t, BANG, 38.6)); return dict(tgt=(.8, .8, 0), az=18, el=5, dist=7.2 - 1.6 * q, fov=42, shake=1.2 * math.exp(-(t - BANG) / .35))
    if t < 39.8:
        q = q_of(t, 38.6, 39.8); return dict(tgt=(-.3, .7, 0), az=200 + 200 * q, el=14 + 10 * math.sin(q * math.pi), dist=6.4, fov=34, roll=math.radians(25 * math.sin(q * 2 * math.pi)))
    q = smooth(q_of(t, 39.8, 41.0)); return dict(tgt=(-2.0, .6, 0), az=178, el=6, dist=7.5 - 1.5 * q, fov=38)


def logo_cam(t):
    if t < LOGO_T + T_FILL0:
        q = smooth(q_of(t, LOGO_T, LOGO_T + T_FILL0))
        return dict(eye=(-6.0 + 7.5 * q, 1.6 + 2.6 * q, 4.6 - 2.2 * q), tgt=(F.LOGO_X - 4. + 4. * q, 3.2 + 1.4 * q, -1. + 1. * q), fov=54 - 10 * q)
    q = q_of(t, LOGO_T + T_FILL0, DURATION)
    return dict(eye=(5.0 + 1.6 * q, 4.4 + .4 * q, 2.0 - 2.6 * q), tgt=(F.LOGO_X, 4.6, 0.), fov=42 - 2. * q)


def as_float(col):
    return col.astype(np.float32) / 255.


class Director:
    def __init__(self, w, h):
        self.r = Renderer(w, h); self.W, self.H = w, h; self.cache = {}

    # --- a 3D frame with jittered sub-frames (anti-aliasing + motion blur)
    def three_d(self, t, camf, sub=4, floor=True):
        acc = None; J = ((.25, .25), (-.25, -.25), (.25, -.25), (-.25, .25))
        for k in range(sub):
            tt = t + ((k + .5) / sub - .5) * .5 / FPS if sub > 1 else t; WALL[0] = tt
            col, _, _ = self.r.render_view(tt, camf(tt), seed=t * 7 + k, floor=floor, jitter=J[k % 4] if sub > 1 else (0, 0))
            acc = col.astype(np.float32) if acc is None else acc + col
        WALL[0] = t
        return acc / sub / 255.

    def view2d(self, t, cam):
        WALL[0] = t; col, gb, vp = self.r.render_view(t, cam, gbuf=True, floor=False)
        return col, gb, vp

    def anime(self, t, cam=None, strength=1., ink=1., bg=1.):
        cam = cam or cam_at(ANIME_CAMS, t); col, gb, vp = self.view2d(t, cam)
        gy = self.r.project(vp, (0, 0, 0))[1]; ppm = self.H / (2 * cam['oh'])
        return S2.anime(col, gb, t, gy, ppm, travel(t), strength, ink, bg)

    def manga(self, t):
        cams, boxes, mode = manga_layout(t); k = int((t - ACT['manga'][0]) // BAR); b0 = ACT['manga'][0] + k * BAR
        panels = []
        for i, c in enumerate(cams):
            if t < b0 + i * BEAT and len(cams) > 1:              # panels pop in on the beat
                panels.append(np.full((self.H, self.W, 3), .97, np.float32)); continue
            col, gb, _ = self.view2d(t, c); panels.append(S2.manga(col, gb, t, mode))
        S = min(self.W, self.H) / 1080.
        sfx = [('VRRRMMM!!', (self.W * .74, self.H * .2), 150 * S, (10, 10, 10, 255), 'mm', int(10 * S), (255, 255, 255, 255), 8)] if mode == 'focus' else \
              [('FWOOSH', (self.W * .2, self.H * .14), 90 * S, (10, 10, 10, 255), 'mm', int(7 * S), (255, 255, 255, 255), 10)] if k == 1 else \
              [('VRMM', (self.W * .82, self.H * .12), 84 * S, (10, 10, 10, 255), 'mm', int(7 * S), (255, 255, 255, 255), -8)]
        if mode == 'focus':
            sfx.append(('FULL THROTTLE.', (self.W * .1, self.H * .86), 54 * S, (255, 255, 255, 255), 'lm', int(5 * S), (10, 10, 10, 255), 0))
        return S2.manga_page(panels, boxes, self.W, self.H, t, sfx)

    def blueprint(self, t):
        a0 = ACT['blueprint'][0]; W, H = self.W, self.H; S = min(H, W) / 1080.
        col, gb, vp = self.view2d(t, BP_MAIN)
        out = S2.blueprint_bg(W, H, t)
        a, pen, hatch = S2.blueprint_lines(gb, q_of(t, a0, a0 + 1.6))
        out = S2.over(out, S2.BP_LINE, np.clip(a + pen * .8 + hatch, 0, 1))
        pm = S2.plume_mask(col, S2.unpack(gb)[0], .25)
        pe = np.clip(S2.nd.gaussian_gradient_magnitude(pm, 1.2) * 5, 0, 1)
        yy, xx = np.mgrid[0:H, 0:W]; dash = ((xx + t * 300) % (26 * S) < 14 * S)
        out = S2.over(out, S2.BP_LINE, pe * dash * q_of(t, a0 + .8, a0 + 1.6))
        if 'bp_insets' not in self.cache:                       # the car is still in its own frame: draw the insets once
            ins = []
            for c, sc in ((BP_TOP, .30), (BP_FRONT, .26)):
                _, g2, _ = self.view2d(a0 + 2.0, c); la, _, lh = S2.blueprint_lines(g2, 1.0, 1.6)
                ins.append((np.clip(la + lh, 0, 1), sc))
            self.cache['bp_insets'] = ins
        for (la, sc), (px, py), k in zip(self.cache['bp_insets'], ((.66, .06), (.70, .40)), (0, 1)):
            rv = q_of(t, a0 + 1.6 + .4 * k, a0 + 2.4 + .4 * k)
            if rv <= 0:
                continue
            small = np.asarray(Image.fromarray((la * 255).astype(np.uint8)).resize((int(W * sc), int(H * sc)), Image.BILINEAR)).astype(np.float32) / 255.
            h2, w2 = small.shape; xs = np.arange(w2)[None, :] < rv * w2
            x0, y0 = int(px * W), int(py * H); reg = out[y0:y0 + h2, x0:x0 + w2]
            out[y0:y0 + h2, x0:x0 + w2] = S2.over(reg, S2.BP_LINE, small * xs)
        img = Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8)); dr = ImageDraw.Draw(img); L = (234, 243, 255)
        f1 = ImageFont.truetype(FONT, int(30 * S)); f2 = ImageFont.truetype(FONT, int(44 * S))
        P = lambda p: self.r.project(vp, p); beat = (t - a0) / BEAT
        fr, rr, top, wf, wr = P((2.45, 0, 0)), P((-2.40, 0, 0)), P((0, 1.52, 0)), P((1.38, .44, 0)), P((-1.38, .44, 0))
        if beat > 4:
            S2.dimension(dr, rr, fr, 70 * S, '4 850', S)
        if beat > 5:
            S2.dimension(dr, (fr[0], top[1]), (fr[0], fr[1]), 60 * S, '1 520', S, vertical=True)
        if beat > 6:
            for c in (wf, wr):
                rad = .397 * H / (2 * BP_MAIN['oh']); dr.ellipse((c[0] - rad - 8 * S, c[1] - rad - 8 * S, c[0] + rad + 8 * S, c[1] + rad + 8 * S), outline=L, width=int(1.5 * S))
                dr.line([(c[0] - rad - 20 * S, c[1]), (c[0] + rad + 20 * S, c[1])], fill=L, width=1); dr.line([(c[0], c[1] - rad - 20 * S), (c[0], c[1] + rad + 20 * S)], fill=L, width=1)
            dr.text((wf[0] + 20 * S, wf[1] - .397 * H / (2 * BP_MAIN['oh']) - 40 * S), 'Ø 794', font=f1, fill=L)
        if beat > 6.5:
            for pt, lab, (lx, ly) in (((-2.7, .5, 0), 'TWIN BOOSTER ASSY', (.08, .2)), ((-.24, 1.2, 0), 'PLASMA CORE', (.30, .1)), ((1.4, .92, 0), 'MOLTEN VEIN CH. ×18', (.45, .16))):
                a = P(pt); b = (lx * W, ly * H); dr.line([a, b], fill=L, width=int(1.4 * S)); dr.ellipse((a[0] - 4 * S, a[1] - 4 * S, a[0] + 4 * S, a[1] + 4 * S), fill=L)
                dr.text((b[0], b[1] - 8 * S), lab, font=f1, fill=L, anchor='lb')
        if beat > 3:
            x0, y0 = W * .66, H * .78; dr.rectangle((x0, y0, W * .97, H * .95), outline=L, width=int(2 * S))
            dr.line([(x0, y0 + H * .07), (W * .97, y0 + H * .07)], fill=L, width=int(1.4 * S)); dr.line([(x0 + W * .15, y0 + H * .07), (x0 + W * .15, H * .95)], fill=L, width=int(1.4 * S))
            dr.text((x0 + 16 * S, y0 + 14 * S), 'blitzedo  ·  VESPER / 09', font=f2, fill=L)
            dr.text((x0 + 16 * S, y0 + H * .07 + 12 * S), 'SIDE ELEVATION\nSCALE 1:20', font=f1, fill=L)
            dr.text((x0 + W * .15 + 16 * S, y0 + H * .07 + 12 * S), 'FLAT OUT\nSHEET 2 / D', font=f1, fill=L)
        if beat > 3:
            dr.text((W * .67, H * .035), 'TOP', font=f1, fill=L); dr.text((W * .71, H * .37), 'FRONT', font=f1, fill=L)
        return np.asarray(img).astype(np.float32) / 255.

    def riso(self, t):
        cam = cam_at(RISO_CAMS, t); col, gb, _ = self.view2d(t, cam)
        return S2.riso(col, gb, t, 'FLAT OUT', beat_pulse(t))

    def pixel(self, t):
        col, gb, vp = self.view2d(t, PIXEL_CAM); gy = self.r.project(vp, (0, 0, 0))[1]
        return S2.pixel(col, gb, t, travel(t), gy / self.H, int(travel(t) * 10))

    # --- one frame of the film
    def frame(self, t):
        A = act_of(t); W, H = self.W, self.H
        if A == 'cine':
            img = self.three_d(t, cine_cam)
        elif A == 'flatten':
            if t < 9.3:
                img = self.three_d(t, flatten_cam)
            else:
                k = q_of(t, 9.3, 10.9); base = self.three_d(t, flatten_cam, sub=2)
                cam = flatten_cam(t)
                if 'oh' in cam:
                    an = self.anime(t, cam, 1., 1., 1.)
                else:
                    WALL[0] = t; col, gb, vp = self.r.render_view(t, cam, gbuf=True, floor=False)
                    gy = self.r.project(vp, (0, 0, 0))[1]; an = S2.anime(col, gb, t, gy, H / 3.8, travel(t), k, min(1., k * 1.6), smooth(q_of(t, 10.0, 10.9)))
                img = base * (1 - smooth(k)) + an * smooth(k)
        elif A == 'anime':
            img = self.anime(t)
        elif A == 'manga':
            img = self.manga(t)
        elif A == 'blueprint':
            img = self.blueprint(t)
        elif A == 'riso':
            img = self.riso(t)
        elif A == 'pixel':
            img = self.pixel(t)
        elif A == 'line':
            if t < 36.6:
                src = self.pixel(min(t, 35.6))
                sy = max(.003, 1 - smooth(q_of(t, 35.0, 36.1)) ** .6 * .997) if t < 36.1 else .003
                sx = 1 - smooth(q_of(t, 36.1, 36.6)) * .995
                img = S2.crt(src, sy, sx)
            else:
                fl = 1. if t < 36.95 else 0.
                img = S2.dot(W, H, 6 * (1 - q_of(t, 36.6, 36.95)) + 1, fl * (.8 + .2 * math.sin(t * 80)))
        elif A == 'bang':
            img = self.three_d(t, bang_cam)
            if t < BANG + .6:                                   # the big bang: an iris out of the point, style shards
                yy, xx = np.mgrid[0:H, 0:W]; d = np.sqrt((xx - W / 2) ** 2 + (yy - H / 2) ** 2); R = (t - BANG) / .3 * math.hypot(W, H) / 2
                ring = np.exp(-((d - R) / (30 * H / 1080)) ** 2)[..., None]
                img = np.where((d < R)[..., None], img, 0.) + ring * np.array([1., .8, 1.]) * 1.5
                if t > BANG + .08:
                    WALL[0] = t; col, gb, vp = self.r.render_view(t, bang_cam(t), gbuf=True, floor=False)
                    gy = self.r.project(vp, (0, 0, 0))[1]; rng = np.random.default_rng(int(t * 30))
                    shards = [S2.anime(col, gb, t, gy, H / 4, travel(t)), np.repeat(S2.manga(col, gb, t, 'focus')[..., :1], 3, -1), S2.riso(col, gb, t, '')]
                    n_b = 14; fade = 1 - q_of(t, BANG + .1, BANG + .6)
                    for b in range(n_b):
                        if rng.random() < .55 * fade:
                            y0, y1 = int(b * H / n_b), int((b + 1) * H / n_b); img[y0:y1] = shards[rng.integers(0, 3)][y0:y1]
                img = np.clip(img, 0, 1)
        else:
            img = self.three_d(t, logo_cam)
        img = self.transition(t, img)
        return overlay(img, t, A)

    def transition(self, t, img):
        """Wipes between the 2D styles, built from both neighbouring styles."""
        W, H = self.W, self.H; yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); S = min(H, W) / 1080.
        def near(b, d=.3):
            return b <= t < b + d
        if near(ACT['manga'][0]):                               # ink brush wipe from anime into manga
            q = smooth((t - ACT['manga'][0]) / .3); prev = self.anime(ACT['manga'][0] - .01)
            edge = (xx + yy * .45) / (W + H * .45) + .03 * np.sin(yy * .05); m = (edge > q * 1.15 - .05)[..., None]
            img = np.where(m, prev, img); band = np.abs(edge - (q * 1.15 - .05)) < .012
            img[band] = 0.05
        elif near(ACT['blueprint'][0]):                         # copier scan
            q = smooth((t - ACT['blueprint'][0]) / .3); prev = self.manga(ACT['blueprint'][0] - .01); m = (xx / W > q)[..., None]
            img = np.where(m, prev, img); img = img + (np.exp(-((xx / W - q) / .012) ** 2)[..., None] * np.array([.8, .95, 1.]))
        elif near(ACT['riso'][0]):                              # ink roller
            q = smooth((t - ACT['riso'][0]) / .3); prev = self.blueprint(ACT['riso'][0] - .01); m = (xx / W > q)[..., None]
            img = np.where(m, prev, img); roll = np.abs(xx / W - q) < .02
            img[roll] = img[roll] * .3 + np.array([1., .28, .69]) * .7
        elif near(ACT['pixel'][0], .35):                        # mosaic from riso down to 8-bit
            q = (t - ACT['pixel'][0]) / .35
            if q < .6:
                prev = self.riso(ACT['pixel'][0] - .01); bs = int(2 + q / .6 * 22)
                small = Image.fromarray((np.clip(prev, 0, 1) * 255).astype(np.uint8)).resize((W // bs, H // bs), Image.BOX).resize((W, H), Image.NEAREST)
                img = np.asarray(small).astype(np.float32) / 255.
        return img


# ================================================================== overlays: the dimension counter, captions, title
CAPTION = dict(anime='2D  ·  CEL', manga='2D  ·  MANGA', blueprint='2D  ·  BLUEPRINT', riso='2D  ·  RISOGRAPH', pixel='2D  ·  8-BIT')


def overlay(img, t, A):
    H, W = img.shape[:2]; S = min(H, W) / 1080.
    im = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).convert('RGBA'); lay = Image.new('RGBA', im.size); d = ImageDraw.Draw(lay)
    dark = A in ('manga', 'riso')
    ink = (20, 12, 30) if dark else (255, 240, 255)
    if A not in ('logo',) and t > .8:
        dim = '3' if A in ('cine', 'bang') else ('2' if A not in ('line',) else ('1' if t < 36.6 else '0'))
        if A == 'flatten':
            dim = '3' if t < 10.3 else '2'
        if A == 'bang' and t > BANG + 2.5:
            dim = None
        if dim:
            f = ImageFont.truetype(FONT, int(96 * S)); fs = ImageFont.truetype(FONT, int(22 * S))
            a = int(230 * min(1., (t - .8) / .4)); y0 = 50 * S if W > H else 190 * S    # portrait: below the app's top bar
            d.text((54 * S, y0), dim + 'D', font=f, fill=(*ink, a)); d.text((58 * S, y0 + 110 * S), 'DIMENSIONS', font=fs, fill=(*ink, int(a * .8)))
    if A in CAPTION:
        a0 = ACT[A][0]; a = int(255 * min(1., (t - a0) / .25)); fs = ImageFont.truetype(FONT, int(30 * S))
        d.text((W - 54 * S, H - 64 * S) if W > H else (54 * S, 190 * S + 170 * S), CAPTION[A], font=fs, fill=(*ink, a), anchor='rs' if W > H else 'ls')
    if 8.9 < t < 11.2:                                          # the title flattens with the world
        q = q_of(t, 8.9, 11.2); a = int(255 * min(1., (t - 8.9) / .3) * (1 - smooth(q_of(t, 10.8, 11.2))))
        f = ImageFont.truetype(FONT, int(190 * S)); bb = f.getbbox('FLAT OUT'); tile = Image.new('RGBA', (bb[2] - bb[0] + 40, bb[3] - bb[1] + 40))
        ImageDraw.Draw(tile).text((20 - bb[0], 20 - bb[1]), 'FLAT OUT', font=f, fill=(255, 245, 255, a))
        sq = max(.06, 1 - .94 * smooth(q_of(t, 9.6, 10.8))); tile = tile.resize((tile.width, max(2, int(tile.height * sq))), Image.BICUBIC)
        lay.alpha_composite(tile, (int(W / 2 - tile.width / 2), int(H * .78 - tile.height / 2)))
    if A == 'logo' and t > LOGO_T + T_SWEEP0 and W > H:        # the studio's line, from blitzedo.com
        a = min(1., (t - LOGO_T - T_SWEEP0) / .25)
        g = np.clip((np.arange(H) / H - .74) / .14, 0., 1.) ** 1.5 * .78 * 255 * a      # soft scrim so the red URL reads over the red floor
        lay.alpha_composite(Image.fromarray(np.broadcast_to((g[:, None, None] * np.array([0, 0, 0, 1.])).astype(np.uint8) + np.array([4, 2, 10, 0], np.uint8), (H, W, 4)).copy(), 'RGBA'))
        d = ImageDraw.Draw(lay); f1 = ImageFont.truetype(FONT, round(34 * S)); f2 = ImageFont.truetype(FONT, round(30 * S)); yb = H * (1 - LETTERBOX) - 70 * S
        d.text((W / 2, yb), '  '.join('WE BUILD WORLDS, ONE PIXEL AT A TIME.'.split(' ')), font=f1, fill=(243, 240, 233, int(255 * a)), anchor='mm')
        d.text((W / 2, yb + 44 * S), 'BLITZEDO.COM', font=f2, fill=(237, 28, 36, int(255 * a)), anchor='mm')
    bar = round(H * LETTERBOX)
    if bar:
        d.rectangle((0, 0, W, bar), fill=(4, 2, 10, 255)); d.rectangle((0, H - bar, W, H), fill=(4, 2, 10, 255))
    if t < .5 or t > DURATION - .5:
        a = 1 - min(1., t / .5) if t < .5 else smooth((t - DURATION + .5) / .5)
        d.rectangle((0, 0, W, H), fill=(4, 2, 10, int(255 * a)))
    return np.asarray(Image.alpha_composite(im, lay).convert('RGB'))


STILLS = [1.2, 3.6, 6.3, 7.4, 8.7, 9.9, 10.7, 12.0, 14.0, 16.0, 17.6, 19.8, 22.0, 23.8, 25.5, 26.6, 28.0, 30.0, 32.5, 35.4, 36.3, 36.8,
          37.2, 38.0, 39.2, 40.4, 42.0, 43.8]


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--stills', action='store_true'); p.add_argument('--width', type=int, default=1920); p.add_argument('--height', type=int, default=1080)
    p.add_argument('--start', type=float, default=0.); p.add_argument('--seconds', type=float, default=DURATION)
    p.add_argument('--times', default=''); p.add_argument('--output', default=str(ROOT / 'FLAT_picture.mp4')); p.add_argument('--outdir', default=str(ROOT / 'renders'))
    a = p.parse_args(); D = Director(a.width, a.height)
    if a.stills:
        out = Path(a.outdir); out.mkdir(parents=True, exist_ok=True)
        for t in ([float(x) for x in a.times.split(',')] if a.times else STILLS):
            Image.fromarray(D.frame(t)).save(out / f'{t:05.2f}_{act_of(t)}.png'); print('STILL', t, flush=True)
        return
    cmd = ['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{a.width}x{a.height}', '-r', str(FPS), '-i', '-', '-an',
           '-c:v', 'libx264', '-preset', 'slow', '-crf', '16', '-pix_fmt', 'yuv420p', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709',
           '-movflags', '+faststart', a.output]
    out = subprocess.Popen(cmd, stdin=subprocess.PIPE); begin = time.time()
    f0 = round(a.start * FPS); n = round(a.seconds * FPS)
    for i in range(f0, f0 + n):
        out.stdin.write(D.frame(i / FPS).tobytes())
        if i % 30 == 0:
            print('FRAME', i, 'elapsed', round(time.time() - begin, 1), flush=True)
    out.stdin.close(); assert out.wait() == 0; print('PICTURE COMPLETE', a.output, flush=True)


if __name__ == '__main__':
    main()
