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
    NOTE,
    Summary,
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
    row = next(line for line in render_markdown(summary).splitlines() if "| clean |" in line)
    cols = [c.strip() for c in row.split("|")[1:-1]]
    assert cols[2] == "0/1"
    assert cols[3] == "n/a"
    assert cell.statuses == {"turn_timeout": 1}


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


NOT_MEASURED_STATUSES = [
    "rate_limited",
    "hms_error",
    "agent_unreachable",
    "protocol_error",
    "internal_error",
    "interrupted",
    "real_data_refused",
]


def test_newer_hms_error_report_makes_no_unknown_setup() -> None:
    done = rep(run_id="r1", created_at="2026-12-13T09:00:00+00:00")
    failed = rep(
        run_id="r2",
        created_at="2026-12-13T10:00:00+00:00",
        status="hms_error",
        agent_info={},
    )
    summary = summarize([failed, done])
    (cell,) = summary.cells
    assert summary.setups == [f"{STT} / {LLM}"]
    assert cell.completed == cell.runs == 1
    assert summary.left_out == {"hms_error": 1}


@pytest.mark.parametrize("status", NOT_MEASURED_STATUSES)
def test_unmeasured_run_adds_nothing(status: str) -> None:
    done = rep(scenario_id="a", turns=[turn(0, 1000.0)], loose_wer=0.2)
    other = rep(
        scenario_id="b",
        status=status,
        turns=[turn(0, 9000.0, stop=900.0)],
        loose_wer=0.9,
        task_success=TaskResult(status="fail"),
        judge=JudgeReport(status="skipped", prompt_version="1"),
    )
    (alone,) = summarize([done]).cells
    summary = summarize([done, other])
    assert summary.cells == [alone]
    assert summary.left_out == {status: 1}


def test_unmeasured_newer_run_does_not_replace_a_measured_one() -> None:
    done = rep(run_id="r1", created_at="2026-12-13T09:00:00+00:00", loose_wer=0.2)
    limited = rep(run_id="r2", created_at="2026-12-13T10:00:00+00:00", status="rate_limited")
    (cell,) = summarize([done, limited]).cells
    assert cell.statuses == {"completed": 1}
    assert cell.loose_wer_mean == pytest.approx(0.2)


def test_timing_unreliable_run_is_left_out_and_status_wins() -> None:
    slow = rep(scenario_id="a", timing_unreliable=True)
    both = rep(scenario_id="b", status="rate_limited", timing_unreliable=True)
    summary = summarize([slow, both, rep(scenario_id="c")])
    (cell,) = summary.cells
    assert cell.runs == 1
    assert summary.left_out == {"rate_limited": 1, "timing_unreliable": 1}
    assert list(summary.left_out) == ["rate_limited", "timing_unreliable"]


@pytest.mark.parametrize(
    "status", ["turn_timeout", "call_timeout", "agent_disconnected", "agent_hung_up_early"]
)
def test_agent_results_stay(status: str) -> None:
    summary = summarize([rep(status=status)])
    (cell,) = summary.cells
    assert cell.statuses == {status: 1}
    assert summary.left_out == {}
    assert "Left out:" not in render_markdown(summary)


def test_left_out_line() -> None:
    one = summarize([rep(scenario_id="a", status="rate_limited")])
    assert (
        "Left out: 1 run that did not measure the agent (rate_limited 1)."
        in render_markdown(one).splitlines()
    )
    many = summarize(
        [rep(scenario_id=s, status="rate_limited") for s in "abc"]
        + [rep(scenario_id="d", status="hms_error")]
    )
    lines = render_markdown(many).splitlines()
    line = "Left out: 4 runs that did not measure the agent (hms_error 1, rate_limited 3)."
    assert lines.index(line) > lines.index(NOTE)


def test_all_left_out_still_writes_files(tmp_path: Path) -> None:
    write(rep(status="rate_limited"), tmp_path / "in put" / "run")
    out = tmp_path / "out dir"
    result = CliRunner().invoke(app, ["summary", str(tmp_path / "in put"), "--out", str(out)])
    assert result.exit_code == 0, result.output
    text = (out / "summary.md").read_text(encoding="utf-8")
    assert "Left out: 1 run that did not measure the agent (rate_limited 1)." in text
    assert "|" not in text
    assert (out / "summary.json").is_file()


def _flagged(sid: str, indices: list[int], **update: Any) -> Report:
    report = rep(scenario_id=sid, loose_wer=0.143, **update)
    metrics = report.metrics.model_copy(update={"script_unsupported_turns": indices})
    return report.model_copy(update={"metrics": metrics})


def _cols(summary: Summary) -> list[str]:
    row = next(line for line in render_markdown(summary).splitlines() if "| clean |" in line)
    return [c.strip() for c in row.split(" | ")]


def test_wer_cell_shows_turns_left_out_of_completed_runs_only() -> None:
    summary = summarize([_flagged("a", [0, 2]), _flagged("b", [1], status="turn_timeout")])
    (cell,) = summary.cells
    assert cell.script_unsupported_turns == 2
    assert _cols(summary)[3] == "14.3 % (2 turns left out)"
    assert _cols(summarize([_flagged("a", [0])]))[3] == "14.3 % (1 turn left out)"
    assert _cols(summarize([_flagged("a", [])]))[3] == "14.3 %"


def test_latency_cell_shows_turn_count() -> None:
    summary = summarize([rep(turns=[turn(0, 1000.0), turn(1, 3000.0)])])
    assert _cols(summary)[4].endswith("ms (n=2)")
    assert _cols(summarize([rep(turns=[])]))[4] == "n/a"


def test_note_says_what_each_figure_covers() -> None:
    assert NOTE == (
        "Loose WER is the mean over completed runs, without the turns transcribed in a script "
        "Parakh cannot compare (shown as left out). Latency pools every answered turn, n in all, "
        "including turns of runs that did not complete. Stop p50 is the median over barge-in "
        "turns where the agent yielded. Task pass counts every run in the cell with an expected "
        "booking. Judge mean covers the runs the judge rated. Each cell uses the newest report "
        "per scenario, preset and setup."
    )
    assert NOTE in render_markdown(summarize([rep()]))


def test_setup_label_cannot_break_the_table() -> None:
    summary = summarize([rep(agent_info={"stt_model": "a|b", "llm_model": "c\nd\r\ne"})])
    row = next(line for line in render_markdown(summary).splitlines() if "| clean |" in line)
    assert "a\\|b / c d e" in row


def test_summary_cli_out_is_a_file_exit_2(tmp_path: Path) -> None:
    write(rep(), tmp_path / "in put" / "run")
    out = tmp_path / "a file"
    out.write_text("x", encoding="utf-8")
    result = CliRunner().invoke(app, ["summary", str(tmp_path / "in put"), "--out", str(out)])
    assert result.exit_code == 2, result.output
    assert "cannot write the summary" in result.output
