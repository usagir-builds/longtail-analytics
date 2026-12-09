# Demo video and screenshots

The captioned walkthrough starts with an offline replay of the bundled GeckoTerminal capture, then opens the dashboard generated from that capture. Bash runs the repository's `run_study.py` in a real pseudoterminal (PTY). The recorder saves raw output bytes with their timing and plays them back through xterm.js, including the shell prompt and command echo.

The finished recording runs 70 seconds. Scene ranges measured from the final file (±2s):

| Time | Recorded scene |
| --- | --- |
| 0:00–0:13 | The terminal runs the CLI offline and displays the capture timestamp, pool counts, thresholds, and cohort results. |
| 0:13–0:27 | The headline cards show pass rates, age windows, and thresholds; the view then scrolls so the card footers and the sampling caveat below the cards are visible. The caveat identifies both cohorts as samples from activity-ranked DEX leaderboards. |
| 0:27–0:41 | The DEX breakdown shows the denominators and N/A entries for families with no cohort members. |
| 0:41–0:53 | The expanded near-day-7 pool audit shows pool reserves, trailing 24h volume, and threshold results. |
| 0:53–1:10 | The methodology explains the age windows, thresholds, and limits of sampling from ranked lists. |

## Reproduce the walkthrough

The capture script uses Bash, Playwright with Chromium, FFmpeg, and xterm.js. Set `LONGTAIL_CHROMIUM` to the Chromium executable if needed. Set `LONGTAIL_XTERM_DIR` to the local xterm.js assets or the `@xterm/xterm` package directory to load them offline. Otherwise the recorder loads xterm.js 5.5.0 from jsDelivr.

```sh
python3 run_study.py --out docs/index.html
python3 scripts/capture_demo.py
```

The script writes `docs/demo.mp4` and the overview, DEX breakdown, and full pool-audit section images in `docs/screenshots/`. The pool-audit image includes the CoinGecko attribution at the bottom of the section.
