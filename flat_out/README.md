# FLAT OUT — a film in 3, 2, 1, 0… and 3 dimensions

45 seconds · 1920×1080 · 30 fps · stereo · one car: **Vesper / 09**.

**[Watch FLAT_OUT_45s.mp4](FLAT_OUT_45s.mp4)**

![Contact sheet from the encoded film](FLAT_contact_sheet.png)

Owner brief: work on a single car, make a short 45-second cinematic film, mix different art styles,
turn 3D into 2D, surprise me.

**The idea.** Vesper goes *flat out*, and flattens. The film counts the dimensions down: full 3D →
2D in five art styles → a 1D line → a 0D point → a big bang back into 3D → the BLITZEDO mark in brand red. A counter
in the corner keeps score (3D, 2D, 1D, 0D, 3D). The music changes genre with every style, on one
120 BPM grid in F minor.

## The film

| Time | Dimension | Picture | Sound |
|---|---|---|---|
| 0–8 s | **3D** | The Afterlight look: the heart wakes, the veins flood, the lamps fire, the petals open, two pops, ignition, launch | Dark pad, heartbeat, flood shimmer, ignition braam, roar |
| 8–11 s | 3D → 2D | **The flattening.** A dolly zoom keeps Vesper the same size while the field of view falls from 34° to under 1°, then hands over to a true orthographic camera: perspective is gone. Ink lines draw themselves on, the colours band into cel, and the title FLAT OUT squashes flat | The mix narrows to mono and a thin, rising band |
| 11–17 s | **2D · Cel** | Anime cel bands and ink outlines, a striped retro sun, parallax mountains, lane dashes, speed lines; a flat three-quarter view; a booster close-up | Synth-pop: 16th arpeggios, four-on-the-floor, a square-wave melody |
| 17–23 s | **2D · Manga** | Black ink, screentone halftones, speed lines, panels that land on the beat (side, wheel, plasma heart; boosters, nose, top view), then a full splash with focus lines: VRRRMMM!! | Taiko, pentatonic plucks, a breathy flute, panel slaps, a taiko roll into the splash |
| 23–27 s | **2D · Blueprint** | White line art on a blue grid draws itself, dashed plume lines, top and front views, dimensions (4 850, 1 520, Ø 794), callouts, a title block | Minimal techno; typewriter clicks while the pen draws; a blip per dimension |
| 27–31 s | **2D · Risograph** | Three misregistered fluorescent inks (pink, teal, yellow) as halftones on grainy paper, registration marks, FLAT OUT poster type | Lo-fi: dusty drums, Rhodes chords, vinyl crackle, tape wow |
| 31–35 s | **2D · 8-bit** | 320×180, a 16-colour palette, Bayer dithering, a pixel sunset and parallax, a side-scroller HUD | Chiptune: square lead, triangle bass, noise drums, coin blips |
| 35–36.6 s | **1D** | The picture crushes into a glowing scanline, like an old CRT switching off | Everything collapses into one falling tone |
| 36.6–37 s | **0D** | A single point. Then nothing | Silence |
| 37–41 s | **3D again** | The big bang: an iris tears out of the point, bands of every 2D style flicker over the 3D frame, and Vesper is back, now with **all the colours** (multi-colour lava and plumes) | Every genre at once: braam, the drop, arps, taiko and chip lead |
| 41–45 s | **BLITZEDO** | Vesper's comet draws the studio's real mark in the air (orbit, circles, BLIT, ZEDO). The strokes crystallise into glass, and the glass settles into the logo's colours: **brand red** crescent and ZEDO, paper-white circles and BLIT. The studio line and BLITZEDO.COM close it | Comet zip, laser pen, a bell per letter, glass impact, final heartbeat |

## How it's built

- **`flat.py`** drives the story film's renderer ([`hijack_film/film.py`](../hijack_film/README.md))
  with one car:
  - perspective, dolly-zoom and orthographic cameras
  - jittered sub-frames for anti-aliasing and motion blur in the 3D acts
  - a **G-buffer** pass (`shaders/gbuf.frag`: view-space normals, depth, emissive flag) that feeds
    every 2D style
  - the director that picks the act, cameras, transitions and overlays per frame
- **`styles2d.py`** turns 3D into 2D with NumPy and SciPy:
  - ink lines from depth and normal discontinuities
  - cel banding; screentone and AM halftone screens at chosen angles
  - three-ink riso separation with misregistration
  - palette quantisation with ordered dithering
  - the CRT collapse and the point
- **Transitions** are built from both neighbouring styles: an ink-brush wipe, a copier scan, an ink
  roller, a mosaic, the CRT collapse and the big-bang iris with style shards.
- **`score.py`** builds the soundtrack section by section with [`blitz_cut/synth.py`](../blitz_cut/synth.py).
  The flattening narrows its own stereo and spectrum, the riso section is tape-wowed, and the 8-bit
  section is bit-crushed before it collapses into the 1D tone.
- The BLITZEDO reveal reuses [`blitz_cut/logo_vec.py`](../blitz_cut/logo_vec.py), which traces the logo
  from the sibling `blitzedo_website` checkout. Here one comet draws the whole mark.

## Reproduce

```bash
cd flat_out
pip install scipy fonttools mapbox_earcut         # plus Afterlight's: EGL/OpenGL, NumPy, Pillow, FFmpeg
python3 flat.py --stills --width 960 --height 540                         # stills of every act -> renders/
python3 flat.py --start 0 --seconds 22.5 --output FLAT_partA.mp4 &        # two halves in parallel
python3 flat.py --start 22.5 --seconds 22.5 --output FLAT_partB.mp4      # (~35 min on 4 CPU threads)
ffmpeg -i FLAT_partA.mp4 -i FLAT_partB.mp4 -filter_complex concat=n=2:v=1 FLAT_picture.mp4
# the logo (41-45 s) can be re-rendered on its own and spliced in at frame 1230:
#   python3 flat.py --start 41 --seconds 4 --output FLAT_logo.mp4
python3 score.py && python3 master.py                                     # -> FLAT_OUT_45s.mp4
```
