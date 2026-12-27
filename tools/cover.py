"""Rebuild the animated README strip from a synthetic, rotating torus knot."""
from pathlib import Path
import math
import subprocess
import sys

import cv2 as cv
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "agent-skills/video-editing/particle-edit"
sys.path.insert(0, str(SKILL / "scripts"))
from particles import render

font = ImageFont.truetype(str(SKILL / "assets/Inter-SemiBold.ttf"), 16)
labels = ("01    SOURCE", "02    OVERRIDE", "03    AFTERIMAGE")
target = ROOT / "assets/particle-edit.gif"


def knot(angle):
    k = np.linspace(0, math.tau, 1200)
    r = 2.05 + 0.9 * np.cos(3 * k)
    x = r * np.cos(2 * k)
    y = r * np.sin(2 * k)
    z = np.sin(3 * k)
    x, z = x * np.cos(angle) - z * np.sin(angle), x * np.sin(angle) + z * np.cos(angle)
    y, z = y * 0.94 - z * 0.34, y * 0.34 + z * 0.94
    a = np.zeros((270, 480), np.uint8)
    for i in np.argsort(z):
        q = 286 / (9.8 - z[i])
        cx, cy = round(240 + x[i] * q), round(135 + y[i] * q)
        radius = round(q * .54)
        for j in range(7):
            shade = int((65 + 16 * z[i]) * (.6 + .14 * j))
            cv.circle(a, (cx-j, cy-j), radius-j, shade, -1, cv.LINE_AA)
    return a


def strip(i):
    angle = i * math.tau / 64
    mono = knot(angle)
    canvas = Image.new("RGB", (1080, 362), "#06070b")
    d = ImageDraw.Draw(canvas)
    for j, label in enumerate(labels):
        if not j:
            pic = cv.cvtColor(mono[:, 105:375], cv.COLOR_GRAY2RGB)
        else:
            fx = "wind" if j == 1 else "orbit"
            pal = 1 if j == 1 else 5
            shot = [0, 0, 1, 1, .5, .5, pal, fx]
            frame = render(mono, i, 100, shot, 64, -10, -10, 1920, .10)
            pic = cv.cvtColor(frame[:, 420:1500], cv.COLOR_BGR2RGB)
        canvas.paste(Image.fromarray(pic).resize((354, 354), Image.Resampling.LANCZOS), (360*j+3, 4))
        d.text((360*j+23, 22), label, fill=("#d8dde6", "#73e1fc", "#ffd698")[j], font=font)
    return canvas


if __name__ == "__main__":
    command = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
               "-s", "1080x362", "-r", "16", "-i", "-", "-filter_complex",
               "split[x][y];[x]palettegen=max_colors=180[p];[y][p]paletteuse=dither=bayer:bayer_scale=4",
               "-loop", "0", str(target)]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as proc:
        for num in range(64):
            proc.stdin.write(strip(num).tobytes())
        proc.stdin.close()
        if proc.wait():
            raise SystemExit("GIF encode failed")
    print(target, target.stat().st_size)
