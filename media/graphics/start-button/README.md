The three PNGs are the Start button artwork: `default` for normal, `hover` for hot,
and `pressed` while clicked or the menu is open. Explorer uses all three, and reuses
`default` for disabled and keyboard-focused, so every state has to carry the same
mark.

They are generated from the CompuVerse C in `image/data/icon.ico` - the same mark the
launcher and the disc icon use. The red arrow that sits under the C in the icon is
left out, because at the size the taskbar draws the button it collapses into a red
smudge, and the C on its own stays readable at 16 and 20 pixels.

All three share one 640x640 canvas and one box, so the mark keeps its position and
scale between states and the button keeps its size and margins.

To regenerate from the repository root (needs Pillow and numpy):

```sh
python3 tools/branding/make-start-button.py
```

Normal ReactOS builds use the checked-in PNGs and do not need Python.
