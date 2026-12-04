# Installing and running TuftGauge

TuftGauge is one Python file that imports only the standard library. The
shortest path is step 3 alone; steps 1-2 are only needed for the test suite and
the optional `tuftgauge` console script.

## Prerequisites (installed by the machine, never by this project)

- Python 3.9 or newer, available as `python3` (`python` on Windows).
- `pip` for the Python you are using, if you want the test suite or the console
  script. Nothing else: no compiler, no system packages, no database, no
  network access at runtime.

Python package manager for this project: **pip** (`requirements.txt`, pinned).

## 1. Install the dependencies

```bash
bash install.sh
```

`install.sh` runs as an ordinary user, installs nothing system-wide, and exits
when it is done. It upgrades `pip`/`setuptools`/`wheel`, installs
`requirements.txt` (pytest only), installs this project in editable mode so the
`tuftgauge` command lands on your PATH, and then prints the version. It never
starts a long-running process, so it is safe to re-run.

If your machine has no package registry access, the install is still fine for
the tool itself - it just skips the optional pieces and tells you so.

## 2. Run the tests

```bash
python3 -m pytest
```

The suite covers the yarn math, the report, the JSON contract, the validation
matrix, exit codes, stdout/stderr routing and statelessness. It needs no
network and no fixtures on disk.

## 3. Run the tool

```bash
python3 tuftgauge.py --width 24 --height 36 --pile-height 0.75 --gauge 4
```

Expected total: `752.6 yd` (13,824 tufts x 1.75 in, plus the Medium 12% waste
allowance). If you installed the console script in step 1, the same command is
available as `tuftgauge --width 24 ...`.

Other entry points:

```bash
python3 tuftgauge.py --help           # every flag with its default, worked example, assumptions
python3 tuftgauge.py --list-presets   # the four frame-size waste bands
python3 tuftgauge.py --version
bash demo.sh                          # non-interactive tour of every feature
```

## 4. There is no seed step and no service to start

TuftGauge is stateless by design: it stores no projects, writes no files, has no
database and no user accounts, and does not open a port. Every run is computed
from its flags alone, so there is nothing to migrate, seed or keep running.

## Troubleshooting

- `python3: command not found` - on Windows use `python` or `py -3`; on Linux
  the interpreter may be `python3.11`.
- `bash: install.sh: No such file or directory` - run it from the project root,
  or `bash /path/to/tuftgauge/install.sh`; the script changes into its own
  directory itself.
- `error: --gauge must be greater than 0` - the gauge is tufts per inch (or per
  cm with `--units metric`), never tufts per square inch.
- Unexpectedly large yardage - check `--units`: in metric mode bare dimensions
  are centimetres and the gauge is tufts per cm.
