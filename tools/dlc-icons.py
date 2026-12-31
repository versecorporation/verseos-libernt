#!/usr/bin/env python3
"""
PROJECT:     CompuVerse Recovery CD
LICENSE:     GPL-2.0-or-later
PURPOSE:     Give each DLC tool the icon of the program it actually launches

Most of DLC's tiles are .cmd launchers, and a .cmd has no icon of its own, so every one
of them used to draw the same CompuVerse C. The program behind each launcher lives in
DLC's own archives (files\\<name>.7z); this opens the archive, finds the program the
script really starts, and writes that program's icon out as a small .ico the disc can
carry.

The rules, in order, per launcher:

  1. The icon of the program the script starts, read from the archive it unpacks.
  2. An .ico DLC ships in its own Icon tree, if one is named for the program.
  3. An .ico DLC ships named for the tool itself.
  4. Nothing. The launcher then draws the C, which is better than a guessed icon.

A .cmd that chains into another .cmd is followed to the end before giving up.

Usage:
    dlc-icons.py --payload <payload dir> --out <icon output dir> [--work <temp dir>]
"""

import argparse
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile

MAX_ICON_EDGE = 128         # sizes above this are dropped: the launcher draws at 80 px
MAX_CHAIN = 4               # .cmd that chains into .cmd, followed this far

START_RE = re.compile(r'^\s*start\b(.*)$', re.IGNORECASE)
EXE_RE = re.compile(r'([A-Za-z0-9_.\-+ ]+\.exe)', re.IGNORECASE)
SEVENZ_RE = re.compile(r'files\\([^\\/:*?"<>|]+)\.7z', re.IGNORECASE)
PASSWORD_RE = re.compile(r'-p([^\s"\']+)')
CMD_RE = re.compile(r'([A-Za-z0-9_.\-+ ]+\.cmd)', re.IGNORECASE)


# --------------------------------------------------------------------------- PE


def _u16(buf, off):
    return struct.unpack_from('<H', buf, off)[0]


def _u32(buf, off):
    return struct.unpack_from('<I', buf, off)[0]


def pe_sections(handle):
    """(sections, resource_rva) for a PE file, or (None, 0)."""
    head = handle.read(0x40)
    if len(head) < 0x40 or head[:2] != b'MZ':
        return None, 0
    pe = _u32(head, 0x3C)
    handle.seek(pe)
    sig = handle.read(24)
    if len(sig) < 24 or sig[:4] != b'PE\0\0':
        return None, 0
    count = _u16(sig, 6)
    optional_size = _u16(sig, 20)
    optional_start = pe + 24
    handle.seek(optional_start)
    optional = handle.read(optional_size)
    if len(optional) < optional_size:
        return None, 0
    magic = _u16(optional, 0)
    directories = 112 if magic == 0x20B else 96
    entry = directories + 2 * 8          # resource directory is the third entry
    resource_rva = 0
    if len(optional) >= entry + 8:
        resource_rva = _u32(optional, entry)
    handle.seek(optional_start + optional_size)
    table = handle.read(count * 40)
    sections = []
    for index in range(count):
        raw = table[index * 40:(index + 1) * 40]
        if len(raw) < 40:
            break
        virtual_size = _u32(raw, 8)
        virtual_address = _u32(raw, 12)
        raw_size = _u32(raw, 16)
        raw_pointer = _u32(raw, 20)
        sections.append((virtual_address, max(virtual_size, raw_size), raw_pointer))
    return sections, resource_rva


def rva_to_offset(sections, rva):
    for virtual_address, span, raw_pointer in sections:
        if virtual_address <= rva < virtual_address + span:
            return raw_pointer + (rva - virtual_address)
    return None


def resource_entries(handle, sections, base_offset, directory_offset):
    """(name_or_id, is_directory, offset) for one resource directory."""
    handle.seek(base_offset + directory_offset)
    head = handle.read(16)
    if len(head) < 16:
        return []
    named, ids = struct.unpack_from('<HH', head, 12)
    out = []
    for index in range(named + ids):
        handle.seek(base_offset + directory_offset + 16 + index * 8)
        raw = handle.read(8)
        if len(raw) < 8:
            break
        name, offset = struct.unpack('<II', raw)
        out.append((name, bool(offset & 0x80000000), offset & 0x7FFFFFFF))
    return out


def exe_icon_groups(path):
    """Every RT_GROUP_ICON in the file, as (entries, images) with raw image bytes."""
    groups = []
    try:
        with open(path, 'rb') as handle:
            sections, resource_rva = pe_sections(handle)
            if not sections or not resource_rva:
                return groups
            base = rva_to_offset(sections, resource_rva)
            if base is None:
                return groups

            icons = {}      # id -> (bytes, )
            for name, _is_dir, offset in resource_entries(handle, sections, base, 0):
                if name != 3:                    # RT_ICON; every type entry is a directory
                    continue
                for icon_id, _icon_is_dir, icon_offset in resource_entries(handle, sections, base, offset):
                    for _lang, lang_is_dir, lang_offset in resource_entries(handle, sections, base, icon_offset):
                        if lang_is_dir:
                            continue
                        handle.seek(base + lang_offset)
                        data = handle.read(16)
                        if len(data) < 16:
                            continue
                        data_rva, size = struct.unpack_from('<II', data, 0)
                        image_offset = rva_to_offset(sections, data_rva)
                        if image_offset is None or size == 0 or size > (4 << 20):
                            continue
                        handle.seek(image_offset)
                        icons[icon_id] = handle.read(size)
                        break

            for name, _is_dir, offset in resource_entries(handle, sections, base, 0):
                if name != 14:                   # RT_GROUP_ICON
                    continue
                for group_id, _group_is_dir, group_offset in resource_entries(handle, sections, base, offset):
                    for _lang, lang_is_dir, lang_offset in resource_entries(handle, sections, base, group_offset):
                        if lang_is_dir:
                            continue
                        handle.seek(base + lang_offset)
                        data = handle.read(16)
                        if len(data) < 16:
                            continue
                        data_rva, size = struct.unpack_from('<II', data, 0)
                        group_offset_file = rva_to_offset(sections, data_rva)
                        if group_offset_file is None or size < 6:
                            continue
                        handle.seek(group_offset_file)
                        group = handle.read(size)
                        count = struct.unpack_from('<H', group, 4)[0]
                        entries = []
                        for index in range(count):
                            at = 6 + index * 14
                            if at + 14 > len(group):
                                break
                            width = group[at]
                            height = group[at + 1]
                            planes, bits = struct.unpack_from('<HH', group, at + 4)
                            image_size = struct.unpack_from('<I', group, at + 8)[0]
                            icon_id = struct.unpack_from('<H', group, at + 12)[0]
                            image = icons.get(icon_id)
                            if image is None:
                                continue
                            entries.append((width, height, planes, bits, image))
                        if entries:
                            groups.append(entries)
                        break
    except (OSError, struct.error):
        return groups
    return groups


def write_ico(groups, out_path):
    """Write the first icon group, keeping its small sizes, as a real .ico file."""
    if not groups:
        return 0
    entries = [e for e in groups[0] if (e[0] or 256) <= MAX_ICON_EDGE] or groups[0]
    header = struct.pack('<HHH', 0, 1, len(entries))
    offset = 6 + 16 * len(entries)
    directory = b''
    body = b''
    for width, height, planes, bits, image in entries:
        directory += struct.pack('<BBBBHHII', width, height, 0, 0, planes or 1, bits or 32,
                                 len(image), offset)
        body += image
        offset += len(image)
    with open(out_path, 'wb') as handle:
        handle.write(header + directory + body)
    return len(entries)


# ------------------------------------------------------------------- launchers


def read_text(path):
    with open(path, 'rb') as handle:
        raw = handle.read(65536)
    for encoding in ('cp1252', 'latin-1'):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return ''


def launch_targets(text, base=None, depth=0, seen=None):
    """Program names the script starts, most likely first, then its archive name.

    A "start" line is what actually launches something, so it wins. An archive name
    comes next: DLC names the archive after the program it holds. Anything else the
    script merely tests for with "if exist" is ignored, because those are guards, not
    launches.
    """
    seen = seen or set()
    started = []
    others = []
    archives = []
    chained = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith((':', 'rem ', '::')):
            continue
        low = stripped.lower()
        if 'msgbox' in low:
            continue
        for match in SEVENZ_RE.finditer(line):
            archives.append(match.group(1))
        if low.startswith('call ') or (low.startswith('start ') and '.cmd' in low):
            for cmd in CMD_RE.finditer(line):
                chained.append(cmd.group(1).strip())
        match = START_RE.match(line)
        if match:
            for exe in EXE_RE.finditer(match.group(1)):
                started.append(exe.group(1).strip())
            continue
        if low.startswith('if '):
            continue
        for exe in EXE_RE.finditer(line):
            name = exe.group(1).strip()
            if name.lower() != '7z.exe':
                others.append(name)

    ordered = []
    for name in started + archives + others:
        name = name.strip()
        if name and name.lower() not in seen:
            seen.add(name.lower())
            ordered.append(name)

    if depth < MAX_CHAIN:
        for name in chained:
            if name.lower() in seen:
                continue
            seen.add(name.lower())
            sibling = os.path.join(base or '.', name)
            if os.path.isfile(sibling):
                ordered += launch_targets(read_text(sibling), base, depth + 1, seen)
    return ordered


def find_ico_tree(payload):
    """Map lower-case stem -> path for every .ico the payload ships."""
    found = {}
    for root, dirs, files in os.walk(payload):
        for name in files:
            if name.lower().endswith('.ico'):
                stem = os.path.splitext(name)[0].lower()
                found.setdefault(stem, os.path.join(root, name))
    return found


def extract_from_archive(archive, targets, work, password=None):
    """Pull the target program out of the archive and return its path."""
    wanted = []
    for name in targets:
        stem = os.path.splitext(os.path.basename(name))[0].lower()
        if stem and stem not in wanted:
            wanted.append(stem)
    if not wanted:
        return None
    out = tempfile.mkdtemp(dir=work)
    key = ['-p' + password] if password else []
    listing = subprocess.run(['7z', 'l', '-ba', '-slt'] + key + [archive],
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, errors='ignore')
    paths = []
    current = None
    for line in (listing.stdout or '').splitlines():
        if line.startswith('Path = '):
            current = line[7:].strip()
        elif line.startswith('Size = ') and current:
            paths.append(current)
    chosen = None
    for stem in wanted:
        for path in paths:
            base = os.path.splitext(os.path.basename(path))[0].lower()
            if base == stem and path.lower().endswith('.exe'):
                chosen = path
                break
        if chosen:
            break
    if not chosen:
        return None
    subprocess.run(['7z', 'e', '-y', '-o' + out] + key + [archive, chosen],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    candidate = os.path.join(out, os.path.basename(chosen))
    return candidate if os.path.isfile(candidate) else None


def main():
    parser = argparse.ArgumentParser(description='Give DLC launchers their program icons')
    parser.add_argument('--payload', required=True)
    parser.add_argument('--out', required=True)
    parser.add_argument('--work', default=None)
    args = parser.parse_args()

    payload = args.payload
    out_dir = args.out
    os.makedirs(out_dir, exist_ok=True)
    work = args.work or tempfile.mkdtemp(prefix='dlc-icons-')

    dlc = os.path.join(payload, 'DLC')
    if not os.path.isdir(dlc):
        for entry in os.listdir(payload):
            if entry.lower() == 'dlc':
                dlc = os.path.join(payload, entry)
                break
    launchers = os.path.join(dlc, 'Programs', 'Windows')
    files_dir = os.path.join(launchers, 'Files')
    icos = find_ico_tree(dlc)

    stats = {'from_program': 0, 'from_ico': 0, 'none': 0}
    report = []
    if os.path.isdir(launchers):
        for entry in sorted(os.listdir(launchers), key=str.lower):
            if not entry.lower().endswith('.cmd'):
                continue
            tool = os.path.splitext(entry)[0]
            path = os.path.join(launchers, entry)
            text = read_text(path)
            targets = launch_targets(text, launchers)
            match = PASSWORD_RE.search(text)
            password = match.group(1) if match else None
            icon_written = 0
            source = ''

            for target in targets:
                archive = os.path.join(files_dir, target + '.7z')
                if os.path.isfile(archive):
                    exe = extract_from_archive(archive, [target], work, password)
                    if exe:
                        icon_written = write_ico(exe_icon_groups(exe), os.path.join(out_dir, tool + '.ico'))
                        if icon_written:
                            source = 'program:%s' % os.path.basename(exe)
                            break
                if icon_written:
                    break

            if not icon_written:
                for target in targets:
                    stem = os.path.splitext(target)[0].lower()
                    if stem in icos:
                        shutil.copyfile(icos[stem], os.path.join(out_dir, tool + '.ico'))
                        icon_written, source = 1, 'ico:%s' % os.path.basename(icos[stem])
                        break

            if not icon_written and tool.lower() in icos:
                shutil.copyfile(icos[tool.lower()], os.path.join(out_dir, tool + '.ico'))
                icon_written, source = 1, 'ico:%s' % os.path.basename(icos[tool.lower()])

            if icon_written:
                stats['from_program' if source.startswith('program') else 'from_ico'] += 1
            else:
                stats['none'] += 1
            report.append('%s|%s|%s' % (tool, source or '-', ','.join(targets[:3]) or '-'))

    with open(os.path.join(out_dir, 'DLC-ICONS.txt'), 'w', encoding='utf-8', newline='\r\n') as handle:
        handle.write('# tool|icon source|what the script starts\n')
        for line in report:
            handle.write(line + '\r\n')

    print('DLC icons: %d from the program itself, %d from a shipped .ico, %d left without one'
          % (stats['from_program'], stats['from_ico'], stats['none']))
    shutil.rmtree(work, ignore_errors=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
