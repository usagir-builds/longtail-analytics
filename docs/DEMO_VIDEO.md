# Demo video and screenshots

Record the walkthrough using the bundled GeckoTerminal dashboard and its offline CLI output. Keep the public recording under three minutes.

## Capture the walkthrough

```sh
python3 run_study.py --out docs/index.html
```

To refresh the snapshot separately, run `python3 run_study.py --snapshot --pages 10 --out docs/index.html`. A 10-page capture takes about four minutes at the default request pacing.

| Time | Show |
| --- | --- |
| 0:00–0:25 | Open LongTail Lens and point out the source, capture time and the question the two age cohorts answer. |
| 0:25–1:05 | Read the two overall cards with their sample sizes. Compare DEX rows and explain any N/A cells. |
| 1:05–1:45 | Expand the pool audit. Show how reserve and trailing volume determine the result, then open the request provenance. |
| 1:45–2:20 | Run the CLI offline. Match the printed counts to the dashboard and explain the ranked-list bias. |

The README screenshots and the captioned walkthrough are recorded from the real bundled dashboard and CLI by `scripts/capture_demo.py` (Playwright + FFmpeg; needs the Playwright Chromium build):

```sh
python3 scripts/capture_demo.py
```

It writes `docs/screenshots/overview.png`, `docs/screenshots/dex-breakdown.png`, `docs/screenshots/pool-audit.png` and `docs/demo.mp4`. Verify that values, timestamps, and attribution are readable in the captures before publishing.
