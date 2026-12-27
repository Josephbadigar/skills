"""Deterministic point renderer. Motion is in 1920x1080 design coordinates."""

import math

import cv2 as cv
import numpy as np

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
