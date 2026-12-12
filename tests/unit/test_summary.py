"""parakh summary: aggregate finished runs by setup, language and preset."""

from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from parakh.cli import app
from parakh.report.model import (
    BargeInReport,
    JudgeReport,
    Report,
    TaskResult,
    TurnReport,
    write_report_json,
)
from parakh.report.summary import (
    SummaryError,
    collect_reports,
    render_markdown,
    setup_label,
    summarize,
    write_summary,
)
from tests.fakes import make_report

STT = "whisper-large-v3-turbo"
LLM = "openai/gpt-oss-20b"
INFO = {"stt_model": STT, "llm_model": LLM}


def rep(**update: Any) -> Report:
    base = {"agent_info": INFO, "language": "hi-en"}
    scenario_id = update.pop("scenario_id", "s1")
    preset = update.pop("preset", "clean")
    status = update.pop("status", "completed")
    run_id = update.pop("run_id", "a1b2c3d4")
    loose_wer = update.pop("loose_wer", 0.1)
    report = make_report(
        scenario_id=scenario_id, preset=preset, status=status, run_id=run_id, loose_wer=loose_wer
    )
    return report.model_copy(update={**base, **update})


def turn(index: int, latency: float | None, stop: float | None = None) -> TurnReport:
    barge = None
    if stop is not None:
        barge = BargeInReport(
            after_agent_ms=1.0,
            onset_ms=1.0,
            stop_latency_ms=stop,
            result="yielded",
            via="audio",
        )
    return TurnReport(
        index=index,
        say="",
        reference="",
        transcript="",
        latency_ms=latency,
        latency_reason=None,
        strict_wer=None,
        loose_wer=None,
        agent_text="",
        agent_ttfb_ms=[],
        barge_in=barge,
    )


def write(report: Report, directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    write_report_json(report, directory / "report.json")
    return directory


def test_setup_label() -> None:
    assert setup_label(rep()) == f"{STT} / {LLM}"
    assert setup_label(rep(agent_info={})) == "unknown"
    assert setup_label(rep(agent_info={"stt_model": STT})) == "unknown"


def test_setups_never_pooled() -> None:
    a = rep()
    b = rep(agent_info={"stt_model": "local", "llm_model": LLM})
    summary = summarize([a, b])
    assert len(summary.cells) == 2
    assert [c.runs for c in summary.cells] == [1, 1]
    assert len(summary.setups) == 2


def test_newest_report_per_cell_wins() -> None:
    old = rep(created_at="2026-12-13T09:00:00+00:00", loose_wer=0.5, run_id="r1")
    new = rep(created_at="2026-12-13T10:00:00+00:00", loose_wer=0.1, run_id="r2")
    (cell,) = summarize([old, new]).cells
    assert cell.runs == 1
    assert cell.loose_wer_mean == pytest.approx(0.1)


def test_real_runs_are_their_own_setup() -> None:
    summary = summarize([rep(), rep(real_audio=True)])
    assert len(summary.setups) == 2
    assert any(s.endswith(" [real]") for s in summary.setups)


def test_wer_mean_uses_completed_only() -> None:
    ok = rep(scenario_id="a", loose_wer=0.2)
    bad = rep(scenario_id="b", status="turn_timeout", loose_wer=0.9)
    (cell,) = summarize([ok, bad]).cells
    assert cell.loose_wer_mean == pytest.approx(0.2)
    assert cell.completed == 1
    assert cell.runs == 2
    assert cell.statuses == {"completed": 1, "turn_timeout": 1}


def test_empty_cell_shows_na() -> None:
    summary = summarize([rep(status="turn_timeout", loose_wer=0.9)])
    (cell,) = summary.cells
    assert cell.loose_wer_mean is None
    row = next(line for line in render_markdown(summary).splitlines() if "clean" in line)
    assert "0/1" in row
    assert "n/a" in row


def test_latency_pools_turns() -> None:
    a = rep(scenario_id="a", turns=[turn(0, 1000.0), turn(1, 3000.0)])
    b = rep(scenario_id="b", turns=[turn(0, 2000.0), turn(1, None)])
    (cell,) = summarize([a, b]).cells
    assert cell.latency_n == 3
    assert cell.latency_p50_ms == 2000.0


def test_stop_p50() -> None:
    a = rep(turns=[turn(0, 1.0, stop=300.0), turn(1, 1.0, stop=500.0)])
    (cell,) = summarize([a]).cells
    assert cell.stop_p50_ms == 400.0


def test_task_counts_and_judge() -> None:
    def with_task(sid: str, status: str | None) -> Report:
        task = None if status is None else TaskResult(status=status)  # type: ignore[arg-type]
        return rep(scenario_id=sid, task_success=task)

    reports = [
        with_task(s, t) for s, t in zip("abcd", ["pass", "fail", "error", None], strict=True)
    ]
    (cell,) = summarize(reports).cells
    assert cell.task_pass == 1
    assert cell.task_scored == 2
    skipped = JudgeReport(status="skipped", prompt_version="1")
    (cell2,) = summarize([rep(judge=skipped)]).cells
    assert cell2.judge_mean is None


def test_cells_sorted() -> None:
    specs = [
        ("ta-en", "clean"),
        ("xx", "clean"),
        ("hi-en", "telephone"),
        ("hi-en", "clean"),
        ("kn-en", "clean"),
        ("en", "clean"),
    ]
    reports = [
        rep(scenario_id=f"s{n}", language=lang, preset=p) for n, (lang, p) in enumerate(specs)
    ]
    reports.append(rep(scenario_id="u", agent_info={}))
    cells = summarize(reports).cells
    keys = [(c.setup, c.language, c.preset) for c in cells]
    assert [k[0] for k in keys] == sorted(k[0] for k in keys)
    named = [c for c in cells if c.setup != "unknown"]
    assert [(c.language, c.preset) for c in named] == [
        ("hi-en", "clean"),
        ("hi-en", "telephone"),
        ("kn-en", "clean"),
        ("ta-en", "clean"),
        ("en", "clean"),
        ("xx", "clean"),
    ]


def test_summary_has_no_paths(tmp_path: Path) -> None:
    root = tmp_path / "my runs"
    write(rep(), root / "run one")
    summary = summarize(collect_reports([root]))
    md = write_summary(summary, root / "out dir")
    text = md.read_text(encoding="utf-8") + (md.parent / "summary.json").read_text(encoding="utf-8")
    for bad in (str(tmp_path), tmp_path.as_posix(), "report.html", "runs/"):
        assert bad not in text


def test_collect_reports_recurses_and_dedupes(tmp_path: Path) -> None:
    batch = tmp_path / "batch dir"
    write(rep(scenario_id="a", run_id="r1"), batch / "run a")
    write(rep(scenario_id="b", run_id="r2"), batch / "run b")
    found = collect_reports([batch, batch / "run a"])
    assert sorted(r.run_id for r in found) == ["r1", "r2"]


def test_unreadable_report_raises(tmp_path: Path) -> None:
    bad = tmp_path / "bad run"
    bad.mkdir()
    (bad / "report.json").write_text("{", encoding="utf-8")
    with pytest.raises(SummaryError, match="report.json"):
        collect_reports([tmp_path])


def test_summary_cli_writes_files(tmp_path: Path) -> None:
    write(rep(), tmp_path / "in put" / "run")
    out = tmp_path / "out dir"
    result = CliRunner().invoke(app, ["summary", str(tmp_path / "in put"), "--out", str(out)])
    assert result.exit_code == 0, result.output
    assert (out / "summary.json").is_file()
    assert (out / "summary.md").is_file()
    assert "summary.md" in result.output


def test_summary_cli_no_reports_exit_2(tmp_path: Path) -> None:
    empty = tmp_path / "empty dir"
    empty.mkdir()
    result = CliRunner().invoke(app, ["summary", str(empty), "--out", str(tmp_path / "o")])
    assert result.exit_code == 2
    assert "no report.json under" in result.output
