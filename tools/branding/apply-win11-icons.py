#!/usr/bin/env python3
"""Replace shell and applet icon resources with Windows 11 style artwork.

The artwork is NOT in this repository: Windows 11 icon packs are fan recreations
of Microsoft's icons, licensed for personal use only, so they are downloaded on
the build machine and applied here. See tools/branding/WINDOWS11-ICONS.md for
the pack, its source and its licence.

Usage:  apply-win11-icons.py --pack <directory of the extracted pack> [--apply]

Each target keeps the frame sizes its own resource already declares; every frame
is resampled from the pack's largest frame and written back as a 32-bit icon.
"""
import argparse
import os
import struct
import sys

from PIL import Image

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# target .ico -> pack file name (matched case-insensitively anywhere in the pack)
MAP = {
    # desktop and shell: these come from the real Windows 11 set, by imageres id
    "dll/win32/shell32/res/icons/4.ico": ("arnav", 3),
    "dll/win32/shell32/res/icons/5.ico": "explorer.ico",
    "dll/win32/shell32/res/icons/9.ico": ("arnav", 28),
    "dll/win32/shell32/res/icons/16.ico": ("arnav", 109),
    "dll/win32/shell32/res/icons/18.ico": ("arnav", 25),
    "dll/win32/shell32/res/icons/32.ico": ("arnav", 54),
    "dll/win32/shell32/res/icons/33.ico": ("arnav", 55),
    "dll/win32/shell32/res/icons/35.ico": ("arnav", 120),
    "dll/win32/shell32/res/icons/44.ico": ("arnav", 115),
    "dll/win32/shell32/res/icons/137.ico": ("arnav", 27),
    "base/setup/libernt/res/libernt.ico": "setup.ico",
    "dll/win32/shell32/res/icons/152.ico": ("arnav", 19),
    "dll/win32/shell32/res/icons/173.ico": ("arnav", 115),
    "dll/win32/shell32/res/icons/235.ico": ("arnav", 190),
    "dll/win32/shell32/res/icons/236.ico": ("arnav", 113),
    "dll/win32/shell32/res/icons/237.ico": ("arnav", 108),
    "dll/win32/shell32/res/icons/238.ico": ("arnav", 189),
    "dll/win32/shell32/res/icons/512.ico": "edge.ico",
    "dll/win32/shell32/res/icons/downloads.ico": ("arnav", 184),
    "dll/win32/windows.storage/res/usersfiles.ico": ("arnav", 123),
    # control panel applets
    "dll/cpl/main/resources/keyboard.ico": "keyboard.ico",
    "dll/cpl/input/resources/keyboard.ico": "keyboard.ico",
    "dll/cpl/joy/joy.ico": "games.ico",
    "dll/cpl/hdwwiz/resources/applet.ico": "devices.ico",
    "dll/cpl/inetcpl/inetcpl.ico": "globe.ico",
    "dll/cpl/timedate/resources/applet.ico": "time.ico",
    "dll/cpl/usrmgr/resources/applet.ico": "user.ico",
    "dll/cpl/sysdm/resources/applet.ico": "settings.ico",
    "dll/cpl/desk/resources/personalization.ico": "personalization.ico",
    # applications and tools
    "base/applications/calc/res/calc.ico": "calculator.ico",
    "base/applications/notepad/res/notepad.ico": "notepad.ico",
    "base/applications/mspaint/img/paint.ico": "paint.ico",
    "base/applications/capture/res/capture.ico": "camera.ico",
    "base/applications/terminal/res/terminal.ico": "terminal.ico",
    "base/applications/taskmgr/res/taskmgr11.ico": "taskmanager.ico",
    "base/applications/mscutils/devmgmt/devmgmt.ico": "devices.ico",
    "base/applications/mscutils/diskmgmt/res/hdisk.ico": "drive.ico",
    "base/applications/mscutils/servman/res/system.ico": "service.ico",
    "base/applications/msconfig/res/msconfig.ico": "settings.ico",
    "base/applications/mscutils/certmgr/resources/certmgr.ico": "security.ico",
    "base/applications/magnify/res/magnify.ico": "magnifier.ico",
    "base/applications/charmap/res/charmap.ico": "font.ico",
}


def index_pack(root):
    idx = {}
    for dirpath, _dirs, files in os.walk(root):
        for f in files:
            if f.lower().endswith(".ico"):
                idx.setdefault(f.lower(), os.path.join(dirpath, f))
    return idx


def frames_of(path):
    d = open(path, "rb").read()
    n = struct.unpack("<H", d[4:6])[0]
    out = []
    for i in range(n):
        off = 6 + 16 * i
        w = d[off] or 256
        out.append(w)
    return out


def dib(img):
    w, h = img.size
    px = img.load()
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
    n = len(frames)
    out = struct.pack("<HHH", 0, 1, n)
    off = 6 + 16 * n
    for (size, _), blob in zip(frames, blobs):
        out += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(blob), off)
        off += len(blob)
    for blob in blobs:
        out += blob
    open(path, "wb").write(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", required=True, help="directory of the fan pack, for applications")
    ap.add_argument("--real", help="directory of the real Windows 11 imageres set, for the shell")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    idx = index_pack(a.pack)
    real = index_pack(a.real) if a.real else {}
    done = missing_src = missing_dst = 0
    for rel, name in sorted(MAP.items()):
        dst = os.path.join(REPO, rel)
        if isinstance(name, tuple):          # ("arnav", <imageres id>)
            src = real.get("imageres_%d.ico" % name[1])
            if src:
                name = "imageres_%d.ico" % name[1]
        else:
            src = idx.get(name.lower())
        if not os.path.exists(dst):
            print("missing target", rel)
            missing_dst += 1
            continue
        if not src:
            print("missing pack icon", name, "for", rel)
            missing_src += 1
            continue
        sizes = frames_of(dst)
        big = Image.open(src).convert("RGBA")
        frames = [(s, big.resize((s, s), Image.LANCZOS)) for s in sizes]
        if a.apply:
            write_ico(dst, frames)
        done += 1
        print("ok", rel, "<-", os.path.basename(src), sizes)
    print("applied %d, missing pack %d, missing target %d" % (done, missing_src, missing_dst))


if __name__ == "__main__":
    main()
