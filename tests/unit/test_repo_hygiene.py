"""Repository rules that protect secrets: ignore patterns and CI hardening."""

import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]


def _ignored(path: str) -> bool:
    result = subprocess.run(
        ["git", "check-ignore", "-q", "--no-index", path], cwd=ROOT, capture_output=True
    )
    assert result.returncode in (0, 1), result.stderr
    return result.returncode == 0


@pytest.mark.parametrize("path", [".env", ".env.local", ".env.production", "sub/.env"])
def test_env_files_are_ignored(path):
    assert _ignored(path)


def test_env_example_is_not_ignored():
    assert not _ignored(".env.example")


def _ci_jobs():
    workflow = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text("utf-8"))
    return workflow["jobs"]


def test_ci_checkouts_do_not_persist_credentials():
    checkouts = [
        step
        for job in _ci_jobs().values()
        for step in job["steps"]
        if str(step.get("uses", "")).startswith("actions/checkout@")
    ]
    assert checkouts
    assert all(step.get("with", {}).get("persist-credentials") is False for step in checkouts)


def test_ci_jobs_have_timeouts():
    jobs = _ci_jobs()
    assert {name: isinstance(job.get("timeout-minutes"), int) for name, job in jobs.items()} == {
        name: True for name in jobs
    }


def test_pytest_turns_warnings_into_errors():
    # CI runs plain `uv run pytest -q`; the config, not a -W flag, makes a new
    # warning (a deprecation in a pinned dependency, an unclosed resource) fail it.
    import tomllib

    config = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))
    options = config["tool"]["pytest"]["ini_options"]
    assert options.get("filterwarnings", [])[:1] == ["error"]


def _linux_ffmpeg_steps():
    workflows = ROOT / ".github" / "workflows"
    return [
        step
        for name in ("ci.yml", "e2e.yml")
        for job in yaml.safe_load((workflows / name).read_text("utf-8"))["jobs"].values()
        for step in job["steps"]
        if "apt-get" in str(step.get("run", "")) and "ffmpeg" in step["run"]
    ]


def test_linux_ffmpeg_install_is_bounded_and_retried():
    # A slow mirror does not trip apt's own timeout; one install took 18 minutes.
    steps = _linux_ffmpeg_steps()
    assert len(steps) == 2
    for step in steps:
        assert step.get("timeout-minutes") == 14
        assert "timeout -k 10 240 " in step["run"]
        assert "for attempt in 1 2 3" in step["run"]
        assert "Acquire::Retries=3" in step["run"]
