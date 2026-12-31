#!/usr/bin/env python3
"""
PROJECT:     CompuVerse Recovery CD
LICENSE:     GPL-2.0-or-later
PURPOSE:     Write TOOLS.INI for the disc from the payload that is actually there

The disc carries the Hiren's BootCD PE and DLC Boot trees exactly as they ship.
This walks those trees and writes one record per *tool*, not per file: a tool is a
folder, and the record points at the program a person would actually launch. A folder
that holds only drivers, DLLs or setup helpers produces no record at all, and a console
program is never chosen over a windowed one.

Record format, one per line, fields separated by '|':

    TOOL|Category|Name|RelativePath|Notes|Bitness|Kind|Icon

RelativePath is relative to the disc root and uses backslashes. Kind is "exe" or
"cmd"; Bitness is 32, 64, or 0 when it cannot be read. Icon is the .ico to draw on the
tile, relative to the disc root, and is empty when the tool has no icon of its own: the
launcher then draws the CompuVerse C rather than a guess.

The picks that were not a plain name match are written to TOOLS.UNCERTAIN.txt next to
the manifest, so a person can check them against the disc.
"""

import argparse
import os
import re
import struct
import sys

MAX_NOTE = 110

# Names that are almost never the program itself: installers, uninstallers, updaters,
# crash reporters, registration helpers. A folder holding only these gets no tile.
HELPER_WORDS = ("setup", "install", "unins", "uninstall", "update", "updater", "upgrade",
                "crash", "report", "helper", "regsvr", "register", "elevate", "readme",
                "license", "licence", "remove", "repair")


def pe_info(path):
    """Return (bits, subsystem) from a PE header, (0, 0) when it is not a PE file.

    Subsystem 2 is a windowed program, 3 a console one. The launcher should never open
    a console window when a windowed program exists in the same folder.
    """
    try:
        with open(path, "rb") as handle:
            head = handle.read(0x40)
            if len(head) < 0x40 or head[:2] != b"MZ":
                return 0, 0
            offset = struct.unpack_from("<I", head, 0x3C)[0]
            handle.seek(offset)
            signature = handle.read(0x60)
            if len(signature) < 0x60 or signature[:4] != b"PE\0\0":
                return 0, 0
            machine = struct.unpack_from("<H", signature, 4)[0]
            optional = 24  # after the 4-byte signature and the 20-byte file header
            magic = struct.unpack_from("<H", signature, optional)[0]
            subsystem_offset = optional + (0x44 if magic == 0x20B else 0x44)
            subsystem = struct.unpack_from("<H", signature, subsystem_offset)[0]
    except (OSError, struct.error):
        return 0, 0
    bits = {0x014C: 32, 0x8664: 64, 0x01C0: 32, 0xAA64: 64}.get(machine, 0)
    return bits, subsystem


def has_icon(path):
    """True when the PE file carries an icon group the shell can extract."""
    try:
        with open(path, "rb") as handle:
            head = handle.read(0x40)
            if len(head) < 0x40 or head[:2] != b"MZ":
                return False
            pe = struct.unpack_from("<I", head, 0x3C)[0]
            handle.seek(pe)
            sig = handle.read(0x18)
            if len(sig) < 0x18 or sig[:4] != b"PE\0\0":
                return False
            sections = struct.unpack_from("<H", sig, 6)[0]
            optional_size = struct.unpack_from("<H", sig, 20)[0]
            optional_start = pe + 24
            handle.seek(optional_start)
            optional = handle.read(optional_size)
            if len(optional) < optional_size:
                return False
            magic = struct.unpack_from("<H", optional, 0)[0]
            directories = 112 if magic == 0x20B else 96
            # The resource directory is the third entry in the data directory table.
            resource_entry = directories + 2 * 8
            if len(optional) < resource_entry + 8:
                return False
            rva, size = struct.unpack_from("<II", optional, resource_entry)
            if not rva or not size:
                return False
            handle.seek(optional_start + optional_size)
            table = handle.read(sections * 40)
            for index in range(sections):
                entry = table[index * 40:(index + 1) * 40]
                if len(entry) < 40:
                    break
                virtual_size, virtual_address, raw_size, raw_pointer = struct.unpack_from("<IIII", entry, 8)
                span = max(virtual_size, raw_size)
                if virtual_address <= rva < virtual_address + span:
                    handle.seek(raw_pointer + (rva - virtual_address))
                    root = handle.read(16)
                    if len(root) < 16:
                        return False
                    named, ids = struct.unpack_from("<HH", root, 12)
                    for position in range(named + ids):
                        handle.seek(raw_pointer + (rva - virtual_address) + 16 + position * 8)
                        entry_bytes = handle.read(8)
                        if len(entry_bytes) < 8:
                            break
                        name_field, _offset = struct.unpack("<II", entry_bytes)
                        if name_field & 0x80000000:
                            continue
                        if name_field == 14:  # RT_GROUP_ICON
                            return True
                    return False
    except (OSError, struct.error):
        return False
    return False


def norm(text):
    """A name reduced to letters and digits, so '7-Zip', '7zip' and '7_ZIP' compare."""
    return "".join(ch for ch in text.lower() if ch.isalnum())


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


def helper_name(stem, folder_name):
    """True when this program is a helper rather than the tool itself.

    The words are matched as whole words, so WinNTSetup is a tool and Setup.exe is not:
    a plain substring test threw the real program out of its own folder and left the tile
    pointing at whatever else was in there.
    """
    wanted = norm(folder_name)
    if norm(stem).startswith(wanted) or norm(stem) == wanted:
        return False
    words = re.split(r"[^a-z0-9]+", re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", stem).lower())
    if any(word in HELPER_WORDS for word in words if word):
        return True
    flat = norm(stem)
    return any(flat.endswith(suffix) and flat != suffix
               for suffix in ("reporter", "updater", "installer", "uninstaller"))


def gui_executables(folder):
    """Every windowed program in the folder, biggest first, helpers skipped."""
    found = []
    for root, dirs, files in os.walk(folder):
        if os.path.basename(root).lower() in ("need", "icon"):
            dirs[:] = []
            continue
        for name in files:
            if not name.lower().endswith(".exe"):
                continue
            if helper_name(os.path.splitext(name)[0], os.path.basename(folder.rstrip("\\/"))):
                continue
            path = os.path.join(root, name)
            bits, subsystem = pe_info(path)
            if subsystem != 2:
                continue
            try:
                size = os.path.getsize(path)
            except OSError:
                size = 0
            found.append((size, path, bits))
    found.sort(reverse=True)
    return found


def pick_executable(folder):
    """The one program a person would launch from this tool folder.

    Returns (path, bits, how) where how is "name", "prefix", "largest" or None.
    Name matches win, then a name that starts with the folder's name, then the largest
    windowed program. A folder with no windowed program gets no tile at all.
    """
    candidates = gui_executables(folder)
    if not candidates:
        return None, 0, None
    wanted = norm(os.path.basename(folder.rstrip("\\/")))
    for size, path, bits in candidates:
        if norm(os.path.splitext(os.path.basename(path))[0]) == wanted:
            return path, bits, "name"
    prefixed = [(len(os.path.basename(path)), -size, path, bits) for size, path, bits in candidates
                if norm(os.path.splitext(os.path.basename(path))[0]).startswith(wanted)]
    if prefixed:
        prefixed.sort()
        _, _, path, bits = prefixed[0]
        return path, bits, "prefix"
    size, path, bits = candidates[0]
    return path, bits, "largest"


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


def scan_hirens(records, uncertain, no_icon, payload, disc_prefix):
    root = payload_dir(payload, "HIRENS")
    if not os.path.isdir(root):
        return 0

    category = "Hiren's BootCD PE"
    count = 0
    programs = os.path.join(root, "Programs")
    if os.path.isdir(programs):
        for entry in sorted(os.listdir(programs), key=str.lower):
            entry_path = os.path.join(programs, entry)
            if os.path.isdir(entry_path):
                # One folder is one tool.
                exe, bits, how = pick_executable(entry_path)
                if not exe:
                    continue
                add(records, category, entry, rel(disc_prefix, os.path.relpath(exe, payload)),
                    read_note(entry_path) or category, bits, "exe")
                if how != "name":
                    uncertain.append((entry, os.path.basename(exe), how))
                if not has_icon(exe):
                    no_icon.append("%s\\%s" % (entry, os.path.basename(exe)))
                count += 1
            elif entry.lower().endswith(".exe"):
                bits, subsystem = pe_info(entry_path)
                if subsystem != 2:
                    continue
                add(records, category, os.path.splitext(entry)[0],
                    rel(disc_prefix, os.path.relpath(entry_path, payload)), category, bits, "exe")
                count += 1

    # The helpers that sit at the top of the Hiren's tree rather than under Programs.
    for entry in sorted(os.listdir(root), key=str.lower):
        entry_path = os.path.join(root, entry)
        if entry.lower() == "programs" or not os.path.isdir(entry_path):
            continue
        exe, bits, how = pick_executable(entry_path)
        if not exe:
            continue
        add(records, category, entry, rel(disc_prefix, os.path.relpath(exe, payload)),
            read_note(entry_path) or category, bits, "exe")
        if how != "name":
            uncertain.append((entry, os.path.basename(exe), how))
        count += 1

    return count


def scan_dlc(records, uncertain, no_icon, payload, disc_prefix):
    root = payload_dir(payload, "DLC")
    if not os.path.isdir(root):
        return 0

    category = "DLC Boot"
    count = 0
    launchers = os.path.join(root, "Programs", "Windows")
    if os.path.isdir(launchers):
        for entry in sorted(os.listdir(launchers), key=str.lower):
            if not entry.lower().endswith(".cmd"):
                continue
            entry_path = os.path.join(launchers, entry)
            name = os.path.splitext(entry)[0]
            add(records, category, name, rel(disc_prefix, os.path.relpath(entry_path, payload)),
                read_note(launchers), 0, "cmd")
            count += 1

    tools = os.path.join(root, "Tools")
    if os.path.isdir(tools):
        for entry in sorted(os.listdir(tools), key=str.lower):
            entry_path = os.path.join(tools, entry)
            if os.path.isdir(entry_path):
                exe, bits, how = pick_executable(entry_path)
                if not exe:
                    continue
                add(records, category, entry, rel(disc_prefix, os.path.relpath(exe, payload)),
                    read_note(entry_path) or category, bits, "exe")
                if how != "name":
                    uncertain.append((entry, os.path.basename(exe), how))
                count += 1
            elif entry.lower().endswith((".exe", ".cmd")):
                if entry.lower().endswith(".exe"):
                    bits, subsystem = pe_info(entry_path)
                    if subsystem != 2:
                        continue
                    kind = "exe"
                else:
                    bits, kind = 0, "cmd"
                add(records, category, os.path.splitext(entry)[0],
                    rel(disc_prefix, os.path.relpath(entry_path, payload)), category, bits, kind)
                count += 1

    return count


def main():
    parser = argparse.ArgumentParser(description="Write TOOLS.INI for the CompuVerse Recovery CD")
    parser.add_argument("--payload", required=True, help="directory holding the HIRENS and DLC trees")
    parser.add_argument("--out", required=True, help="TOOLS.INI to write")
    parser.add_argument("--disc-prefix", default="TOOLS", help="folder on the disc that holds the payload")
    parser.add_argument("--icons", default="", help="folder of .ico files written for the tools that need one")
    args = parser.parse_args()

    records = []
    uncertain = []
    no_icon = []
    hirens = scan_hirens(records, uncertain, no_icon, args.payload, args.disc_prefix)
    dlc = scan_dlc(records, uncertain, no_icon, args.payload, args.disc_prefix)
    records.sort(key=lambda item: (item[0].lower(), item[1].lower()))

    # Icons extracted for the launcher scripts, one file named for its tool.
    icons = {}
    if args.icons and os.path.isdir(args.icons):
        for entry in sorted(os.listdir(args.icons)):
            if entry.lower().endswith(".ico"):
                icons[os.path.splitext(entry)[0].lower()] = entry

    with open(args.out, "w", encoding="utf-8", newline="\r\n") as handle:
        handle.write("# CompuVerse Recovery CD tools manifest\n")
        handle.write("# Generated at build time from the payload on the disc. Do not edit by hand.\n")
        handle.write("# TOOL|Category|Name|RelativePath|Notes|Bitness|Kind|Icon\n")
        handle.write("VERSION|1\n")
        for category, name, path, note, bits, kind in records:
            icon = icons.get(name.lower(), "")
            icon_path = rel(args.disc_prefix, "ICONS/" + icon) if icon else ""
            handle.write("TOOL|%s|%s|%s|%s|%d|%s|%s\n"
                         % (category, name, path, note, bits, kind, icon_path))

    report = os.path.join(os.path.dirname(os.path.abspath(args.out)), "TOOLS.UNCERTAIN.txt")
    with open(report, "w", encoding="utf-8", newline="\r\n") as handle:
        handle.write("# %d tiles, %d of them with no icon in the file (the launcher draws the C)\n"
                     % (len(records), len(no_icon)))
        handle.write("# Tool folders where the program was not an exact name match.\n")
        handle.write("# folder|chosen exe|how it was chosen\n")
        for folder, exe, how in sorted(uncertain, key=lambda item: item[0].lower()):
            handle.write("%s|%s|%s\r\n" % (folder, exe, how))

    categories = sorted({item[0] for item in records}, key=str.lower)
    print("TOOLS.INI: %d tools from %d categories (%d from Hiren's, %d from DLC) -> %s"
          % (len(records), len(categories), hirens, dlc, args.out))
    with_icon = sum(1 for r in records if r[1].lower() in icons)
    print("TOOLS.UNCERTAIN.txt: %d folders chosen without an exact name match, %d tiles with no icon"
          % (len(uncertain), len(no_icon)))
    print("tile icons: %d of %d records carry an .ico of their own" % (with_icon, len(records)))
    if not records:
        print("ERROR: no tools found in %s" % args.payload, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
