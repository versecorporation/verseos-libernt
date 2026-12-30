#!/usr/bin/env python3
"""Draw the shortcut overlay arrow that Windows 7 shows on a shortcut icon.

The Windows 11 icon set this project uses (arnav-kr/windows-11-icons) carries imageres
icons only, and the shortcut overlay is not one of them: Windows draws it from its own
shell resources, which that set does not include. So the arrow is drawn here instead,
to the shape Windows 7 uses: a short, chunky white arrow pointing up and to the right
with a solid dark outline, sitting in the lower left of the icon square.

Run with --apply to write it into the shell's shortcut icon resource at the sizes that
resource already declares.
"""
import argparse, math, os, struct, sys
from PIL import Image, ImageChops, ImageDraw, ImageFilter

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TARGET = "dll/win32/shell32/res/icons/30.ico"


VERSE_BLUE = (0, 120, 255)   # the brighter blue of the V mark in the wallpaper


def badge(size):
    """Side of the arrow badge in icon pixels: a quarter of the icon, the way Windows
    draws the shortcut overlay (about 4 px on a 16 px icon, 8 on 32, 12 on 48)."""
    return max(4, int(round(size * 0.25)))


def mask(b, ss=8):
    """The arrow, drawn inside a b x b badge at ss times that size."""
    B = b * ss
    im = Image.new("L", (B, B), 0)
    d = ImageDraw.Draw(im)
    tip = (0.74 * B, 0.16 * B); tail = (0.14 * B, 0.76 * B)
    dx, dy = tip[0] - tail[0], tip[1] - tail[1]
    L = math.hypot(dx, dy); ux, uy = dx / L, dy / L; px, py = -uy, ux
    w = 0.135 * B
    shaft = [(tail[0] + px * w, tail[1] + py * w), (tip[0] + px * w * 0.6, tip[1] + py * w * 0.6),
             (tip[0] - px * w * 0.6, tip[1] - py * w * 0.6), (tail[0] - px * w, tail[1] - py * w)]
    hw = 0.30 * B; base = (tip[0] - ux * 0.26 * B, tip[1] - uy * 0.26 * B)
    head = [(tip[0], tip[1]), (base[0] + px * hw, base[1] + py * hw), (base[0] - px * hw, base[1] - py * hw)]
    d.polygon(shaft, fill=255); d.polygon(head, fill=255)
    return im


def build(size):
    """A flat light arrow with a soft shadow, the way Windows 10 and 11 draw the shortcut
    badge: no hard outline, just enough shadow to lift it off a pale icon."""
    b = badge(size)
    ss = 8
    B = b * ss
    m = mask(b, ss)
    arrow = Image.new("RGBA", (B, B), (0, 0, 0, 0))

    soft = m.filter(ImageFilter.GaussianBlur(radius=0.16 * B))
    shadow = Image.new("RGBA", (B, B), (0, 0, 0, 255))
    shadow.putalpha(soft.point(lambda v: int(v * 0.85)))
    arrow = Image.alpha_composite(arrow, ImageChops.offset(shadow, max(1, int(0.06 * B)), max(1, int(0.08 * B))))

    light = Image.new("RGBA", (B, B), VERSE_BLUE + (255,))
    light.putalpha(m)
    arrow = Image.alpha_composite(arrow, light)

    arrow = arrow.resize((b, b), Image.LANCZOS)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(arrow, (0, size - b), arrow)
    return out


def frames_of(path):
    d = open(path, "rb").read(); n = struct.unpack("<H", d[4:6])[0]
    return [d[6 + 16 * i] or 256 for i in range(n)]


def dib(img):
    w, h = img.size; px = img.load()
    hdr = struct.pack("<IiiHHIIiiII", 40, w, h * 2, 1, 32, 0, w * h * 4, 0, 0, 0, 0)
    rows = []
    for y in range(h - 1, -1, -1):
        row = bytearray()
        for x in range(w):
            r, g, b, a = px[x, y]
            row += bytes((b, g, r, a))
        rows.append(bytes(row))
    return hdr + b"".join(rows) + bytes((((w + 31) // 32) * 4) * h)


def write_ico(path, frames):
    blobs = [dib(img) for _, img in frames]
    n = len(frames); out = struct.pack("<HHH", 0, 1, n); off = 6 + 16 * n
    for (size, _), blob in zip(frames, blobs):
        out += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(blob), off)
        off += len(blob)
    for blob in blobs:
        out += blob
    open(path, "wb").write(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    dst = os.path.join(REPO, TARGET)
    sizes = frames_of(dst)
    frames = [(s, build(s)) for s in sizes]
    print("arrow frames", sizes)
    if a.apply:
        write_ico(dst, frames)
        print("written", TARGET)


if __name__ == "__main__":
    main()
