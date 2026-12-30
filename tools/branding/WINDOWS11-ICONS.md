# Windows 11 icons

The shell, control panel and tool icons in this image are Windows 11 artwork taken
from two outside sources. Neither set is part of this repository and neither may be
redistributed with it.

## Where each icon comes from

- **Shell and desktop icons** come from `arnav-kr/windows-11-icons`, a set of
  `imageres_<id>.ico` files extracted from Windows 11 itself. The ids are the ones
  Windows uses for the same things, so This PC is 109, the closed folder 3, the music
  folder 108, the shield 106, a document 15, the recycle bin 54 and 55.
- **Application and applet icons** come from the WindowsIcons fan pack, because the
  extracted set contains only `imageres` icons and has no Notepad, Paint, Calculator,
  Command Prompt, Task Manager, Device Manager, Disk Management, Services, capture
  tool or control panel applet artwork.
- **Nothing is left on Fluent System Icons.** The CompuVerse mark itself, the boot splash
  and the composed lockups are the project's own artwork, not icons.

## The two sources

1. Name: windows-11-icons
   - Author: arnav-kr (GitHub user `arnav-kr`)
   - Source: https://github.com/arnav-kr/windows-11-icons
   - Contents: 334 `imageres_<id>.ico` files, each up to 256x256, plus a copy of the
     Segoe UI Emoji font that the build does not use.
   - Licence: no licence file and no licence field; the README is one line. These are
     Microsoft's Windows 11 icons extracted from a Windows installation, so they are
     used for this personal build only and are never redistributed.
2. Name: WindowsIcons
   - Author: Hayden Reeve (GitHub user `HaydenReeve`)
   - Source: https://github.com/HaydenReeve/WindowsIcons
   - Licence: no licence file and no licence field. The artwork is a fan recreation of
     Microsoft's Windows 11 icons, personal use only, never redistributed.
   - Alternative sources considered: https://github.com/squintdev/windows-11-icons
     (no licence either).

## Licence position

Both sets are Microsoft artwork or a fan recreation of it, with no licence that
permits redistribution. They are therefore treated as personal use only:

- the artwork is not committed to this repository, which stays public;
- the build downloads both sets on the build machine and applies them there;
- any image that carries the artwork is delivered privately, not as a public release.

## How it is applied

`tools/branding/apply-win11-icons.py` reads both sets and rewrites the icon
resources listed in its `MAP` table. A `("arnav", <id>)` value means the icon comes
from the extracted Windows 11 set at that `imageres` id; a plain file name means it
comes from the fan pack. Each target keeps the frame sizes its own
resource already declares, and every frame is written back as a 32-bit icon with
alpha, so resource IDs and every `.rc` reference stay untouched. Every icon a person
sees on a default desktop, Start menu or control panel is covered by one of the two
sets.

The build downloads the pack, extracts it, and runs:

```sh
python tools/branding/apply-win11-icons.py --pack <fan pack> --real <windows 11 set> --apply
```

## Mapping

The mapping is the `MAP` table in `apply-win11-icons.py`: one line per resource, the
repository path on the left and the pack's file name on the right. `--apply` prints
the same list, the source icon it took for each, and the frame sizes it wrote.
