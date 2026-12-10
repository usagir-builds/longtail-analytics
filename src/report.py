"""Render a standalone dashboard with its cohort and request audit."""
from decimal import Decimal, ROUND_DOWN, localcontext
from html import escape
from urllib.parse import urlsplit

from src import cohorts

CREDIT = 'Data by <a href="https://www.coingecko.com/en/api/">CoinGecko API</a>'
CSS = """
:root {color-scheme:dark;--ink:#edf3f8;--muted:#a4b6c8;--line:#2a4053;
  --panel:#132434;--mint:#84efc7;--blue:#a8bcff}
* {box-sizing:border-box}
body {margin:0;background:#0b1724;color:var(--ink);font:16px/1.55 system-ui,sans-serif}
main {max-width:1140px;margin:auto;padding:34px clamp(16px,4vw,54px) 70px}
a {color:var(--mint)}
nav {display:flex;justify-content:space-between;gap:16px;flex-wrap:wrap;
  padding-bottom:18px;border-bottom:1px solid var(--line)}
nav strong {font-size:1.12rem}
nav a {margin-left:12px}
header {padding:45px 0 20px}
h1,h2,h3,p {margin:0 0 .7em}
h1 {font-size:clamp(2.7rem,7vw,5rem);max-width:16ch;line-height:1;letter-spacing:-.06em}
h2 {font-size:1.6rem;line-height:1.2}
h3 {font-size:1rem}
.kicker {text-transform:uppercase;letter-spacing:.12em;color:var(--mint);font-size:.8rem;font-weight:700}
.lead {font-size:1.15rem;max-width:65ch}
.meta,small {color:var(--muted)}
.cards {display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,250px),1fr));gap:16px}
.panel,.card {border:1px solid var(--line);background:var(--panel);padding:clamp(15px,3vw,28px);
  border-radius:14px;margin:0 0 18px}
.card {border-top:3px solid var(--mint)}
.card+ .card {border-top-color:var(--blue)}
.big {font-size:2.75rem;font-weight:700;letter-spacing:-.05em;line-height:1;margin:.3em 0}
meter {width:100%;height:.75rem;display:block;margin:.8em 0;accent-color:var(--mint)}
.scroll {overflow-x:auto}
table {width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
th,td {text-align:left;vertical-align:top;padding:.65em;border-bottom:1px solid var(--line)}
thead th {color:var(--muted);white-space:nowrap}
tbody tr:last-child>* {border-bottom:0}
summary {cursor:pointer;color:var(--mint);padding:.35em 0}
td, code {overflow-wrap:anywhere}
.pool {white-space:nowrap}
.pool a {font-family:ui-monospace,monospace}
footer {margin-top:24px}
"""


def shell(content):
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>LongTail Lens | Solana pool survival</title>
<style>{CSS}</style></head><body><main>
<nav><strong>LongTail Lens</strong><span><a href="#method">Methodology</a></span></nav>
<header><p class="kicker">Solana mainnet · Pool cohorts</p>
<h1>Which pools keep trading?</h1>
<p class="lead">A look at liquidity and recent trading around two milestones in a pool’s life.</p>
<p class="meta">{CREDIT}</p></header>
{content}
<footer class="meta">LongTail Lens · {CREDIT}</footer>
</main></body></html>
"""


def methodology():
    return f"""<section class="panel" id="method"><h2>How to read the study</h2>
<p>A pool meets the survival criteria when reported USD reserve is at least
<strong>${cohorts.MIN_RESERVE:,}</strong> and reported trailing 24-hour USD volume is at least
<strong>${cohorts.MIN_VOLUME:,}</strong>. This proxy does not verify organic trades or execution depth.</p>
<p>The 7-day cohort admits ages ≥6 and &lt;8 days. The 30-day cohort admits ages ≥29 and &lt;31 days.
Age is the elapsed time from <code>pool_created_at</code> to the UTC response capture time.
Each address uses its first appearance across the recent, network top and selected DEX top pools pages.
The source may cache values. Capture time is the time the response was received.</p>
<p>The share divides pools that meet both thresholds by cohort pools with both valid metrics.
Missing, nonnumeric or negative metrics are shown as missing. Pools without a creation time
cannot enter either cohort. Named DEX families combine their known API variants.</p>
<p>The study enumerates recent listings from <code>/new_pools</code> and uses the default rankings
for <code>/pools</code> and <code>/dexes/{{dex}}/pools</code>, which prioritize trailing 24-hour
transaction count. Pools with no current activity may be underrepresented in the enumerated sample.
Survival shares describe only enumerated pools in each age cohort with valid metrics.
The two cohorts contain different sets of pools, so comparing them cannot establish attrition,
a token’s launchpad of origin, or market-wide survival. A pool may have lost and later regained activity.
<a href="https://api.geckoterminal.com/docs/index.html">GeckoTerminal API reference</a></p>
<p class="meta">{CREDIT}</p></section>"""


def card(age, result):
    measured = result.passed + result.below
    meter = (
        f'<meter min="0" max="{measured}" value="{result.passed}" '
        f'aria-label="Share that met both thresholds near day {age}"></meter>'
        if measured else ""
    )
    return f"""<article class="card"><h3>Near day {age}</h3>
<p class="big">{result.share}</p>{meter}
<p>Pools aged {age - cohorts.HALF_WINDOW_DAYS} to &lt;{age + cohorts.HALF_WINDOW_DAYS} days</p>
<p>Pass requires reserve ≥ ${cohorts.MIN_RESERVE:,} and trailing 24h volume ≥ ${cohorts.MIN_VOLUME:,}.</p>
<p>{result.passed}/{measured} measured passed · {result.unknown} missing · {result.total} in cohort</p>
</article>"""


def cohort_cell(result):
    return (f"<td><strong>{result.share}</strong><br>"
            f"<small>{result.passed}/{result.passed + result.below} passed · "
            f"{result.unknown} missing · {result.total} total</small></td>")


def depth_section(manifest, shallow=3):
    full = cohorts.full_depth(manifest)
    if full <= shallow:
        return ""
    samples = cohorts.depth_comparison(manifest, shallow)
    tables = [dict(cohorts.table_rows(members)) for members, _, _ in samples.values()]
    labels = set(tables[0]) | set(tables[1])
    empty = dict.fromkeys(cohorts.AGES, cohorts.Counts(0, 0, 0))
    rows = []
    for label in ["Overall", *sorted(labels - {"Overall"})]:
        cells = "".join(cohort_cell(table.get(label, empty)[age])
                        for age in cohorts.AGES for table in tables)
        rows.append(f'<tr><th scope="row">{escape(label)}</th>{cells}</tr>')

    findings = []
    for age in cohorts.AGES:
        first, last = (table["Overall"][age] for table in tables)
        change = (f"stayed at {last.share}" if first.share == last.share
                  else f"moved from {first.share} to {last.share}")
        findings.append(f"the near-day-{age} share {change} "
                        f"({first.passed + first.below} → {last.passed + last.below} measured)")
    if all(table[dex][age].share == "N/A" for table in tables
           for dex in ("Pump.fun", "PumpSwap") for age in cohorts.AGES):
        findings.append("Pump.fun and PumpSwap remained N/A in both cohorts at both depths")
    conclusion = ", ".join(findings[:-1]) + ", and " + findings[-1]
    headers = "".join(f'<th scope="col">Near day {age} · {depth} pages</th>'
                      for age in cohorts.AGES for depth in samples)
    return f"""<section class="panel" id="sampling-depth"><h2>Sampling depth</h2>
<p>Unique pools: {samples[shallow][1]:,} at {shallow} pages per endpoint and {samples[full][1]:,} at {full}.</p>
<div class="scroll" tabindex="0"><table><thead><tr><th scope="col">DEX family</th>{headers}</tr></thead>
<tbody>{''.join(rows)}</tbody></table></div>
<p>Across sampled pools, {conclusion}.</p>
<p>The snapshot preserves each request’s page parameter and order, so keeping the first {shallow} pages
per endpoint exactly reconstructs the {shallow}-page sample from this capture.</p>
<p class="meta">{CREDIT}</p></section>
"""


def reading(overall, cohort_sources):
    if cohort_sources and all("/dexes/" in path for path in cohort_sources):
        caveat = ("Both cohorts come from activity-ranked top-pool lists "
                  "(per-DEX leaderboards ranked by trailing 24h transaction count). "
                  "The recent-listings feed (<code>/new_pools</code>) contributed no cohort members "
                  "in this capture. The rates describe survival among sampled, already-active pools. "
                  "They cannot estimate survival across all new launches.")
    else:
        caveat = ("The rates describe survival only among sampled pools. "
                  "Activity-ranked top-pool lists can underrepresent pools with little or no activity.")
    caveat += ' See the <a href="#method">methodology</a>.'
    available = [age for age, result in overall.items() if result.share != "N/A"]
    if len(available) == 2:
        return caveat
    if available:
        return f"Only the near-day-{available[0]} cohort has measurable pools in this capture. " + caveat
    return "Neither cohort has measurable pools in this capture. A survival share is unavailable."


def display_metric(value):
    if value is None:
        return "—"
    with localcontext() as context:
        context.prec = max(context.prec, value.adjusted() + 3)
        truncated = value.quantize(Decimal("0.01"), rounding=ROUND_DOWN)
    return f"${truncated:,.2f}"


def pool_table(age, members):
    details = []
    for pool in sorted(members, key=lambda item: (item.dex, item.created, item.address)):
        address = escape(pool.address, quote=True)
        details.append(f'<tr><td class="pool"><a href="https://www.geckoterminal.com/solana/pools/{address}" '
                       f'aria-label="Pool {address}">{address[:8]}…</a></td><td>{escape(pool.dex)}</td>'
                       f'<td>{pool.created.isoformat(timespec="seconds")}</td>'
                       f'<td>{pool.observed.isoformat(timespec="seconds")}</td>'
                       f'<td>{display_metric(pool.reserve)}</td><td>{display_metric(pool.volume)}</td>'
                       f'<td>{pool.status}</td></tr>')
    content = ("<div class=\"scroll\" tabindex=\"0\"><table><thead><tr><th>Pool</th><th>DEX</th>"
               "<th>Created UTC</th><th>Observed UTC</th><th>Reserve</th><th>24h volume</th>"
               f"<th>Result</th></tr></thead><tbody>{''.join(details)}</tbody></table></div>"
               if details else "<p>No sampled pools fell in this age window.</p>")
    return f"<details><summary>Near day {age} · {len(members)} pools</summary>{content}</details>"


def render(manifest, members, unique, undated):
    rows = list(cohorts.table_rows(members))
    overall = rows[0][1]
    cards = "".join(card(age, result) for age, result in overall.items())
    breakdown = "".join(f'<tr><th scope="row">{escape(label)}</th>'
                        + "".join(cohort_cell(result) for result in results.values()) + "</tr>"
                        for label, results in rows)
    pool_tables = "".join(pool_table(age, pools) for age, pools in members.items())
    requests = []
    # Attribute each cohort pool to its first appearance, as in the study.
    remaining = {pool.address for pools in members.values() for pool in pools}
    cohort_sources = set()
    for request in manifest["requests"]:
        status = request["status"]
        if status == 200 and remaining:
            found = remaining.intersection(row["address"] for row in request["response"]["pools"])
            if found:
                cohort_sources.add(urlsplit(request["url"]).path)
                remaining.difference_update(found)
        returned = request["response"]["pool_rows"] if status == 200 else "—"
        requests.append(f"<tr><td><code>{escape(request['url'])}</code></td>"
                        f"<td>{escape(request['captured_at_utc'])}</td><td>{status}</td>"
                        f"<td>{returned}</td></tr>")
    start = escape(manifest["started_at_utc"])
    end = escape(manifest["fetched_at_utc"])
    source = escape(manifest["source"])
    return shell(f"""<p class="meta">{source} · As of <time datetime="{end}">{end}</time></p>
<div class="cards">{cards}</div>
<p>{reading(overall, cohort_sources)}</p>
<section class="panel" aria-labelledby="dex-title"><h2 id="dex-title">By DEX</h2>
<div class="scroll" tabindex="0"><table><thead><tr>
<th scope="col">DEX family</th><th scope="col">Near day 7</th><th scope="col">Near day 30</th></tr>
</thead><tbody>{breakdown}</tbody></table></div><p class="meta">{CREDIT}</p></section>
{depth_section(manifest)}{methodology()}
<section class="panel"><h2>Pool audit</h2>{pool_tables}<p class="meta">{CREDIT}</p></section>
<section class="panel"><h2>Capture provenance</h2>
<p>{unique:,} distinct pools from {len(manifest["requests"]):,} API requests · {undated} missing creation time</p>
<p class="meta">Capture started {start}. Up to {manifest['pages_per_endpoint']} pages per endpoint.</p>
<details><summary>Show API requests</summary><div class="scroll" tabindex="0"><table>
<thead><tr><th>Endpoint and parameters</th><th>Captured UTC</th><th>HTTP status</th><th>Rows</th></tr></thead>
<tbody>{''.join(requests)}</tbody></table></div></details>
<p class="meta">{CREDIT}</p></section>""")


def unavailable():
    return shell("""<section class="panel"><h2>Snapshot unavailable</h2>
<p>The live capture could not connect to the API. Survival shares will be available after a successful capture.</p>
<p><code>python3 run_study.py --snapshot --out docs/index.html</code></p></section>""" + methodology())
