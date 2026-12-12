# BikeShift | Station flow lab

[Run the live demo](https://yash2505iitkgp.github.io/portfolio-lab/bikeshift.html). This repository contains the editable source, fixtures and tests for this project.

A portfolio project that uses SQL to turn bike-share trips into station-hour counts, then compares three one-hour net-flow baselines on later dates. The self-contained dashboard is at `site/index.html` and works offline. It compares observed and forecast series, shows a ranked forecast review list, and separates development and test performance.

## Reproduce

Requirements: Python 3.10+ (standard library and bundled SQLite). No Python package install or credentials.

```sh
python build.py --fetch
python -m unittest discover -s tests -v
```

The build reads the official Jersey City/Hoboken January 2025 ZIP from its published download location, verifies the SHA-256 before processing, and emits the same HTML for the same bytes. Review the [operator's trip-data page](https://citibikenyc.com/system-data) and [data-sharing terms](https://citibikenyc.com/data-sharing-policy) before downloading. If already downloaded, supply `--archive PATH`. The ZIP is not included or redistributed. The dashboard is unofficial, non-commercial analysis and contains station-hour aggregates as chart source, not original trip records, rider demographics, or brand logos.

An optional UI smoke test uses Node, Playwright, and Chromium installed separately. Set `CHROMIUM_PATH` if Chromium is not at `/usr/bin/chromium`.

```sh
node tests/browser.cjs
```

## What the data says

- 50,611 source trips; 132 endpoints lacked a station ID and were excluded individually. No duplicate ride IDs or invalid-duration records in this archive.
- SQL selects the 12 busiest stations using arrivals + departures from Jan 2–15 only. It then fills a station × hour grid, producing explicit zero counts for hours without recorded trip events.
- January 1 is omitted to reduce the effect of trips started before the archive's month. Endpoint events at or after February 1 are not counted. Timestamps are used as published local clock; this date range has no DST transitions.
- Each predicted hour uses the equivalent previously completed station-hour, 24 or 168 hours earlier, or always zero. This is rolling historical replay, not a single nine-day forecast or a live feed.
- Jan 16–22 development set: 2,016 station-hours. Jan 23–31 final set: 2,592 station-hours. Earlier observations inside each replay are available once they have occurred. Candidate rules do not train or tune on test results.

| Rule | Development MAE | Final MAE | Final MAE where observed net ≠ 0 |
| --- | ---: | ---: | ---: |
| Always zero | 1.675 | 2.108 | 3.203 |
| Same hour, previous day | 1.860 | 2.002 | 2.628 |
| Same hour, previous week | 2.094 | 1.914 | 2.552 |

Zero was strongest on development; previous week won on this particular final window. The rank change is a reason to test on more months, not to declare a winner. 1,706 of the 2,592 final station-hours had nonzero net flow. MAE is in bikes per station-hour. The nonzero slice is a diagnostic based on actual future outcomes and is not a live targeting rule.

Trip net flow is not inventory, dock availability, stockout risk, or rebalancing need. A zero records no net trip movement; it does not establish whether a station was operating. The project does not claim causality, savings, production readiness, or performance on stations/periods outside this slice. No ML model is included in this MVP. Next: multiple months with additional holdout windows and a gradient-boosted comparator, before considering deep learning.
