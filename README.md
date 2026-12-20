# PythonASCIIChristmasTreeTerminal

**Web version:** https://christmastree.three.sudarshantechlabs.com

![License: MIT](https://img.shields.io/badge/license-MIT-green) ![Python 3](https://img.shields.io/badge/python-3-blue) ![Terminal](https://img.shields.io/badge/platform-terminal-black)

> A turning 3D Christmas tree drawn in coloured ASCII letters in your terminal, growing from the ground up and dressing itself with tinsel, baubles, lights, a star and presents.

PythonASCIIChristmasTreeTerminal is a single Python script with no dependencies. A point-cloud tree grows whorl by whorl, then gets its tinsel, star, baubles, lights and presents while snow falls, and a MERRY CHRISTMAS message types itself out underneath. It draws in 24-bit colour with plain text characters. It is for anyone who wants a festive terminal.

## Screenshots

![PythonASCIIChristmasTreeTerminal screenshot 1](screenshots/screenshot-1.jpg)
![PythonASCIIChristmasTreeTerminal screenshot 2](screenshots/screenshot-2.jpg)
![PythonASCIIChristmasTreeTerminal screenshot 3](screenshots/screenshot-3.jpg)
![PythonASCIIChristmasTreeTerminal screenshot 4](screenshots/screenshot-4.jpg)
![PythonASCIIChristmasTreeTerminal screenshot 5](screenshots/screenshot-5.jpg)

## Overview

The tree is a cloud of 3D points: needles, tinsel, lights and snow. Each frame turns the cloud, projects it onto the terminal grid, keeps the nearest point in each character cell and prints that cell's letter in its colour. The baubles are shaded by a key light, and snow sticks to the tree and builds a drift on the ground. The show loops every 45 seconds. Everything uses the Python standard library.

## Features

- A tree that grows from the bottom up in about six seconds, then gets tinsel, a star, baubles, 170 blinking lights and presents, one after another.
- A typed message under the scene, MERRY CHRISTMAS and the current year by default.
- Snow that falls, sticks to the tree and piles up on the ground.
- Four scenes: **tree**, **snowman**, **ornament** (a striped bauble swinging on its thread) and **countdown** (days, hours, minutes and seconds to 25 December in a block font).
- Three themes (**classic**, **frost**, **candy**) and three light modes (**spiral**, **tips**, **off**).
- Hi-res and low-res modes. The scene scales to fit the terminal.
- **Music**: the Jingle Bells chorus (public domain), written once to a WAV file in the temp folder and played with `afplay` on macOS.
- Mouse drag or arrow keys rotate and tilt the view; it turns slowly on its own.
- A one-frame snapshot mode (`--at`) that prints plain text and exits.

## Usage

```sh
git clone https://github.com/SUDARSHANCHAUDHARI/PythonASCIIChristmasTreeTerminal.git
cd PythonASCIIChristmasTreeTerminal
```

From this folder:

```sh
python3 xmas_tree.py
python3 xmas_tree.py --scene countdown --theme frost
python3 xmas_tree.py --at 20          # print one plain-text frame at 20 seconds and exit
```

Tip: shrink the terminal font (`Cmd -`) for the full hi-res look. The live view needs a terminal of at least 60 × 30 characters.

## Keys

- `Space` pause
- `R` restart
- `1`-`4` scene (tree, snowman, ornament, countdown)
- `L` lights (spiral, tips, off)
- `T` theme
- `H` hi-res or low-res
- `M` music (macOS; the status line shows `music n/a` elsewhere)
- Mouse drag or arrow keys: rotate and tilt
- `Q` or `Esc` quit

## Options

- `--scene {tree,snowman,ornament,countdown}`: start scene (default `tree`)
- `--theme {classic,frost,candy}`: start theme (default `classic`)
- `--msg TEXT`: message instead of MERRY CHRISTMAS and the year
- `--lowres`: start in low-res mode
- `--at T`: print one plain-text frame at T seconds and exit

## Requirements

- Python 3, standard library only
- A terminal with 24-bit (truecolor) colour, for example iTerm2, macOS Terminal, kitty or Windows Terminal
- Keyboard and mouse controls need a POSIX terminal (macOS or Linux); elsewhere the scene plays without them
- Music needs `afplay`, which ships with macOS

## Tech Stack

- **Language**: Python 3, standard library only — no `pip install`, no `requirements.txt`
- **Rendering**: 24-bit ANSI escape codes, one character per terminal cell, with a depth buffer that keeps the nearest point per cell
- **Input**: `termios` and `tty` for cbreak-mode keys and mouse tracking, both optional — without them the scene plays without controls
- **Audio**: `afplay` (macOS), fed a WAV written once per run to the temp folder
- **Build**: none

## License

MIT © 2026 Sudarshan Kishor Chaudhari (SudarshanTechLabs) — see [LICENSE](LICENSE). The Jingle Bells tune is in the public domain.

---

## About

I'm Sudarshan Kishor Chaudhari, a Senior Quality Engineer, Test Automation specialist, and AI systems builder based in Bangkok, Thailand.

I have 13+ years of experience in software quality engineering, working across SaaS, fintech, gaming, web, mobile, cloud, and digital signage platforms. My background combines hands-on test automation with QA leadership, test strategy, CI/CD, release quality, production investigation, and cross-platform validation.

Alongside my professional QA career, I run [SudarshanTechLabs](https://sudarshantechlabs.com/), my independent engineering and product lab where I design, build, test, and ship software across Android, web, AI, cybersecurity, developer tooling, and cross-platform applications.

### What I work on

- ⚙️ **Quality Engineering & Test Automation** — Playwright, Selenium, Cypress, Appium, API testing, automation frameworks, end-to-end testing, CI/CD, release gates, GitHub Actions, risk-based testing, and production validation
- 🤖 **AI Systems & Automation** — AI agents, multi-agent orchestration, MCP servers, AI-assisted QA, prompt tooling, developer workflows, automation systems, and Claude Code plugins
- 📱 **Mobile & Cross-Platform Applications** — Android applications built with Kotlin and Jetpack Compose, Google Play releases, automated build and publishing pipelines, and cross-platform development spanning iOS, web, Windows, and macOS
- 🌐 **Web Applications & Platforms** — Full-stack applications using Next.js, TypeScript, Firebase, Cloudflare, REST APIs, and modern web infrastructure
- 🛠️ **Developer Tooling & CLI Engineering** — Rust, Python, TypeScript, CLI utilities, multi-repository tooling, build automation, release tooling, and engineering productivity systems
- 🛡️ **Cybersecurity & Observability** — Threat detection, log analysis, security auditing, vulnerability assessment, monitoring, and security-focused developer tools
- 📺 **Digital Signage & Device Platforms** — Content validation, playback testing, device compatibility, production investigation, monitoring, and QA across diverse hardware and operating-system environments

My work sits at the intersection of quality engineering, automation, AI, and software development. I approach products with a QA mindset from the beginning: understanding failure modes, designing for testability, automating repetitive work, and building release confidence into the engineering process.

Through SudarshanTechLabs, I also build products and tools from idea to production, covering architecture, development, testing, CI/CD, release automation, monitoring, and ongoing maintenance.

🌐 [sudarshantechlabs.com](https://sudarshantechlabs.com/) · 💼 [LinkedIn](https://linkedin.com/in/sudarshan-chaudhari) · 🐙 [GitHub](https://github.com/SUDARSHANCHAUDHARI) · ✉️ [sunny.sudarshan@gmail.com](mailto:sunny.sudarshan@gmail.com)
