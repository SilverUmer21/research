"""BLITZ CUT, vertical (1080x1920, ~20.6 s) for TikTok, Reels and Shorts.

Bar-aligned excerpts of the 128 BPM edit: the rear dolly and orbit, the name cards, the build,
the 3-2-1, the dead beat and the drop. Every shot is re-framed for portrait (wider vertical
views, pulled back on pack shots; the top-down spin is rotated so the cars race up the screen).
It ends on the BLITZEDO end card, on the original logo cues.
"""
import sys, math, argparse, time
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / 'blitz_cut')); sys.path.insert(0, str(ROOT))
import cut as C  # noqa: E402
import vcut, endcard as E  # noqa: E402

W, H = 1080, 1920
SEGS = [(C.bar(2), C.bar(4)), (C.bar(6), C.bar(13)), (C.LOGO_T, C.LOGO_T + 2 * C.BAR)]
C.LETTERBOX = 0.
PORTRAIT = {  # shot: (field-of-view factor on tan, distance factor, roll override in degrees)
    'rear_dolly': (1.3, 1.0, None), 'rear_orbit': (1.55, 1.15, None), 'nozzle_macro': (1.3, 1.0, None), 'card_glacier': (1.35, 1.15, None),
    'card_cinder': (1.35, 1.15, None), 'card_vesper': (1.35, 1.15, None), 'three_front': (1.7, 1.35, None), 'heart_cu': (1.3, 1.0, None),
    'cinder_rear': (1.4, 1.1, None), 'glacier_front': (1.4, 1.1, None), 'vesper_face': (1.4, 1.1, None), 'nozzle_cu': (1.3, 1.0, None),
    'wheel_cu': (1.3, 1.1, None), 'three_rear': (1.75, 1.25, None), 'launch': (1.6, 1.1, None), 'side_track': (1.55, 1.2, None),
    'wheel_crash': (1.3, 1.0, None), 'top_spin': (1.35, 1.1, 90.), 'front_chase': (1.5, 1.2, None), 'passby': (1.45, 1.0, None),
    'barrel': (1.5, 1.15, None), 'nozzle_speed': (1.3, 1.0, None), 'heart_speed': (1.3, 1.0, None), 'overtake': (1.6, 1.25, None),
    'flyover': (1.5, 1.1, None), 'black': (1., 1., None)}
_camera_for = C.camera_for


def camera_for(name, q, t, s, a0):
    eye, tgt, fov, roll = _camera_for(name, q, t, s, a0)
    k, d, r = PORTRAIT.get(name, (1.4, 1.1, None))
    eye = tgt + (eye - tgt) * d
    fov = math.degrees(2 * math.atan(math.tan(math.radians(fov) / 2) * k))
    if r is not None:
        roll = math.radians(r)
    return eye, tgt, fov, roll


C.camera_for = camera_for


class VCut:
    def __init__(self, w, h):
        self.r = C.make_renderer(w, h); self.card = E.EndCard(w, h, E.cues_for(C.BEAT, 2 * C.BAR))

    def vframe(self, u):
        i, t, local = vcut.seg_index(SEGS, u)
        if i == len(SEGS) - 1:
            return self.card.frame(t - C.LOGO_T)
        return np.asarray(C.frame_at(self.r, t, C.subframes_for(t, 3)))


def main():
    global W, H
    p = argparse.ArgumentParser(); p.add_argument('--stills', default=''); p.add_argument('--outdir', default=str(ROOT / 'renders'))
    p.add_argument('--width', type=int, default=W); p.add_argument('--height', type=int, default=H)
    a = p.parse_args(); W, H = a.width, a.height
    V = VCut(W, H); total = vcut.total(SEGS)
    if a.stills:
        out = Path(a.outdir); out.mkdir(parents=True, exist_ok=True)
        for u in [float(x) for x in a.stills.split(',')]:
            Image.fromarray(V.vframe(u)).save(out / f'blitzv_{u:05.2f}.png'); print('STILL', u, flush=True)
        return
    pic = ROOT / 'BLITZ_vertical_picture.mp4'; enc = vcut.encoder(pic, W, H); begin = time.time(); n = int(round(total * C.FPS))
    for i in range(n):
        enc.stdin.write(V.vframe(i / C.FPS).tobytes())
        if i % 30 == 0:
            print('FRAME', i, '/', n, 'elapsed', round(time.time() - begin, 1), flush=True)
    enc.stdin.close(); assert enc.wait() == 0
    vcut.cut_audio(ROOT.parent / 'blitz_cut' / 'BLITZ_score.wav', SEGS, ROOT / 'BLITZ_vertical.wav')
    vcut.mux(pic, ROOT / 'BLITZ_vertical.wav', ROOT / 'BLITZ_CUT_vertical.mp4', total)
    print('DONE', ROOT / 'BLITZ_CUT_vertical.mp4', flush=True)


if __name__ == '__main__':
    main()
