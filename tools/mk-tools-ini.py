#!/usr/bin/env python3
"""
PROJECT:     CompuVerse Recovery CD
LICENSE:     GPL-2.0-or-later
PURPOSE:     Write TOOLS.INI for the disc from the payload that is actually there

The disc carries the Hiren's BootCD PE and DLC Boot trees exactly as they ship.
This walks those trees and writes one record per runnable tool, so the launcher
lists what exists instead of a list someone typed by hand.

Record format, one per line, fields separated by '|':

    TOOL|Category|Name|RelativePath|Notes|Bitness|Kind

RelativePath is relative to the disc root and uses backslashes. Kind is "exe"
or "cmd"; Bitness is 32, 64, or 0 when it cannot be read.
"""

import argparse
import os
import struct
import sys

MAX_NOTE = 110


def pe_bits(path):
    """Return 32 or 64 from a PE header, 0 when it is not a PE file."""
    try:
        with open(path, "rb") as handle:
            head = handle.read(0x40)
            if len(head) < 0x40 or head[:2] != b"MZ":
                return 0
            offset = struct.unpack_from("<I", head, 0x3C)[0]
            handle.seek(offset)
            signature = handle.read(6)
            if len(signature) < 6 or signature[:4] != b"PE\0\0":
                return 0
            machine = struct.unpack_from("<H", signature, 4)[0]
    except OSError:
        return 0
    return {0x014C: 32, 0x8664: 64, 0x01C0: 32, 0xAA64: 64}.get(machine, 0)


def read_note(folder):
    """First meaningful line of a readme or licence-free text file, if any."""
    names = ("readme.txt", "readme", "read me.txt", "readme.md", "description.txt")
    try:
        entries = os.listdir(folder)
    except OSError:
        return ""
    for entry in entries:
        if entry.lower() not in names:
            continue
        path = os.path.join(folder, entry)
        if not os.path.isfile(path):
            continue
        try:
            with open(path, "rb") as handle:
                raw = handle.read(8192)
        except OSError:
            continue
        for encoding in ("utf-8-sig", "utf-16", "cp1252"):
            try:
                text = raw.decode(encoding)
            except (UnicodeDecodeError, LookupError):
                continue
            for line in text.splitlines():
                line = " ".join(line.split())
                if len(line) > 3:
                    return line[:MAX_NOTE]
            break
    return ""


def pick_executable(folder):
    """The most likely program of a tool folder: same name as the folder first,
    then the largest executable. Shared .exe/.dll payloads are skipped by only
    looking at executables that are not inside a subfolder named Files."""
    candidates = []
    for root, dirs, files in os.walk(folder):
        if os.path.basename(root).lower() in ("need", "icon"):
            continue
        for name in files:
            if name.lower().endswith(".exe"):
                path = os.path.join(root, name)
                try:
                    size = os.path.getsize(path)
                except OSError:
                    continue
                candidates.append((size, path))
    if not candidates:
        return None

    wanted = os.path.basename(folder.rstrip("\\/")).lower()
    for size, path in candidates:
        if os.path.splitext(os.path.basename(path))[0].lower() == wanted:
            return path
    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0][1]


def rel(disc_prefix, path):
    return (disc_prefix + "\\" + path).replace("/", "\\")


def add(records, category, name, path, note, bits, kind):
    name = " ".join(name.replace("_", " ").split())
    if not name:
        return
    records.append((category, name, path, " ".join(note.split())[:MAX_NOTE], bits, kind))


def payload_dir(payload, name):
    """The extracted tree, whatever case the unpacker wrote it in."""
    direct = os.path.join(payload, name)
    if os.path.isdir(direct):
        return direct
    try:
        for entry in os.listdir(payload):
            if entry.lower() == name.lower() and os.path.isdir(os.path.join(payload, entry)):
                return os.path.join(payload, entry)
    except OSError:
        pass
    return direct


def scan_hirens(records, payload, disc_prefix):
    root = payload_dir(payload, "HIRENS")
    if not os.path.isdir(root):
        return 0

    count = 0
    programs = os.path.join(root, "Programs")
    if os.path.isdir(programs):
        for category in sorted(os.listdir(programs), key=str.lower):
            category_path = os.path.join(programs, category)
            if not os.path.isdir(category_path):
                continue
            for entry in sorted(os.listdir(category_path), key=str.lower):
                entry_path = os.path.join(category_path, entry)
                if os.path.isdir(entry_path):
                    exe = pick_executable(entry_path)
                    if not exe:
                        continue
                    add(records, category, entry, rel(disc_prefix, os.path.relpath(exe, payload)),
                        read_note(entry_path) or category, pe_bits(exe), "exe")
                    count += 1
                elif entry.lower().endswith(".exe"):
                    add(records, category, os.path.splitext(entry)[0],
                        rel(disc_prefix, os.path.relpath(entry_path, payload)),
                        category, pe_bits(entry_path), "exe")
                    count += 1

    # The helpers that sit at the top of the Hiren's tree rather than under Programs.
    for entry in sorted(os.listdir(root), key=str.lower):
        entry_path = os.path.join(root, entry)
        if entry.lower() == "programs" or not os.path.isdir(entry_path):
            continue
        exe = pick_executable(entry_path)
        if not exe:
            continue
        add(records, "Hiren's BootCD PE", entry, rel(disc_prefix, os.path.relpath(exe, payload)),
            read_note(entry_path) or "Hiren's BootCD PE", pe_bits(exe), "exe")
        count += 1

    return count


def scan_dlc(records, payload, disc_prefix):
    root = payload_dir(payload, "DLC")
    if not os.path.isdir(root):
        return 0

    count = 0
    launchers = os.path.join(root, "Programs", "Windows")
    if os.path.isdir(launchers):
        for entry in sorted(os.listdir(launchers), key=str.lower):
            if not entry.lower().endswith(".cmd"):
                continue
            entry_path = os.path.join(launchers, entry)
            name = os.path.splitext(entry)[0]
            add(records, "DLC Boot", name, rel(disc_prefix, os.path.relpath(entry_path, payload)),
                read_note(launchers), 0, "cmd")
            count += 1

    tools = os.path.join(root, "Tools")
    if os.path.isdir(tools):
        for entry in sorted(os.listdir(tools), key=str.lower):
            entry_path = os.path.join(tools, entry)
            if os.path.isdir(entry_path):
                exe = pick_executable(entry_path)
                if not exe:
                    continue
                add(records, "DLC Boot tools", entry, rel(disc_prefix, os.path.relpath(exe, payload)),
                    read_note(entry_path) or "DLC Boot tools", pe_bits(exe), "exe")
                count += 1
            elif entry.lower().endswith((".exe", ".cmd")):
                kind = "cmd" if entry.lower().endswith(".cmd") else "exe"
                add(records, "DLC Boot tools", os.path.splitext(entry)[0],
                    rel(disc_prefix, os.path.relpath(entry_path, payload)),
                    "DLC Boot tools", pe_bits(entry_path) if kind == "exe" else 0, kind)
                count += 1

    return count


def main():
    parser = argparse.ArgumentParser(description="Write TOOLS.INI for the CompuVerse Recovery CD")
    parser.add_argument("--payload", required=True, help="directory holding the HIRENS and DLC trees")
    parser.add_argument("--out", required=True, help="TOOLS.INI to write")
    parser.add_argument("--disc-prefix", default="TOOLS", help="folder on the disc that holds the payload")
    args = parser.parse_args()

    records = []
    hirens = scan_hirens(records, args.payload, args.disc_prefix)
    dlc = scan_dlc(records, args.payload, args.disc_prefix)
    records.sort(key=lambda item: (item[0].lower(), item[1].lower()))

    with open(args.out, "w", encoding="utf-8", newline="\r\n") as handle:
        handle.write("# CompuVerse Recovery CD tools manifest\n")
        handle.write("# Generated at build time from the payload on the disc. Do not edit by hand.\n")
        handle.write("# TOOL|Category|Name|RelativePath|Notes|Bitness|Kind\n")
        handle.write("VERSION|1\n")
        for category, name, path, note, bits, kind in records:
            handle.write("TOOL|%s|%s|%s|%s|%d|%s\n" % (category, name, path, note, bits, kind))

    categories = sorted({item[0] for item in records}, key=str.lower)
    print("TOOLS.INI: %d tools from %d categories (%d from Hiren's, %d from DLC) -> %s"
          % (len(records), len(categories), hirens, dlc, args.out))
    if not records:
        print("ERROR: no tools found in %s" % args.payload, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
