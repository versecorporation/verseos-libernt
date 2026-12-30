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
from PIL import Image, ImageDraw, ImageFilter

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TARGET = "dll/win32/shell32/res/icons/30.ico"


def mask(size, ss=8):
    S = size * ss
    im = Image.new("L", (S, S), 0)
    d = ImageDraw.Draw(im)
    tip = (0.68 * S, 0.22 * S); tail = (0.18 * S, 0.70 * S)
    dx, dy = tip[0] - tail[0], tip[1] - tail[1]
    L = math.hypot(dx, dy); ux, uy = dx / L, dy / L; px, py = -uy, ux
    w = 0.105 * S
    shaft = [(tail[0] + px * w, tail[1] + py * w), (tip[0] + px * w * 0.6, tip[1] + py * w * 0.6),
             (tip[0] - px * w * 0.6, tip[1] - py * w * 0.6), (tail[0] - px * w, tail[1] - py * w)]
    hw = 0.255 * S; base = (tip[0] - ux * 0.28 * S, tip[1] - uy * 0.28 * S)
    head = [(tip[0], tip[1]), (base[0] + px * hw, base[1] + py * hw), (base[0] - px * hw, base[1] - py * hw)]
    d.polygon(shaft, fill=255); d.polygon(head, fill=255)
    return im


def build(size):
    S = size * 8
    m = mask(size)
    ring = m.filter(ImageFilter.MaxFilter(23))
    out = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    dark = Image.new("RGBA", (S, S), (24, 24, 24, 255)); dark.putalpha(ring)
    white = Image.new("RGBA", (S, S), (255, 255, 255, 255)); white.putalpha(m)
    out = Image.alpha_composite(out, dark)
    out = Image.alpha_composite(out, white)
    return out.resize((size, size), Image.LANCZOS)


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
