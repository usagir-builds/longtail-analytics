#!/usr/bin/env python3
"""Capture CLI output and dashboard views using Playwright and FFmpeg.

Produces the three README screenshots in docs/screenshots/ and the
captioned walkthrough in docs/demo.mp4. Everything shown is a real run:
the CLI replays the bundled snapshot offline and the browser renders the
bundled dashboard in docs/index.html.

The offline CLI runs in bash under a PTY. Its timed byte stream is replayed
by xterm.js. Set LONGTAIL_XTERM_DIR to a directory containing xterm.js and
xterm.css, or to the @xterm/xterm package directory from npm. When unset,
the recorder loads @xterm/xterm@5.5.0 from jsDelivr.
"""
from base64 import b64encode
import errno
import fcntl
import os
from pathlib import Path
import pty
from select import select
import signal
import struct
import subprocess
import termios
from tempfile import TemporaryDirectory
from time import monotonic, sleep

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
CHROMIUM = os.environ.get(
    "LONGTAIL_CHROMIUM", "chromium")
TERMINAL_COLS = 140
TERMINAL_ROWS = 30


def run_cli(directory):
    # Run from the repository root with the relative command from the README
    # quick start, so the recorded terminal shows no local absolute paths.
    command = "python3 run_study.py"
    prompt = b"$ "
    pid, leader = pty.fork()
    if pid == 0:
        try:
            os.chdir(ROOT)
            env = {**os.environ, "TERM": "xterm-256color", "PS1": prompt.decode(),
                   "PROMPT_COMMAND": "", "INPUTRC": os.devnull,
                   "HISTFILE": os.devnull}
            os.execvpe("bash", ["bash", "--noprofile", "--norc", "-i"], env)
        finally:
            os._exit(127)

    start = monotonic()
    chunks = []
    tail = b""
    command_sent = False
    eof_sent = False
    try:
        fcntl.ioctl(leader, termios.TIOCSWINSZ,
                    struct.pack("HHHH", TERMINAL_ROWS, TERMINAL_COLS, 0, 0))
        while True:
            remaining = 10 - (monotonic() - start)
            if remaining <= 0 or not select([leader], [], [], remaining)[0]:
                raise TimeoutError("Offline CLI session timed out")
            try:
                chunk = os.read(leader, 4096)
            except OSError as error:
                if error.errno != errno.EIO:
                    raise
                break  # Linux reports EIO when the PTY slave closes.
            if not chunk:
                break
            chunks.append((monotonic() - start, chunk))
            tail = (tail + chunk)[-len(prompt):]
            if tail == prompt and not command_sent:
                sleep(0.5)
                os.write(leader, (command + "\n").encode())
                command_sent = True
            elif tail == prompt and not eof_sent:
                os.write(leader, b"\x04")
                eof_sent = True
    except BaseException:
        os.kill(pid, signal.SIGKILL)
        raise
    finally:
        os.close(leader)
        _, status = os.waitpid(pid, 0)
    exit_code = os.waitstatus_to_exitcode(status)
    if exit_code or not (ROOT / "report.html").is_file():
        raise RuntimeError(f"Offline CLI session failed (bash exited with status {exit_code})")
    return chunks


def show_terminal(page, chunks, directory):
    local = os.environ.get("LONGTAIL_XTERM_DIR")
    if local is None:
        cdn = "https://cdn.jsdelivr.net/npm/@xterm/xterm@5.5.0"
        tags = (f'<link rel="stylesheet" href="{cdn}/css/xterm.css">'
                f'<script src="{cdn}/lib/xterm.js"></script>')
        page.set_content(f"""<!doctype html><meta charset="utf-8">
<title>LongTail Lens CLI</title>
{tags}
<style>
body {{background: #0e1718; margin: 24px}}
</style>
<div id="terminal"></div>
""", timeout=30_000)
    else:
        assets = Path(local).resolve()
        js, css = assets / "xterm.js", assets / "xterm.css"
        if not (js.is_file() and css.is_file()):
            js, css = assets / "lib/xterm.js", assets / "css/xterm.css"
        if not (js.is_file() and css.is_file()):
            raise FileNotFoundError(f"xterm.js and xterm.css not found in {assets}")
        page.set_content("""<!doctype html><meta charset="utf-8">
<title>LongTail Lens CLI</title>
<style>
body {background: #0e1718; margin: 24px}
</style>
<div id="terminal"></div>
""")
        page.add_style_tag(content=css.read_text(encoding="utf-8"))
        page.add_script_tag(content=js.read_text(encoding="utf-8"))
    page.evaluate("""({cols, rows, chunks}) => {
        const terminal = new Terminal({
            cols, rows, fontSize: 14, fontFamily: 'monospace', disableStdin: true,
            lineHeight: 1.2,
            theme: {background: '#0e1718', foreground: '#eff5f1'},
        });
        terminal.open(document.getElementById('terminal'));
        for (const [delay, encoded] of chunks) {
            const bytes = Uint8Array.from(atob(encoded), byte => byte.charCodeAt(0));
            setTimeout(() => terminal.write(bytes), delay);
        }
    }""", {"cols": TERMINAL_COLS, "rows": TERMINAL_ROWS,
           "chunks": [(delay * 1000, b64encode(chunk).decode()) for delay, chunk in chunks]})


def dex_section(page):
    return page.locator('section[aria-labelledby="dex-title"]')


def depth_section(page):
    return page.locator('#sampling-depth')


def audit_section(page):
    heading = page.get_by_role("heading", name="Pool audit")
    return page.locator("section.panel").filter(has=heading)


def expand_audit(page):
    audit = audit_section(page)
    audit.locator("details summary").first.click()
    return audit


def screenshots(browser, dashboard, directory):
    page = browser.new_page(
        viewport={"width": 1280, "height": 900}, device_scale_factor=2)
    page.goto(dashboard)
    page.wait_for_timeout(600)
    # Overview runs from the page top through the end of the Sampling depth
    # panel, so the depth comparison — the headline of this refresh — is in
    # the overview composition. A viewport screenshot is capped at the
    # viewport, so the overview is taken on a separate tall-viewport page
    # whose height is the depth panel's document-space bottom (+16px).
    depth_box = depth_section(page).bounding_box()
    clip_height = int(depth_box["y"] + depth_box["height"] + 16)
    tall = browser.new_page(
        viewport={"width": 1280, "height": clip_height},
        device_scale_factor=2)
    tall.goto(dashboard)
    tall.wait_for_timeout(600)
    tall.screenshot(path=directory / "overview.png")
    tall.close()
    dex_section(page).screenshot(path=directory / "dex-breakdown.png")
    audit = expand_audit(page)
    audit.screenshot(path=directory / "pool-audit.png")
    page.close()


def timestamp(seconds):
    minutes, milliseconds = divmod(round(seconds * 1000), 60_000)
    return f"00:{minutes:02d}:{milliseconds // 1000:02d},{milliseconds % 1000:03d}"


def record(browser, dashboard, chunks, directory):
    viewport = {"width": 1280, "height": 720}
    context = browser.new_context(
        viewport=viewport, record_video_dir=directory,
        record_video_size=viewport,
    )
    page = context.new_page()
    video = page.video
    start = monotonic()
    captions = []
    caption_end = 0.0

    def hold(message, milliseconds):
        nonlocal caption_end
        begin = monotonic() - start
        page.wait_for_timeout(milliseconds)
        end = monotonic() - start
        caption_end = end
        captions.append(
            f"{len(captions) + 1}\n{timestamp(begin)} --> {timestamp(end)}\n"
            f"{message}\n")

    try:
        # Opening scene: the sampling-depth comparison comes first.
        page.goto(dashboard)
        page.wait_for_timeout(600)
        depth_section(page).scroll_into_view_if_needed()
        page.wait_for_timeout(400)
        hold("Same snapshot, two sampling depths: 3 pages per endpoint "
             "(543 pools) vs 10 pages (1,743 pools).", 8000)
        hold("Depth changes the denominators: day-30 goes from 2/2 at "
             "3 pages to 6/6 at 10 pages, and day-7 moves from 75.0% "
             "to 66.7%.", 9000)
        show_terminal(page, chunks, directory)
        hold("Replay the bundled GeckoTerminal capture offline: one command "
             "regenerates the whole study.", 12000)
        page.goto(dashboard)
        page.wait_for_timeout(600)
        headline = ("Among sampled, already-active pools, 66.7% near day 7 and "
                    "100.0% near day 30 met both thresholds.")
        hold(headline, 7000)
        # The cards are taller than the 720p frame; scroll mid-scene so the
        # card footers and the sampling caveat below them are also shown.
        page.locator(".cards + p").scroll_into_view_if_needed()
        hold(headline, 7000)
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
        "-movflags", "+faststart", "-t", f"{caption_end + 1.5:.2f}", "demo.mp4",
    ], cwd=directory, check=True, timeout=180)


def main():
    dashboard = (ROOT / "docs" / "index.html").as_uri()
    with TemporaryDirectory(prefix="longtail-lens-capture-") as temporary:
        directory = Path(temporary)
        chunks = run_cli(directory)
        (ROOT / "report.html").unlink(missing_ok=True)
        with sync_playwright() as playwright, playwright.chromium.launch(
            executable_path=CHROMIUM,
        ) as browser:
            screenshots(browser, dashboard, directory)
            record(browser, dashboard, chunks, directory)

        target = ROOT / "docs" / "screenshots"
        target.mkdir(exist_ok=True)
        for name in ("overview.png", "dex-breakdown.png", "pool-audit.png"):
            (target / name).write_bytes((directory / name).read_bytes())
        (ROOT / "docs" / "demo.mp4").write_bytes(
            (directory / "demo.mp4").read_bytes())


if __name__ == "__main__":
    main()
