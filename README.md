# TuftGauge — complete Full-stack app command-line tool example app

Clone it. Run it. Own it. **TuftGauge** is a complete, Apache-2.0-licensed command-line tool in Full-stack app — full source, demo data included. TuftGauge is a stateless, single-file, standard-library-only Python command-line tool that turns a rug's frame size, pile height, and the tufter's own gauge (tufts per inch) into an honest wool yardage estimate. Self-host TuftGauge on your own infrastructure, or open it on [cenius.ai](https://cenius.ai/marketplace/p/tuftgauge?ref=gh&utm_campaign=tuftgauge-webapp) to request changes and get a TuftGauge fresh build.


[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE) ![Stack](https://img.shields.io/badge/Stack-Full--stack%20app-3b82f6) [![Built with cenius.ai](https://img.shields.io/badge/Built%20with-cenius.ai-8b5cf6)](https://cenius.ai)

[![Open in cenius.ai](https://img.shields.io/badge/▶%20Open%20%26%20edit%20in-cenius.ai-8b5cf6?style=for-the-badge)](https://cenius.ai/marketplace/p/tuftgauge?ref=gh&utm_campaign=tuftgauge-webapp)

> **▶ [Open & edit in cenius.ai](https://cenius.ai/marketplace/p/tuftgauge?ref=gh&utm_campaign=tuftgauge-webapp)** — one click to an editable workspace: describe changes in plain English, get an instant preview, one-click deploy and host. Modifications made on the platform come with full rebrand & relicense rights.

_Local clone? See [Quick start](#quick-start) below. cenius.ai is the zero-setup path._

## Demo

![TuftGauge demo — command-line tool built with Full-stack app](.github/media/hero.gif)

📽 **[Watch the walkthrough](https://cenius.ai/marketplace/p/tuftgauge?ref=gh&utm_campaign=tuftgauge-webapp)** — plays on cenius.ai · [MP4 file](.github/media/demo.mp4)

## Screenshots

<img src=".github/media/shot-1.png" width="32%" alt="TuftGauge command-line tool screenshot 1"/> <img src=".github/media/shot-2.png" width="32%" alt="TuftGauge command-line tool screenshot 2"/>

## Architecture

Everything runs out of the box: a Full-stack app codebase (12 files). `./install.sh` gets you from a fresh clone to a running instance with sample data in a single step. Top-level layout: `tests/`. Step-by-step setup guide: [`INSTALL.md`](INSTALL.md).

## Features

- Pile-height yarn estimate (core calculation)
- Per-color wool yardage totals
- Frame-size waste allowance presets
- Dual units with imperial default
- Input validation with actionable errors
- JSON output for piping
- Self-documenting help and worked example

## Quick start

```bash
./install.sh   # installs dependencies + seeds demo data
```

See [`INSTALL.md`](INSTALL.md) for full setup and usage instructions.

## Usage guide

### Overview

Rug tufting wool yarn estimator: pile height, gauge, per-color yardage and frame-size waste presets.

### Quickstart

```bash
tuftgauge --help
## or, if installed from source without symlink:
python -m tuftgauge --help
```

### Commands

_No subcommands were auto-extracted. Run `tuftgauge --help` to see the available commands._

### Worked example

1. Verify the CLI is on your PATH: `which tuftgauge` (or run via `cargo run --`/`python -m`).
2. Show all subcommands: `tuftgauge --help`.

### Reference

#### Entry points

| Kind | Name | Source |
|------|------|--------|
| Console script | `tuftgauge` | `tuftgauge:main` (pyproject.toml) |

### Next steps

- Read [INSTALL.md](./INSTALL.md) if anything in the Quickstart didn't work.
- Inspect `.env.example` for the full list of environment variables this project understands.
- See [README.md](./README.md) for the architecture diagram + feature list.

_Full guide: [`USAGE.md`](USAGE.md)_

## FAQ

### What does it take to self-host TuftGauge?

`git clone` + `./install.sh` gets you a running instance — the install script provisions dependencies and demo data. Full steps live in [`INSTALL.md`](INSTALL.md); nothing external is needed to try it.

### How do I make TuftGauge my own brand?

Rebranding is straightforward under the MIT license — change what you want in the source. Or [open it on cenius.ai](https://cenius.ai/marketplace/p/tuftgauge?ref=gh&utm_campaign=tuftgauge-webapp): the platform handles the changes and grants full rebrand rights on the result.

### Can non-developers customise TuftGauge?

The easiest route: [visit the project on cenius.ai](https://cenius.ai/marketplace/p/tuftgauge?ref=gh&utm_campaign=tuftgauge-webapp), tell the platform what to change, and collect the updated build. No source-editing needed.

### What technologies are in TuftGauge's stack?

TuftGauge runs on Full-stack app. This repo holds the full production source: you can inspect every part of it before deploying. Highlights include dual units with imperial default.

### Can I build a business on TuftGauge?

Confirmed free for commercial use — MIT terms let you incorporate, resell, or ship it in any product. [LICENSE](LICENSE).

## License & rebranding

Released under the [Apache License 2.0](LICENSE) (© 2026 Cenius AI) — free for personal and commercial use. The Cenius name/logo are trademarks (see NOTICE).

**Need a customized version?** [Remix this app on cenius.ai](https://cenius.ai/marketplace/p/tuftgauge?ref=gh&utm_campaign=tuftgauge-webapp) — modifications made on the platform come with **full rebrand & relicense rights** over your derivative.

## Built with cenius.ai

This entire application — code, design, seeded demo data — was generated on **[cenius.ai](https://cenius.ai)** from a plain-English description.

- 🚀 [Build your own app on cenius.ai](https://cenius.ai)
- 🎛️ [Remix TuftGauge on the marketplace](https://cenius.ai/marketplace/p/tuftgauge?ref=gh&utm_campaign=tuftgauge-webapp) — open it in a workspace, prompt for changes, and ship your own version.

More open-source apps: [the Cenius-ai catalog](https://github.com/Cenius-ai) · [showcase index](https://github.com/Cenius-ai/showcase)
