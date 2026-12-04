#!/usr/bin/env bash
# TuftGauge end-to-end demo: every command is non-interactive and exits 0
# (the one validation case is expected to exit 2 and is checked below).
set -euo pipefail
cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3}"
tg() { "$PYTHON" tuftgauge.py "$@"; }
section() { printf '\n$ python3 tuftgauge.py %s\n' "$*"; }

section --version
tg --version

section "--width 24 --height 36 --pile-height 0.75 --gauge 4"
tg --width 24 --height 36 --pile-height 0.75 --gauge 4

section "--width 60 --height 96 --pile-height 0.9 --gauge 5 -c wool=55 -c oatmeal=30 -c rust=15"
tg --width 60 --height 96 --pile-height 0.9 --gauge 5 \
   -c wool=55 -c oatmeal=30 -c rust=15

section "--units metric --width 60 --height 90 --pile-height 2 --gauge 1.6"
tg --units metric --width 60 --height 90 --pile-height 2 --gauge 1.6

section "--width 24 --height 36 --pile-height 0.75 --gauge 4 --waste 20"
tg --width 24 --height 36 --pile-height 0.75 --gauge 4 --waste 20

section "--width 60 --height 60 --pile-height 1 --gauge 4 --preset small"
tg --width 60 --height 60 --pile-height 1 --gauge 4 --preset small

section --list-presets
tg --list-presets

section "--json --width 24 --height 36 --pile-height 0.75 --gauge 4 -c wool=100"
tg --json --width 24 --height 36 --pile-height 0.75 --gauge 4 -c wool=100

printf '\nvalidation: --gauge 0 must exit 2 (expected failure below)\n'
set +e
tg --width 24 --height 36 --pile-height 0.75 --gauge 0
status=$?
set -e
printf 'exit status %s (expected 2)\n' "$status"
test "$status" -eq 2

printf '\ndemo complete\n'
