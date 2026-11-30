## Sumit Dilip Babar
## Email: sumitbabar1234@gmail.com
## Video: https://drive.google.com/file/d/12nYy0vlSRjOZRg63KGSIJuuOTtFlMbxE/view?usp=sharing
## Run: `python checker.py .`

# Aeron weather-network checker

This project checks the supplied weather-station data pack and writes a reviewable `flags.csv`. Run the command above from the repository root; `.` means the pack in that directory. The checker reads `stations.csv`, each listed station's weather CSV in `data/`, and matching GPS files in `gps/`. It does not search recursively or read its generated `flags.csv` as input.

Install dependencies from the repository root:

```sh
python -m pip install -r requirements.txt
```

Run the checker from the repository root:

```sh
python checker.py .
```

Here, `.` is the supplied data pack in the repository root.

The checker writes `flags.csv` to the current working directory. Each row records a station, channel, time range, issue, action and evidence note. The supplied-pack output contains 49 findings: 37 `exclude`, 2 `correct` and 10 `keep`.

The checks cover time gaps, clock changes confirmed by GPS, duplicate rows, physical limits, spikes and stuck readings, sunlight relative to solar position, rain-gauge patterns, pressure and wind changes across stations, GPS positions and message checksums.

- `exclude`: leave out the affected readings.
- `correct`: apply the stated adjustment to a working copy; preserve original data.
- `keep`: retain the unusual but supported reading, with its evidence note.

Run the automated tests with:

```sh
python -m pytest
```

`DECISIONS.md` records the visit recommendation, uncertainty, AI correction, scaling approach and S04 solar-noon working. `report.html` is the printable network report. `ai_logs/session-ebba0fee-fccf-495c-9a77-d52483eb2d8b.md` is the available OpenCode conversation export; no ChatGPT export is included. The video link above remains a placeholder until recording and upload.

The original data pack is in the repository root (`data/`, `gps/`, `stations.csv`, `maintenance_log.md`) and must not be published. Main project files: `checker.py`, `config.py`, `src/`, `tests/`, `flags.csv`, `report.html`, `DECISIONS.md`, and `ai_logs/`.
