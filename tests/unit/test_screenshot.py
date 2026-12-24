"""Tests for tools.screenshot. No real browser is ever launched."""

from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import pytest

from tools import screenshot


def _page(tmp_path: Path, text: str = "<html>ok</html>") -> Path:
    d = tmp_path / "my reports"
    d.mkdir()
    page = d / "report.html"
    page.write_text(text, encoding="utf-8")
    return page


def test_command_uses_own_profile(tmp_path: Path) -> None:
    page = _page(tmp_path)
    profile = tmp_path / "prof dir"
    out = tmp_path / "out.png"
    cmd = screenshot.build_command(Path("msedge.exe"), page, out, 1280, 900, profile)
    assert "--headless=new" in cmd
    assert f"--user-data-dir={profile}" in cmd
    assert f"--screenshot={out}" in cmd
    assert "--window-size=1280,900" in cmd
    assert cmd[-1] == page.resolve().as_uri()
    assert cmd[-1].startswith("file:")
    assert "%20" in cmd[-1]


def test_output_path_is_absolute(tmp_path: Path) -> None:
    page = _page(tmp_path)
    cmd = screenshot.build_command(
        Path("msedge.exe"), page, Path("shots/out.png"), 1280, 900, tmp_path / "prof"
    )
    shot = Path(next(a for a in cmd if a.startswith("--screenshot=")).split("=", 1)[1])
    assert shot.is_absolute()
    assert shot.name == "out.png"


def test_contains_local_path_forms() -> None:
    home = Path.home()
    assert screenshot.contains_local_path(str(home).upper(), home)
    assert screenshot.contains_local_path(home.as_posix().lower(), home)
    assert screenshot.contains_local_path(home.as_uri(), home)
    assert not screenshot.contains_local_path("nothing here", home)


def test_find_browser_explicit_missing_returns_none(tmp_path: Path) -> None:
    assert screenshot.find_browser(tmp_path / "nope.exe") is None


def test_find_browser_explicit_existing(tmp_path: Path) -> None:
    exe = tmp_path / "my browser.exe"
    exe.write_text("x", encoding="utf-8")
    assert screenshot.find_browser(exe) == exe


def test_find_browser_env_missing_returns_none(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PARAKH_BROWSER", str(tmp_path / "gone.exe"))
    assert screenshot.find_browser(None) is None


def test_refuses_home_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    page = _page(tmp_path, f"<html>{Path.home()}</html>")
    exe = tmp_path / "b.exe"
    exe.write_text("x", encoding="utf-8")
    calls: list[Any] = []
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: calls.append(a))
    rc = screenshot.main([str(page), str(tmp_path / "o.png"), "--browser", str(exe)])
    assert rc == 2
    assert calls == []
    assert "refused" in capsys.readouterr().err


def test_missing_browser_exit_2(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    page = _page(tmp_path)
    monkeypatch.delenv("PARAKH_BROWSER", raising=False)
    rc = screenshot.main([str(page), str(tmp_path / "o.png"), "--browser", str(tmp_path / "x.exe")])
    assert rc == 2


def test_browser_failure_exit_2(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    page = _page(tmp_path)
    exe = tmp_path / "b.exe"
    exe.write_text("x", encoding="utf-8")

    def fake_run(cmd: list[str], **_: Any) -> subprocess.CompletedProcess[bytes]:
        return subprocess.CompletedProcess(cmd, 1, b"", b"")

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert screenshot.main([str(page), str(tmp_path / "o.png"), "--browser", str(exe)]) == 2


def test_timeout_exit_2(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    page = _page(tmp_path)
    exe = tmp_path / "b.exe"
    exe.write_text("x", encoding="utf-8")

    def fake_run(cmd: list[str], **_: Any) -> subprocess.CompletedProcess[bytes]:
        raise subprocess.TimeoutExpired(cmd, 60)

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert screenshot.main([str(page), str(tmp_path / "o.png"), "--browser", str(exe)]) == 2


def test_missing_png_exit_2(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    page = _page(tmp_path)
    exe = tmp_path / "b.exe"
    exe.write_text("x", encoding="utf-8")
    monkeypatch.setattr(
        subprocess, "run", lambda cmd, **_: subprocess.CompletedProcess(cmd, 0, b"", b"")
    )
    assert screenshot.main([str(page), str(tmp_path / "o.png"), "--browser", str(exe)]) == 2


def test_success_reports_size(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    page = _page(tmp_path)
    exe = tmp_path / "b.exe"
    exe.write_text("x", encoding="utf-8")
    out = tmp_path / "shots" / "o.png"

    def fake_run(cmd: list[str], **_: Any) -> subprocess.CompletedProcess[bytes]:
        shot = next(a for a in cmd if a.startswith("--screenshot="))
        Path(shot.split("=", 1)[1]).write_bytes(b"x" * 2048)
        return subprocess.CompletedProcess(cmd, 0, b"", b"")

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert screenshot.main([str(page), str(out), "--browser", str(exe)]) == 0
    assert "(2 KB)" in capsys.readouterr().out


def test_contains_local_path_doubled_backslashes() -> None:
    # Absolute on both systems; on Linux the backslash is part of the directory name.
    home = Path(Path.cwd().anchor) / "Users\\some user"
    as_json = json.dumps({"audio": str(home / "x.wav")})
    assert str(home) not in as_json
    assert screenshot.contains_local_path(as_json, home)


def test_contains_local_path_uri_of_home_with_a_space() -> None:
    home = Path(Path.cwd().anchor) / "Users" / "some user"
    uri = home.as_uri() + "/report.html"
    assert "%20" in uri
    assert screenshot.contains_local_path(f'<a href="{uri}">x</a>', home)


def test_profile_cleanup_errors_are_ignored(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    page = _page(tmp_path)
    exe = tmp_path / "b.exe"
    exe.write_text("x", encoding="utf-8")
    seen: dict[str, Any] = {}
    real = tempfile.TemporaryDirectory

    def spy(*args: Any, **kwargs: Any) -> Any:
        seen.update(kwargs)
        return real(*args, **kwargs)

    monkeypatch.setattr(tempfile, "TemporaryDirectory", spy)
    monkeypatch.setattr(
        subprocess, "run", lambda cmd, **_: subprocess.CompletedProcess(cmd, 1, b"", b"")
    )
    screenshot.main([str(page), str(tmp_path / "o.png"), "--browser", str(exe)])
    assert seen["ignore_cleanup_errors"] is True
