#!/usr/bin/env python3
"""Replace the shell's icon resources with the Molta Bella System Icons (Black & Blue) set.

The pack is committed at media/graphics/molta-bella/ and unzipped by the build, so the artwork
travels with the repository and the build needs no download. Provenance, the author's terms and the
credit line are in NOTICE.md beside it.

The pack is numbered by the Windows resource ids it was made for, and the shell keeps one .ico per
resource id under dll/win32/shell32/res/icons, so a replacement is one for one on the id: the pack's
shell32.dll.mun/Icon/<id>.ico is written over <id>.ico. An id the pack does not carry keeps the icon
the tree already has; nothing is invented and nothing is renamed.

The pack's frames are 16, 20, 24, 32, 40, 48, 64 and 256 pixels, with 128 on some of them. There is
no 512 frame in this pack, so none is written.

Usage:  apply-molta-bella.py --pack <unzipped pack directory> [--apply] [--list]
"""
import argparse
import os
import shutil
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SHELL_ICONS = os.path.join(REPO, "dll/win32/shell32/res/icons")

# Ids where the pack's artwork for that number is not the role the shell uses it for.
# shell32 35 is a folder in this set, not the desktop; 43 is the desktop here.
OVERRIDES = {
    "35": "43",
}

# Resource files the pack does not cover; they stay exactly as they are.
KEEP = {
    "dll/win32/windows.storage/res/usersfiles.ico",
}


def pack_icons(pack):
    found = {}
    for root, _dirs, files in os.walk(pack):
        low = root.lower()
        if "shell32" not in low:
            continue
        for name in files:
            if name.lower().endswith(".ico"):
                found.setdefault(os.path.splitext(name)[0], os.path.join(root, name))
    return found


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", required=True)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()

    icons = pack_icons(a.pack)
    if not icons:
        print("no shell32 icons found under", a.pack)
        return 1

    replaced = kept = 0
    for name in sorted(os.listdir(SHELL_ICONS)):
        if not name.lower().endswith(".ico"):
            continue
        target = os.path.join(SHELL_ICONS, name)
        rel = os.path.relpath(target, REPO).replace(os.sep, "/")
        if rel in KEEP:
            kept += 1
            continue
        key = os.path.splitext(name)[0]
        key = OVERRIDES.get(key, key)
        source = icons.get(key)
        if source is None:
            kept += 1
            continue
        if a.list:
            print("%-6s <- %s" % (name, os.path.relpath(source, a.pack)))
        if a.apply:
            shutil.copyfile(source, target)
        replaced += 1

    print("replaced %d icon resources, kept %d as they were" % (replaced, kept))
    return 0


if __name__ == "__main__":
    sys.exit(main())
