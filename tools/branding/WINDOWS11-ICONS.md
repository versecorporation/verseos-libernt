# Windows 11 style icons

The shell, control panel and tool icons in this image are Windows 11 style artwork
taken from an outside icon pack. The artwork is **not** part of this repository and
must not be redistributed with it.

## The pack

- Name: WindowsIcons
- Author: Hayden Reeve (GitHub user `HaydenReeve`)
- Source: https://github.com/HaydenReeve/WindowsIcons
- Licence: the repository states no licence file and no licence field. The artwork is
  a fan recreation of Microsoft's Windows 11 icons, so it is used for this personal
  build only. It is not redistributed: the pack is downloaded on the build machine and
  applied to the image there, and any ISO that carries it is delivered privately.
- Alternative sources considered: https://github.com/arnav-kr/windows-11-icons and
  https://github.com/squintdev/windows-11-icons; both state no licence either.

## How it is applied

`tools/branding/apply-win11-icons.py` reads the extracted pack and rewrites the icon
resources listed in its `MAP` table. Each target keeps the frame sizes its own
resource already declares, and every frame is written back as a 32-bit icon with
alpha, so resource IDs and every `.rc` reference stay untouched. Icons the pack does
not cover keep the Fluent System Icons (MIT) artwork from
`media/graphics/user-folders` and the earlier branding pass.

The build downloads the pack, extracts it, and runs:

```sh
python tools/branding/apply-win11-icons.py --pack <extracted pack> --apply
```

## Mapping

The mapping is the `MAP` table in `apply-win11-icons.py`: one line per resource, the
repository path on the left and the pack's file name on the right. `--apply` prints
the same list with the frame sizes it wrote for each icon.
