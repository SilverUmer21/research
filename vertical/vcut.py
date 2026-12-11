"""Shared machinery for the 9:16 cutdowns: segment maps, audio excerpts and the mux.

A cutdown is a list of source-time segments from the full film. Picture frames are rendered at
those source times with portrait cameras, so picture and music stay in sync; the music is cut
from the full film's score at the same (beat-aligned) times, with short crossfades. The last
segment carries the logo cues and is drawn as the BLITZEDO end card.
"""
import json, re, subprocess, wave
import numpy as np

SR = 48000


def seg_index(segs, u):
    acc = 0.
    for i, (a, b) in enumerate(segs):
        if u < acc + (b - a) or i == len(segs) - 1:
            return i, a + (u - acc), u - acc
        acc += b - a


def total(segs):
    return sum(b - a for a, b in segs)


def cut_audio(src_wav, segs, dst_wav, xfade=.015):
    w = wave.open(str(src_wav)); x = np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, 2).astype(np.float32) / 32768.
    out = []; n = int(xfade * SR); ramp = np.linspace(0, 1, n)[:, None]
    for a, b in segs:
        piece = x[int(a * SR):int(b * SR)].copy()
        if out:
            prev = out[-1]; piece[:n] = piece[:n] * ramp + prev[-n:] * (1 - ramp); out[-1] = prev[:-n]
        out.append(piece)
    y = np.concatenate(out); y[-int(.4 * SR):] *= np.linspace(1, 0, int(.4 * SR))[:, None]
    with wave.open(str(dst_wav), 'wb') as f:
        f.setnchannels(2); f.setsampwidth(2); f.setframerate(SR); f.writeframes(np.int16(np.clip(y, -1, 1) * 32767).tobytes())


def mux(pic, wav, dst, seconds):
    target = 'I=-14:TP=-1:LRA=11'
    log = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', str(wav), '-af', f'loudnorm={target}:print_format=json', '-f', 'null', '-'], capture_output=True, text=True).stderr
    m = json.loads(re.search(r'\{[^{}]*"input_i"[^{}]*\}', log, re.S).group(0))
    af = (f"loudnorm={target}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
          f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    subprocess.run(['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error', '-i', str(pic), '-i', str(wav), '-map', '0:v:0', '-map', '1:a:0', '-c:v', 'copy',
                    '-af', af, '-c:a', 'aac', '-b:a', '256k', '-ar', '48000', '-t', f'{seconds:.3f}', '-movflags', '+faststart', str(dst)], check=True)


def encoder(path, W, H, fps=30):
    cmd = ['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(fps), '-i', '-', '-an',
           '-c:v', 'libx264', '-preset', 'slow', '-crf', '17', '-pix_fmt', 'yuv420p', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709',
           '-movflags', '+faststart', str(path)]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE)
