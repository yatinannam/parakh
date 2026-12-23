import json
from pathlib import Path

import httpx
import pytest

from parakh.budget.estimate import GROQ_LLM_ASSUMED, estimate
from parakh.report.model import TaskResult, load_report, write_report_json
from parakh.scenario import load_scenario
from tests.unit.test_report import make_report
from tools.e2e_budget import SAFETY_FACTOR
from tools.e2e_budget import main as budget_main
from tools.e2e_check import main as check_main
from tools.e2e_tts_probe import main as probe_main

SMOKE = [
    "scenarios/hinglish/clinic-book-hinglish-01.yaml",
    "scenarios/hinglish/clinic-bargein-hinglish-01.yaml",
]
KEY = "gsk_test_secret_value"


def _groq(remaining: str | None, seen: list[httpx.Request] | None = None):
    def handler(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(request)
        headers = {} if remaining is None else {"x-ratelimit-remaining-requests": remaining}
        return httpx.Response(200, json={"choices": []}, headers=headers)

    return httpx.MockTransport(handler)


def _go(remaining: str | None, seen=None) -> int:
    return budget_main([*SMOKE, "--presets", "2"], transport=_groq(remaining, seen))


@pytest.fixture
def repo_cwd(monkeypatch):
    # Scenario paths are relative to the repository root.
    monkeypatch.chdir(Path(__file__).resolve().parents[2])


def test_budget_go_and_skip(monkeypatch, repo_cwd, capsys):
    monkeypatch.setenv("GROQ_API_KEY", KEY)
    seen: list[httpx.Request] = []
    assert _go("1000", seen) == 0
    out = capsys.readouterr().out
    assert "remaining 1000, needed " in out
    body = json.loads(seen[0].content)
    assert body["max_tokens"] == 1
    assert body["messages"] == [{"role": "user", "content": "ping"}]
    assert body["model"] == "openai/gpt-oss-20b"
    assert _go("10") == 3
    assert "remaining 10, needed " in capsys.readouterr().out


def test_smoke_plan_fits_daily_limit(repo_cwd):
    scenarios = [load_scenario(Path(p)) for p in SMOKE]
    needed = SAFETY_FACTOR * estimate(scenarios, presets=2, judge=False).llm_calls
    assert needed <= GROQ_LLM_ASSUMED["rpd"]


def test_budget_missing_header_is_error(monkeypatch, repo_cwd):
    monkeypatch.setenv("GROQ_API_KEY", KEY)
    assert _go(None) == 2


def test_budget_missing_key_is_error(monkeypatch, repo_cwd, tmp_path):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.chdir(tmp_path)
    assert _go("1000") == 2


def test_budget_never_prints_key(monkeypatch, repo_cwd, capsys):
    monkeypatch.setenv("GROQ_API_KEY", KEY)
    for remaining in ("1000", "10", None):
        _go(remaining)
    captured = capsys.readouterr()
    assert KEY not in captured.out + captured.err


def _write(root: Path, name: str, **kw) -> None:
    status = kw.pop("status", "completed")
    task = kw.pop("task", "pass")
    backend = kw.pop("backend", "hms")
    preset = kw.pop("preset", "clean")
    report = make_report(status=status, agent_info={"backend": backend}).model_copy(
        update={
            "preset": preset,
            "task_success": None if task is None else TaskResult(status=task),
            "scenario_id": kw.pop("scenario_id", "s1"),
        }
    )
    run = root / "batch 1" / name
    run.mkdir(parents=True)
    write_report_json(report, run / "report.json")


def _four(root: Path, **override) -> None:
    for i, preset in enumerate(["clean", "phone", "clean", "phone"]):
        _write(root, f"r{i}", preset=preset, **(override if i == 0 else {}))


def test_check_passes_valid_runs(tmp_path, capsys):
    _four(tmp_path)
    assert check_main([str(tmp_path), "--expect-runs", "4"]) == 0
    lines = [ln for ln in capsys.readouterr().out.splitlines() if "completed" in ln]
    assert len(lines) == 4
    assert "s1" in lines[0] and "task pass" in lines[0]


def test_check_allows_failed_task(tmp_path):
    _four(tmp_path, task="fail")
    assert check_main([str(tmp_path), "--expect-runs", "4"]) == 0


@pytest.mark.parametrize("status", ["protocol_error", "hms_error", "interrupted"])
def test_check_fails_on_infra_status(tmp_path, status):
    _four(tmp_path, status=status)
    assert check_main([str(tmp_path), "--expect-runs", "4"]) == 1


@pytest.mark.parametrize("task", [None, "error"])
def test_check_fails_on_unscored_task(tmp_path, task):
    _four(tmp_path, task=task)
    assert check_main([str(tmp_path), "--expect-runs", "4"]) == 1


def test_check_fails_on_wrong_count(tmp_path):
    _four(tmp_path)
    assert check_main([str(tmp_path), "--expect-runs", "5"]) == 1
    assert check_main([str(tmp_path / "nothing"), "--expect-runs", "4"]) == 1


def test_check_fails_on_memory_backend(tmp_path):
    _four(tmp_path, backend="memory")
    assert check_main([str(tmp_path), "--expect-runs", "4"]) == 1


class _Engine:
    name = "fake"
    version = "0"

    def __init__(self, result: bytes | Exception):
        self.result = result

    async def synthesize(self, text: str, voice: str, rate: str, pitch: str) -> bytes:
        assert text == "ping"
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def test_tts_probe_exit_codes(capsys):
    assert probe_main([], engine=_Engine(b"audio")) == 0
    assert probe_main([], engine=_Engine(b"")) == 2
    assert "no audio" in capsys.readouterr().err
    assert probe_main([], engine=_Engine(OSError("blocked"))) == 2
    assert "OSError" in capsys.readouterr().err


def test_check_fails_when_no_run_completed(tmp_path, capsys):
    _four(tmp_path)
    for path in tmp_path.rglob("report.json"):
        report = load_report(path)
        write_report_json(report.model_copy(update={"status": "turn_timeout"}), path)
    assert check_main([str(tmp_path), "--expect-runs", "4"]) == 1
    assert "no run completed" in capsys.readouterr().out


def test_check_fails_on_rate_limited_run(tmp_path, capsys):
    _four(tmp_path, status="rate_limited")
    assert check_main([str(tmp_path), "--expect-runs", "4"]) == 1
    assert "rate limited: Groq budget exhausted" in capsys.readouterr().out


def test_check_passes_with_one_completed_among_timeouts(tmp_path):
    for i, preset in enumerate(["clean", "phone", "clean", "phone"]):
        _write(tmp_path, f"r{i}", preset=preset, status="completed" if i == 0 else "turn_timeout")
    assert check_main([str(tmp_path), "--expect-runs", "4"]) == 0
