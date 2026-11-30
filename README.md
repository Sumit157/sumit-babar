## name: Sumit Dilip Babar
## email: sumitbabar1234@gmail.com
## video Link : 
## Run: python checker.py

# Aeron weather-network checker

This project checks a weather-station data pack and writes a reviewable `flags.csv`. It reads the pack without changing its source files. The supplied pack's checked results are in the root `flags.csv`; the printable network report is `report.html`.

## Install and run

Use Python 3.10 or later. From the repository root, install the dependencies:

```sh
python -m pip install -r requirements.txt
```

The command on line 4 runs the checker on the pack in the current directory. It writes `flags.csv` in the current working directory. To check another pack, run from the directory where you want the output and give the pack directory as the argument:

```sh
python checker.py /path/to/data-pack
```

You can choose another output path with `--out`, or supply a JSON configuration override with `--config`. For example:

```sh
python checker.py /path/to/data-pack --out /path/to/output/flags.csv
```

## What the checks cover

- Time grid, missing intervals, duplicate records and GPS-confirmed logger clock changes.
- Physical limits and isolated spikes in weather readings.
- Readings stuck at one value, with context to avoid expected stable periods.
- Sunlight compared with the Sun's position.
- Rain-gauge zero runs and bursts, checked against other stations and maintenance notes.
- Sudden pressure or wind changes compared with nearby stations.
- GPS position compared with station metadata, and GPS time compared with logger time.
- GPS message checksums.

The checks use configurable limits; see `config.py` and `docs/STAGE2_STRATEGY.md`.

## Reading `flags.csv`

Each row describes a finding, including its station, affected channel and time range. `exclude` means leave the affected readings out; `correct` means apply the stated adjustment in a working copy, not to the original files; `keep` means retain an unusual reading or finding, with a note where relevant. A finding is not automatically a reason to discard an entire station.

## Tests

Install dependencies as above, then run:

```sh
python -m pytest
```

## Remaining work

The candidate must add their name, email and recorded-video link above; complete the personal answers and by-hand calculation marked in `DECISIONS.md`; and export and add the genuine AI conversation logs described in `ai_logs/README.md`. The three-minute recording has not been made. Final verification is Stage 7.

## Main folders

- `checker.py`, `config.py`, `src/` — command-line checker, settings and checks.
- `tests/` — automated tests.
- `data/`, `gps/`, `stations.csv`, `maintenance_log.md` — supplied data pack; do not publish it.
- `flags.csv`, `report.html`, `DECISIONS.md` — assignment outputs.
- `docs/` — analysis strategy, current state and recording outline.
- `ai_logs/` — instructions and, when added, genuine conversation exports.
