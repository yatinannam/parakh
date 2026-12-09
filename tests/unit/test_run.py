import json
import math
import subprocess
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any, cast

import httpx
import pytest

from parakh import batch as batch_module
from parakh import run as run_module
from parakh.adapters.base import AdapterError, EndStateAdapter
from parakh.caller.driver import CallResult, CallStatus
from parakh.caller.pacer import JitterStats
from parakh.hms.seed import load_seed
from parakh.judge.providers import load_config
from parakh.judge.runner import JudgeRunner
from parakh.report import build as build_module
from parakh.report.agent_checks import agent_warnings
from parakh.report.build import _git_sha, build_report
from parakh.report.metrics import ttfb_ms as _ttfb_ms
from parakh.report.model import (
    JitterModel,
    JudgeReport,
    LatencyStatsModel,
    Metrics,
    Report,
    TaskResult,
    write_report_json,
)
from parakh.run import exit_code, run_batch, run_scenario
from parakh.scenario import Scenario, ScenarioError
from parakh.score.wer import NO_TRANSCRIPT_REASON
from parakh.transport.ws import redact_url, redact_urls
from tests.fakes import FakeEngine, make_report


def test_ttfb_ms_converts_and_skips_malformed():
    data: dict[str, Any] = {
        "ttfb": [
            {"value": 0.25},
            {"value": 1},
            {"value": True},
            {"value": "0.3"},
            {"value": math.nan},
            {"value": math.inf},
            {"value": -0.1},
            {"processor": "x"},
            "junk",
            None,
        ]
    }
    assert _ttfb_ms(data) == [250.0, 1000.0]
    assert _ttfb_ms({"ttfb": "nope"}) == []
    assert _ttfb_ms({}) == []
    assert _ttfb_ms(None) == []


def _report(status: str, unreliable: bool = False) -> Report:
    return Report(
        parakh_version="0",
        git_sha=None,
        run_id="r",
        created_at="t",
        scenario_id="s",
        scenario_title="s",
        language="en",
        preset="clean",
        seed=None,
        agent_url="ws://h",
        agent_info={},
        status=status,
        timing_unreliable=unreliable,
        jitter=JitterModel(n=0, p50_ms=0, p99_ms=0, max_ms=0),
        cpu_max_percent=0,
        turns=[],
        metrics=Metrics(
            latency=LatencyStatsModel(n=0, p50_ms=None, p90_ms=None, p95_ms=None, max_ms=None),
            strict_wer=None,
            loose_wer=None,
            loose_cer=None,
            wer_reason=None,
        ),
        warnings=[],
    )


@pytest.mark.parametrize(
    ("status", "code"),
    [
        ("completed", 0),
        ("agent_hung_up_early", 1),
        ("turn_timeout", 2),
        ("call_timeout", 2),
        ("agent_disconnected", 2),
        ("agent_unreachable", 2),
        ("protocol_error", 2),
        ("internal_error", 2),
        ("interrupted", 2),
    ],
)
def test_exit_code_by_status(status: str, code: int):
    assert exit_code(_report(status)) == code


def test_exit_code_timing_unreliable_is_2_even_when_completed():
    assert exit_code(_report("completed", unreliable=True)) == 2


def test_git_sha_none_when_git_fails(monkeypatch: pytest.MonkeyPatch):
    def boom(*_a: Any, **_k: Any):
        raise FileNotFoundError("git")

    monkeypatch.setattr(subprocess, "run", boom)
    assert _git_sha() is None
    monkeypatch.setattr(
        subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 128, b"", b"fatal")
    )
    assert _git_sha() is None


def test_greeting_items_are_dropped_not_given_to_turn_0():
    scenario = Scenario.model_validate(
        {
            "schema_version": 1,
            "id": "s",
            "title": "s",
            "language": "en",
            "domain": "d",
            "clock": "2026-11-19T10:00:00+05:30",
            "caller": {"voice": "v"},
            "turns": [{"say": "one"}, {"say": "two"}],
        }
    )
    jitter = JitterStats(n=0, p50_ms=0.0, p99_ms=0.0, max_ms=0.0)
    result = CallResult("completed", Path("."), 2, jitter, False, 0.0, {}, [])
    events: list[dict[str, Any]] = [
        {"kind": "bot_output", "t_ms": 100.0, "text": "hello greeting"},
        {"kind": "agent_metrics", "t_ms": 110.0, "data": {"ttfb": [{"value": 0.5}]}},
        {"kind": "caller_turn_start", "t_ms": 1000.0, "turn": 0},
        {"kind": "bot_output", "t_ms": 1500.0, "text": "reply one"},
        {"kind": "agent_metrics", "t_ms": 1510.0, "data": {"ttfb": [{"value": 0.2}]}},
        {"kind": "caller_turn_start", "t_ms": 3000.0, "turn": 1},
    ]
    report = build_report(scenario, result, events, run_id="r", agent_url="ws://h", preset="clean")
    assert report.turns[0].agent_text == "reply one"
    assert report.turns[0].agent_ttfb_ms == [200.0]
    assert report.turns[1].agent_text == ""


def test_redact_url():
    assert redact_url("wss://user:pw@h.example:8443/ws?token=abc#x") == "wss://h.example:8443/ws"
    assert redact_url("ws://h.example") == "ws://h.example"


def _three_turn_scenario() -> Scenario:
    return Scenario.model_validate(
        {
            "schema_version": 1,
            "id": "s",
            "title": "s",
            "language": "en",
            "domain": "d",
            "clock": "2026-11-19T10:00:00+05:30",
            "caller": {"voice": "v"},
            "turns": [{"say": "one two"}, {"say": "three four"}, {"say": "five"}],
        }
    )


def _wer_report(events: list[dict[str, Any]]) -> Report:
    jitter = JitterStats(n=0, p50_ms=0.0, p99_ms=0.0, max_ms=0.0)
    result = CallResult("turn_timeout", Path("."), 2, jitter, False, 0.0, {}, [])
    return build_report(
        _three_turn_scenario(), result, events, run_id="r", agent_url="ws://h", preset="clean"
    )


def test_reached_turn_with_empty_transcript_has_wer_1():
    # EC-46: an empty hypothesis gives WER 1.0. The agent exposes a transcript (turn 0
    # has one), so turn 1, reached but unheard, is a full miss, not "no data".
    events: list[dict[str, Any]] = [
        {"kind": "caller_turn_start", "t_ms": 1000.0, "turn": 0},
        {"kind": "caller_transcript", "t_ms": 1800.0, "text": "one two", "final": True},
        {"kind": "caller_turn_start", "t_ms": 3000.0, "turn": 1},
    ]
    report = _wer_report(events)
    assert (report.turns[0].strict_wer, report.turns[0].loose_wer) == (0.0, 0.0)
    assert (report.turns[1].strict_wer, report.turns[1].loose_wer) == (1.0, 1.0)
    assert report.turns[1].transcript == ""
    # Turn 2 was never reached: no WER.
    assert (report.turns[2].strict_wer, report.turns[2].loose_wer) == (None, None)
    assert report.turns[2].latency_reason == "turn not reached"
    assert report.metrics.wer_reason is None


def test_no_caller_transcript_at_all_keeps_wer_null_with_reason():
    events: list[dict[str, Any]] = [
        {"kind": "caller_turn_start", "t_ms": 1000.0, "turn": 0},
        {"kind": "caller_turn_start", "t_ms": 3000.0, "turn": 1},
    ]
    report = _wer_report(events)
    assert all(t.strict_wer is None and t.loose_wer is None for t in report.turns)
    assert report.metrics.wer_reason == NO_TRANSCRIPT_REASON


def test_redact_urls_in_free_text():
    text = "failed: https://u:pw@api.example/v1/x?key=SECRET and ws://h:1/p#frag, done"
    assert redact_urls(text) == "failed: https://api.example/v1/x and ws://h:1/p, done"
    assert redact_urls("no url here") == "no url here"


_SCENARIO_YAML = """\
schema_version: 1
id: run-int-01
title: Interrupt
language: en
domain: clinic
clock: "2026-11-19T10:00:00+05:30"
caller:
  voice: v
turns:
  - say: "one two"
  - say: "three four"
"""


def _setup(tmp_path: Path) -> tuple[Path, Path, Path]:
    base = tmp_path / "dir with space"
    base.mkdir()
    scenario = base / "s.yaml"
    scenario.write_text(_SCENARIO_YAML, encoding="utf-8")
    return scenario, base / "runs", base / "cache"


def _write_events(run_dir: Path, events: list[dict[str, Any]]) -> None:
    run_dir.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(e) for e in events]
    (run_dir / "events.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")


async def _interrupted(scenario: Path, runs: Path, cache: Path, preset: str = "clean") -> None:
    await run_scenario(
        scenario,
        "ws://127.0.0.1:1",
        preset=preset,
        runs_dir=runs,
        engine=FakeEngine(),
        cache_dir=cache,
    )


async def test_interrupt_writes_partial_report(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    scenario, runs, cache = _setup(tmp_path)

    async def fake_run_call(_url: str, _scn: Scenario, _clips: Any, run_dir: Path, **_k: Any):
        _write_events(
            run_dir,
            [
                {"kind": "call_start", "t_ms": 0.0},
                {"kind": "agent_info", "t_ms": 1.0, "info": {"name": "bot"}},
                {"kind": "warning", "t_ms": 2.0, "message": "cpu high"},
                {"kind": "caller_turn_start", "t_ms": 100.0, "turn": 0},
                {"kind": "caller_speech_end", "t_ms": 600.0, "turn": 0},
                {"kind": "agent_audio", "t_ms": 900.0, "dbfs": -10.0, "duration_ms": 20},
                {"kind": "caller_transcript", "t_ms": 1000.0, "text": "one two", "final": True},
            ],
        )
        raise KeyboardInterrupt

    monkeypatch.setattr(run_module, "run_call", fake_run_call)
    with pytest.raises(KeyboardInterrupt):
        await _interrupted(scenario, runs, cache)
    (run_dir,) = list(runs.iterdir())
    data = json.loads((run_dir / "report.json").read_text(encoding="utf-8"))
    assert data["status"] == "interrupted"
    assert data["turns"][0]["transcript"] == "one two"
    assert data["turns"][0]["latency_ms"] is not None
    assert data["turns"][1]["latency_reason"] == "turn not reached"
    assert data["agent_info"] == {"name": "bot"}
    assert data["warnings"] == ["cpu high", "interrupted by the user"]
    assert (run_dir / "report.html").exists()


async def test_interrupt_before_events_writes_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    scenario, runs, cache = _setup(tmp_path)

    async def fake_run_call(*_a: Any, **_k: Any):
        raise KeyboardInterrupt

    monkeypatch.setattr(run_module, "run_call", fake_run_call)
    with pytest.raises(KeyboardInterrupt):
        await _interrupted(scenario, runs, cache)
    (run_dir,) = list(runs.iterdir())
    data = json.loads((run_dir / "report.json").read_text(encoding="utf-8"))
    assert data["status"] == "interrupted"
    assert data["warnings"] == ["interrupted by the user"]


async def test_interrupt_survives_report_write_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    scenario, runs, cache = _setup(tmp_path)

    async def fake_run_call(*_a: Any, **_k: Any):
        raise KeyboardInterrupt

    def bad_write(*_a: Any, **_k: Any):
        raise OSError("disk full")

    monkeypatch.setattr(run_module, "run_call", fake_run_call)
    monkeypatch.setattr(run_module, "_write", bad_write)
    with pytest.raises(KeyboardInterrupt):
        await _interrupted(scenario, runs, cache)


async def test_on_start_called_once_with_run_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    scenario, runs, cache = _setup(tmp_path)
    seen: list[Path] = []

    async def fake_run_call(_url: str, _scn: Scenario, _clips: Any, run_dir: Path, **_k: Any):
        assert seen == [run_dir]
        _write_events(run_dir, [{"kind": "call_start", "t_ms": 0.0}])
        jitter = JitterStats(n=0, p50_ms=0.0, p99_ms=0.0, max_ms=0.0)
        return CallResult("completed", run_dir, 0, jitter, False, 0.0, {}, [])

    monkeypatch.setattr(run_module, "run_call", fake_run_call)
    _report_obj, run_dir = await run_scenario(
        scenario,
        "ws://127.0.0.1:1",
        runs_dir=runs,
        engine=FakeEngine(),
        cache_dir=cache,
        on_start=seen.append,
    )
    assert seen == [run_dir]


def test_git_sha_none_outside_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    root = tmp_path / "no git here"
    root.mkdir()
    monkeypatch.setattr(build_module, "_REPO_ROOT", root)

    def boom(*_a: Any, **_k: Any):
        raise AssertionError("git must not run outside a repo")

    monkeypatch.setattr(subprocess, "run", boom)
    assert _git_sha() is None


def test_git_sha_none_on_timeout(monkeypatch: pytest.MonkeyPatch):
    seen: dict[str, Any] = {}

    def slow(*_a: Any, **kwargs: Any):
        seen.update(kwargs)
        raise subprocess.TimeoutExpired("git", 5)

    monkeypatch.setattr(subprocess, "run", slow)
    monkeypatch.setattr(build_module, "_installed_from_repo", lambda: True)
    assert _git_sha() is None
    assert seen["timeout"] == 5


async def test_unsupported_agent_rate_rejected(tmp_path: Path):
    scenario, runs, cache = _setup(tmp_path)
    with pytest.raises(ValueError, match="agent_rate"):
        await run_scenario(
            scenario,
            "ws://127.0.0.1:1",
            runs_dir=runs,
            agent_rate=16001,
            engine=FakeEngine(),
            cache_dir=cache,
        )
    assert not runs.exists() or not list(runs.iterdir())


# Batch runs: run_scenario is replaced by a recorder that returns fixture reports.


def _batch_fake(
    monkeypatch: pytest.MonkeyPatch,
    statuses: list[str] | None = None,
    interrupt_at: int = -1,
    error_at: int = -1,
    error: Exception | None = None,
) -> list[tuple[str, str, Path]]:
    calls: list[tuple[str, str, Path]] = []

    async def fake(path: Path, _url: str, *, preset: str, runs_dir: Path, **_k: Any):
        n = len(calls)
        calls.append((path.stem, preset, runs_dir))
        status = statuses[n] if statuses else "completed"
        report = make_report(scenario_id=path.stem, preset=preset, status=status, run_id=f"r{n}")
        if n == error_at and error is not None:
            raise error  # before the call starts: no run dir, no report
        run_dir = runs_dir / f"r{n}"
        run_dir.mkdir(parents=True)
        if n == interrupt_at:
            report = make_report(scenario_id=path.stem, preset=preset, status="interrupted")
            write_report_json(report, run_dir / "report.json")
            raise KeyboardInterrupt
        write_report_json(report, run_dir / "report.json")
        return report, run_dir

    monkeypatch.setattr(run_module, "run_scenario", fake)
    return calls


def _scenario_files(base: Path, names: tuple[str, ...]) -> list[Path]:
    files: list[Path] = []
    for name in names:
        path = base / f"{name}.yaml"
        path.write_text(_SCENARIO_YAML.replace("run-int-01", f"{name}-01"), encoding="utf-8")
        files.append(path)
    return files


async def _batch(
    tmp_path: Path,
    presets: list[str],
    names: tuple[str, ...] = ("s1", "s2"),
    on_batch: Callable[[Path], None] | None = None,
    gap_s: float = 0.0,
    on_done: Callable[[Report, Path], None] | None = None,
    on_warning: Callable[[str], None] | None = None,
):
    base = tmp_path / "dir with space"
    base.mkdir(exist_ok=True)
    return await run_batch(
        _scenario_files(base, names),
        "ws://127.0.0.1:1",
        presets,
        runs_dir=base / "runs",
        agent_rate=16000,
        engine=FakeEngine(),
        cache_dir=base / "cache",
        on_batch=on_batch,
        on_done=on_done,
        on_warning=on_warning,
        gap_s=gap_s,
    )


async def test_batch_runs_presets_back_to_back(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    calls = _batch_fake(monkeypatch)
    results, batch_dir = await _batch(tmp_path, ["clean", "phone"])
    assert [(s, p) for s, p, _ in calls] == [
        ("s1", "clean"),
        ("s1", "phone"),
        ("s2", "clean"),
        ("s2", "phone"),
    ]
    assert batch_dir is not None
    assert all(d == batch_dir for _, _, d in calls)
    assert len(batch_dir.name) == 8
    assert (batch_dir / "compare.html").exists()
    assert (batch_dir / "compare.json").exists()
    assert len(results) == 4


async def test_single_run_has_no_batch_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    calls = _batch_fake(monkeypatch)
    results, batch_dir = await _batch(tmp_path, ["clean"], names=("s1",))
    assert batch_dir is None
    assert calls[0][2] == tmp_path / "dir with space" / "runs"
    assert len(results) == 1
    assert not list((tmp_path / "dir with space" / "runs").glob("compare.*"))


async def test_batch_continues_after_failed_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    calls = _batch_fake(monkeypatch, statuses=["completed", "agent_unreachable", "completed"])
    results, batch_dir = await _batch(tmp_path, ["clean", "phone", "bad_line"], names=("s1",))
    assert len(calls) == 3
    assert batch_dir is not None
    rows = json.loads((batch_dir / "compare.json").read_text(encoding="utf-8"))["rows"]
    assert len(rows) == 3
    assert "agent_unreachable" in [r["status"] for r in rows]
    assert [r.status for r, _ in results] == ["completed", "agent_unreachable", "completed"]


async def test_batch_interrupt_writes_compare_for_finished_runs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    calls = _batch_fake(monkeypatch, interrupt_at=1)
    with pytest.raises(KeyboardInterrupt):
        await _batch(tmp_path, ["clean", "phone"])
    assert len(calls) == 2
    batch_dir = calls[0][2]
    rows = json.loads((batch_dir / "compare.json").read_text(encoding="utf-8"))["rows"]
    assert sorted(r["status"] for r in rows) == ["completed", "interrupted"]
    assert (batch_dir / "compare.html").exists()


@pytest.mark.parametrize("error", [ValueError("bad preset"), ScenarioError("bad scenario")])
async def test_batch_pre_call_error_writes_compare_for_finished_runs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: Exception
):
    calls = _batch_fake(monkeypatch, error_at=1, error=error)
    seen: list[Path] = []
    with pytest.raises(type(error)):
        await _batch(tmp_path, ["clean", "phone"], on_batch=seen.append)
    assert len(calls) == 2
    batch_dir = calls[0][2]
    assert seen == [batch_dir]
    rows = json.loads((batch_dir / "compare.json").read_text(encoding="utf-8"))["rows"]
    assert [r["status"] for r in rows] == ["completed"]
    assert (batch_dir / "compare.html").exists()


async def test_single_run_does_not_call_on_batch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    _batch_fake(monkeypatch)
    seen: list[Path] = []
    await _batch(tmp_path, ["clean"], names=("s1",), on_batch=seen.append)
    assert seen == []


async def test_batch_pauses_between_runs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    # The agent may still be finishing the previous call (a segment its VAD was hearing
    # when the caller hung up); the pause lets that land before the next caller connects.
    _batch_fake(monkeypatch)
    sleeps: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        sleeps.append(seconds)

    monkeypatch.setattr(run_module.asyncio, "sleep", fake_sleep)
    base = tmp_path / "dir with space"
    base.mkdir()
    # No gap_s argument: the CLI relies on the default, so the default is what is pinned.
    await run_batch(
        _scenario_files(base, ("s1", "s2")),
        "ws://127.0.0.1:1",
        ["clean", "phone"],
        runs_dir=base / "runs",
        engine=FakeEngine(),
        cache_dir=base / "cache",
    )
    assert sleeps == [3.0, 3.0, 3.0]  # 4 runs, 3 gaps, none before the first or after the last


async def test_interrupt_partial_report_keeps_seed_and_degradation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    scenario, runs, cache = _setup(tmp_path)

    async def fake_run_call(_url: str, _scn: Scenario, _clips: Any, run_dir: Path, **_k: Any):
        _write_events(
            run_dir,
            [
                {"kind": "call_start", "t_ms": 0.0},
                {"kind": "caller_turn_start", "t_ms": 100.0, "turn": 0},
            ],
        )
        raise KeyboardInterrupt

    monkeypatch.setattr(run_module, "run_call", fake_run_call)
    with pytest.raises(KeyboardInterrupt):
        await _interrupted(scenario, runs, cache, "phone_lossy")
    (run_dir,) = list(runs.iterdir())
    data = json.loads((run_dir / "report.json").read_text(encoding="utf-8"))
    assert data["status"] == "interrupted"
    assert data["preset"] == "phone_lossy"
    assert isinstance(data["seed"], int)
    assert data["turns"][0]["degradation"]["frames"] > 0
    assert data["turns"][1]["degradation"] is None


# preflight

_BAD_YAML = "schema_version: 1\nid: bad\n"


class _FailOnTextEngine(FakeEngine):
    async def synthesize(self, text: str, voice: str, rate: str, pitch: str) -> bytes:
        if text == "three four":
            raise RuntimeError("engine down")
        return await super().synthesize(text, voice, rate, pitch)


def _recording_run_call(monkeypatch: pytest.MonkeyPatch) -> list[Path]:
    calls: list[Path] = []

    async def fake_run_call(_url: str, _scn: Scenario, _clips: Any, run_dir: Path, **_k: Any):
        calls.append(run_dir)
        raise AssertionError("no call expected")

    monkeypatch.setattr(run_module, "run_call", fake_run_call)
    return calls


async def test_preflight_rejects_bad_scenario_before_any_call(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    base = tmp_path / "s p"
    base.mkdir()
    good = _scenario_files(base, ("good",))[0]
    bad = base / "bad.yaml"
    bad.write_text(_BAD_YAML, encoding="utf-8")
    calls = _recording_run_call(monkeypatch)
    with pytest.raises(ScenarioError, match="bad.yaml"):
        await run_batch(
            [good, bad],
            "ws://127.0.0.1:1",
            ["clean"],
            runs_dir=base / "runs",
            engine=FakeEngine(),
            cache_dir=base / "cache",
        )
    assert calls == []
    assert not (base / "runs").exists()


async def test_preflight_builds_all_clips_first(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    base = tmp_path / "s p"
    base.mkdir()
    first, second = _scenario_files(base, ("a", "b"))
    # The second scenario alone carries the text the engine refuses.
    second.write_text(second.read_text(encoding="utf-8").replace("one two", "three four"), "utf-8")
    calls = _recording_run_call(monkeypatch)
    with pytest.raises(RuntimeError, match="engine down"):
        await run_batch(
            [first, second],
            "ws://127.0.0.1:1",
            ["clean"],
            runs_dir=base / "runs",
            engine=_FailOnTextEngine(),
            cache_dir=base / "cache",
        )
    assert calls == []
    assert not (base / "runs").exists()


async def test_preflight_builds_babble_once_for_noise_presets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    order: list[str] = []
    seen: list[Any] = []

    async def fake_noise_track(spec: Any, seed: int, _cache: Any, _engine: Any):
        order.append("noise")
        seen.append((spec.noise.kind, seed))

    monkeypatch.setattr(batch_module, "noise_track", fake_noise_track)
    _batch_fake(monkeypatch)
    inner = run_module.run_scenario

    async def tracking(*a: Any, **k: Any):
        order.append("run")
        return await inner(*a, **k)

    monkeypatch.setattr(run_module, "run_scenario", tracking)
    await _batch(tmp_path, ["clean", "phone_noisy"], names=("s1",))
    assert order == ["noise", "run", "run"]
    assert seen == [("babble", 0)]


async def test_on_done_called_per_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    _batch_fake(monkeypatch)
    done: list[tuple[str, bool]] = []

    def on_done(report: Report, run_dir: Path) -> None:
        done.append((report.run_id, (run_dir / "report.json").exists()))

    await _batch(tmp_path, ["clean", "phone"], names=("s1",), on_done=on_done)
    assert done == [("r0", True), ("r1", True)]
    single: list[str] = []
    await _batch(tmp_path, ["clean"], names=("s1",), on_done=lambda r, _d: single.append(r.run_id))
    assert len(single) == 1


async def test_comparison_write_error_does_not_stop_batch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    calls = _batch_fake(monkeypatch)

    def bad_write(*_a: Any, **_k: Any):
        raise OSError("disk full")

    monkeypatch.setattr(batch_module, "write_comparison", bad_write)
    warnings: list[str] = []
    results, _ = await _batch(
        tmp_path, ["clean", "phone", "bad_line"], names=("s1",), on_warning=warnings.append
    )
    assert len(calls) == 3
    assert len(results) == 3
    assert warnings
    assert all(w.startswith("could not write the comparison") for w in warnings)


def _stamped(report: Report, created_at: str) -> Report:
    return report.model_copy(update={"created_at": created_at})


async def test_resume_skips_completed_and_supersedes_stale(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    base = tmp_path / "dir with space"
    base.mkdir()
    batch = base / "runs" / "abcd1234"
    for run_id, preset, status in (
        ("old1", "clean", "turn_timeout"),
        ("old2", "phone", "completed"),
    ):
        run_dir = batch / run_id
        run_dir.mkdir(parents=True)
        report = make_report(scenario_id="a-01", preset=preset, status=status, run_id=run_id)
        write_report_json(_stamped(report, "2026-11-20T10:00:00+00:00"), run_dir / "report.json")
    calls: list[tuple[str, str, Path]] = []

    async def fake(path: Path, _url: str, *, preset: str, runs_dir: Path, **_k: Any):
        calls.append((path.stem, preset, runs_dir))
        report = _stamped(
            make_report(scenario_id="a-01", preset=preset, run_id="new1"),
            "2026-11-23T10:00:00+00:00",
        )
        run_dir = runs_dir / "new1"
        run_dir.mkdir()
        write_report_json(report, run_dir / "report.json")
        return report, run_dir

    monkeypatch.setattr(run_module, "run_scenario", fake)
    skipped: list[tuple[str, str]] = []
    done: list[str] = []
    results, batch_dir = await run_batch(
        _scenario_files(base, ("a",)),
        "ws://127.0.0.1:1",
        ["clean", "phone"],
        runs_dir=base / "runs",
        engine=FakeEngine(),
        cache_dir=base / "cache",
        gap_s=0.0,
        resume=batch,
        on_skip=lambda sid, preset: skipped.append((sid, preset)),
        on_done=lambda r, _d: done.append(r.preset),
    )
    assert calls == [("a", "clean", batch)]
    assert batch_dir == batch
    assert skipped == [("a-01", "phone")]
    assert done == ["clean"]
    assert [r.preset for r, _ in results] == ["clean"]
    rows = json.loads((batch / "compare.json").read_text(encoding="utf-8"))["rows"]
    assert sorted((r["preset"], r["run_id"]) for r in rows) == [
        ("clean", "new1"),
        ("phone", "old2"),
    ]


async def test_resume_with_nothing_left_writes_comparison(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    base = tmp_path / "dir with space"
    base.mkdir()
    batch = base / "runs" / "abcd1234"
    (batch / "old1").mkdir(parents=True)
    report = make_report(scenario_id="a-01", preset="clean", run_id="old1")
    write_report_json(report, batch / "old1" / "report.json")
    (batch / "bad").mkdir()
    (batch / "bad" / "report.json").write_text("{", encoding="utf-8")
    calls = _batch_fake(monkeypatch)
    warnings: list[str] = []
    results, batch_dir = await run_batch(
        _scenario_files(base, ("a",)),
        "ws://127.0.0.1:1",
        ["clean"],
        runs_dir=base / "runs",
        engine=FakeEngine(),
        cache_dir=base / "cache",
        resume=batch,
        on_warning=warnings.append,
    )
    assert calls == []
    assert results == []
    assert batch_dir == batch
    assert (batch / "compare.html").is_file()
    assert len(warnings) == 1
    assert "unreadable" in warnings[0]


async def test_resume_rejects_non_batch_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    calls = _batch_fake(monkeypatch)
    base = tmp_path / "dir with space"
    base.mkdir()
    for target in (base / "missing", base):
        with pytest.raises(ValueError, match="not a batch directory"):
            await run_batch(
                _scenario_files(base, ("a",)),
                "ws://127.0.0.1:1",
                ["clean"],
                runs_dir=base / "runs",
                engine=FakeEngine(),
                cache_dir=base / "cache",
                resume=target,
            )
    assert calls == []


# --- judge wiring -------------------------------------------------------------------------


class _FakeJudge:
    def __init__(self, result: JudgeReport | BaseException) -> None:
        self.result = result
        self.calls = 0

    async def judge(self, _report: Report, *, force: bool = False) -> JudgeReport:
        self.calls += 1
        if isinstance(self.result, BaseException):
            raise self.result
        return self.result


def _call_result(status: str, run_dir: Path) -> CallResult:
    jitter = JitterStats(n=0, p50_ms=0.0, p99_ms=0.0, max_ms=0.0)
    return CallResult(cast(CallStatus, status), run_dir, 0, jitter, False, 0.0, {}, [])


def _patch_call(monkeypatch: pytest.MonkeyPatch, status: str) -> None:
    async def fake_run_call(_url: str, _scn: Scenario, _clips: Any, run_dir: Path, **_k: Any):
        _write_events(run_dir, [{"kind": "call_start", "t_ms": 0.0}])
        return _call_result(status, run_dir)

    monkeypatch.setattr(run_module, "run_call", fake_run_call)


async def _run_with(tmp_path: Path, judge: _FakeJudge | JudgeRunner | None) -> tuple[Report, Path]:
    scenario, runs, cache = _setup(tmp_path)
    return await run_scenario(
        scenario,
        "ws://127.0.0.1:1",
        runs_dir=runs,
        engine=FakeEngine(),
        cache_dir=cache,
        judge=cast("JudgeRunner | None", judge),
    )


_OK = JudgeReport(status="ok", provider="groq", model="m", prompt_version="v1")


async def test_judge_runs_after_scoring(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    _patch_call(monkeypatch, "completed")
    fake = _FakeJudge(_OK)
    report, run_dir = await _run_with(tmp_path, fake)
    assert fake.calls == 1
    data = json.loads((run_dir / "report.json").read_text(encoding="utf-8"))
    assert data["judge"]["status"] == "ok"
    assert report.judge == _OK
    assert "Judge (advisory)" in (run_dir / "report.html").read_text(encoding="utf-8")


async def test_no_judge_leaves_judge_null(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    _patch_call(monkeypatch, "completed")
    report, run_dir = await _run_with(tmp_path, None)
    assert report.judge is None
    data = json.loads((run_dir / "report.json").read_text(encoding="utf-8"))
    assert data["judge"] is None
    assert "Judge (advisory)" not in (run_dir / "report.html").read_text(encoding="utf-8")


async def test_unreachable_run_is_not_judged(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    _patch_call(monkeypatch, "agent_unreachable")
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(500)

    real = JudgeRunner(
        load_config(),
        {"GROQ_API_KEY": "not-a-real-key"},
        cache_dir=tmp_path / "judge cache",
        quota_dir=tmp_path / "quota dir",
        transport=httpx.MockTransport(handler),
    )
    report, run_dir = await _run_with(tmp_path, real)
    assert report.status == "agent_unreachable"
    assert report.judge is not None
    assert report.judge.status == "skipped"
    assert report.judge.reason == "nothing to judge"
    assert seen == []
    data = json.loads((run_dir / "report.json").read_text(encoding="utf-8"))
    assert data["judge"]["reason"] == "nothing to judge"


async def test_judge_error_keeps_status_and_exit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    _patch_call(monkeypatch, "completed")
    bad = JudgeReport(status="judge_error", prompt_version="v1", reason="groq: HTTP 500")
    report, _ = await _run_with(tmp_path, _FakeJudge(bad))
    assert report.status == "completed"
    assert report.judge is not None and report.judge.status == "judge_error"
    assert exit_code(report) == 0


async def test_judge_crash_is_contained(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    _patch_call(monkeypatch, "completed")
    report, run_dir = await _run_with(tmp_path, _FakeJudge(RuntimeError("boom")))
    assert report.status == "completed"
    assert exit_code(report) == 0
    data = json.loads((run_dir / "report.json").read_text(encoding="utf-8"))
    assert data["status"] == "completed"
    assert data["judge"]["status"] == "judge_error"
    assert data["judge"]["reason"] == "internal: RuntimeError"
    assert data["judge"]["prompt_version"] == load_config().prompt_version


async def test_interrupt_during_judge_still_writes_report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    _patch_call(monkeypatch, "completed")
    with pytest.raises(KeyboardInterrupt):
        await _run_with(tmp_path, _FakeJudge(KeyboardInterrupt()))
    (run_dir,) = list((tmp_path / "dir with space" / "runs").iterdir())
    data = json.loads((run_dir / "report.json").read_text(encoding="utf-8"))
    assert data["status"] == "completed"
    assert data["judge"] is None


async def test_run_batch_passes_judge_through(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    scenario, runs, cache = _setup(tmp_path)
    seen: list[Any] = []

    async def fake(_p: Path, _u: str, *, runs_dir: Path, judge: Any = None, **_k: Any):
        seen.append(judge)
        report = make_report(run_id="r1")
        runs_dir.mkdir(parents=True, exist_ok=True)
        return report, runs_dir / "r1"

    monkeypatch.setattr(run_module, "run_scenario", fake)
    marker = cast("JudgeRunner", object())
    await run_batch(
        [scenario],
        "ws://127.0.0.1:1",
        ["clean"],
        runs_dir=runs,
        engine=FakeEngine(),
        cache_dir=cache,
        judge=marker,
    )
    assert seen == [marker]


async def test_resume_reruns_completed_run_with_unreliable_timing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    base = tmp_path / "dir with space"
    base.mkdir()
    batch = base / "runs" / "abcd1234"
    run_dir = batch / "old1"
    run_dir.mkdir(parents=True)
    report = make_report(scenario_id="a-01", preset="clean", status="completed", run_id="old1")
    report = report.model_copy(update={"timing_unreliable": True})
    write_report_json(report, run_dir / "report.json")
    calls: list[str] = []

    async def fake(path: Path, _url: str, *, preset: str, runs_dir: Path, **_k: Any):
        calls.append(preset)
        new = make_report(scenario_id="a-01", preset=preset, run_id="new1")
        d = runs_dir / "new1"
        d.mkdir()
        write_report_json(new, d / "report.json")
        return new, d

    monkeypatch.setattr(run_module, "run_scenario", fake)
    await run_batch(
        _scenario_files(base, ("a",)),
        "ws://127.0.0.1:1",
        ["clean"],
        runs_dir=base / "runs",
        engine=FakeEngine(),
        cache_dir=base / "cache",
        gap_s=0.0,
        resume=batch,
    )
    assert calls == ["clean"]


async def test_preflight_rejects_duplicate_scenario_ids(tmp_path: Path):
    base = tmp_path / "s p"
    base.mkdir()
    one, two = _scenario_files(base, ("one", "two"))
    two.write_text(one.read_text(encoding="utf-8"), encoding="utf-8")
    with pytest.raises(ScenarioError, match=r"one\.yaml.*two\.yaml|two\.yaml.*one\.yaml"):
        await run_batch(
            [one, two],
            "ws://127.0.0.1:1",
            ["clean"],
            runs_dir=base / "runs",
            engine=FakeEngine(),
            cache_dir=base / "cache",
        )


# --- real recordings (D10) ---------------------------------------------------------------


def _record(base: Path, ids: tuple[str, ...] = ("run-int-01",)) -> Path:
    """data/real-style folder with a recording for both turns of the test scenario."""
    root = base / "real"
    for scenario_id in ids:
        for n in (1, 2):
            path = root / scenario_id / f"turn-{n:02d}.wav"
            path.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(
                ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i"]
                + ["sine=frequency=440:duration=0.5", "-ar", "48000", "-ac", "2", str(path)],
                check=True,
                capture_output=True,
            )
    return root


async def test_real_run_refuses_remote_url(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    scenario, runs, cache = _setup(tmp_path)
    calls = _recording_run_call(monkeypatch)
    engine = FakeEngine()
    with pytest.raises(ValueError, match="real recordings need an agent on this machine"):
        await run_scenario(
            scenario,
            "ws://10.0.0.5:8765",
            runs_dir=runs,
            engine=engine,
            cache_dir=cache,
            real=True,
            real_root=_record(runs.parent),
        )
    assert calls == [] and engine.calls == 0
    assert not runs.exists() and not cache.exists()


async def test_real_run_without_recordings_fails_before_anything_is_written(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    scenario, runs, cache = _setup(tmp_path)
    calls = _recording_run_call(monkeypatch)
    engine = FakeEngine()
    with pytest.raises(ValueError, match=r"no recording for turn 1.*turn-01\.\*"):
        await run_scenario(
            scenario,
            "ws://127.0.0.1:1",
            runs_dir=runs,
            engine=engine,
            cache_dir=cache,
            real=True,
            real_root=runs.parent / "real",
        )
    assert calls == [] and engine.calls == 0 and not runs.exists()


async def test_real_run_skips_judge(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(500)

    judge = JudgeRunner(
        load_config(),
        {"GROQ_API_KEY": "not-a-real-key"},
        cache_dir=tmp_path / "judge cache",
        quota_dir=tmp_path / "quota dir",
        transport=httpx.MockTransport(handler),
    )
    kwargs: dict[str, Any] = {}

    async def fake_run_call(_url: str, _scn: Scenario, _line: Any, run_dir: Path, **k: Any):
        kwargs.update(k)
        _write_events(run_dir, [{"kind": "call_start", "t_ms": 0.0}])
        return _call_result("completed", run_dir)

    monkeypatch.setattr(run_module, "run_call", fake_run_call)
    scenario, runs, cache = _setup(tmp_path)
    engine = FakeEngine()
    report, run_dir = await run_scenario(
        scenario,
        "ws://127.0.0.1:1",
        runs_dir=runs,
        engine=engine,
        cache_dir=cache,
        judge=judge,
        real=True,
        real_root=_record(runs.parent),
    )
    assert kwargs == {"real": True}
    assert engine.calls == 0  # no caller turn went to the TTS engine
    assert seen == []
    assert report.real_audio is True
    assert report.judge is not None and report.judge.status == "skipped"
    assert report.judge.reason == "real recording (D20)"
    data = json.loads((run_dir / "report.json").read_text(encoding="utf-8"))
    assert data["real_audio"] is True
    html = (run_dir / "report.html").read_text(encoding="utf-8")
    assert "Real recording: audio stays on this machine" in html


async def test_real_run_batch_preflight_refuses_remote_url(tmp_path: Path):
    base = tmp_path / "s p"
    base.mkdir()
    files = _scenario_files(base, ("a",))
    with pytest.raises(ValueError, match="real recordings need an agent on this machine"):
        await run_batch(
            files,
            "ws://example.com:1",
            ["clean"],
            runs_dir=base / "runs",
            engine=FakeEngine(),
            cache_dir=base / "cache",
            real=True,
            real_root=base / "real",
        )
    assert not (base / "runs").exists()


def test_real_data_refused_exits_2():
    assert exit_code(_report("real_data_refused")) == 2


def test_report_without_real_audio_field_still_loads():
    data = _report("completed").model_dump()
    del data["real_audio"]
    assert Report.model_validate(data).real_audio is False


# --- HMS reset and task success (M4) ----------------------------------------------------

_HMS_SCENARIO_YAML = """\
schema_version: 1
id: run-hms-01
title: HMS booking
language: en
domain: clinic
clock: "2026-11-19T10:00:00+05:30"
caller:
  voice: v
hms_seed: seed.yaml
turns:
  - say: "one two"
expect:
  hms:
    exact_count: true
    appointments:
      - {doctor_id: dr-rao, date: "2026-11-20", time: "10.30", patient_phone: "098450 12345"}
"""

_SEED_YAML = """\
schema_version: 1
doctors:
  - {id: dr-rao, name: Doctor Rao, specialty: general physician, start: "09:00", end: "12:00"}
"""

_BOOKED = {
    "id": "ap-001",
    "doctor_id": "dr-rao",
    "date": "2026-11-20",
    "time": "10:30",
    "patient_phone": "9845012345",
}
_BACKEND_WARNING = "agent does not report an HMS backend; its bookings may not reach the HMS"
_NO_HMS_WARNING = "task success not scored: no HMS (--hms)"


class _FakeAdapter:
    """Records every call; reset and fetch_state fail when told to."""

    def __init__(
        self,
        state: dict[str, Any] | None = None,
        reset_error: str | None = None,
        state_error: str | None = None,
    ) -> None:
        self.state = state if state is not None else {"clock": "x", "appointments": []}
        self.reset_error = reset_error
        self.state_error = state_error
        self.calls: list[str] = []
        self.resets: list[tuple[dict[str, Any], datetime]] = []

    async def check(self) -> None:
        self.calls.append("check")

    async def reset(self, seed: dict[str, Any], clock: datetime) -> None:
        self.calls.append("reset")
        self.resets.append((seed, clock))
        if self.reset_error is not None:
            raise AdapterError(self.reset_error)

    async def fetch_state(self) -> dict[str, Any]:
        self.calls.append("state")
        if self.state_error is not None:
            raise AdapterError(self.state_error)
        return self.state


def _hms_setup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, text: str = _HMS_SCENARIO_YAML
) -> tuple[Path, Path, Path]:
    base = tmp_path / "hms dir"
    base.mkdir()
    (base / "seed.yaml").write_text(_SEED_YAML, encoding="utf-8")
    scenario = base / "s.yaml"
    scenario.write_text(text, encoding="utf-8")
    monkeypatch.chdir(base)  # hms_seed is relative to the working directory
    return scenario, base / "runs", base / "cache"


def _hms_call(
    monkeypatch: pytest.MonkeyPatch,
    adapter: _FakeAdapter | None = None,
    agent_info: dict[str, Any] | None = None,
    status: str = "completed",
) -> list[list[str]]:
    """Patch run_call; each call records what the adapter had seen when it started."""
    calls: list[list[str]] = []

    async def fake_run_call(_url: str, _scn: Scenario, _line: Any, run_dir: Path, **_k: Any):
        calls.append(list(adapter.calls) if adapter is not None else [])
        _write_events(run_dir, [{"kind": "call_start", "t_ms": 0.0}])
        jitter = JitterStats(n=0, p50_ms=0.0, p99_ms=0.0, max_ms=0.0)
        info = agent_info if agent_info is not None else {"backend": "hms"}
        return CallResult(cast(CallStatus, status), run_dir, 1, jitter, False, 0.0, info, [])

    monkeypatch.setattr(run_module, "run_call", fake_run_call)
    return calls


async def _hms_run(
    scenario: Path, runs: Path, cache: Path, adapter: _FakeAdapter | None
) -> tuple[Report, Path]:
    return await run_scenario(
        scenario,
        "ws://127.0.0.1:1",
        runs_dir=runs,
        engine=FakeEngine(),
        cache_dir=cache,
        adapter=cast("EndStateAdapter | None", adapter),
    )


async def test_task_success_scored_with_adapter(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    scenario, runs, cache = _hms_setup(tmp_path, monkeypatch)
    adapter = _FakeAdapter(state={"clock": "x", "appointments": [_BOOKED]})
    calls = _hms_call(monkeypatch, adapter)
    report, run_dir = await _hms_run(scenario, runs, cache, adapter)
    assert calls == [["reset"]]  # reset before the call, state read after it
    assert adapter.calls == ["reset", "state"]
    ((seed, clock),) = adapter.resets
    assert seed == load_seed(scenario.parent / "seed.yaml").model_dump(mode="json")
    assert clock == datetime.fromisoformat("2026-11-19T10:00:00+05:30")
    assert report.task_success == TaskResult(status="pass")
    assert report.warnings == []
    assert exit_code(report) == 0
    data = json.loads((run_dir / "report.json").read_text(encoding="utf-8"))
    assert data["task_success"] == {"status": "pass", "diff": [], "reason": None}

    adapter.state = {"clock": "x", "appointments": []}
    report, _ = await _hms_run(scenario, runs, cache, adapter)
    assert report.task_success is not None and report.task_success.status == "fail"
    assert report.task_success.diff == ["missing: dr-rao 2026-11-20 10:30 9845012345"]
    assert exit_code(report) == 0  # a failed task alone does not change the exit code


async def test_no_adapter_warns_and_leaves_null(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    scenario, runs, cache = _hms_setup(tmp_path, monkeypatch)
    _hms_call(monkeypatch, agent_info={})
    report, run_dir = await _hms_run(scenario, runs, cache, None)
    assert report.task_success is None
    assert report.warnings == [_NO_HMS_WARNING]  # no backend warning without --hms
    assert exit_code(report) == 0
    data = json.loads((run_dir / "report.json").read_text(encoding="utf-8"))
    assert data["task_success"] is None


async def test_seed_without_expect_resets_and_stays_unscored(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    text = _HMS_SCENARIO_YAML.split("expect:")[0]
    scenario, runs, cache = _hms_setup(tmp_path, monkeypatch, text)
    adapter = _FakeAdapter()
    _hms_call(monkeypatch, adapter)
    report, _ = await _hms_run(scenario, runs, cache, adapter)
    assert adapter.calls == ["reset"]
    assert report.task_success is None
    assert report.warnings == []


async def test_reset_failure_ends_run_hms_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    scenario, runs, cache = _hms_setup(tmp_path, monkeypatch)
    adapter = _FakeAdapter(reset_error="POST http://h/reset: HTTP 500")
    calls = _hms_call(monkeypatch, adapter)
    report, run_dir = await _hms_run(scenario, runs, cache, adapter)
    assert calls == []  # no call was made
    assert adapter.calls == ["reset"]  # and no state was read
    assert report.status == "hms_error"
    assert report.warnings == ["HMS reset failed: POST http://h/reset: HTTP 500"]
    assert report.task_success is None
    assert exit_code(report) == 2
    data = json.loads((run_dir / "report.json").read_text(encoding="utf-8"))
    assert data["status"] == "hms_error"
    assert (run_dir / "report.html").is_file()


async def test_state_read_failure_is_task_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    scenario, runs, cache = _hms_setup(tmp_path, monkeypatch)
    adapter = _FakeAdapter(state_error="GET http://h/state: ReadTimeout")
    _hms_call(monkeypatch, adapter)
    report, _ = await _hms_run(scenario, runs, cache, adapter)
    assert report.status == "completed"
    assert report.task_success is not None and report.task_success.status == "error"
    assert report.task_success.reason is not None
    assert "GET http://h/state: ReadTimeout" in report.task_success.reason
    assert exit_code(report) == 2


async def test_timed_out_call_is_still_scored(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    scenario, runs, cache = _hms_setup(tmp_path, monkeypatch)
    adapter = _FakeAdapter(state={"clock": "x", "appointments": [_BOOKED]})
    _hms_call(monkeypatch, adapter, status="turn_timeout")
    report, _ = await _hms_run(scenario, runs, cache, adapter)
    assert report.status == "turn_timeout"
    assert report.task_success == TaskResult(status="pass")


async def test_interrupted_run_is_not_scored(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    scenario, runs, cache = _hms_setup(tmp_path, monkeypatch)
    adapter = _FakeAdapter()

    async def fake_run_call(*_a: Any, **_k: Any):
        raise KeyboardInterrupt

    monkeypatch.setattr(run_module, "run_call", fake_run_call)
    with pytest.raises(KeyboardInterrupt):
        await _hms_run(scenario, runs, cache, adapter)
    assert adapter.calls == ["reset"]
    (run_dir,) = list(runs.iterdir())
    data = json.loads((run_dir / "report.json").read_text(encoding="utf-8"))
    assert data["status"] == "interrupted"
    assert data["task_success"] is None


def _clock_scenario() -> Scenario:
    return Scenario.model_validate(
        {
            "schema_version": 1,
            "id": "s",
            "title": "s",
            "language": "hi-en",
            "domain": "d",
            "clock": "2026-11-19T10:00:00+05:30",
            "caller": {"voice": "v"},
            "turns": [{"say": "one"}],
        }
    )


async def test_clock_mismatch_warns(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    scenario = _clock_scenario()
    wrong = "agent clock 2026-11-19T09:00:00+05:30 does not match scenario clock"
    assert agent_warnings(scenario, {"clock": "2026-11-19T09:00:00+05:30"}) == [
        f"{wrong} 2026-11-19T10:00:00+05:30"
    ]
    # The same instant in another offset matches; no clock gives no warning.
    assert agent_warnings(scenario, {"clock": "2026-11-19T04:30:00+00:00"}) == []
    assert agent_warnings(scenario, {}) == []
    # A clock without an offset, or not a time at all, cannot match.
    assert len(agent_warnings(scenario, {"clock": "2026-11-19T10:00:00"})) == 1
    assert len(agent_warnings(scenario, {"clock": "tomorrow"})) == 1
    # The language warning lives here too, before the clock one.
    assert agent_warnings(scenario, {"language": "ta", "clock": "2026-11-19T09:00:00+05:30"}) == [
        "agent language ta does not match scenario language hi-en",
        f"{wrong} 2026-11-19T10:00:00+05:30",
    ]

    scenario_path, runs, cache = _hms_setup(tmp_path, monkeypatch)
    adapter = _FakeAdapter(state={"clock": "x", "appointments": [_BOOKED]})
    _hms_call(
        monkeypatch, adapter, agent_info={"backend": "hms", "clock": "2026-11-20T10:00+05:30"}
    )
    report, _ = await _hms_run(scenario_path, runs, cache, adapter)
    assert report.warnings == [
        "agent clock 2026-11-20T10:00+05:30 does not match scenario clock 2026-11-19T10:00:00+05:30"
    ]


async def test_backend_warning(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    scenario, runs, cache = _hms_setup(tmp_path, monkeypatch)
    adapter = _FakeAdapter(state={"clock": "x", "appointments": [_BOOKED]})
    _hms_call(monkeypatch, adapter, agent_info={"name": "bot"})
    report, _ = await _hms_run(scenario, runs, cache, adapter)
    assert report.warnings == [_BACKEND_WARNING]
    _hms_call(monkeypatch, adapter, agent_info={"backend": "memory"})
    report, _ = await _hms_run(scenario, runs, cache, adapter)
    assert report.warnings == [_BACKEND_WARNING]
    _hms_call(monkeypatch, adapter, agent_info={"backend": "hms"})
    report, _ = await _hms_run(scenario, runs, cache, adapter)
    assert report.warnings == []


async def test_batch_goes_on_after_hms_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    scenario, runs, cache = _hms_setup(tmp_path, monkeypatch)
    other = scenario.with_name("t.yaml")
    other.write_text(_HMS_SCENARIO_YAML.replace("run-hms-01", "run-hms-02"), encoding="utf-8")

    class _FailFirstReset(_FakeAdapter):
        async def reset(self, seed: dict[str, Any], clock: datetime) -> None:
            self.reset_error = "HTTP 503" if not self.resets else None
            await super().reset(seed, clock)

    adapter = _FailFirstReset(state={"clock": "x", "appointments": [_BOOKED]})
    calls = _hms_call(monkeypatch, adapter)
    results, _batch_dir = await run_batch(
        [scenario, other],
        "ws://127.0.0.1:1",
        ["clean"],
        runs_dir=runs,
        engine=FakeEngine(),
        cache_dir=cache,
        gap_s=0.0,
        adapter=cast("EndStateAdapter", adapter),
    )
    assert [r.status for r, _ in results] == ["hms_error", "completed"]
    assert [exit_code(r) for r, _ in results] == [2, 0]
    assert adapter.calls == ["check", "reset", "reset", "state"]
    assert len(calls) == 1


async def test_preflight_checks_hms_and_loads_seeds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    scenario, runs, cache = _hms_setup(tmp_path, monkeypatch)
    calls = _recording_run_call(monkeypatch)

    class _Down(_FakeAdapter):
        async def check(self) -> None:
            raise AdapterError("GET http://127.0.0.1:9/state: ConnectError: refused")

    with pytest.raises(ValueError, match=r"http://127\.0\.0\.1:9/state"):
        await run_batch(
            [scenario],
            "ws://127.0.0.1:1",
            ["clean"],
            runs_dir=runs,
            engine=FakeEngine(),
            cache_dir=cache,
            adapter=cast("EndStateAdapter", _Down()),
        )
    (scenario.parent / "seed.yaml").unlink()
    with pytest.raises(ScenarioError, match="seed.yaml"):
        await run_batch(
            [scenario],
            "ws://127.0.0.1:1",
            ["clean"],
            runs_dir=runs,
            engine=FakeEngine(),
            cache_dir=cache,
            adapter=cast("EndStateAdapter", _FakeAdapter()),
        )
    assert calls == [] and not runs.exists()


def test_hms_error_exits_2():
    assert exit_code(_report("hms_error")) == 2
    report = _report("completed").model_copy(
        update={"task_success": TaskResult(status="error", reason="x")}
    )
    assert exit_code(report) == 2


def test_threshold_failure_exits_1():
    report = _report("completed").model_copy(update={"threshold_failures": ["latency p95 9 ms"]})
    assert exit_code(report) == 1


def test_infra_beats_threshold():
    report = _report("turn_timeout").model_copy(update={"threshold_failures": ["x"]})
    assert exit_code(report) == 2
    hms = _report("hms_error").model_copy(update={"threshold_failures": ["x"]})
    assert exit_code(hms) == 2


async def test_unreachable_agent_is_not_scored(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    scenario, runs, cache = _hms_setup(tmp_path, monkeypatch)
    adapter = _FakeAdapter()
    _hms_call(monkeypatch, adapter, agent_info={}, status="agent_unreachable")
    report, _ = await _hms_run(scenario, runs, cache, adapter)
    assert report.status == "agent_unreachable"
    assert report.task_success is None
    assert _BACKEND_WARNING not in report.warnings
    assert _NO_HMS_WARNING not in report.warnings
    assert adapter.calls == ["reset"]  # no state read


async def test_no_backend_warning_without_hms_seed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    head = _HMS_SCENARIO_YAML.split("expect:")[0]  # expect needs hms_seed, so drop both
    text = head.replace("hms_seed: seed.yaml\n", "")
    scenario, runs, cache = _hms_setup(tmp_path, monkeypatch, text)
    adapter = _FakeAdapter(state={"clock": "x", "appointments": [_BOOKED]})
    _hms_call(monkeypatch, adapter, agent_info={"name": "bot"})
    report, _ = await _hms_run(scenario, runs, cache, adapter)
    assert _BACKEND_WARNING not in report.warnings
