# Vertical cutdowns (9:16) for TikTok, Reels and Shorts

1080×1920, 30 fps, −14 LUFS. Each cutdown is re-framed shot by shot for portrait, not cropped, and
ends on the **BLITZEDO** end card built from the studio's own logo.

| Film | Length | Watch |
|---|---|---|
| BLITZ CUT, vertical | ~20.6 s | [BLITZ_CUT_vertical.mp4](BLITZ_CUT_vertical.mp4) |
| FLAT OUT, vertical | ~27.9 s | [FLAT_OUT_vertical.mp4](FLAT_OUT_vertical.mp4) |

## Brand

Taken from [blitzedo_website](https://github.com/SilverUmer21/blitzedo_website) (`app/globals.css`, `public/`):

| Token | Value |
|---|---|
| Red | `#ED1C24` |
| Dark red | `#A00E15` |
| Paper | `#F3F0E9` |
| Night | `#111212` |
| Ink | `#171716` |
| Tagline | "We build worlds, one pixel at a time." |
| Domain | blitzedo.com |

The end card (`endcard.py`) animates the real logo (`blitzedo_website/public/blitzedo-logo-original.jpeg`,
read from the sibling checkout and not copied here) on each film's own logo cues:
1. A comet rises and traces the red orbit crescent, which draws on behind it.
2. The two white circles pop in.
3. BLIT (from the left) and ZEDO (from the right) slam together on the bar downbeat, with a shock ring.
4. The reflection, the website's red horizon line, the typed tagline and blitzedo.com follow.
5. The glow pulses on the beat and on a final heartbeat.

## The edits

**BLITZ CUT vertical** (`blitz_v.py`) uses bar-aligned excerpts of the 128 BPM edit:
- bars 2–3: the rear dolly and orbit
- bars 6–12: the name cards, build, 3-2-1, dead beat and drop
- the logo bars, as the end card

Each shot keeps its motion but gets a portrait framing: a taller field of view, pulled back on
pack shots. The top-down spin is turned 90° so the cars race up the screen.

**FLAT OUT vertical** (`flat_v.py`) condenses the dimension journey into nine excerpts: ignition →
flattening → cel → manga splash → blueprint → riso → 8-bit → 1D and 0D → big bang → end card. The 2D
styles get portrait layouts:
- **cel:** a tall sunset sky with the car low in frame
- **manga:** three panels stacked down the page, each a wide crop of its own camera
- **blueprint:** the side elevation over the top and front views, with a title block
- **riso:** FLAT and OUT stacked as poster type
- **8-bit:** drawn natively at 180×320

**Safe zones.** In portrait the letterbox is off, and the dimension counter and captions sit below
the app's top bar. The end card's tagline stays above the bottom caption area.

**Sound.** Music is cut from each film's score at the same beat-aligned source times (15 ms
crossfades), so picture and sound stay locked. `vcut.py` holds the shared segment, audio and mux code.

## Reproduce

```bash
cd vertical
python3 blitz_v.py      # -> BLITZ_CUT_vertical.mp4   (needs blitz_cut/ and its score)
python3 flat_v.py       # -> FLAT_OUT_vertical.mp4    (needs flat_out/ and its score)
# stills: python3 flat_v.py --stills 1,6,9,14 --width 540 --height 960
```
