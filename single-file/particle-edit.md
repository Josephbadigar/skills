---
name: particle-edit
description: Turn personal video clips into moving particle films with Python. Use for video-to-particle conversions, Override or Afterimage edits, a spoken opening with a timed glitch, beat cuts, and landscape 1080p or 4K MP4 delivery.
---

# Particle Edit

Make a finished video from the user's clips using the included local renderer. The particle field follows the moving source on every frame. Use the original soundtrack only when supplied or selected by the user.

## Run from this one file

Save the entire Python block below as `render.py` in a new working folder. Keep original clips separate. Both timelines are embedded. Optional captions use Pillow's built-in font. Use a Python 3.10–3.13 virtual environment and run these commands in it. Installing the packages needs internet access. The renderer runs locally.

```sh
python -m pip install "numpy>=1.26,<3" "opencv-python-headless>=4.9,<5" "Pillow>=10.1,<14" "imageio-ffmpeg>=0.5,<1"
python render.py --demo --quality preview --duration 3 --output test.mp4
```

The demo generates a moving knot. Use the user's footage for the actual edit. If missing, ask for the clips. Never scan unrelated folders.

1. Choose one pre-cut movie or a folder of trimmed selects in filename order. Override cuts 54 shots in 16 seconds at 150 BPM. Afterimage builds more slowly over 18.7 seconds at 180 BPM. Short inputs loop. Use `--duration` for a different length in seconds.
2. With a spoken opening, trim it to 30 seconds or less. Time `--glitch 2.0` to the chosen word, leaving eight frames for the effect. Omit it if unwanted. Only add captions on request. Example `--captions words.json` content is `[[0.2, 1.2, "left", "My life"], [1.2, 2.0, "right", "in code"]]`.
3. For music, align the first particle frame to a downbeat using `--music-start` in seconds. Set `--bpm` for the track's tempo. For one clip without music, use `--keep-audio` to include its audio. Otherwise the montage is silent. The intro keeps its audio when available.
4. Preview the cut, check subject framing, loops, voice and drop. Both presets have flashes. Offer `--calm` to reduce effects. Render a fresh MP4 in landscape at 30 fps with `--quality hd` or `--quality 4k`. Return the file, its settings and any playback issues. Do not overwrite existing files.

```sh
python render.py --clips "clips" --style override --quality preview --output preview.mp4
python render.py --clips "clips" --style override --quality hd --output film.mp4
python render.py --intro "opening.mp4" --glitch 2 --clips "clips" --style afterimage --music "beat.wav" --music-start 3.2 --quality 4k --output film-4k.mp4
```

## Complete renderer

```python
"""Render a local, frame-accurate particle edit. Run with --help for options."""

import argparse
import math
import collections
import json
import shutil
import subprocess as sp
import tempfile
import wave
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image, ImageDraw, ImageFont

PRESETS = {'override': {'frames': 480,
              'flashes': [0, 48, 96, 144, 192, 240, 288, 336, 384, 432],
              'beats': [0, 6, 12, 18, 24, 30, 36, 42, 48, 54, 60, 66, 72, 78, 84, 90, 96, 102, 108, 114, 120,
                        126, 132, 138, 144, 150, 156, 162, 168, 174, 180, 186, 240, 246, 252, 258, 264, 270,
                        276, 282, 288, 294, 300, 306, 312, 318, 324, 330, 336, 342, 348, 354, 360, 366, 372,
                        378, 384, 390, 396, 402, 408, 414, 420, 426, 432],
              'shots': [[0, 0, 1.54, 2.08, 0.49, 0.73, 1, 'wind'], [12, 1, 1, 1.17, 0.73, 0.32, 1, ''],
                        [24, 2, 1.21, 1.41, 0.52, 0.5, 0, ''],
                        [30, 2, 1.56, 1.36, 0.5, 0.57, 0, 'tear split'],
                        [36, 2, 1, 1.07, 0.5, 0.53, 0, 'tunnel'], [48, 3, 1, 1.26, 0.48, 0.75, 2, ''],
                        [60, 3, 1.45, 1.7, 0.44, 0.71, 1, ''], [66, 4, 1, 1.2, 0.68, 0.4, 1, ''],
                        [72, 3, 1.21, 1, 0.55, 0.5, 1, 'tear'], [78, 3, 1, 1.1, 0.59, 0.44, 1, ''],
                        [84, 3, 1.15, 1.51, 0.62, 0.42, 1, 'wind'], [96, 5, 1.28, 1, 0.56, 0.48, 0, 'orbit'],
                        [108, 5, 1.45, 1.62, 0.56, 0.64, 0, ''], [120, 5, 1, 1.16, 0.52, 0.5, 2, ''],
                        [132, 0, 2, 2.15, 0.51, 0.72, 1, ''], [135, 1, 1.63, 1.69, 0.77, 0.36, 2, ''],
                        [138, 2, 1.14, 1.25, 0.52, 0.43, 0, ''], [141, 6, 1.1, 1.43, 0.51, 0.57, 0, 'split'],
                        [144, 7, 1.18, 1, 0.43, 0.5, 1, ''], [156, 7, 1.2, 1.56, 0.45, 0.48, 1, 'echo'],
                        [168, 7, 1.05, 1.22, 0.44, 0.52, 2, ''], [174, 8, 1.23, 1.6, 0.37, 0.5, 0, ''],
                        [180, 8, 1.75, 1.1, 0.37, 0.5, 0, 'tear'], [186, 8, 1.2, 1.42, 0.38, 0.49, 0, 'drag'],
                        [192, 9, 1, 1.34, 0.5, 0.42, 2, 'hold'], [218, 9, 1.22, 1, 0.5, 0.49, 2, 'collapse'],
                        [240, 9, 1, 1.09, 0.51, 0.5, 0, 'split'], [252, 9, 1, 1.12, 0.52, 0.45, 0, 'echo'],
                        [264, 9, 1.26, 1.44, 0.5, 0.5, 0, ''], [276, 10, 1.1, 1.2, 0.5, 0.5, 1, ''],
                        [279, 10, 1.5, 1.61, 0.42, 0.6, 1, 'split'], [282, 10, 1.8, 2.04, 0.41, 0.57, 0, ''],
                        [285, 10, 2.2, 2.9, 0.39, 0.55, 0, ''], [288, 9, 1, 1.18, 0.49, 0.54, 0, 'tunnel'],
                        [306, 9, 1, 1.12, 0.5, 0.49, 2, 'panels'], [318, 11, 1.17, 1.22, 0.5, 0.5, 1, 'spin'],
                        [324, 11, 1, 1.09, 0.5, 0.54, 1, ''], [330, 11, 1.21, 1.52, 0.54, 0.5, 1, 'tear'],
                        [336, 12, 1.08, 1.37, 0.51, 0.47, 0, 'tunnel'],
                        [348, 12, 1.18, 1, 0.51, 0.5, 0, 'ramp'],
                        [360, 12, 1.33, 1.43, 0.54, 0.52, 1, 'etch'],
                        [366, 12, 1, 1.1, 0.51, 0.47, 1, 'hold'], [384, 1, 1, 1.18, 0.73, 0.45, 0, 'split'],
                        [396, 2, 1.32, 1.1, 0.5, 0.42, 0, ''], [408, 5, 1.1, 1.2, 0.5, 0.6, 2, ''],
                        [411, 0, 1.85, 2, 0.5, 0.71, 1, ''], [414, 3, 1.1, 1.2, 0.6, 0.6, 1, ''],
                        [417, 8, 1.48, 1.51, 0.43, 0.5, 2, ''], [420, 13, 1.3, 1.5, 0.63, 0.47, 0, ''],
                        [423, 6, 1.24, 1.43, 0.54, 0.54, 0, ''], [426, 9, 1.15, 1.28, 0.5, 0.41, 0, ''],
                        [429, 12, 1.11, 1, 0.51, 0.41, 2, ''], [432, 14, 1.32, 1.03, 0.5, 0.4, 1, 'echo'],
                        [444, 14, 1, 1, 0.5, 0.46, 1, 'collapse hold']]},
 'afterimage': {'frames': 561,
                'flashes': [1, 61, 121, 181, 241, 281, 321, 361, 401, 441, 481, 521],
                'beats': [1, 21, 41, 61, 81, 101, 121, 141, 156, 161, 166, 171, 176, 181, 186, 191, 196, 201,
                          241, 246, 251, 256, 261, 266, 271, 276, 281, 286, 291, 296, 301, 306, 311, 316, 321,
                          326, 331, 336, 341, 346, 351, 356, 361, 366, 371, 376, 381, 386, 391, 396, 401, 406,
                          411, 416, 421, 426, 431, 436, 441, 446, 451, 456, 461, 466, 471, 476, 481, 486, 491,
                          496, 501, 506, 511, 516, 521, 526, 531, 536, 541, 546, 551, 556],
                'shots': [[0, 0, 1, 1.54, 0.39, 0.67, 4, 'hold'], [21, 0, 1.69, 2.2, 0.39, 0.68, 4, 'wind'],
                          [41, 1, 1.15, 1.76, 0.43, 0.57, 2, 'hold'], [61, 2, 1.13, 1, 0.56, 0.56, 5, ''],
                          [81, 3, 1.42, 1.18, 0.63, 0.52, 5, ''], [91, 2, 1.4, 1.69, 0.53, 0.64, 5, ''],
                          [101, 3, 1.14, 1.36, 0.6, 0.47, 5, 'wind'], [121, 4, 1.05, 1.24, 0.61, 0.42, 4, ''],
                          [131, 4, 1.42, 1.59, 0.61, 0.48, 4, ''], [141, 5, 1.09, 1.31, 0.48, 0.46, 5, ''],
                          [156, 5, 1.56, 1.75, 0.46, 0.45, 5, 'orbit'],
                          [161, 5, 1.11, 1, 0.43, 0.39, 4, 'echo'], [171, 4, 1.55, 1.3, 0.6, 0.47, 4, ''],
                          [176, 6, 1.1, 1.22, 0.57, 0.5, 5, ''], [181, 6, 1.2, 1.52, 0.62, 0.46, 5, 'hold'],
                          [201, 7, 1.4, 1.68, 0.33, 0.47, 4, 'hold'],
                          [222, 7, 1.68, 1.96, 0.37, 0.47, 4, 'wind hold'],
                          [231, 7, 1.99, 1.27, 0.39, 0.47, 4, 'fall'],
                          [241, 8, 1, 1.33, 0.5, 0.57, 5, 'orbit'], [256, 9, 1.67, 1.52, 0.55, 0.73, 4, ''],
                          [261, 10, 1.71, 2.3, 0.47, 0.74, 5, 'split'],
                          [271, 8, 1.5, 1.14, 0.57, 0.57, 5, ''], [281, 11, 1, 1.29, 0.51, 0.52, 4, 'tunnel'],
                          [291, 12, 1.25, 1.57, 0.54, 0.47, 6, ''],
                          [296, 12, 1.57, 1.33, 0.54, 0.55, 6, 'wind'],
                          [304, 12, 1.04, 1.2, 0.52, 0.42, 6, ''], [311, 13, 1.12, 1.43, 0.53, 0.53, 4, ''],
                          [316, 13, 1.46, 1.71, 0.53, 0.49, 4, 'tear'], [321, 14, 1.22, 1, 0.41, 0.54, 5, ''],
                          [331, 14, 1.34, 1.17, 0.42, 0.47, 5, 'echo'],
                          [341, 14, 1.3, 1.55, 0.44, 0.48, 4, ''], [351, 14, 1.54, 1.2, 0.45, 0.41, 4, ''],
                          [361, 15, 1.14, 1.28, 0.54, 0.43, 5, ''], [371, 15, 1, 1.11, 0.56, 0.47, 5, 'wind'],
                          [381, 15, 1, 1.14, 0.55, 0.43, 5, 'ramp'],
                          [391, 15, 1.02, 1.09, 0.52, 0.47, 2, 'hold'],
                          [401, 16, 1.13, 2.11, 0.39, 0.56, 6, 'ramp'],
                          [411, 16, 2.11, 2.63, 0.39, 0.56, 6, ''],
                          [416, 17, 1.16, 1.28, 0.54, 0.51, 4, 'spin'],
                          [424, 17, 1.24, 1, 0.55, 0.49, 4, 'wind'],
                          [431, 18, 1.23, 1, 0.52, 0.49, 5, 'tunnel'],
                          [441, 18, 1.1, 1.46, 0.52, 0.45, 5, ''], [451, 18, 1.7, 1.4, 0.51, 0.47, 5, 'wind'],
                          [461, 18, 1.14, 1, 0.51, 0.46, 4, ''], [471, 18, 1, 1, 0.5, 0.42, 4, 'split'],
                          [481, 18, 1, 1.11, 0.51, 0.42, 5, ''], [491, 2, 1.3, 1.6, 0.51, 0.6, 5, ''],
                          [496, 4, 1.3, 1.7, 0.62, 0.47, 5, ''], [501, 8, 1.04, 1.3, 0.54, 0.5, 5, ''],
                          [506, 0, 1.21, 1.65, 0.41, 0.69, 4, ''], [511, 1, 1.22, 1.6, 0.4, 0.6, 4, ''],
                          [516, 5, 1.47, 1.77, 0.44, 0.42, 4, ''], [521, 19, 1.3, 1.14, 0.5, 0.39, 5, 'hold'],
                          [538, 19, 1.14, 1.44, 0.49, 0.43, 5, 'fall hold']]}}
FPS = 30
RATE = 48000


W, H = 1920, 1080
cv.setNumThreads(3)
rng = np.random.default_rng(240)
Y, X = np.mgrid[:270, :480].astype("f")
A, B, C, D, E = rng.random((5, 270, 480), dtype=np.float32)
xx = X * 4 + 2 * (Y % 2) + (A - 0.5) * 1.35
yy = Y * 4 + 1 + (B - 0.5) * 1.25
cross = cv.getStructuringElement(cv.MORPH_ELLIPSE, (3, 3))
feather = cv.createCLAHE(2.5, (10, 6))


def ease(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


# BGR endpoint pairs: copper, ice, monochrome, cobalt, violet, honey, rose, jade.
inks = np.float32(
    [
        [[32, 46, 255], [34, 167, 255]],
        [[255, 235, 87], [245, 136, 24]],
        [[218, 219, 207], [252, 246, 240]],
        [[255, 117, 42], [255, 54, 107]],
        [[230, 80, 176], [255, 117, 87]],
        [[48, 148, 255], [141, 228, 255]],
        [[135, 54, 255], [97, 154, 255]],
        [[207, 255, 115], [241, 181, 51]],
    ]
)


def stamp(im, x, y, light, rgb):
    scale = im.shape[1] / W
    i = np.rint((x + 0.5) * scale - 0.5).astype("i")
    j = np.rint((y + 0.5) * scale - 0.5).astype("i")
    ok = (i >= 0) & (i < im.shape[1]) & (j >= 0) & (j < im.shape[0]) & (light > 0.036)
    im[j[ok], i[ok]] = np.uint8(np.clip(rgb[ok], 0, 255))


def glow(points, scale):
    if scale == 2:
        kernel = np.uint8(
            [
                [0, 1, 1, 1, 0],
                [1, 1, 1, 1, 1],
                [1, 1, 1, 1, 1],
                [1, 1, 1, 1, 1],
                [0, 1, 1, 1, 0],
            ]
        )
    else:
        kernel = cross
    cores = cv.dilate(points, kernel)
    if scale < 1:
        cores = cv.addWeighted(points, 0.55, cores, 0.33, 0)
    small = cv.resize(cores, (480, 270), interpolation=cv.INTER_AREA)
    haze = cv.addWeighted(
        cv.GaussianBlur(small, (0, 0), 1.27),
        1.58,
        cv.GaussianBlur(small, (0, 0), 6.2),
        0.66,
        0,
    )
    return cv.add(cores, cv.resize(haze, (points.shape[1], points.shape[0])))


def expose(mono, black):
    # Retain dark clothing outlines while avoiding a bright fog over the whole frame.
    g = mono.astype("f") / 255
    local = feather.apply(mono).astype("f") / 255
    detail = g - cv.GaussianBlur(g, (0, 0), 3.5)
    gray = np.clip(0.53 * g + 0.47 * local + detail, 0, 1)
    edge = cv.Canny(mono, 31, 89).astype("f") / 255
    structure = cv.GaussianBlur(edge, (0, 0), 5)
    mask = np.clip((g - black) * 2.55 + 0.32 * local + structure * 2.2, 0, 1)
    rim = cv.morphologyEx(mask, cv.MORPH_GRADIENT, cross)
    light = (
        mask * (0.032 + 1.42 * gray**1.34 + 0.32 * edge)
        + 0.66 * rim
        + (1 - mask) * (0.05 * g + 0.55 * edge)
    )
    light = np.minimum(light, 0.44) + 0.55 * (
        1 - np.exp(-np.maximum(light - 0.44, 0) / 0.7)
    )
    return light, rim, edge, mask, gray


def render(mono, n, total, shot, end, attack, flash, width, black=0.14, calm=False):
    a, _slot, zoom, zend, px, py, pal, mode = shot
    height = width * 9 // 16
    scale = width / W
    t = n / 30
    u = (n - a) / max(1, end - a - 1)
    q = 0.55 * u + 0.45 * ease(u) if "ramp" not in mode else 0.22 * u + 0.78 * u**2
    light, rim, edge, mask, gray = expose(mono, black)
    if calm:
        mode = "hold"
        zoom = 1 + 0.46 * (zoom - 1)
        zend = 1 + 0.46 * (zend - 1)
    if "etch" in mode:
        light = 0.33 * light + 0.85 * edge + 0.85 * rim
    pulse = max(0, 1 - (n - attack) / 4) ** 2 if not calm else 0.0
    if "hold" in mode:
        pulse *= 0.11
    z = zoom + (zend - zoom) * q + 0.061 * pulse
    # The optical center follows a portrait through each lens punch.
    cx = px * W
    cy = py * H
    depth = (gray - 0.42) * 76 + rim * 37 + edge * 12
    angle = 0.25 * math.sin(t * 3.4) + (0.63 * (u - 0.5) if "orbit" in mode else 0)
    x = (xx - cx) * z + cx + depth * angle + np.sin(yy * 0.024 + t * 6) * 1.67
    y = (
        (yy - cy) * z
        + cy
        + depth * 0.15 * math.cos(t * 2.9)
        + np.cos(xx * 0.023 + t * 5) * 1.4
    )
    if "spin" in mode:
        theta = (u - 0.5) * 0.56
        dx = x - W / 2
        dy = y - H / 2
        x = W / 2 + math.cos(theta) * dx - math.sin(theta) * dy
        y = H / 2 + math.sin(theta) * dx + math.cos(theta) * dy
    if "bend" in mode:
        x += np.sin(yy * 0.014 + t * 15) * 58 * np.sin(u * np.pi)
    if "tear" in mode:
        x += np.sin(np.floor(yy / 53) * 219 + n * 1.4) * pulse * 108
    if "drag" in mode:
        v = ease((u - 0.42) * 2.2)
        x += v * (A - 0.5) * 970
        y += v * (B - 0.5) * 440
        light *= 1 - 0.72 * v
    if "fall" in mode:
        v = ease((u - 0.31 - 0.22 * C) * 2.3)
        y += v * (295 + 860 * D)
        x += (A - 0.5) * v * 520
        light *= 1 - v * 0.92
    if "collapse" in mode:
        v = ease((u - 0.26 - 0.19 * C) * 2.0)
        y = y * (1 - v) + v * (540 + 17 * (D - 0.5))
        x = x * (1 - v**6) + v**6 * (960 + 29 * (A - 0.5))
        light *= 1 - v**4
    color0, color1 = inks[pal]
    grad = ease(
        0.51
        + 0.3 * np.sin(X * 0.015 + Y * 0.009 + t * 2.15)
        + 0.31 * (E - 0.5)
        + 0.12 * (Y / 270 - 0.5)
    )
    color = color0 + (color1 - color0) * grad[:, :, None]
    energy = light * (
        0.76
        + 0.37 * B
        + 0.15 * np.sin(t * 9 + C * 31)
        + pulse * 0.16
        + 0.38 * (D > 0.961)
    )
    hdr = energy[:, :, None]
    rgb = color * hdr + np.maximum(0, hdr - 0.56) * 315
    dst = np.zeros((height, width, 3), "uint8")
    # Trailing sparks drift from edges, driven by the intensity and direction of the beat.
    drift = (D + t * 0.57) % 1
    smoke = (rim + 0.32 * edge * mask) * (1 - drift) ** 2 * (1 + pulse)
    vx = (C * 370 + 45) * np.sign(X - 240)
    vy = A * 415 - 211 + 57 * np.sin(C * 18 + t * 6)
    if "wind" in mode:
        vx = 980 * C
        vy *= 0.49
    stamp(dst, x + drift * vx, y + drift * vy, smoke, 2 * color * smoke[:, :, None])
    if "echo" in mode:
        for sign in [-1, 1]:
            off = sign * (467 + 128 * math.sin(5 * u))
            stamp(
                dst,
                x + off,
                y + sign * 15,
                energy * mask,
                0.46 * rgb * mask[:, :, None],
            )
    if "tunnel" in mode:
        for r in [2.4, 1.65, 1.27]:
            sc = r + 0.16 * math.sin(5 * u)
            stamp(
                dst,
                (x - W * 0.5) * sc + W * 0.5,
                (y - H * 0.5) * sc + H * 0.5,
                edge + rim,
                color * (edge + rim)[:, :, None] * (0.85 / r),
            )
    stamp(dst, x, y, energy, rgb)
    img = cv.convertScaleAbs(glow(dst, scale), alpha=min(2.2, 1.09 * z**1.02))
    if "split" in mode:
        dx = round(scale * (5 + 16 * pulse))
        img[:, :, 2] = np.roll(img[:, :, 2], dx, axis=1)
        img[:, :, 0] = np.roll(img[:, :, 0], -dx, axis=1)
    if "mirror" in mode:
        img[:, width // 2 :] = img[:, : width // 2][:, ::-1]
    if "panels" in mode:
        third = width // 3
        loc = round(np.clip(0.5 + (px - 0.5) * (1 - 1 / z), 0.18, 0.82) * width)
        clip = img[:, loc - third // 2 : loc + third // 2].copy()
        img[:, third : width - third] = cv.resize(clip, (width - 2 * third, height))
        img[:, :third] = cv.convertScaleAbs(clip[:, ::-1], alpha=0.63)
        img[:, width - third :] = img[:, :third]
    delta = n - flash
    if delta < 4 and not calm:
        p = [1, 0.49, 0.2, 0.065][delta]
        # Localized bloom and an exposure kick, with detail retained at the peak.
        img = cv.convertScaleAbs(img, alpha=1 + 0.82 * p, beta=18 * p)
        img = cv.add(
            img,
            cv.resize(np.uint8(flare[:, :, None] * p * color1 * 0.5), (width, height)),
        )
    if n >= total - 7:
        img = cv.convertScaleAbs(img, alpha=(total - n) / 8)
    return img


flare = np.exp(-((X - 231) ** 2 / 30200 + (Y - 141) ** 2 / 12440))


def glitch(img, index, width, black):
    """One 8-frame interruption based on the current moving portrait."""
    if not 0 <= index < 8:
        return img
    g = cv.cvtColor(
        cv.resize(img, (480, 270), interpolation=cv.INTER_AREA), cv.COLOR_BGR2GRAY
    )
    dust = render(
        g, index, 24, [0, 0, 1, 1, 0.5, 0.5, 1, "hold"], 8, -10, -10, width, black
    )
    strength = [0.07, 0.23, 0.62, 0.98, 1, 0.76, 0.24, 0.06][index]
    streak = [0.22, 0.54, 0.88, 0.32, 0.15, 0.81, 0.45, 0.13][index]
    rng = np.random.default_rng(index + 42)
    mix = cv.addWeighted(img, 1 - strength, dust, strength, 0)
    for _ in range(15):
        y = int(rng.uniform(0.05, 0.93) * img.shape[0])
        part = mix[y : y + round(rng.uniform(5, 42) * width / W)]
        part[:] = np.roll(
            part, round(rng.uniform(-142, 142) * streak * width / W), axis=1
        )
    for c, d in [(0, 1), (2, -1)]:
        mix[:, :, c] = np.roll(mix[:, :, c], d * round(22 * streak * width / W), axis=1)
    return mix


def demo(n):
    """Rotating 3D torus knot for a first run without camera media."""
    t = n / 30
    k = np.linspace(0, 2 * math.pi, 1350)
    radius = 2 + np.cos(3 * k + t)
    x = radius * np.cos(2 * k)
    y = radius * np.sin(2 * k)
    z = np.sin(3 * k + t)
    x, z = x * np.cos(t) - z * np.sin(t), x * np.sin(t) + z * np.cos(t)
    y, z = (
        y * np.cos(0.63 * t) - z * np.sin(0.63 * t),
        y * np.sin(0.63 * t) + z * np.cos(0.63 * t),
    )
    out = np.zeros((270, 480), np.uint8)
    for i in np.argsort(z):
        q = 320 / (9 - z[i])
        cv.circle(
            out,
            (round(240 + x[i] * q), round(135 + y[i] * q)),
            round(q * 0.45),
            int(103 + z[i] * 21),
            -1,
            cv.LINE_AA,
        )
    return out


def binary():
    location = shutil.which("ffmpeg")
    if location:
        return location
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()


def options():
    p = argparse.ArgumentParser(description=__doc__)
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--clips",
        type=Path,
        nargs="+",
        help="Local videos or a directory of trimmed selects",
    )
    source.add_argument(
        "--demo", action="store_true", help="Use a generated moving knot"
    )
    p.add_argument("--output", type=Path, required=True, help="New MP4 file")
    p.add_argument("--style", choices=["override", "afterimage"], default="override")
    p.add_argument("--timeline", type=Path, help="Edited copy of a preset JSON")
    p.add_argument("--quality", choices=["preview", "hd", "4k"], default="hd")
    p.add_argument(
        "--duration", type=float, help="Seconds of montage, excluding intro, 1 to 60"
    )
    p.add_argument(
        "--bpm", type=float, help="Retime template to the selected tempo, 80 to 210"
    )
    p.add_argument(
        "--black", type=float, default=0.14, help="Background suppression 0 to 0.8"
    )
    p.add_argument(
        "--focus",
        nargs=2,
        type=float,
        metavar=("X", "Y"),
        help="Override lens anchor, normalized 0 to 1",
    )
    p.add_argument(
        "--calm",
        action="store_true",
        help="Skip exposure flashes, glitches and strong distortions",
    )
    p.add_argument("--intro", type=Path, help="Optional trim of your on-camera opening")
    p.add_argument(
        "--glitch", type=float, help="Time in seconds for one eight-frame intro glitch"
    )
    p.add_argument("--captions", type=Path, help="Intro caption cues JSON")
    sound = p.add_mutually_exclusive_group()
    sound.add_argument(
        "--music", type=Path, help="Your own local music or pre-mixed sound"
    )
    sound.add_argument(
        "--keep-audio", action="store_true", help="Use audio of a single input clip"
    )
    p.add_argument(
        "--music-start",
        type=float,
        default=0,
        help="Second of the music file to put at the first particle frame",
    )
    p.add_argument("--fit", choices=["crop", "contain"], default="crop")
    p.add_argument(
        "--gpu", action="store_true", help="Use NVIDIA h264_nvenc instead of libx264"
    )
    args = p.parse_args()
    if args.output.suffix.lower() != ".mp4" or args.output.exists():
        p.error("Choose a fresh .mp4 output path.")
    if args.duration is not None and not 1 <= args.duration <= 60:
        p.error("Duration must be 1 to 60 seconds.")
    if args.bpm is not None and not 80 <= args.bpm <= 210:
        p.error("Tempo must be 80 to 210 BPM.")
    if not 0 <= args.black <= 0.8 or (
        args.focus and not all(0 <= v <= 1 for v in args.focus)
    ):
        p.error("Check --black and --focus bounds.")
    if args.music_start < 0 or (args.music_start and not args.music):
        p.error("Use a nonnegative offset with --music.")
    if (args.glitch is not None or args.captions) and not args.intro:
        p.error("Intro options need --intro.")
    videos = []
    for path in args.clips or []:
        if path.is_dir():
            videos.extend(
                v
                for v in sorted(path.iterdir())
                if v.is_file()
                and v.suffix.lower()
                in {".mov", ".mp4", ".m4v", ".mkv", ".webm", ".avi"}
            )
        else:
            videos.append(path)
    if not videos and not args.demo:
        p.error("No clips found.")
    if args.keep_audio and len(videos) != 1:
        p.error("--keep-audio needs exactly one source.")
    for v in videos + [args.intro, args.captions, args.timeline, args.music]:
        if v and not v.is_file():
            p.error(f"Missing file: {v}")
    args.clips = videos
    return args


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def schedule(a):
    spec = load_json(a.timeline) if a.timeline else PRESETS[a.style]
    bpm = 150 if a.style == "override" else 180
    scale = bpm / (a.bpm or bpm)
    cycle = round(spec["frames"] * scale)
    total = round(a.duration * FPS) if a.duration else cycle
    starts = [s[0] for s in spec["shots"]]
    if (
        not starts
        or starts[0] != 0
        or sorted(set(starts)) != starts
        or starts[-1] >= spec["frames"]
    ):
        raise ValueError(
            "Shot starts must increase from frame zero and fit the template."
        )
    shots = []
    beats = set()
    flashes = set()
    for offset in range(0, total, cycle):
        for dst, events in [(beats, spec["beats"]), (flashes, spec["flashes"])]:
            dst.update(offset + round(k * scale) for k in events)
        for start, slot, z0, z1, x, y, pal, fx in spec["shots"]:
            n = offset + round(start * scale)
            if n >= total:
                break
            if a.focus:
                x, y = a.focus
            if not (
                0 <= x <= 1
                and 0 <= y <= 1
                and 0 <= pal < 8
                and slot >= 0
                and 1 <= z0 <= 6
                and 1 <= z1 <= 6
            ):
                raise ValueError(f"Invalid lens, palette or slot at frame {start}")
            shots.append([n, slot % max(1, len(a.clips)), z0, z1, x, y, pal, fx])
            beats.add(n)
    plan = []
    attack = flash = -50
    for shot, end in zip(shots, [r[0] for r in shots[1:]] + [total]):
        for n in range(shot[0], end):
            if n in beats:
                attack = n
            if n in flashes:
                flash = n
            plan.append((shot, end, attack, flash))
    return plan


def read_input(path):
    return [
        FF,
        "-nostdin",
        "-v",
        "error",
        "-protocol_whitelist",
        "file,pipe",
        "-i",
        str(path.resolve()),
    ]


def frames(path, w, h, count, fit, gray=False):
    vf = (
        f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}"
        if fit == "crop"
        else f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:black"
    )
    cmd = read_input(path) + [
        "-map",
        "0:v:0",
        "-an",
        "-vf",
        f"fps=30,{vf},setsar=1",
        "-frames:v",
        str(count),
        "-pix_fmt",
        "gray" if gray else "bgr24",
        "-f",
        "rawvideo",
        "-",
    ]
    size = w * h * (1 if gray else 3)
    with sp.Popen(cmd, stdout=sp.PIPE) as proc:
        try:
            for _ in range(count):
                data = proc.stdout.read(size)
                if not data:
                    break
                if len(data) != size:
                    raise ValueError(f"Incomplete video frame in {path}")
                yield np.frombuffer(data, np.uint8).reshape(
                    (h, w) if gray else (h, w, 3)
                )
        finally:
            proc.stdout.close()
            if proc.poll() is None and proc.wait() != 0:
                raise ValueError(f"Could not decode {path}")
        if proc.returncode:
            raise ValueError(f"Could not decode {path}")


def audio(path, n, start=0, optional=False):
    cmd = read_input(path) + [
        "-ss",
        str(start),
        "-t",
        str(n / RATE),
        "-vn",
        "-map",
        "0:a:0",
        "-ac",
        "2",
        "-ar",
        str(RATE),
        "-f",
        "f32le",
        "-",
    ]
    r = sp.run(cmd, capture_output=True, check=False)
    if r.returncode or len(r.stdout) < 8:
        if optional and b"matches no streams" in r.stderr:
            return None
        raise ValueError(
            f"No usable audio at {start}s in {path}. "
            + r.stderr.decode(errors="replace")[-320:]
        )
    return np.frombuffer(r.stdout, "<f4").reshape(-1, 2)


def mix(a, path, intro, total):
    first = intro * 1600
    n = total * 1600
    buf = np.zeros((first + n, 2), "f")
    voice = audio(a.intro, first, optional=True) if first else None
    if voice is not None:
        buf[: min(first, len(voice))] = voice[:first]
        buf[first - 240 : first] *= np.linspace(1, 0, 240)[:, None]
    if a.music:
        pre = min(first, round(a.music_start * RATE))
        song = audio(a.music, n + pre, max(0, a.music_start - pre / RATE))
        if len(song) <= pre:
            raise ValueError("Music ends before the first montage beat.")
        length = min(len(song), n + pre)
        if length < n + pre - 1600:
            print("Music ends early. The remaining tail is silent.")
        level = np.ones((length, 1), "f")
        if pre:
            level[:pre] = 0.15
            level[max(0, pre - 960) : pre, 0] = np.linspace(0.15, 1, min(pre, 960))
        level[-min(9600, length) :, 0] *= np.linspace(1, 0, min(9600, length))
        buf[first - pre : first - pre + length] += song[:length] * level
    elif a.keep_audio:
        src = audio(a.clips[0], n)
        buf[first:] = src[np.arange(n) % len(src)]
    elif voice is None:
        return None
    else:
        print("Intro voice only. No audio selected for the montage.")
    buf *= min(1, 0.89 / max(0.001, float(abs(buf).max())))
    with wave.open(str(path), "wb") as wav:
        wav.setparams((2, 2, RATE, 0, "NONE", ""))
        wav.writeframes((buf * 32767).astype("<i2").tobytes())
    return path


def titles(path, width, limit):
    cues = []
    for begin, end, side, text in load_json(path) if path else []:
        if not (
            0 <= begin < end <= limit / FPS + 0.01
            and side in ("left", "right")
            and 0 < len(text) <= 100
            and text.strip()
        ):
            raise ValueError(f"Check caption timing and side for {text!r}.")
        size = round(0.056 * width)
        while size > 0.026 * width:
            font = ImageFont.load_default(size=size)
            weight = max(1, round(size * 0.018))
            params = {
                "font": font,
                "align": "center",
                "spacing": round(size * 0.06),
                "stroke_width": weight,
            }
            box = ImageDraw.Draw(Image.new("L", (1, 1))).multiline_textbbox(
                (0, 0), text, **params
            )
            if box[2] - box[0] <= width * 0.205 and box[3] - box[1] <= width * 0.155:
                break
            size -= 1
        else:
            raise ValueError("Split long captions into shorter phrases.")
        pad = round(0.016 * width)
        mask = Image.new(
            "L",
            (
                int(np.ceil(box[2] - box[0])) + 2 * pad,
                int(np.ceil(box[3] - box[1])) + 2 * pad,
            ),
        )
        ImageDraw.Draw(mask).multiline_text(
            (pad - box[0], pad - box[1]), text, fill=255, stroke_fill=255, **params
        )
        m = np.asarray(mask, dtype="f") / 255
        s = cv.GaussianBlur(m, (0, 0), 0.004 * width) * 0.68
        cx = round(width * (0.2 if side == "left" else 0.8))
        cues.append(
            (round(begin * FPS), round(end * FPS), cx, m[:, :, None], s[:, :, None])
        )
    return cues


def opening(frame, i, count, a, cues):
    h, w = frame.shape[:2]
    u = i / max(count - 1, 1)
    scale = 1 + 0.11 * np.sin(min(1, u) * np.pi) ** 2
    frame = cv.warpAffine(
        frame,
        cv.getRotationMatrix2D((w * 0.5, h * 0.4), 0, scale),
        (w, h),
        flags=cv.INTER_CUBIC,
    )
    if a.glitch is not None and not a.calm:
        frame = glitch(frame, i - round(a.glitch * FPS), w, a.black)
    for start, end, cx, m, shadow in cues:
        if start <= i < end:
            hh, ww = m.shape[:2]
            x = cx - ww // 2
            y = round(h * 0.45) - hh // 2
            r = frame[y : y + hh, x : x + ww]
            r[:] = r * (1 - shadow) * (1 - m) + 255 * m
    return frame


def main(a):
    intro = 0
    if a.intro:
        intro = sum(1 for _ in frames(a.intro, 32, 18, 901, a.fit, True))
        if not 1 <= intro <= 900:
            raise ValueError("Use a trimmed intro of up to 30 seconds.")
        if a.glitch is not None and not 0 <= a.glitch <= (intro - 8) / FPS:
            raise ValueError("The 8-frame glitch needs to fit inside the intro.")
    plan = schedule(a)
    total = len(plan)
    width = {"preview": 1280, "hd": 1920, "4k": 3840}[a.quality]
    height = width * 9 // 16
    cues = titles(a.captions, width, intro)
    clips = {}
    positions = collections.Counter()
    if not a.demo:
        uses = collections.Counter(event[0][1] for event in plan)
        for slot, count in sorted(uses.items()):
            src = a.clips[slot]
            data = list(frames(src, 480, 270, count, a.fit, True))
            if not data:
                raise ValueError(f"No frames from {src}")
            if len(data) < count:
                print(
                    f"Looping short select {src.name} ({len(data)} frames for {count} slots)."
                )
            clips[slot] = data
        if len(uses) < len(a.clips):
            print(f"This timeline uses {len(uses)} of {len(a.clips)} supplied clips.")
    print(
        f"Rendering {intro} opening frames + {total} montage frames at {width}x{height}.",
        flush=True,
    )
    a.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=a.output.parent, prefix=".particle-") as td:
        track = mix(a, Path(td) / "mix.wav", intro, total)
        dest = Path(td) / "film.mp4"
        codec = (
            ["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "constqp", "-qp", "16"]
            if a.gpu
            else [
                "-c:v",
                "libx264",
                "-crf",
                "16" if width > 1280 else "20",
                "-preset",
                "veryfast",
                "-threads",
                "6",
            ]
        )
        sound = (
            [
                "-i",
                str(track),
                "-map",
                "0:v:0",
                "-map",
                "1:a:0",
                "-c:a",
                "aac",
                "-b:a",
                "320k",
            ]
            if track
            else ["-an"]
        )
        cmd = [
            FF,
            "-nostdin",
            "-v",
            "error",
            "-f",
            "rawvideo",
            "-s",
            f"{width}x{height}",
            "-pix_fmt",
            "bgr24",
            "-r",
            "30",
            "-i",
            "-",
            *sound,
            *codec,
            "-pix_fmt",
            "yuv420p",
            "-g",
            "30",
            "-movflags",
            "+faststart",
            str(dest),
        ]
        with sp.Popen(cmd, stdin=sp.PIPE) as proc:
            try:
                if intro:
                    for i, pic in enumerate(
                        frames(a.intro, width, height, intro, a.fit)
                    ):
                        proc.stdin.write(memoryview(opening(pic, i, intro, a, cues)))
                for n, (shot, end, attack, flash) in enumerate(plan):
                    slot = shot[1]
                    if a.demo:
                        mono = demo(n)
                    else:
                        segment = clips[slot]
                        mono = segment[positions[slot] % len(segment)]
                        positions[slot] += 1
                    pic = render(
                        mono, n, total, shot, end, attack, flash, width, a.black, a.calm
                    )
                    proc.stdin.write(memoryview(pic))
                    if n % 60 == 59:
                        print(f"{n + 1}/{total}", flush=True)
            finally:
                proc.stdin.close()
        if proc.returncode:
            raise RuntimeError(
                "Video encode failed. Check FFmpeg and try the default CPU encoder."
            )
        # Count every decoded frame, check dimensions and audio before publishing the output.
        cap = cv.VideoCapture(str(dest))
        try:
            dims = (int(cap.get(3)), int(cap.get(4)))
            count = 0
            while cap.grab():
                count += 1
        finally:
            cap.release()
        if dims != (width, height) or count != intro + total:
            raise ValueError(
                f"Decoded {count} frames at {dims}. Check the input files and encoder."
            )
        if track:
            decoded = audio(dest, (intro + total) * 1600)
            if abs(len(decoded) - (intro + total) * 1600) > 1600:
                raise ValueError("Audio is shorter than the picture.")
            if abs(decoded).max() < 0.001:
                print("Warning: supplied audio is silent.")
        with dest.open("rb") as src, a.output.open("xb") as dst:
            shutil.copyfileobj(src, dst)
    print(
        f"Verified {count} frames, {count / FPS:.2f}s. {'Stereo AAC' if track else 'Silent'}. {a.output.resolve()}"
    )


if __name__ == "__main__":
    args = options()
    FF = binary()
    try:
        main(args)
    except (ValueError, RuntimeError, OSError, sp.SubprocessError, KeyError) as err:
        raise SystemExit(str(err))
```
