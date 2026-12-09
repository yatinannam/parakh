"""Runs against the mock HMS served over loopback HTTP, with the integration fake agent.

The HMS runs in uvicorn on a daemon thread; the fake agent shares the test's event loop
(or, for CLI runs, its own thread). Nothing leaves 127.0.0.1 and no key is needed.
"""

import json
import shutil
import socket
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
import uvicorn
from typer.testing import CliRunner

from parakh import cli
from parakh.adapters.mock_hms import MockHmsAdapter
from parakh.cli import app
from parakh.hms.app import create_app
from parakh.hms.seed import load_seed
from parakh.report.model import Report, write_report_json
from parakh.run import run_batch
from tests.fakes import FakeEngine, make_report
from tests.integration.fake_agent import FakeBehaviour, fake_agent
from tests.integration.test_cli_run import background_agent

pytestmark = pytest.mark.integration

if shutil.which("ffmpeg") is None:  # pragma: no cover
    pytest.skip("ffmpeg not installed", allow_module_level=True)

SEED = Path(__file__).resolve().parents[2] / "seeds" / "clinic_basic.yaml"
CLOCK = datetime.fromisoformat("2026-11-19T10:00:00+05:30")
EXPECTED = "missing: dr-rao 2026-11-20 10:30 9845012345"
STRAY = {
    "doctor_id": "dr-iyer",
    "date": "2026-11-20",
    "time": "14:00",
    "patient_phone": "9876543210",
}

SCENARIO = """\
schema_version: 1
id: {id}
title: HMS run test
language: hi-en
domain: clinic
clock: "2026-11-19T10:00:00+05:30"
agent_speaks_first: true
caller:
  voice: hi-IN-SwaraNeural
hms_seed: seed.yaml
turns:
  - say: "one"
  - say: "two"
expect:
  hms:
    exact_count: true
    appointments:
      - {{doctor_id: dr-rao, date: "2026-11-20", time: "10:30", patient_phone: "9845012345"}}
limits: {{ max_turns: 12, response_timeout_s: 1.5, call_timeout_s: 20 }}
"""


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@contextmanager
def hms_server() -> Iterator[str]:
    """Serve the mock HMS on a free loopback port in a daemon thread; yield its URL."""
    port = _free_port()
    config = uvicorn.Config(
        create_app(load_seed(SEED), CLOCK), host="127.0.0.1", port=port, log_level="warning"
    )
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started:
        assert thread.is_alive(), "the HMS server thread died"
        assert time.monotonic() < deadline, "the HMS server never started"
        time.sleep(0.02)
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.should_exit = True
        thread.join(10)


@pytest.fixture
def base(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A working directory with spaces holding seed.yaml, as hms_seed is relative to it."""
    root = tmp_path / "dir with space"
    root.mkdir()
    shutil.copyfile(SEED, root / "seed.yaml")
    monkeypatch.chdir(root)
    return root


def _scenarios(base: Path, *ids: str) -> list[Path]:
    paths: list[Path] = []
    for sid in ids:
        path = base / f"{sid}.yaml"
        path.write_text(SCENARIO.format(id=sid), encoding="utf-8")
        paths.append(path)
    return paths


def _book(hms: str, booking: dict[str, str]) -> None:
    assert httpx.post(f"{hms}/appointments", json=booking).status_code == 201


def _appointments(hms: str) -> list[dict[str, Any]]:
    return httpx.get(f"{hms}/state").json()["appointments"]


async def test_each_run_resets_hms(base: Path) -> None:
    done: list[Report] = []

    def on_done(report: Report, _run_dir: Path) -> None:
        done.append(report)
        if len(done) == 1:  # leave a booking behind for the second run to inherit
            _book(hms, {**STRAY, "time": "14:30"})
            assert len(_appointments(hms)) == 1

    with hms_server() as hms:
        _book(hms, STRAY)  # stale state from before the batch
        async with fake_agent(FakeBehaviour(connections=2)) as url:
            results, batch_dir = await run_batch(
                _scenarios(base, "hms-a", "hms-b"),
                url,
                ["clean"],
                runs_dir=base / "runs",
                engine=FakeEngine(),
                cache_dir=base / "cache",
                gap_s=0.0,
                on_done=on_done,
                adapter=MockHmsAdapter(hms),
            )
    assert batch_dir is not None
    assert [r.status for r, _ in results] == ["completed", "completed"]
    for report, _ in results:
        assert report.task_success is not None
        # No extra: or closest: line for the stray booking: each run started clean.
        assert report.task_success.diff == [EXPECTED]


async def test_resumed_batch_resets_hms(base: Path) -> None:
    first, second = _scenarios(base, "hms-a", "hms-b")
    batch_dir = base / "runs" / "b1"
    (batch_dir / "r0").mkdir(parents=True)
    # hms-a completed in an earlier session; only hms-b is left to run.
    write_report_json(make_report(scenario_id="hms-a"), batch_dir / "r0" / "report.json")
    skipped: list[str] = []
    with hms_server() as hms:
        _book(hms, STRAY)  # what the interrupted session left in the HMS
        async with fake_agent(FakeBehaviour()) as url:
            results, _ = await run_batch(
                [first, second],
                url,
                ["clean"],
                runs_dir=base / "runs",
                engine=FakeEngine(),
                cache_dir=base / "cache",
                gap_s=0.0,
                resume=batch_dir,
                on_skip=lambda sid, _preset: skipped.append(sid),
                adapter=MockHmsAdapter(hms),
            )
        assert _appointments(hms) == []
    assert skipped == ["hms-a"]
    ((report, _),) = results
    assert report.scenario_id == "hms-b"
    assert report.task_success is not None
    assert report.task_success.diff == [EXPECTED]


def _invoke(base: Path, agent: str, hms: str):
    (scenario,) = _scenarios(base, "hms-cli")
    args = [
        "run",
        str(scenario),
        "--agent",
        agent,
        "--hms",
        hms,
        "--cache-dir",
        str(base / "cache"),
        "--runs-dir",
        str(base / "runs"),
        "--no-judge",
    ]
    return CliRunner().invoke(app, args)


@pytest.fixture(autouse=True)
def _fake_engine(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli, "make_engine", lambda: FakeEngine())


def test_preflight_fails_when_hms_unreachable(base: Path) -> None:
    closed = f"http://127.0.0.1:{_free_port()}"
    result = _invoke(base, "ws://127.0.0.1:1", closed)
    assert result.exit_code == 2, result.output
    assert closed in result.output
    assert not (base / "runs").exists()


def test_report_json_holds_task_success(base: Path) -> None:
    with (
        hms_server() as hms,
        background_agent(
            FakeBehaviour(transcripts=["one", "two"], agent_info={"name": "bot"})
        ) as url,
    ):
        result = _invoke(base, url, hms)
    assert result.exit_code == 0, result.output
    (run_dir,) = list((base / "runs").iterdir())
    report = json.loads((run_dir / "report.json").read_text(encoding="utf-8"))
    assert report["status"] == "completed"
    assert report["task_success"]["status"] == "fail"
    assert report["task_success"]["diff"] == [EXPECTED]
    backend = "agent does not report an HMS backend; its bookings may not reach the HMS"
    assert backend in report["warnings"]
