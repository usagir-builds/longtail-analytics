# LongTail Lens

See which sampled Solana DEX pools still have liquidity and recent trading activity around day 7 and day 30. The dashboard gives researchers a DEX breakdown, the denominator behind every share, and a pool-by-pool audit.

## Quick start

Use Python 3.10 or newer. From the checkout root, run:

```sh
python3 run_study.py
```

Open `report.html` in your browser. The default command replays the bundled GeckoTerminal capture in `data/snapshot/manifest.json` entirely offline with the Python standard library. The live dashboard serves the generated `docs/index.html` from the same capture. [Live dashboard](https://usagir-builds.github.io/longtail-analytics/)

<!-- demo captures start -->
![Cohort overview](docs/screenshots/overview.png)

The bundled GeckoTerminal capture returned 1,743 distinct pools from 100 API requests as of `2026-12-09T16:17:08.257148+00:00`. Among sampled, already-active pools, 66.7% (16/24) near day 7 and 100.0% (6/6) near day 30 met both thresholds. A pool passes with at least $1,000 in reserve and at least $100 in trailing 24h volume. The overview image runs from the headline cards through the By DEX panel to the full Sampling depth comparison below it: the same snapshot at 3 pages per endpoint (543 pools) vs 10 pages (1,743), where depth changes the denominators — near day 30 goes from 2/2 to 6/6 and the near-day-7 share moves from 75.0% to 66.7%.

![Survival by DEX family](docs/screenshots/dex-breakdown.png)

Every share prints its denominator, and DEX families with no cohort members show N/A.

![Pool audit](docs/screenshots/pool-audit.png)

The pool audit behind the near-day-7 share, with each pool’s reserve, trailing 24-hour volume and result.

Demo video: [watch on Loom](https://www.loom.com/share/a59ff446396d48558b3c61222f03d1c5) (88 seconds, captioned, opens with the sampling-depth comparison); the file is also in this repo at [docs/demo.mp4](docs/demo.mp4).
<!-- demo captures end -->

## Explore the cohorts

```sh
python3 run_study.py --depth-compare
python3 run_study.py --live --out report.html
python3 run_study.py --snapshot --pages 10 --out docs/index.html
python3 run_study.py --help
```

`--depth-compare` prints the overall and per-DEX cohort results at both sampling depths offline.

`--live` fetches current observations for that run. `--snapshot` saves a fresh capture and renders it. A 10-page capture takes about four minutes at the default request pacing. Use `--pages` to change the maximum pages per endpoint. A connection or required request failure exits with an error and preserves the existing capture. To host the dashboard, configure GitHub Pages to serve the repository’s `/docs` folder.

## How CoinGecko API is used

GeckoTerminal is CoinGecko’s onchain API product, and its keyless public API is the default provider. The tool reads the latest pool list, the network’s top pools, and the top pools for selected Solana DEX variants. API response fields drive pool creation time, venue, USD reserve and trailing 24-hour USD volume. Requests start at least 2.2 seconds apart. Retries honor `Retry-After` or use backoff.

| Endpoint under `/networks/solana` | Role |
| --- | --- |
| `/new_pools` | Recent listings, typically too young for either milestone |
| `/pools` | Network-wide ranked discovery |
| `/dexes/{dex}/pools` | Additional ranked discovery from selected venues |

The snapshot manifest stores the provider, capture interval, per-request UTC timestamps, endpoint URLs, parameters, statuses and the relevant fields from each response. It keeps public pool addresses and the fields needed to replay the study. It drops free-text token names, symbols and other fields outside the study. Known protocol IDs roll up to Raydium, Orca, Pump.fun, PumpSwap and Meteora. Other and unknown DEX rows are labeled in the breakdown when present. A DEX endpoint that returns HTTP 404 appears in the request audit.

Setting `COINGECKO_API_KEY` privately in your shell switches the same study to CoinGecko Pro onchain endpoints for live captures. The CLI sends it as `x-cg-pro-api-key` to CoinGecko Pro and keeps it out of snapshot files. The variable is listed in the empty [.env.example](.env.example).

Data by [CoinGecko API](https://www.coingecko.com/en/api/) via GeckoTerminal or CoinGecko Pro. [Attribution guide](https://brand.coingecko.com/resources/attribution-guide).

## How Solana is used

The study covers Raydium, Orca, Meteora (including DLMM and DAMM variants), Pump.fun, and PumpSwap. Each observation is keyed by the pool’s public Solana mainnet base58 address. The pool audit links back to GeckoTerminal so readers can inspect a pool’s market directly.

## Method and limits

- **Near day 7** includes pools at least 6 and less than 8 days old. **Near day 30** includes pools at least 29 and less than 31 days old. Age is elapsed time since `pool_created_at` at the response’s receipt time. Each address uses its first appearance in the capture. The provider may cache values.
- **Meets both thresholds** means at least **$1,000 USD reserve** and **$100 trailing 24-hour USD volume**. These are operational proxies for liquidity and activity. They cannot establish executable depth, identify wash trading, or detect a pool that went inactive and later recovered.
- **Share** means passes divided by pools with both valid metrics in that cohort. Missing metrics appear alongside each denominator. Pools missing creation time cannot be assigned. A cohort with no measurable pools displays **N/A**.
- The study enumerates recent listings from `/new_pools` and uses the default rankings for `/pools` and `/dexes/{dex}/pools`, which prioritize trailing 24-hour transaction count. Pools with no current activity may be underrepresented in the enumerated sample. The survival shares describe only the enumerated pools in each age cohort with valid metrics. The two cohorts contain different sets of pools observed during the same run, so their shares cannot measure attrition, market-wide survival or the launchpad where a token originated. [GeckoTerminal API reference](https://api.geckoterminal.com/docs/index.html)

### Sampling depth

The snapshot preserves each request’s page parameter and order. Keeping pages 1–3 per endpoint before deduplicating pool addresses exactly replays the shallow sample from the same capture.

| Pages per endpoint | Unique pools | Overall near day 7 (passed/measured) | Overall near day 30 (passed/measured) |
| --- | ---: | ---: | ---: |
| 3 | 543 | 75.0% (6/8) | 100.0% (2/2) |
| 10 | 1,743 | 66.7% (16/24) | 100.0% (6/6) |

Pump.fun and PumpSwap had no members in either age cohort at either depth, so all their shares remain N/A.

## Built during the hackathon

LongTail Lens is a new project built during the Long Tail hackathon window that began 1 December 2026. The build adds a keyless Solana data capture, age-cohort analysis, a CLI and a static pool audit for the Analytics, Data & Media track.

## Verification and submission

Run `python3 -m unittest discover -s tests` for offline checks of data projection, cohort math, request retries, and agreement between the dashboard and CLI. See the [submission summary](docs/SUBMISSION.md) and [demo walkthrough](docs/DEMO_VIDEO.md).

MIT license.
