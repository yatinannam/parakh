"""Screenshot a self-contained HTML report with a headless Chromium-family browser.

Usage:
    python -m tools.screenshot HTML OUT [--width 1280] [--height 900] [--browser PATH]

Each run uses a fresh temporary --user-data-dir, so a running browser is never touched.
The page is refused if it contains the home directory path, so no published image leaks it.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

_EDGE_PATHS = (
    Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"),
    Path("C:/Program Files/Microsoft/Edge/Application/msedge.exe"),
)
_BROWSER_NAMES = (
    "msedge",
    "microsoft-edge",
    "chromium",
    "chromium-browser",
    "google-chrome",
    "chrome",
)
_TIMEOUT_S = 60


def find_browser(explicit: Path | None) -> Path | None:
    """Return a browser executable, or None. An explicit or env path never falls through."""
    if explicit is not None:
        return explicit if explicit.is_file() else None
    env = os.environ.get("PARAKH_BROWSER")
    if env:
        candidate = Path(env)
        return candidate if candidate.is_file() else None
    for edge in _EDGE_PATHS:
        if edge.is_file():
            return edge
    for name in _BROWSER_NAMES:
        found = shutil.which(name)
        if found:
            return Path(found)
    return None


def contains_local_path(html_text: str, home: Path) -> bool:
    """True if the text holds the home directory in any usual form.

    Forms: backslash, doubled backslash (as in JSON), slash and file URI.
    """
    haystack = html_text.lower()
    forms = (str(home), str(home).replace("\\", "\\\\"), home.as_posix(), home.as_uri())
    return any(form.lower() in haystack for form in forms)


def build_command(
    browser: Path, html: Path, out: Path, width: int, height: int, profile_dir: Path
) -> list[str]:
    return [
        str(browser),
        "--headless=new",
        "--disable-gpu",
        "--hide-scrollbars",
        "--no-first-run",
        "--no-default-browser-check",
        f"--user-data-dir={profile_dir}",
        f"--window-size={width},{height}",
        # Edge ignores a relative path: it exits 0 and writes no file.
        f"--screenshot={out.resolve()}",
        html.resolve().as_uri(),
    ]


def _fail(message: str) -> int:
    print(message, file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tools.screenshot", description=__doc__)
    parser.add_argument("html", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=900)
    parser.add_argument("--browser", type=Path, default=None)
    args = parser.parse_args(argv)

    browser = find_browser(args.browser)
    if browser is None:
        return _fail("no browser found; pass --browser PATH or set PARAKH_BROWSER")
    try:
        text = args.html.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return _fail(f"cannot read {args.html}: {exc.strerror}")
    if contains_local_path(text, Path.home()):
        return _fail(f"refused: {args.html} contains a local path")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory(prefix="parakh-shot-", ignore_cleanup_errors=True) as profile:
        cmd = build_command(browser, args.html, args.out, args.width, args.height, Path(profile))
        try:
            result = subprocess.run(  # noqa: S603
                cmd, capture_output=True, timeout=_TIMEOUT_S, check=False
            )
        except subprocess.TimeoutExpired:
            return _fail(f"browser timed out after {_TIMEOUT_S} s")
    if result.returncode != 0:
        return _fail(f"browser exited with code {result.returncode}")
    if not args.out.is_file() or args.out.stat().st_size == 0:
        return _fail(f"no screenshot written to {args.out}")
    print(f"wrote {args.out} ({args.out.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
