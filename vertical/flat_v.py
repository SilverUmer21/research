"""FLAT OUT, vertical (1080x1920, ~28 s): the dimension journey condensed for TikTok, Reels and Shorts.

Every act is re-framed for portrait rather than cropped: the cel sky gets a tall sunset, manga
panels stack down the page, the blueprint puts the side elevation over the top view, the riso
poster stacks FLAT / OUT, the pixel art is drawn at 180x320. It ends on the BLITZEDO end card.
"""
import sys, math, argparse, time
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / 'flat_out')); sys.path.insert(0, str(ROOT))
import flat as FL  # noqa: E402
import styles2d as S2  # noqa: E402
import vcut, endcard as E  # noqa: E402
from engine import smooth  # noqa: E402

W, H = 1080, 1920
SEGS = [(2.5, 7.0), (8.5, 12.5), (16.5, 18.5), (21.0, 26.0), (26.5, 28.5), (30.5, 32.5), (34.5, 37.5), (38.6, 40.0), (41.0, 45.0)]
FL.LETTERBOX = 0.


def widen(cam, k=1.35, d=1.0):
    c = dict(cam)
    if 'fov' in c:
        c['fov'] = math.degrees(2 * math.atan(math.tan(math.radians(c['fov']) / 2) * k))
    if 'dist' in c and 'eye' not in c:
        c['dist'] *= d
    return c


_cine, _bang = FL.cine_cam, FL.bang_cam
FL.cine_cam = lambda t: widen(_cine(t), 1.5, 1.05)
FL.bang_cam = lambda t: widen(_bang(t), 1.55, 1.1)


def flatten_cam(t):
    q = smooth(FL.q_of(t, 8.0, 10.6)); Hv = 10.
    if t >= 10.6:
        return dict(tgt=(-.6, 2.8, 0), az=90, el=3, oh=Hv / 2)
    fov = 60. * (.8 / 60.) ** q; dist = Hv / (2 * math.tan(math.radians(fov) / 2))
    return dict(tgt=(-.6 * q + .4 * (1 - q), 2.8 * q + 1.6 * (1 - q), 0), az=55 + 35 * q, el=7 - 4 * q, dist=dist, fov=fov)


FL.flatten_cam = flatten_cam
FL.ANIME_CAMS = [(11., 13., dict(tgt=(-.6, 2.8, 0), az=90, el=3, oh=5.0)), (13., 15., dict(tgt=(-.2, 2.6, 0), az=32, el=8, oh=5.0)),
                 (15., 17., dict(tgt=(-2.6, 1.7, 0), az=90, el=3, oh=2.6))]
FL.RISO_CAMS = [(27., 29., dict(tgt=(-.5, 1.95, 0), az=90, el=2, oh=5.0)), (29., 31., dict(tgt=(-.1, 1.95, 0), az=35, el=9, oh=5.2))]
FL.PIXEL_CAM = dict(tgt=(-.6, 2.8, 0), az=90, el=3, oh=5.0)
PANEL = 3.16                                                    # panel crops are wide strips of a portrait render


def manga_layout(t):
    k = int((t - FL.ACT['manga'][0]) // FL.BAR); P = lambda c: widen(c, PANEL)
    rows = [(.04, .03, .96, .355, 0.), (.04, .37, .96, .655, .02), (.04, .67, .96, .97, .02)]
    if k == 0:
        return [P(dict(tgt=(0, .8, 0), az=100, el=4, dist=9., fov=30)), P(dict(tgt=(1.38, .44, 1.0), eye=(2.9, .62, 3.0), fov=36)),
                P(dict(tgt=(-.24, 1.18, 0), az=60, el=25, dist=2.8, fov=30))], rows, 'speed'
    if k == 1:
        return [P(dict(tgt=(-2.4, .6, 0), az=150, el=10, dist=6., fov=34)), P(dict(tgt=(1.8, .7, 0), az=20, el=4, dist=5.5, fov=34)),
                P(dict(tgt=(0, 0, 0), az=90, el=89.9, dist=9., fov=40))], rows, 'speed'
    return [widen(dict(tgt=(1.0, 1.0, 0), az=15, el=5, dist=7.0 - 1.2 * FL.q_of(t, 21., 23.), fov=48), 1.7)], [(.0, .0, 1., 1., 0.)], 'focus'


FL.manga_layout = manga_layout
BP_MAIN = dict(tgt=(0., -1.54, 0), az=90, el=0, oh=5.2)
BP_TOP = dict(tgt=(-.2, 0, 0), az=90, el=89.9, oh=4.9)
BP_FRONT = dict(tgt=(0, .95, 0), az=0, el=0, oh=2.3)


class VDirector(FL.Director):
    def __init__(self, w, h):
        super().__init__(w, h); self.card = E.EndCard(w, h, E.cues_for(FL.BEAT, 4.0))

    def pixel(self, t):
        col, gb, vp = self.view2d(t, FL.PIXEL_CAM); gy = self.r.project(vp, (0, 0, 0))[1]
        return S2.pixel(col, gb, t, FL.travel(t), gy / self.H, int(FL.travel(t) * 10), lw=180, lh=320)

    def manga(self, t):
        cams, boxes, mode = manga_layout(t); k = int((t - FL.ACT['manga'][0]) // FL.BAR); b0 = FL.ACT['manga'][0] + k * FL.BAR
        panels = []
        for i, c in enumerate(cams):
            if t < b0 + i * FL.BEAT and len(cams) > 1:
                panels.append(np.full((self.H, self.W, 3), .97, np.float32)); continue
            col, gb, _ = self.view2d(t, c); panels.append(S2.manga(col, gb, t, mode))
        sfx = ([('VRRRMMM!!', (W * .55, H * .2), 150, (10, 10, 10, 255), 'mm', 10, (255, 255, 255, 255), 8),
                ('FULL THROTTLE.', (W * .5, H * .72), 70, (255, 255, 255, 255), 'mm', 6, (10, 10, 10, 255), 0)] if mode == 'focus' else
               [('FWOOSH', (W * .7, H * .06), 90, (10, 10, 10, 255), 'mm', 7, (255, 255, 255, 255), 10)] if k == 1 else
               [('VRMM', (W * .78, H * .06), 84, (10, 10, 10, 255), 'mm', 7, (255, 255, 255, 255), -8)])
        return S2.manga_page(panels, boxes, self.W, self.H, t, sfx)

    def blueprint(self, t):
        a0 = FL.ACT['blueprint'][0]; S = 1.
        col, gb, vp = self.view2d(t, BP_MAIN)
        out = S2.blueprint_bg(W, H, t)
        a, pen, hatch = S2.blueprint_lines(gb, FL.q_of(t, a0, a0 + 1.6))
        out = S2.over(out, S2.BP_LINE, np.clip(a + pen * .8 + hatch, 0, 1))
        pm = S2.plume_mask(col, S2.unpack(gb)[0], .25); pe = np.clip(S2.nd.gaussian_gradient_magnitude(pm, 1.2) * 5, 0, 1)
        yy, xx = np.mgrid[0:H, 0:W]; out = S2.over(out, S2.BP_LINE, pe * ((xx + t * 300) % 26 < 14) * FL.q_of(t, a0 + .8, a0 + 1.6))
        if 'bp_insets' not in self.cache:
            ins = []
            for c, band, dest, sc in ((BP_TOP, (.37, .63), (.04, .47), .88), (BP_FRONT, (.36, .64), (.08, .69), .5)):
                _, g2, _ = self.view2d(a0 + 2.0, c); la, _, lh = S2.blueprint_lines(g2, 1.0, 1.3)
                strip = np.clip(la + lh, 0, 1)[int(band[0] * H):int(band[1] * H)]
                im = Image.fromarray((strip * 255).astype(np.uint8)); im = im.resize((int(im.width * sc), int(im.height * sc)), Image.BILINEAR)
                ins.append((np.asarray(im).astype(np.float32) / 255., dest))
            self.cache['bp_insets'] = ins
        for k, (small, (px, py)) in enumerate(self.cache['bp_insets']):
            rv = FL.q_of(t, a0 + 1.6 + .4 * k, a0 + 2.4 + .4 * k)
            if rv <= 0:
                continue
            h2, w2 = small.shape; xs = np.arange(w2)[None, :] < rv * w2; x0, y0 = int(px * W), int(py * H)
            out[y0:y0 + h2, x0:x0 + w2] = S2.over(out[y0:y0 + h2, x0:x0 + w2], S2.BP_LINE, small * xs)
        img = Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8)); dr = ImageDraw.Draw(img); L = (234, 243, 255)
        f1 = ImageFont.truetype(FL.FONT, 30); f2 = ImageFont.truetype(FL.FONT, 46)
        P = lambda p: self.r.project(vp, p); beat = (t - a0) / FL.BEAT
        fr, rr, top = P((2.45, 0, 0)), P((-2.40, 0, 0)), P((0, 1.52, 0))
        if beat > 4:
            S2.dimension(dr, rr, fr, 70, '4 850', S)
        if beat > 5:
            S2.dimension(dr, (fr[0] - 40, top[1]), (fr[0] - 40, fr[1]), 0, '1 520', S, vertical=True)
        if beat > 6.5:
            for pt, lab, (lx, ly) in (((-2.7, .5, 0), 'TWIN BOOSTER ASSY', (.06, .12)), ((-.24, 1.2, 0), 'PLASMA CORE', (.30, .07)), ((1.4, .92, 0), 'MOLTEN VEIN CH. ×18', (.58, .12))):
                a = P(pt); b = (lx * W, ly * H); dr.line([a, b], fill=L, width=2); dr.ellipse((a[0] - 4, a[1] - 4, a[0] + 4, a[1] + 4), fill=L)
                dr.text((b[0], b[1] - 8), lab, font=f1, fill=L, anchor='lb')
        if beat > 3:
            dr.text((W * .06, H * .465), 'TOP', font=f1, fill=L); dr.text((W * .08, H * .665), 'FRONT', font=f1, fill=L)
            x0, y0 = W * .52, H * .66; dr.rectangle((x0, y0, W * .94, H * .76), outline=L, width=2)
            dr.line([(x0, y0 + H * .035), (W * .94, y0 + H * .035)], fill=L, width=2)
            dr.text((x0 + 16, y0 + 12), 'BLITZEDO · VESPER / 09', font=f2, fill=L)
            dr.text((x0 + 16, y0 + H * .035 + 14), 'SIDE / TOP / FRONT\nSCALE 1:20  ·  FLAT OUT', font=f1, fill=L)
        return np.asarray(img).astype(np.float32) / 255.

    def vframe(self, u):
        i, t, local = vcut.seg_index(SEGS, u)
        if i == len(SEGS) - 1:                                  # the BLITZEDO end card on the logo cues
            FL.WALL[0] = t; return self.card.frame(t - FL.LOGO_T)
        return self.frame(t)


def main():
    global W, H
    p = argparse.ArgumentParser(); p.add_argument('--stills', default=''); p.add_argument('--outdir', default=str(ROOT / 'renders'))
    p.add_argument('--width', type=int, default=W); p.add_argument('--height', type=int, default=H)
    a = p.parse_args()
    W, H = a.width, a.height
    D = VDirector(W, H); total = vcut.total(SEGS)
    if a.stills:
        out = Path(a.outdir); out.mkdir(parents=True, exist_ok=True)
        for u in [float(x) for x in a.stills.split(',')]:
            Image.fromarray(D.vframe(u)).save(out / f'flatv_{u:05.2f}.png'); print('STILL', u, flush=True)
        return
    pic = ROOT / 'FLAT_vertical_picture.mp4'; enc = vcut.encoder(pic, W, H); begin = time.time(); n = int(round(total * FL.FPS))
    for i in range(n):
        enc.stdin.write(D.vframe(i / FL.FPS).tobytes())
        if i % 30 == 0:
            print('FRAME', i, '/', n, 'elapsed', round(time.time() - begin, 1), flush=True)
    enc.stdin.close(); assert enc.wait() == 0
    vcut.cut_audio(ROOT.parent / 'flat_out' / 'FLAT_score.wav', SEGS, ROOT / 'FLAT_vertical.wav')
    vcut.mux(pic, ROOT / 'FLAT_vertical.wav', ROOT / 'FLAT_OUT_vertical.mp4', total)
    print('DONE', ROOT / 'FLAT_OUT_vertical.mp4', flush=True)


if __name__ == '__main__':
    main()
