# PythonASCIIChristmasTreeTerminal Repository Instructions

## Scope

PythonASCIIChristmasTreeTerminal is a single Python 3 script, `xmas_tree.py`, that draws in the terminal with 24-bit ANSI colour. It uses the standard library only and has no build step. Do not add third-party packages, a framework, a backend or analytics unless the project owner explicitly asks.

## Behavior contracts

- Standard library only. `termios` and `tty` are optional: without them (non-POSIX) the scene plays without keyboard or mouse controls.
- The tree outline is `envelope(y)`: 0.46 at the bottom of the foliage (y = 0.14) narrowing to 0.02 at the top (y = 0.90). `grow_time` runs from 0.3 s at the ground to 6.0 s at the top. Then tinsel at 6.5 s, star 7 s, baubles 8 s, lights 9 s, presents 11 s, message 13 s. The show restarts after 45 s.
- Placement is seeded (`random.Random(7)` for the tree, `random.Random(3)` for the sky), so every run starts with the same tree.
- Each cell keeps the nearest point (depth buffer). Light modes stay the last point kinds, so `kind >= LIGHT_SPIRAL` picks the lights.
- `--at T` prints one plain-text frame at T seconds, with no ANSI escapes, and exits with code 0. It sizes to the terminal, or 100 × 48 when there is none.
- The live view needs at least 60 × 30 characters; below that it shows "Make the terminal at least 60x30." instead of drawing.
- On every exit (`Q`, `Esc`, Ctrl+C or an error) the terminal is restored: input mode, mouse tracking off, cursor shown, alternate screen left, and the music player stopped.
- Music uses `afplay` (macOS). The WAV is written once per run to the temp folder as `xmas_tree_jingle_bells.wav` and restarted when it ends. Without `afplay`, the status line shows `music n/a` and `M` does nothing.
- `countdown_groups` counts in local time to the next 25 December 00:00. From midnight on the 25th it counts to the following year.
- Mouse drag (left button) and the arrow keys rotate and tilt; the tilt stays within ±0.5 rad.
- The owner approved the current look. Change it only when asked, one part at a time.

## Verification

Byte-compile the script and print a snapshot before committing:

```sh
python3 -m py_compile xmas_tree.py
python3 xmas_tree.py --at 20                    # exit 0: the dressed tree, the typed message and the status lines
python3 xmas_tree.py --scene countdown --at 5   # exit 0: the countdown digits
```

`py_compile` writes `__pycache__/`, which Git ignores. The live view, colours, keys, mouse and music only show in a real terminal, so run `python3 xmas_tree.py` and ask the owner to confirm. Do not use screenshots or recordings unless the project owner explicitly authorizes that exact action in the current request.

## Repository safety

- Use `SUDARSHANCHAUDHARI <sunny.sudarshan@gmail.com>` for Git operations.
- Stage files explicitly; do not use `git add .`.
- Never commit `.env*`, credentials, private keys, host-local state, or generated caches.
- This repository is **public**: the project owner approved public visibility on 2026-12-04. Everything committed here is world-readable, so never add anything that should not be.
- Do not add GitHub Actions workflows.
