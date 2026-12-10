"""Calculate cross-sectional pool survival proxies at two age milestones."""
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from urllib.parse import parse_qs, urlsplit

from src.data_source import DEXES, api_time

AGES = (7, 30)
HALF_WINDOW_DAYS = 1
MIN_RESERVE = 1_000
MIN_VOLUME = 100


@dataclass(frozen=True)
class Observation:
    address: str
    dex: str
    created: datetime
    observed: datetime
    reserve: Decimal | None
    volume: Decimal | None

    @property
    def status(self):
        if self.reserve is None or self.volume is None:
            return "Missing metrics"
        if self.reserve >= MIN_RESERVE and self.volume >= MIN_VOLUME:
            return "Meets both thresholds"
        return "Below threshold"


@dataclass(frozen=True)
class Counts:
    passed: int
    below: int
    unknown: int

    @property
    def total(self):
        return self.passed + self.below + self.unknown

    @property
    def share(self):
        denominator = self.passed + self.below
        return f"{self.passed / denominator:.1%}" if denominator else "N/A"


def counts(pools):
    status = Counter(pool.status for pool in pools)
    return Counts(status["Meets both thresholds"], status["Below threshold"], status["Missing metrics"])


def metric(value):
    try:
        amount = Decimal(value)
    except (InvalidOperation, TypeError, ValueError):
        return None
    return amount if amount.is_finite() and amount >= 0 else None


def request_page(request):
    params = request.get("params", {})
    if "page" in params:
        return int(params["page"])
    query = parse_qs(urlsplit(request.get("url", "")).query)
    return int(query.get("page", ["1"])[0])


def full_depth(manifest):
    return max((request_page(request) for request in manifest["requests"]), default=1)


def depth_comparison(manifest, shallow=3):
    """Map each page limit to its study result, in shallow then full order."""
    full = full_depth(manifest)
    return {depth: study(manifest, max_page=depth) for depth in dict.fromkeys((shallow, full))}


def study(manifest, max_page=None):
    seen = set()
    members = {age: [] for age in AGES}
    undated = 0
    for request in manifest["requests"]:
        if request["status"] != 200 or (max_page is not None and request_page(request) > max_page):
            continue
        observed = api_time(request["captured_at_utc"])
        for row in request["response"]["pools"]:
            address = row["address"]
            if address in seen:
                continue
            seen.add(address)
            created = row["pool_created_at"]
            if created is None:
                undated += 1
                continue
            created = api_time(created)
            age_at_observation = observed - created
            dex = DEXES.get(row["dex_id"], "Other DEX" if row["dex_present"] else "Unknown DEX")
            for age in AGES:
                if timedelta(days=age - HALF_WINDOW_DAYS) <= age_at_observation < timedelta(days=age + HALF_WINDOW_DAYS):
                    members[age].append(Observation(address, dex, created, observed,
                                                    metric(row["reserve_in_usd"]),
                                                    metric(row["volume_usd"]["h24"])))
    return members, len(seen), undated


def table_rows(members):
    dexes = sorted(set(DEXES.values()) | {pool.dex for pools in members.values() for pool in pools})
    yield "Overall", {age: counts(pools) for age, pools in members.items()}
    for dex in dexes:
        yield dex, {age: counts(pool for pool in pools if pool.dex == dex)
                    for age, pools in members.items()}
