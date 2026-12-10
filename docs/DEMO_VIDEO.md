# Demo video and screenshots

The captioned walkthrough opens on the dashboard's Sampling depth panel — the same bundled snapshot replayed at two sampling depths — and only then replays the capture in a terminal and walks the rest of the dashboard. Bash runs the repository's `run_study.py` in a real pseudoterminal (PTY). The recorder saves raw output bytes with their timing and plays them back through xterm.js, including the shell prompt and command echo.

The finished recording runs 88 seconds. Scene ranges measured from the final file (±2s):

| Time | Recorded scene |
| --- | --- |
| 0:00–0:17 | Opening: the Sampling depth panel for the same snapshot at 3 pages per endpoint (543 unique pools) vs 10 pages (1,743). Captions state what depth changes: the near-day-30 denominator goes from 2/2 at 3 pages to 6/6 at 10 pages while the share stays 100.0%, and the near-day-7 share moves from 75.0% (6/8) to 66.7% (16/24). Depth changes the denominators and the day-7 headline; it is not new data. |
| 0:17–0:30 | The terminal runs the CLI offline and displays the capture timestamp, pool counts, thresholds, and cohort results. |
| 0:30–0:45 | The headline cards show pass rates, age windows, and thresholds; the view then scrolls so the card footers and the sampling caveat below the cards are visible. The caveat identifies both cohorts as samples from activity-ranked DEX leaderboards. |
| 0:45–0:59 | The DEX breakdown shows the denominators and N/A entries for families with no cohort members. |
| 0:59–1:13 | The expanded near-day-7 pool audit shows pool reserves, trailing 24h volume, and threshold results. |
| 1:13–1:28 | The methodology explains the age windows, thresholds, and limits of sampling from ranked lists. |

## Screenshots

- `docs/screenshots/overview.png` runs from the page top through the headline cards and the By DEX panel to the full Sampling depth panel, so the depth comparison is in the overview composition.
- `docs/screenshots/dex-breakdown.png` is the full By DEX panel.
- `docs/screenshots/pool-audit.png` is the pool audit panel with the near-day-7 details expanded.

## Reproduce the walkthrough

The capture script uses Bash, Playwright with Chromium, FFmpeg, and xterm.js. Set `LONGTAIL_CHROMIUM` to the Chromium executable if needed. Set `LONGTAIL_XTERM_DIR` to the local xterm.js assets or the `@xterm/xterm` package directory to load them offline. Otherwise the recorder loads xterm.js 5.5.0 from jsDelivr.

```sh
python3 run_study.py --out docs/index.html
python3 scripts/capture_demo.py
```

The script writes `docs/demo.mp4` and the overview, DEX breakdown, and full pool-audit section images in `docs/screenshots/`. The pool-audit image includes the CoinGecko attribution at the bottom of the section.
