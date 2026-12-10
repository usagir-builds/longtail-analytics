# Superteam Earn submission

**LongTail Lens** · Long Tail Analytics, Data & Media with CoinGecko Data

LongTail Lens helps Solana market researchers check how many sampled pools still meet liquidity and activity thresholds around day 7 and day 30. The dashboard exposes the sample sizes, missing metrics and pool-level evidence behind each DEX share. The study uses CoinGecko’s onchain API for Solana mainnet pool creation times, DEX identity, USD reserve and trailing 24-hour USD volume.

## Try it

- The bundled GeckoTerminal capture returned 1,743 distinct pools from 100 API requests as of `2026-12-09T16:17:08.257148+00:00`. A pool passes with at least $1,000 in reserve and at least $100 in trailing 24h volume. Both thresholds were met by 66.7% (16/24) of measured pools near day 7 (aged 6 to <8 days) and 100.0% (6/6) near day 30 (aged 29 to <31 days). [Dashboard](index.html)
- Both cohorts come from activity-ranked top-pool lists (per-DEX leaderboards ranked by trailing 24h transaction count). The recent-listings feed (`/new_pools`) contributed no cohort members in this capture. The rates describe survival among sampled, already-active pools. They cannot estimate survival across all new launches.
- Replaying the same capture at 3 and 10 pages per endpoint moves the near-day-7 share from 75.0% (6/8) to 66.7% (16/24). The near-day-30 share stays at 100.0% as its measured denominator grows from 2 to 6, while Pump.fun and PumpSwap have no cohort members at either depth.
- Use the [README](../README.md) to replay the bundled snapshot offline.
- See the [demo walkthrough](DEMO_VIDEO.md) for the recorded scenes and how to reproduce them.

## Submission links

- Repository: https://github.com/usagir-builds/longtail-analytics
- Live dashboard: https://usagir-builds.github.io/longtail-analytics/
- Demo video: https://www.loom.com/share/a59ff446396d48558b3c61222f03d1c5 (also hosted at https://usagir-builds.github.io/longtail-analytics/demo.mp4)

Data by [CoinGecko API](https://www.coingecko.com/en/api/).
