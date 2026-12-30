# Firefox

This image ships Firefox instead of the Simple Web Browser.

## Why it is not in the repository

Firefox is redistributed unmodified under the Mozilla Public License 2.0, which allows
shipping the unmodified build. It is still not committed here: the archive is tens of
megabytes and a public source tree is the wrong place for it. The build downloads
Mozilla's own win32 release, unpacks it, and installs it.

## How it is added

`base/applications/firefox/CMakeLists.txt` installs whatever directory `FIREFOX_DIR`
points at into `Program Files\Firefox`, one file at a time, through `add_cd_file`. The
build sets `FIREFOX_DIR` to the unpacked directory that holds `firefox.exe`. With the
variable unset the image builds with no browser, so a plain fork of upstream is
unaffected.

Nothing about the application is changed: no rebranding, no patched files, no renamed
executable. The Start menu and desktop shortcut are the image's own, pointing at the
shipped executable.

## Which version

The version has to be one that starts on this kernel, so it was chosen by trying them.
The result is recorded below once a build carrying it has booted.

| version | starts | notes |
| ------- | ------ | ----- |

## What was removed

- `base/applications/iexplore` is still built (the tree stays a fork of upstream) but
  is no longer installed: its `add_cd_file` line is commented out.
- `image/data/componentfiles.txt` no longer lists `iexplore.exe`.
- `image/data/hivesft.inf` now points `http`, `https`, `IE.HTTP`, `IE.HTTPS`, the
  `firefox.exe` application entry and the `StartMenuInternet` client at
  `%ProgramFiles%\Firefox\firefox.exe`.
- The COM class default icons in `image/data/comreg_code.inf` still name
  `iexplore.exe`; they are internal class icons, not something a person opens, and are
  left as upstream.
