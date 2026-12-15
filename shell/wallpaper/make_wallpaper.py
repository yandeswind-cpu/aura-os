#!/usr/bin/env python3
"""Draw the Aura OS wallpaper (aurora night) with Pillow.

Usage: make_wallpaper.py <output.png> [width] [height]

The image is generated, not stored in the repository. stages/02-gui.sh runs
this script inside the root filesystem while python3-pil is installed.
"""

from __future__ import annotations

import math
import random
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter

WIDTH, HEIGHT = 1392, 752

# Palette: "aurora night".
TOP = (9, 13, 32)
MID = (24, 30, 74)
BOTTOM = (6, 9, 20)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def mix(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return tuple(int(round(lerp(c1[i], c2[i], t))) for i in range(3))  # type: ignore[return-value]


def vertical_gradient(width: int, height: int) -> Image.Image:
    column = Image.new("RGB", (1, height))
    for y in range(height):
        t = y / (height - 1)
        if t < 0.45:
            color = mix(TOP, MID, (t / 0.45) ** 1.2)
        else:
            color = mix(MID, BOTTOM, ((t - 0.45) / 0.55) ** 0.9)
        column.putpixel((0, y), color)
    return column.resize((width, height), Image.Resampling.BILINEAR)


def ribbon_layer(width: int, height: int, bands) -> Image.Image:
    """Soft glowing waves: one blurred layer per band."""
    result = Image.new("RGB", (width, height), (0, 0, 0))
    step = 4
    for band in bands:
        layer = Image.new("L", (width, height), 0)
        draw = ImageDraw.Draw(layer)
        for x in range(-step, width + step, step):
            nx = x / width
            y = band["y"] * height
            y += band["amp"] * height * math.sin(nx * band["freq"] + band["phase"])
            y += band["amp2"] * height * math.sin(nx * band["freq2"] + band["phase2"])
            thickness = band["thick"] * height * (0.35 + 0.65 * math.sin(nx * 2.2 + band["phase"]) ** 2)
            envelope = max(0.0, math.sin(nx * math.pi)) ** band["envelope"]
            value = int(255 * band["alpha"] * envelope)
            if value <= 0:
                continue
            draw.ellipse(
                [x - step, y - thickness / 2, x + step, y + thickness / 2],
                fill=value,
            )
        layer = layer.filter(ImageFilter.GaussianBlur(band["blur"]))
        tint = Image.new("RGB", (width, height), band["color"])
        result = ImageChops.screen(result, Image.composite(tint, Image.new("RGB", (width, height), (0, 0, 0)), layer))
    return result


def add_stars(image: Image.Image, count: int = 260) -> None:
    rng = random.Random(20261)
    draw = ImageDraw.Draw(image)
    width, height = image.size
    for _ in range(count):
        x = rng.randrange(width)
        y = int(rng.random() ** 1.6 * height * 0.62)
        brightness = rng.random()
        if brightness < 0.75:
            color = (170, 185, 230)
            radius = 0
        elif brightness < 0.95:
            color = (210, 220, 255)
            radius = 1
        else:
            color = (255, 255, 255)
            radius = 1
        draw.ellipse([x - radius, y - radius, x + radius, y + radius], fill=color)


def make(width: int = WIDTH, height: int = HEIGHT) -> Image.Image:
    base = vertical_gradient(width, height)

    # Glow around the horizon line where the aurora is brightest.
    glow = Image.new("RGB", (width, height), (0, 0, 0))
    glow_draw = ImageDraw.Draw(glow)
    for i in range(60):
        t = i / 59
        y = height * (0.46 + 0.28 * t)
        color = mix((36, 44, 108), (10, 14, 34), t)
        glow_draw.rectangle([0, y, width, y + height * 0.02], fill=color)
    glow = glow.filter(ImageFilter.GaussianBlur(60))
    base = ImageChops.screen(base, glow)

    bands = [
        # Wide violet veil on the left.
        dict(y=0.55, amp=0.17, amp2=0.05, freq=3.4, freq2=7.1, phase=0.4, phase2=1.3,
             thick=0.24, alpha=0.95, blur=52, color=(132, 86, 242), envelope=1.1),
        # Bright teal streamer crossing to the right.
        dict(y=0.58, amp=0.15, amp2=0.04, freq=2.9, freq2=6.2, phase=2.2, phase2=0.2,
             thick=0.075, alpha=1.0, blur=22, color=(96, 228, 208), envelope=1.3),
        # Thin mint highlight above it.
        dict(y=0.50, amp=0.13, amp2=0.03, freq=3.1, freq2=5.6, phase=2.6, phase2=0.8,
             thick=0.028, alpha=0.85, blur=11, color=(165, 250, 232), envelope=1.5),
        # Soft magenta-violet arc high on the right.
        dict(y=0.32, amp=0.10, amp2=0.03, freq=2.4, freq2=4.9, phase=4.4, phase2=1.9,
             thick=0.14, alpha=0.60, blur=56, color=(158, 92, 240), envelope=1.4),
        # Deep blue fill at the bottom.
        dict(y=0.70, amp=0.08, amp2=0.02, freq=2.1, freq2=5.0, phase=1.1, phase2=2.4,
             thick=0.20, alpha=0.45, blur=72, color=(46, 72, 195), envelope=1.3),
    ]
    aurora = ribbon_layer(width, height, bands)
    image = ImageChops.screen(base, aurora)

    add_stars(image)
    return image


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    width = int(sys.argv[2]) if len(sys.argv) > 2 else WIDTH
    height = int(sys.argv[3]) if len(sys.argv) > 3 else HEIGHT
    make(width, height).save(sys.argv[1], "PNG", optimize=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
