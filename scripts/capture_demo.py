#!/usr/bin/env python3
"""Capture CLI output and dashboard views using Playwright and FFmpeg.

Produces the three README screenshots in docs/screenshots/ and the
captioned walkthrough in docs/demo.mp4. Everything shown is a real run:
the CLI replays the bundled snapshot offline and the browser renders the
bundled dashboard in docs/index.html.
"""
import html
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
CHROMIUM = os.environ.get(
    "LONGTAIL_CHROMIUM", "chromium")


def run_cli(directory):
    return subprocess.run(
        [sys.executable, str(ROOT / "run_study.py")],
        cwd=directory, capture_output=True, text=True, check=True,
    )


def show_terminal(page, output):
    command = "python3 run_study.py"
    page.set_content(f"""<!doctype html><title>LongTail Lens CLI</title>
<style>
body {{background: #0e1718; color: #eff5f1; padding: 24px}}
pre {{font: 15px/1.55 monospace; white-space: pre-wrap; overflow-wrap: anywhere}}
</style>
<pre>{html.escape('$ ' + command + chr(10) + output)}</pre>""")


def dex_section(page):
    return page.locator('section[aria-labelledby="dex-title"]')


def audit_section(page):
    heading = page.get_by_role("heading", name="Pool audit")
    return page.locator("section.panel").filter(has=heading)


def expand_audit(page):
    audit = audit_section(page)
    audit.locator("details summary").first.click()
    return audit


def screenshots(browser, dashboard, output, directory):
    page = browser.new_page(
        viewport={"width": 1280, "height": 900}, device_scale_factor=2)
    page.goto(dashboard)
    page.wait_for_timeout(600)
    page.screenshot(path=directory / "overview.png")
    dex_section(page).screenshot(path=directory / "dex-breakdown.png")
    audit = expand_audit(page)
    audit.locator("h2").scroll_into_view_if_needed()
    page.wait_for_timeout(400)
    page.screenshot(path=directory / "pool-audit.png")
    page.close()


def timestamp(seconds):
    minutes, milliseconds = divmod(round(seconds * 1000), 60_000)
    return f"00:{minutes:02d}:{milliseconds // 1000:02d},{milliseconds % 1000:03d}"


def record(browser, dashboard, output, directory):
    viewport = {"width": 1280, "height": 720}
    context = browser.new_context(
        viewport=viewport, record_video_dir=directory,
        record_video_size=viewport,
    )
    page = context.new_page()
    video = page.video
    start = monotonic()
    captions = []

    def hold(message, milliseconds):
        begin = monotonic() - start
        page.wait_for_timeout(milliseconds)
        end = monotonic() - start
        captions.append(
            f"{len(captions) + 1}\n{timestamp(begin)} --> {timestamp(end)}\n"
            f"{message}\n")

    try:
        show_terminal(page, output)
        hold("Replay the bundled GeckoTerminal capture offline: one command "
             "regenerates the whole study.", 12000)
        page.goto(dashboard)
        page.wait_for_timeout(600)
        hold("Headline survival: 66.7% of sampled pools near day 7 and 100.0% "
             "near day 30 still meet both thresholds.", 14000)
        dex_section(page).scroll_into_view_if_needed()
        hold("The DEX breakdown prints every denominator, and N/A where a "
             "family has no cohort members.", 14000)
        audit = expand_audit(page)
        audit.locator("h2").scroll_into_view_if_needed()
        page.wait_for_timeout(400)
        hold("The pool audit lists every cohort pool with its reserve, "
             "trailing 24h volume and result.", 14000)
        page.locator("#method").scroll_into_view_if_needed()
        hold("The methodology states the sampling caveat: activity-ranked "
             "lists, so the shares are not market-wide survival rates.", 13000)
    finally:
        context.close()

    (directory / "captions.srt").write_text(
        "\n".join(captions), encoding="utf-8")
    subprocess.run([
        "ffmpeg", "-nostdin", "-loglevel", "error", "-y",
        "-i", Path(video.path()).name,
        "-vf", "subtitles=captions.srt:force_style='FontSize=16,MarginV=15,"
               "BorderStyle=3,Outline=4'",
        "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", "demo.mp4",
    ], cwd=directory, check=True, timeout=180)


def main():
    dashboard = (ROOT / "docs" / "index.html").as_uri()
    with TemporaryDirectory(prefix="longtail-lens-capture-") as temporary:
        directory = Path(temporary)
        offline = run_cli(directory)
        with sync_playwright() as playwright, playwright.chromium.launch(
            executable_path=CHROMIUM,
        ) as browser:
            screenshots(browser, dashboard, offline.stdout, directory)
            record(browser, dashboard, offline.stdout, directory)

        target = ROOT / "docs" / "screenshots"
        target.mkdir(exist_ok=True)
        for name in ("overview.png", "dex-breakdown.png", "pool-audit.png"):
            (target / name).write_bytes((directory / name).read_bytes())
        (ROOT / "docs" / "demo.mp4").write_bytes(
            (directory / "demo.mp4").read_bytes())


if __name__ == "__main__":
    main()
