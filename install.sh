#!/usr/bin/env bash
# TuftGauge setup: install the test runner and (optionally) the `tuftgauge`
# console script, verify the tool imports, then exit. It runs as an ordinary
# user, installs nothing system-wide, and never starts anything long-running.
# The tool itself imports only the Python standard library, so a failed
# package install never stops you from running `python3 tuftgauge.py`.
set -euo pipefail
cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3}"

echo "==> Python: $("$PYTHON" -c 'import sys; print(sys.version.split()[0])')"

echo "==> Upgrading pip, setuptools and wheel"
if ! "$PYTHON" -m pip install --upgrade pip setuptools wheel; then
  echo "note: could not upgrade the pip tooling (no registry access?); continuing." >&2
fi

echo "==> Installing the test runner (requirements.txt)"
if ! "$PYTHON" -m pip install --upgrade -r requirements.txt; then
  echo "note: could not install from requirements.txt (no registry access?)." >&2
fi
if ! "$PYTHON" -c "import pytest" 2>/dev/null; then
  echo "error: pytest is not importable and could not be installed." >&2
  exit 1
fi

echo "==> Installing the tuftgauge console script (editable, optional)"
if ! "$PYTHON" -m pip install --no-build-isolation -e . ; then
  echo "note: editable install into site-packages failed; retrying with --user." >&2
  if ! "$PYTHON" -m pip install --no-build-isolation --user -e . ; then
    echo "note: no 'tuftgauge' command on PATH; 'python3 tuftgauge.py ...' needs no install." >&2
  fi
fi

echo "==> Checking the tool"
"$PYTHON" -c "import tuftgauge; print('tuftgauge', tuftgauge.VERSION, 'imports OK')"
"$PYTHON" tuftgauge.py --version

echo
echo "Setup complete. Nothing is left running."
echo "Run:   python3 tuftgauge.py --help"
echo "Demo:  bash demo.sh"
echo "Tests: python3 -m pytest"
