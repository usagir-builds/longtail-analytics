"""Capture privacy-filtered Solana pool observations from CoinGecko onchain data."""
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

GT_BASE = "https://api.geckoterminal.com/api/v2"
CG_BASE = "https://pro-api.coingecko.com/api/v3/onchain"
NETWORK = "/networks/solana"
DEXES = {
    "raydium": "Raydium",
    "raydium-clmm": "Raydium",
    "orca": "Orca",
    "meteora": "Meteora",
    "meteora-dlmm-pro": "Meteora",
    "meteora-damm-v2": "Meteora",
    "pump-fun": "Pump.fun",
    "pumpswap": "PumpSwap",
}
ADDRESS = re.compile(r"[1-9A-HJ-NP-Za-km-z]{32,44}")
NUMBER = re.compile(r"-?\d{1,24}(?:\.\d{1,40})?(?:[eE][+-]?\d{1,3})?", re.ASCII)


def utc_now():
    return datetime.now(timezone.utc)


def api_time(value):
    if not isinstance(value, str) or len(value) > 35 or "T" not in value:
        raise ValueError("Expected an API timestamp")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.utcoffset() is None:
        raise ValueError("Expected a timezone-aware API timestamp")
    return parsed.astimezone(timezone.utc)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def retry_delay(header, attempt):
    fallback = 5 * 2 ** attempt
    if header:
        try:
            return max(fallback, int(header))
        except ValueError:
            try:
                return max(fallback, (parsedate_to_datetime(header) - utc_now()).total_seconds())
            except (TypeError, ValueError, OverflowError):
                pass
    return fallback


class Client:
    def __init__(self):
        key = os.environ.get("COINGECKO_API_KEY", "").strip()
        self.base = CG_BASE if key else GT_BASE
        self.source = "CoinGecko Pro onchain API" if key else "GeckoTerminal public API"
        self.headers = {"Accept": "application/json", "User-Agent": "LongTail-Lens/1"}
        if key:
            self.headers["x-cg-pro-api-key"] = key
        self.opener = build_opener(NoRedirect())
        self.next_request = 0.0

    def get(self, url):
        request = Request(url, headers=self.headers)
        for attempt in range(3):
            time.sleep(max(0, self.next_request - time.monotonic()))
            self.next_request = time.monotonic() + 2.2
            try:
                with self.opener.open(request, timeout=20) as response:
                    return json.load(response)
            except HTTPError as error:
                with error:
                    if error.code not in (429, 500, 502, 503, 504) or attempt == 2:
                        raise
                    retry_after = error.headers.get("Retry-After")
            except (URLError, ConnectionError, TimeoutError):
                if attempt == 2:
                    raise
                retry_after = None
            self.next_request = max(
                self.next_request,
                time.monotonic() + retry_delay(retry_after, attempt),
            )


def numeric_value(value):
    # Preserve decimal precision and allow only numeric fields through to disk.
    if isinstance(value, (str, int, float)) and NUMBER.fullmatch(str(value)):
        return str(value)
    return None


def project(payload):
    """Keep the response fields used by the study. Drop token names and free text."""
    records = []
    rows = payload["data"]
    if not isinstance(rows, list):
        raise ValueError("Expected a pool collection")
    for row in rows:
        attributes = row.get("attributes") or {}
        address = attributes.get("address")
        if not isinstance(address, str) or not ADDRESS.fullmatch(address):
            continue
        try:
            created = api_time(attributes.get("pool_created_at")).isoformat()
        except ValueError:
            created = None
        dex = ((row.get("relationships") or {}).get("dex") or {}).get("data") or {}
        dex_id = dex.get("id")
        records.append({
            "address": address,
            "pool_created_at": created,
            "dex_id": dex_id if isinstance(dex_id, str) and dex_id in DEXES else None,
            "dex_present": isinstance(dex_id, str) and bool(dex_id),
            "reserve_in_usd": numeric_value(attributes.get("reserve_in_usd")),
            "volume_usd": {"h24": numeric_value((attributes.get("volume_usd") or {}).get("h24"))},
        })
    return {"pool_rows": len(rows), "pools": records}


def capture(pages):
    client = Client()
    start = utc_now().isoformat()
    endpoints = [NETWORK + "/new_pools", NETWORK + "/pools"]
    endpoints.extend(NETWORK + f"/dexes/{dex}/pools" for dex in DEXES)
    requests = []
    for endpoint in endpoints:
        for page in range(1, pages + 1):
            params = {"page": page}
            url = f"{client.base}{endpoint}?{urlencode(params)}"
            try:
                payload = client.get(url)
            except HTTPError as error:
                if error.code != 404 or "/dexes/" not in endpoint:
                    raise
                requests.append({"url": url, "params": params, "captured_at_utc": utc_now().isoformat(),
                                 "status": 404})
                break
            captured = utc_now().isoformat()
            response = project(payload)
            requests.append({"url": url, "params": params, "captured_at_utc": captured,
                             "status": 200, "response": response})
            if response["pool_rows"] == 0:
                break
    return {"schema_version": 1, "source": client.source, "started_at_utc": start,
            "fetched_at_utc": requests[-1]["captured_at_utc"], "pages_per_endpoint": pages,
            "requests": requests}


def write_snapshot(directory, manifest):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=directory, delete=False) as temp:
        staging = Path(temp.name)
        try:
            json.dump(manifest, temp, indent=2, allow_nan=False)
            temp.write("\n")
            temp.close()
            staging.replace(directory / "manifest.json")
        finally:
            staging.unlink(missing_ok=True)


def load_snapshot(directory):
    with (Path(directory) / "manifest.json").open(encoding="utf-8") as stream:
        manifest = json.load(stream)
    if manifest.get("schema_version") != 1 or not any(
        request["status"] == 200 for request in manifest["requests"]
    ):
        raise ValueError("Snapshot has no successful API responses or uses an unsupported format")
    return manifest
