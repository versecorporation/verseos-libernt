#!/usr/bin/env python3
"""Build the Start button artwork from the CompuVerse mark.

The shell draws the Start button from three transparent PNGs in
media/graphics/start-button (normal, hover, pressed), all of which it uses, so all
three have to carry the same mark or the button changes artwork when it is hovered
or clicked.

The mark is the blue C from the product icon (image/data/icon.ico), the same C the
launcher and the disc icon use. The red arrow that sits under the C in the icon is
left out: at the size the taskbar draws the button the arrow collapses into a red
smudge under the letter, and the C on its own is what stays readable at 16 and 20
pixels. The C is thickened slightly before it is scaled down for the same reason.

The mark goes into the box the previous artwork occupied, so the button keeps its
size, margins and position, and the canvas stays 640x640.

Run from the repository root:  python3 tools/branding/make-start-button.py
"""
import os
from PIL import Image, ImageFilter
import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ICON = os.path.join(REPO, "image/data/icon.ico")
OUT = os.path.join(REPO, "media/graphics/start-button")
BOX = (112, 138, 528, 502)          # the box the previous artwork occupied in a 640x640 canvas

BLUE = (0x02, 0x80, 0xFC)           # the C as it is drawn in the icon and the wallpaper
HOVER = (0x3F, 0xA2, 0xFF)
PRESSED = (0x01, 0x61, 0xB6)


def cut_c():
    """The C alone: the blue pixels of the icon, with the red arrow dropped."""
    a = np.array(Image.open(ICON).convert("RGBA"))
    rgb = a[:, :, :3].astype(int)
    alpha = a[:, :, 3]
    blue = (alpha > 24) & (rgb[:, :, 2] > rgb[:, :, 0] + 20)
    mask = blue.astype(np.uint8) * 255
    ys, xs = np.nonzero(mask)
    mask = mask[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    # Thicken it a little so the letter survives being drawn at 16-20 pixels.
    m = Image.fromarray(mask, "L").filter(ImageFilter.MaxFilter(5))
    return m.filter(ImageFilter.GaussianBlur(0.6))


def compose(mark, scale, color):
    mw, mh = mark.size
    bw, bh = (BOX[2] - BOX[0]) * scale, (BOX[3] - BOX[1]) * scale
    s = min(bw / mw, bh / mh)
    nw, nh = max(1, round(mw * s)), max(1, round(mh * s))
    scaled = mark.resize((nw, nh), Image.LANCZOS)
    layer = Image.new("RGBA", (nw, nh), color + (0,))
    layer.putalpha(scaled)
    canvas = Image.new("RGBA", (640, 640), (0, 0, 0, 0))
    canvas.alpha_composite(layer, (round(BOX[0] + (bw - nw) / 2),
                                   round(BOX[1] + (bh - nh) / 2)))
    return canvas


def main():
    mark = cut_c()
    for name, scale, color in (("default", 1.00, BLUE),
                               ("hover", 1.00, HOVER),
                               ("pressed", 0.94, PRESSED)):
        canvas = compose(mark, scale, color)
        canvas.save(os.path.join(OUT, name + ".png"))
        print("wrote", name + ".png", canvas.getbbox())


if __name__ == "__main__":
    main()
