# Superteam Earn submission

**LongTail Lens** · Long Tail Analytics, Data & Media with CoinGecko Data

LongTail Lens helps Solana market researchers check how many sampled pools still meet liquidity and activity thresholds around day 7 and day 30. The dashboard exposes the sample sizes, missing metrics and pool-level evidence behind each DEX share. The study uses CoinGecko’s onchain API for Solana mainnet pool creation times, DEX identity, USD reserve and trailing 24-hour USD volume.

## Try it

- The bundled GeckoTerminal capture returned 1,743 distinct pools from 100 API requests as of `2026-12-09T16:17:08Z`. Both thresholds were met by 66.7% (16/24) of measured pools near day 7 and 100.0% (6/6) near day 30. [Dashboard](index.html)
- Use the [README](../README.md) to replay the bundled snapshot offline.
- See the [demo outline](DEMO_VIDEO.md) for a recording guide based on the bundled capture.

## Submission links

- Repository: https://github.com/usagir-builds/longtail-analytics
- Live dashboard: https://usagir-builds.github.io/longtail-analytics/
- Demo video: https://usagir-builds.github.io/longtail-analytics/demo.mp4

Data by [CoinGecko API](https://www.coingecko.com/en/api/).
