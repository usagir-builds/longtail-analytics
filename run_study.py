#!/usr/bin/env python3
"""Run the LongTail Lens Solana pool study."""
import argparse
from pathlib import Path
import sys
from urllib.error import HTTPError, URLError

from src import cohorts, data_source, report

ROOT = Path(__file__).resolve().parent
SNAPSHOT = ROOT / "data" / "snapshot"


def print_rows(members):
    for dex, results in cohorts.table_rows(members):
        for age, result in results.items():
            print(f"{dex} | ~{age}d | {result.share} | "
                  f"{result.passed}/{result.passed + result.below} measured passed | "
                  f"{result.unknown} missing | {result.total} in cohort")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--live", action="store_true", help="fetch fresh data for this run")
    mode.add_argument("--snapshot", action="store_true", help="fetch and replace the bundled snapshot")
    parser.add_argument("--pages", type=int, choices=range(1, 11), default=3,
                        help="maximum pages per endpoint in fresh fetches (default: 3)")
    parser.add_argument("--out", type=Path, default=Path("report.html"), help="output HTML path")
    parser.add_argument("--depth-compare", action="store_true",
                        help="print cohort results for the first 3 pages and the full capture")
    args = parser.parse_args(argv)

    try:
        if args.live or args.snapshot:
            manifest = data_source.capture(args.pages)
        else:
            manifest = data_source.load_snapshot(SNAPSHOT)
        members, unique, undated = cohorts.study(manifest)
        html = report.render(manifest, members, unique, undated)
        if args.snapshot:
            data_source.write_snapshot(SNAPSHOT, manifest)
        args.out.write_text(html, encoding="utf-8")
    except FileNotFoundError:
        print("A required file or output directory is missing. Run --snapshot to capture API data.", file=sys.stderr)
        return 1
    except HTTPError as error:
        print(f"API request failed with HTTP {error.code}.", file=sys.stderr)
        return 1
    except (URLError, TimeoutError):
        print("API connection failed. Check outbound access to the configured provider.", file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"Study could not complete ({type(error).__name__}).", file=sys.stderr)
        return 1

    print(f"{manifest['source']} | as of {manifest['fetched_at_utc']} | Data by CoinGecko API")
    print(f"Unique pools returned: {unique} | missing creation time: {undated}")
    print(f"Thresholds: reserve >= ${cohorts.MIN_RESERVE:,} and trailing 24h volume >= ${cohorts.MIN_VOLUME:,}")
    print_rows(members)
    if args.depth_compare:
        print("Sampling depth")
        for depth, (sample, pool_count, _) in cohorts.depth_comparison(manifest).items():
            print(f"{depth} pages per endpoint | {pool_count:,} unique pools")
            print_rows(sample)
    print(f"HTML report written to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
