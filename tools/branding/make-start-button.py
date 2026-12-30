#!/usr/bin/env python3
"""Compose the Start button artwork from the V mark in the desktop wallpaper.

The shell draws the Start button from three transparent PNGs in
media/graphics/start-button (normal, hover, pressed). Those carried the older square
mark; this script takes the white and blue V that the wallpaper shows, cuts it out of
the wallpaper image, and writes it into the same box the old artwork used, so the
button keeps its size, margins and position.

Run from the repository root:  python3 tools/branding/make-start-button.py
"""
import os
import numpy as np
from PIL import Image

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WALL = os.path.join(REPO, "modules/wallpapers/BlueHorizon.png")
OUT = os.path.join(REPO, "media/graphics/start-button")
BOX = (112, 138, 528, 502)      # the box the previous artwork occupied in a 640x640 canvas
CROP = (980, 560, 1580, 880)    # the region of the wallpaper that holds only the mark


def cut_mark():
    wall = Image.open(WALL).convert("RGB")
    c = np.array(wall.crop(CROP)).astype(np.int16)
    ring = np.concatenate([c[:8].reshape(-1, 3), c[-8:].reshape(-1, 3),
                           c[:, :8].reshape(-1, 3), c[:, -8:].reshape(-1, 3)])
    bg = np.median(ring, axis=0)
    dist = np.abs(c - bg).sum(axis=2)
    alpha = np.clip((dist - 12) / 60.0, 0, 1)
    rgba = np.dstack([c, (alpha * 255).astype(np.uint8)]).astype(np.uint8)
    im = Image.fromarray(rgba, "RGBA")
    return im.crop(im.getbbox())


def main():
    mark = cut_mark()
    bw, bh = BOX[2] - BOX[0], BOX[3] - BOX[1]
    scale = min(bw / mark.width, bh / mark.height)
    m = mark.resize((int(mark.width * scale), int(mark.height * scale)), Image.LANCZOS)
    for name in ("default", "hover", "pressed"):
        canvas = Image.new("RGBA", (640, 640), (0, 0, 0, 0))
        canvas.alpha_composite(m, (BOX[0] + (bw - m.width) // 2, BOX[1] + (bh - m.height) // 2))
        canvas.save(os.path.join(OUT, name + ".png"))
        print("wrote", name + ".png", canvas.getbbox())


if __name__ == "__main__":
    main()
