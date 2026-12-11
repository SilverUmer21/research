"""Turning the 3D frame into 2D art. Every style takes the rendered colour (H,W,3 uint8) and the
G-buffer (H,W,4: view normal encoded in rgb, depth in a, +1000 on emissive parts, 0 = background).

anime     cel bands, ink outlines, retro sunset, parallax mountains, speed lines
manga     black ink, screentone halftone, speed or focus lines, panels, sound effects
blueprint white technical line art on blue, grid, dimensions, title block, drawn on
riso      three misregistered fluorescent inks on paper, big type
pixel     320x180 with a 16-colour palette, ordered dithering, a pixel side-scroller and HUD
crt       the picture collapses to a line (1D), then to a point (0D)
"""
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from scipy import ndimage as nd

FONT = str(Path(__file__).resolve().parents[1] / 'afterlight' / 'fonts' / 'BarlowCondensed-Bold.ttf')


def hexc(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], np.float32) / 255.


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def unpack(gb):
    d = gb[..., 3].copy(); em = d > 999.; d[em] -= 1000.
    mask = d > .001; n = gb[..., :3] * 2 - 1
    return mask, em & mask, d, n


def lines(gb, scale=1., inner=.55):
    """Ink lines from the G-buffer: (silhouette, inner) coverage, anti-aliased."""
    mask, em, d, n = unpack(gb)
    ld = np.log(np.maximum(d, 1e-3))
    edge_d = np.zeros(mask.shape, bool); edge_n = np.zeros(mask.shape, bool)
    for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
        d2 = np.roll(np.roll(ld, dy, 0), dx, 1); n2 = np.roll(np.roll(n, dy, 0), dx, 1); m2 = np.roll(np.roll(mask, dy, 0), dx, 1)
        both = mask & m2
        edge_d |= both & (np.abs(ld - d2) > .012)
        edge_n |= both & ((n * n2).sum(-1) < .80)
    sil = mask ^ nd.binary_erosion(mask, iterations=1)
    r_s = max(1, int(round(2.2 * scale))); r_i = max(1, int(round(1.0 * scale)))
    sil = nd.binary_dilation(sil, iterations=r_s); inn = nd.binary_dilation(edge_d | edge_n, iterations=r_i - 1) if r_i > 1 else (edge_d | edge_n)
    sil = nd.gaussian_filter(sil.astype(np.float32), .7); inn = nd.gaussian_filter(inn.astype(np.float32), .6) * inner
    return np.clip(sil, 0, 1), np.clip(inn, 0, 1)


def plume_mask(col, mask, thr=.30, clean=1):
    f = col.astype(np.float32) / 255.; lum = f.max(-1)
    pm = (~mask) & (lum > thr)
    pm = nd.binary_opening(pm, iterations=clean)
    if clean > 1:                                               # drop isolated sparks, keep the plume body
        pm = nd.gaussian_filter(pm.astype(np.float32), 4.) > .35
    return nd.gaussian_filter(pm.astype(np.float32), 1.2)


def halftone(tone, cell, angle, phase=(0., 0.), shape=None):
    """Ink coverage of an AM screen for tone in [0,1] (1 = solid)."""
    H, W = tone.shape; y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    c, s = math.cos(angle), math.sin(angle)
    u = (x * c + y * s) / cell + phase[0]; v = (-x * s + y * c) / cell + phase[1]
    fu, fv = u - np.floor(u) - .5, v - np.floor(v) - .5
    dist = np.sqrt(fu * fu + fv * fv) * cell
    r = np.sqrt(np.clip(tone, 0, 1)) * cell * .72
    return np.clip(r - dist + .7, 0, 1) * (tone > .02) + (tone > .97) * 1.


def over(base, col, a):
    return base * (1 - a[..., None]) + col * a[..., None]


def screen(a, b):
    return 1 - (1 - a) * (1 - b)


def text_layer(size, items):
    """items: (text, xy, px, fill rgba, anchor, stroke, stroke_fill, rotate)."""
    W, H = size; lay = Image.new('RGBA', (W, H))
    for it in items:
        txt, (x, y), px, fill = it[:4]; anchor = it[4] if len(it) > 4 else 'la'; sw = it[5] if len(it) > 5 else 0
        sf = it[6] if len(it) > 6 else None; rotv = it[7] if len(it) > 7 else 0
        f = ImageFont.truetype(FONT, int(px))
        if rotv:
            bb = f.getbbox(txt, stroke_width=sw); tile = Image.new('RGBA', (bb[2] - bb[0] + 40, bb[3] - bb[1] + 40))
            ImageDraw.Draw(tile).text((20 - bb[0], 20 - bb[1]), txt, font=f, fill=fill, stroke_width=sw, stroke_fill=sf)
            tile = tile.rotate(rotv, resample=Image.BICUBIC, expand=True)
            lay.alpha_composite(tile, (int(x - tile.width / 2), int(y - tile.height / 2)))
        else:
            ImageDraw.Draw(lay).text((x, y), txt, font=f, fill=fill, anchor=anchor, stroke_width=sw, stroke_fill=sf)
    return np.asarray(lay).astype(np.float32) / 255.


def put_text(img, items):
    lay = text_layer((img.shape[1], img.shape[0]), items)
    return over(img, lay[..., :3], lay[..., 3])


def hills(W, xs_off, base, amp, freq, seed):
    x = np.arange(W) + xs_off; rng = np.random.default_rng(seed); ph = rng.random(4) * 100
    h = sum(np.sin(x * freq * k + ph[k]) / k for k in (1, 2, 3)) * amp
    return base - h - amp * .3


# =========================================================================== ANIME
def anime(col, gb, t, ground_y, ppm, travel, strength=1., ink_reveal=1., bg_amt=1.):
    H, W = col.shape[:2]; f = col.astype(np.float32) / 255.; S = min(H, W) / 1080.
    mask, em, d, n = unpack(gb)
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    # -- the painted world: a retro anime sunset
    sky = np.zeros((H, W, 3), np.float32); g = np.clip(y / max(ground_y, 1), 0, 1)[..., None]
    sky = (hexc('#1b0b3a') * (1 - g) ** 1.4 + hexc('#ff3d8b') * np.clip(1 - abs(g - .72) * 2.6, 0, 1) + hexc('#ffb347') * np.clip((g - .82) * 5.5, 0, 1))
    sky = np.clip(sky, 0, 1)
    cx, cy, R = W * .70, ground_y - 230 * S, 190 * S                                  # the striped sun
    r = np.sqrt((x - cx) ** 2 + (y - cy) ** 2); sun = (r < R) & ~((((y - cy) / (R * .16) + t * .6) % 1 < .32) & (y > cy))
    sunc = hexc('#ffe36e') * (1 - np.clip((y - (cy - R)) / (2 * R), 0, 1))[..., None] + hexc('#ff4f8b') * np.clip((y - (cy - R)) / (2 * R), 0, 1)[..., None]
    sky = np.where(sun[..., None], sunc, sky)
    for k, (par, base, amp, fr, colh) in enumerate(((.02, ground_y - 40 * S, 120 * S, .004 / S, '#3a1460'), (.07, ground_y - 8 * S, 70 * S, .009 / S, '#24103f'))):
        top = hills(W, travel * ppm * par, base, amp, fr, k)
        sky = np.where((y > top[None, :])[..., None] & (y < ground_y)[..., None], hexc(colh), sky)
    ground = y >= ground_y
    road = hexc('#1a0f2e') * (1 + .25 * np.clip(1 - (y - ground_y) / (200 * S), 0, 1))[..., None]
    sky = np.where(ground[..., None], road, sky)
    lane_y = ground_y + 60 * S; dash = (((x + travel * ppm) % (220 * S)) < 120 * S) & (abs(y - lane_y) < 5 * S)
    sky = np.where(dash[..., None], hexc('#ffd1ec'), sky)
    sky = np.where((abs(y - ground_y) < 2.2 * S)[..., None], hexc('#ff7ac8'), sky)
    rng = np.random.default_rng(int(t * 30))                                          # speed lines
    sl = Image.new('L', (W, H)); dsl = ImageDraw.Draw(sl)
    for i in range(26):
        ly = rng.uniform(.05, .95) * H; L = rng.uniform(150, 520) * S; lx = rng.uniform(0, W + L)
        dsl.line([(lx - L, ly), (lx, ly)], fill=int(rng.uniform(140, 255)), width=max(1, int(rng.uniform(1.5, 4) * S)))
    a = np.asarray(sl).astype(np.float32)[..., None] / 255.
    sky = sky * (1 - a * .65) + a * .65
    shadow = np.exp(-((x - W * .5) / (W * .28)) ** 2 - ((y - ground_y - 6 * S) / (14 * S)) ** 2) * ground
    sky *= (1 - .55 * shadow)[..., None]
    # -- the car in cel bands
    v = f.max(-1, keepdims=True) + 1e-4; hue = f / v
    vb = np.where(v < .22, .16, np.where(v < .48, .42, np.where(v < .8, .72, 1.)))
    vq = v + (vb - v) * strength
    sat = hue ** (1 + .4 * strength)
    car = np.clip(sat * vq, 0, 1)
    car = np.where(em[..., None], np.clip(hue * 1.15, 0, 1), car)
    out = sky * bg_amt + f * (1 - bg_amt)
    pm = plume_mask(col, mask)
    plume = np.clip(np.round(f * 4) / 4 * 1.2, 0, 1)
    out = over(out, screen(out, plume), pm * (.6 + .4 * bg_amt))
    out = over(out, car, mask.astype(np.float32) * strength + (1 - strength) * 0)
    glow = nd.gaussian_filter(em.astype(np.float32), 6 * S)[..., None] * hexc('#ff4fd0')
    out = np.clip(out + glow * .6, 0, 1)
    sil, inn = lines(gb, 1.25 * S)
    if ink_reveal < 1:
        rev = sstep(ink_reveal - .06, ink_reveal, (x / W) * .7 + .3 * np.asarray(Image.fromarray((np.random.default_rng(3).random((H // 16 + 1, W // 16 + 1)) * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR)) / 255.)
        rev = 1 - rev; sil *= rev; inn *= rev
    ink = hexc('#14081f')
    out = over(out, ink, np.maximum(sil, inn))
    return out


# =========================================================================== MANGA
def manga(col, gb, t, mode='speed', ink=1.):
    H, W = col.shape[:2]; f = col.astype(np.float32) / 255.; S = min(H, W) / 1080.
    mask, em, d, n = unpack(gb); y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    lum = (f * [.30, .55, .15]).sum(-1)
    paper = np.full((H, W), .985, np.float32)
    inkc = np.zeros((H, W), np.float32)
    rng = np.random.default_rng(int(t * 24))
    if mode == 'speed':
        sl = Image.new('L', (W, H)); dsl = ImageDraw.Draw(sl)
        for i in range(70):
            ly = rng.uniform(0, H); L = rng.uniform(.2, .9) * W; lx = rng.uniform(0, W)
            dsl.line([(lx - L, ly), (lx, ly)], fill=255, width=max(1, int(rng.uniform(1, 3.2) * S)))
        taper = np.clip(x / W * 1.3, 0, 1)
        inkc = np.maximum(inkc, np.asarray(sl).astype(np.float32) / 255. * (.4 + .6 * taper))
    else:                                                                              # focus lines to the centre
        cx, cy = W * .5, H * .52; a = np.arctan2(y - cy, x - cx); r = np.sqrt((x - cx) ** 2 + (y - cy) ** 2)
        k = 160; frac = (a / (2 * math.pi) * k + rng.random() * 0) % 1
        wedge = np.abs(frac - .5) * 2; ins = 0.28 * min(W, H) + 60 * S * np.sin(a * 7 + t * 3)
        inkc = np.maximum(inkc, (wedge > .78) * sstep(ins, ins + 160 * S, r))
    # screentone shading of the car
    tone = np.where(lum > .55, 0., np.where(lum > .32, .22, np.where(lum > .14, .5, 1.)))
    dots = halftone(tone, 7 * S, math.radians(45))
    car_ink = np.where(em, 0., dots)
    out = np.where(mask, 1 - car_ink, paper - inkc * .95)
    pm = plume_mask(col, mask, .26, 3)
    plume_edge = np.clip(nd.gaussian_gradient_magnitude(pm, 1.5 * S) * 6, 0, 1)
    out = np.where(pm > .4, 1., out); out = out * (1 - plume_edge * .9)
    hatch = ((x + y * .5 + t * 400) % (11 * S) < 2.2 * S) & (pm > .25) & (pm < .7)
    out = np.where(hatch, out * .2, out)
    sil, inn = lines(gb, 1.6 * S, .8)
    out = out * (1 - np.maximum(sil, inn) * ink)
    g = rng.normal(0, .015, (H, W)).astype(np.float32)
    return np.clip(np.repeat((out + g)[..., None], 3, -1), 0, 1)


def manga_page(panels, layout, W, H, t, sfx=()):
    """panels: list of (H,W,3) float images; layout: list of (x0,y0,x1,y1) in 0..1 with skew (dx)."""
    S = min(H, W) / 1080.; page = np.full((H, W, 3), .97, np.float32)
    pg = Image.fromarray((page * 255).astype(np.uint8)); dr = ImageDraw.Draw(pg)
    for img, box in zip(panels, layout):
        x0, y0, x1, y1, sk = box; poly = [(x0 * W + sk * W, y0 * H), (x1 * W, y0 * H), (x1 * W - sk * W, y1 * H), (x0 * W, y1 * H)]
        m = Image.new('L', (W, H)); ImageDraw.Draw(m).polygon(poly, fill=255)
        bw, bh = int((x1 - x0) * W), int((y1 - y0) * H); ih, iw = img.shape[:2]
        if bw / bh > iw / ih:                                   # crop the panel's own render to the panel's shape
            ch = int(iw * bh / bw); c0 = (ih - ch) // 2; crop = img[c0:c0 + ch]
        else:
            cw = int(ih * bw / bh); c0 = (iw - cw) // 2; crop = img[:, c0:c0 + cw]
        full = Image.new('RGB', (W, H), (247, 247, 247))
        full.paste(Image.fromarray((np.clip(crop, 0, 1) * 255).astype(np.uint8)).resize((bw, bh), Image.LANCZOS), (int(x0 * W), int(y0 * H)))
        pg.paste(full, (0, 0), m)
        dr.line(poly + [poly[0]], fill=(10, 10, 10), width=int(7 * S), joint='curve')
    out = np.asarray(pg).astype(np.float32) / 255.
    return put_text(out, list(sfx))


# =========================================================================== BLUEPRINT
BP_BG0, BP_BG1, BP_LINE = hexc('#0e3f95'), hexc('#082a68'), hexc('#eaf3ff')


def blueprint_bg(W, H, t):
    S = min(H, W) / 1080.; y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    g = (y / H)[..., None]; bg = BP_BG0 * (1 - g) + BP_BG1 * g
    minor = ((x % (24 * S)) < 1.1) | ((y % (24 * S)) < 1.1); major = ((x % (120 * S)) < 1.6 * S) | ((y % (120 * S)) < 1.6 * S)
    bg = over(bg, hexc('#3f72d6'), minor * .25 + major * .45)
    return bg


def blueprint_lines(gb, reveal, scale=1.):
    H, W = gb.shape[:2]; S = min(H, W) / 1080. * scale
    mask, em, d, n = unpack(gb)
    sil, inn = lines(gb, 1.0 * S, .9)
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    front = reveal * (W + 200) - 100
    noise = np.asarray(Image.fromarray((np.random.default_rng(9).random((H // 24 + 1, W // 24 + 1)) * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR)).astype(np.float32) / 255.
    vis = 1 - sstep(front - 60, front, x + noise * 120)
    a = np.maximum(sil, inn * .75) * vis
    pen = np.exp(-((x - front) / 18) ** 2) * (np.maximum(sil, inn) > .3) * (reveal < 1)
    hatch = (mask & (((x - y) % (16 * S)) < 1.2 * S)).astype(np.float32)
    return np.clip(a, 0, 1), pen, hatch * vis * .18


def dimension(dr, a, b, off, label, S, col=(234, 243, 255), vertical=False):
    (x0, y0), (x1, y1) = a, b; w = max(1, int(1.6 * S)); f = ImageFont.truetype(FONT, int(30 * S))
    if not vertical:
        yy = max(y0, y1) + off; dr.line([(x0, y0 + 6 * S), (x0, yy + 10 * S)], fill=col, width=w); dr.line([(x1, y1 + 6 * S), (x1, yy + 10 * S)], fill=col, width=w)
        dr.line([(x0, yy), (x1, yy)], fill=col, width=w)
        for xx, sgn in ((x0, 1), (x1, -1)):
            dr.polygon([(xx, yy), (xx + sgn * 16 * S, yy - 6 * S), (xx + sgn * 16 * S, yy + 6 * S)], fill=col)
        dr.text(((x0 + x1) / 2, yy - 6 * S), label, font=f, fill=col, anchor='md')
    else:
        xx = max(x0, x1) + off; dr.line([(x0 + 6 * S, y0), (xx + 10 * S, y0)], fill=col, width=w); dr.line([(x1 + 6 * S, y1), (xx + 10 * S, y1)], fill=col, width=w)
        dr.line([(xx, y0), (xx, y1)], fill=col, width=w)
        for yy, sgn in ((y0, 1), (y1, -1)):
            dr.polygon([(xx, yy), (xx - 6 * S, yy + sgn * 16 * S), (xx + 6 * S, yy + sgn * 16 * S)], fill=col)
        dr.text((xx + 12 * S, (y0 + y1) / 2), label, font=f, fill=col, anchor='lm')


# =========================================================================== RISO
INK_PINK, INK_TEAL, INK_YEL = hexc('#ff48b0'), hexc('#00a5a8'), hexc('#ffd400')


def riso(col, gb, t, title='FLAT OUT', beat=0.):
    H, W = col.shape[:2]; f = col.astype(np.float32) / 255.; S = min(H, W) / 1080.
    mask, em, d, n = unpack(gb); y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    rng = np.random.default_rng(int(t * 8))
    paper = hexc('#f3ead6') * (1 + rng.normal(0, .025, (H, W, 1)).astype(np.float32))
    lum = (f * [.30, .55, .15]).sum(-1); pm = plume_mask(col, mask, .26)
    mag = np.clip((f[..., 0] - f[..., 1]) * 1.6 + .15, 0, 1)
    teal_t = np.where(mask, np.clip((.55 - lum) * 1.9, 0, 1), 0.)
    pink_t = np.where(mask, np.clip(.38 + .55 * mag + .3 * (lum < .6), 0, 1), 0.) + pm * .55
    yel_t = np.where(em, 1., 0.) + pm * .85 + np.where(mask, np.clip((lum - .55) * 2., 0, 1), 0.)
    # big type behind the car, printed in pink and teal
    if H > W and ' ' in title:                                  # portrait: stack the title
        w1, w2 = title.split(' ', 1)
        lay = text_layer((W, H), [(w1, (W * .5, H * .13), 400 * S, (255, 255, 255, 255), 'mm'), (w2, (W * .5, H * .29), 400 * S, (255, 255, 255, 255), 'mm')])[..., 3]
    else:
        lay = text_layer((W, H), [(title, (W * .5, H * .22), 330 * S, (255, 255, 255, 255), 'mm')])[..., 3]
    pink_t = np.maximum(pink_t, lay * .9 * (~mask))
    teal_t = np.maximum(teal_t, np.roll(np.roll(lay, int(10 * S), 0), int(14 * S), 1) * .55 * (~mask) * (lay < .5))
    sub = text_layer((W, H), [('VESPER / 09  ·  TWO-DIMENSIONAL EDITION' if H > W else 'VESPER / 09  ·  TWO-DIMENSIONAL EDITION  ·  blitzedo', (W * .5, H * .86), 46 * S, (255, 255, 255, 255), 'mm')])[..., 3]
    teal_t = np.maximum(teal_t, sub)
    jit = lambda k: (int(round(math.sin(t * 2.1 + k) * 4 * S + beat * 6 * S)), int(round(math.cos(t * 1.7 + k * 2) * 3 * S)))
    out = paper.copy()
    for tone, ink, ang, cell, k in ((yel_t, INK_YEL, 75, 9, 0), (pink_t, INK_PINK, 45, 8, 1), (teal_t, INK_TEAL, 15, 7, 2)):
        dy, dx = jit(k); cov = halftone(np.roll(np.roll(np.clip(tone, 0, 1), dy, 0), dx, 1), cell * S, math.radians(ang))
        out = out * (1 - cov[..., None] * (1 - ink))
    sil, inn = lines(gb, 1.0 * S, .6)
    out = out * (1 - np.maximum(sil, inn)[..., None] * (1 - INK_TEAL) * .9)
    for cx, cy in ((60 * S, 60 * S), (W - 60 * S, 60 * S), (60 * S, H - 60 * S), (W - 60 * S, H - 60 * S)):
        r = np.sqrt((x - cx) ** 2 + (y - cy) ** 2)
        reg = (np.abs(r - 18 * S) < 1.6 * S) | (((np.abs(x - cx) < 1.4 * S) | (np.abs(y - cy) < 1.4 * S)) & (r < 30 * S))
        out = np.where(reg[..., None], out * .25, out)
    return np.clip(out, 0, 1)


# =========================================================================== PIXEL
PAL = np.array([hexc(h) for h in ('#000000', '#1d0b2a', '#3b1450', '#6a1b7a', '#a1207e', '#e0307e', '#ff6bb3', '#ffb3d9',
                                  '#2a2f6e', '#3f5fd1', '#4fd1ff', '#c2f5ff', '#ffcf4a', '#ff8a3d', '#ffffff', '#7a6a8a')])
BAYER = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], np.float32) / 16. - .5)


def quantize(img):
    h, w = img.shape[:2]; b = np.tile(BAYER, (h // 4 + 1, w // 4 + 1))[:h, :w, None]
    q = np.clip(img + b * .14, 0, 1)
    d = ((q[:, :, None, :] - PAL[None, None]) ** 2).sum(-1); return PAL[d.argmin(-1)]


def pixel(col, gb, t, travel, ground_frac, score, lw=320, lh=180):
    H, W = col.shape[:2]
    mask, em, d, n = unpack(gb)
    small = np.asarray(Image.fromarray(col).resize((lw, lh), Image.BOX)).astype(np.float32) / 255.
    m = np.asarray(Image.fromarray((mask * 255).astype(np.uint8)).resize((lw, lh), Image.BOX)) > 110
    pm = np.asarray(Image.fromarray((plume_mask(col, mask) * 255).astype(np.uint8)).resize((lw, lh), Image.BOX)) > 70
    y, x = np.mgrid[0:lh, 0:lw].astype(np.float32); gy = ground_frac * lh
    g = np.clip(y / gy, 0, 1)[..., None]
    bg = hexc('#1d0b2a') * (1 - g) + hexc('#a1207e') * g ** 2.2
    rng = np.random.default_rng(4); sx, sy = rng.integers(0, lw, 40), rng.integers(0, int(gy * .6), 40)
    for a, b in zip(sx, sy):
        bg[b, int(a - travel * .2) % lw] = hexc('#ffffff') if (a + int(t * 4)) % 3 else hexc('#7a6a8a')
    r = np.sqrt((x - lw * .74) ** 2 + (y - gy + 34) ** 2); sun = (r < 22) & ~(((y - (gy - 34)) % 5 < 2) & (y > gy - 34))
    bg = np.where(sun[..., None], hexc('#ffcf4a') * (1 - np.clip((y - gy + 56) / 44, 0, 1))[..., None] + hexc('#ff6bb3') * np.clip((y - gy + 56) / 44, 0, 1)[..., None], bg)
    for k, (par, base, amp, fr, c) in enumerate(((.05, gy - 6, 18, .05, '#3b1450'), (.18, gy - 1, 10, .11, '#6a1b7a'))):
        top = np.round(hills(lw, travel * par * 6, base, amp, fr, k + 7))
        bg = np.where(((y > top[None, :]) & (y < gy))[..., None], hexc(c), bg)
    ground = y >= gy; bg = np.where(ground[..., None], hexc('#2a2f6e') * (1 - .3 * np.clip((y - gy) / 30, 0, 1))[..., None], bg)
    dash = ((x + travel * 6) % 28 < 14) & (np.abs(y - gy - 10) < 1)
    bg = np.where(dash[..., None], hexc('#c2f5ff'), bg); bg = np.where((np.abs(y - gy) < .6)[..., None], hexc('#ff6bb3'), bg)
    img = np.where(m[..., None], small, bg)
    img = np.where((pm & ~m)[..., None], np.clip(small * 1.3, 0, 1), img)
    q = quantize(img)
    edge = m & ~nd.binary_erosion(m); q = np.where(edge[..., None], hexc('#1d0b2a'), q)
    hud = Image.fromarray((q * 255).astype(np.uint8)); dr = ImageDraw.Draw(hud); fnt = ImageFont.load_default()
    sy0 = 12 if lw > lh else 40; sx0 = lw - 104 if lw > lh else lw // 2 - 48
    dr.text((lw // 2 - 34, 12 if lw > lh else 26), '1UP  %06d' % score, font=fnt, fill=(255, 255, 255)); dr.text((sx0, sy0), 'SPEED', font=fnt, fill=(255, 207, 74))
    for k in range(6):
        on = k < 2 + int((t * 4) % 5); dr.rectangle((sx0 + 38 + k * 9, sy0 + 2, sx0 + 44 + k * 9, sy0 + 8), fill=(255, 107, 179) if on else (59, 20, 80))
    dr.text((lw // 2 - 26, lh - 24), 'STAGE 2-D', font=fnt, fill=(194, 245, 255))
    return np.asarray(hud.resize((W, H), Image.NEAREST)).astype(np.float32) / 255.


# =========================================================================== 1D and 0D
def crt(img, sy, sx, glow=1.):
    H, W = img.shape[:2]; S = min(H, W) / 1080.; out = np.zeros_like(img)
    hh = max(1, int(round(H * sy))); ww = max(1, int(round(W * sx)))
    src = np.asarray(Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).resize((ww, hh), Image.BOX)).astype(np.float32) / 255.
    boost = 1 + max(0., .25 - sy) * 8 + (1 - sx) * 3
    y0, x0 = (H - hh) // 2, (W - ww) // 2
    out[y0:y0 + hh, x0:x0 + ww] = np.clip(src * boost + max(0., .3 - sy) * 1.2, 0, 1)
    g = nd.gaussian_filter(out, (18 * S * glow, 30 * S * glow * sx + 3, 0)) * (2.2 if sy < .3 else .6)
    return np.clip(out + g, 0, 1)


def dot(W, H, r, flick):
    S = min(H, W) / 1080.; y, x = np.mgrid[0:H, 0:W].astype(np.float32); d = np.sqrt((x - W / 2) ** 2 + (y - H / 2) ** 2)
    core = np.exp(-(d / (r * S + .5)) ** 2); halo = np.exp(-(d / (60 * S)) ** 2) * .35
    c = (core + halo) * flick
    return np.clip(np.stack([c * 1., c * .85, c * 1.], -1) + core[..., None] * .4, 0, 1)
