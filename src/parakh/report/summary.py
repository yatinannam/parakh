"""Summarise many runs: one cell per setup, language and preset, as summary.json and summary.md."""

import statistics
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

from parakh.degrade.presets import PRESET_ORDER
from parakh.report.model import Report, load_report
from parakh.score.latency import TurnLatency, latency_stats

NOTE = (
    "Loose WER is the mean over completed runs, without the turns transcribed in a script "
    "Parakh cannot compare (shown as left out). Latency pools every answered turn, n in all, "
    "including turns of runs that did not complete. Stop p50 is the median over barge-in turns "
    "where the agent yielded. Task pass counts every run in the cell with an expected booking. "
    "Judge mean covers the runs the judge rated. Each cell uses the newest report per scenario, "
    "preset and setup."
)
# Statuses that say nothing about the agent. Timeouts, disconnects and hang-ups are its results.
NOT_MEASURED = {
    "rate_limited",
    "hms_error",
    "agent_unreachable",
    "protocol_error",
    "internal_error",
    "interrupted",
    "real_data_refused",
}
_LANGUAGE_ORDER = ("hi-en", "kn-en", "ta-en")


class SummaryError(Exception):
    """A report.json could not be read."""


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SummaryCell(_Strict):
    setup: str
    language: str
    preset: str
    runs: int
    completed: int
    statuses: dict[str, int]
    loose_wer_mean: float | None
    latency_n: int
    latency_p50_ms: float | None
    latency_p95_ms: float | None
    stop_p50_ms: float | None
    task_pass: int
    task_scored: int
    judge_mean: float | None
    script_unsupported_turns: int


class Summary(_Strict):
    schema_version: Literal[1] = 1
    created_at: str
    setups: list[str]
    cells: list[SummaryCell]
    # Reports dropped because they did not measure the agent, by reason.
    left_out: dict[str, int] = {}


def setup_label(report: Report) -> str:
    stt = report.agent_info.get("stt_model")
    llm = report.agent_info.get("llm_model")
    label = f"{stt} / {llm}" if stt and llm else "unknown"
    return f"{label} [real]" if report.real_audio else label


def collect_reports(paths: list[Path]) -> list[Report]:
    """Every report.json under each path, recursively; each file is read once."""
    files: dict[Path, None] = {}
    for path in paths:
        for file in sorted(path.rglob("report.json")):
            files.setdefault(file.resolve(), None)
    reports: list[Report] = []
    for file in files:
        try:
            reports.append(load_report(file))
        # ValueError covers non-UTF-8 text and pydantic's ValidationError.
        except (OSError, ValueError) as exc:
            raise SummaryError(f"cannot read {file}: {type(exc).__name__}") from exc
    return reports


def _language_rank(language: str) -> tuple[int, str]:
    if language in _LANGUAGE_ORDER:
        return (_LANGUAGE_ORDER.index(language), "")
    return (len(_LANGUAGE_ORDER), language)


def _preset_rank(name: str) -> int:
    return PRESET_ORDER.index(name) if name in PRESET_ORDER else len(PRESET_ORDER)


def _mean(values: list[float]) -> float | None:
    return statistics.fmean(values) if values else None


def _cell(setup: str, language: str, preset: str, reports: list[Report]) -> SummaryCell:
    statuses: dict[str, int] = defaultdict(int)
    for r in reports:
        statuses[r.status] += 1
    turns = [t for r in reports for t in r.turns]
    stats = latency_stats([TurnLatency(t.index, t.latency_ms, t.latency_reason) for t in turns])
    stops = [
        t.barge_in.stop_latency_ms
        for t in turns
        if t.barge_in is not None and t.barge_in.stop_latency_ms is not None
    ]
    tasks = [r.task_success.status for r in reports if r.task_success is not None]
    judged = [r.judge.mean for r in reports if r.judge is not None]
    done = [r for r in reports if r.status == "completed"]
    return SummaryCell(
        setup=setup,
        language=language,
        preset=preset,
        runs=len(reports),
        completed=statuses.get("completed", 0),
        statuses=dict(sorted(statuses.items())),
        loose_wer_mean=_mean(
            [r.metrics.loose_wer for r in done if r.metrics.loose_wer is not None]
        ),
        latency_n=stats.n,
        latency_p50_ms=stats.p50_ms,
        latency_p95_ms=stats.p95_ms,
        stop_p50_ms=float(statistics.median(stops)) if stops else None,
        task_pass=tasks.count("pass"),
        task_scored=tasks.count("pass") + tasks.count("fail"),
        judge_mean=_mean([m for m in judged if m is not None]),
        script_unsupported_turns=sum(len(r.metrics.script_unsupported_turns) for r in done),
    )


def summarize(reports: list[Report]) -> Summary:
    newest: dict[tuple[str, str, str], Report] = {}
    left_out: dict[str, int] = defaultdict(int)
    for r in reports:
        if r.status in NOT_MEASURED:
            left_out[r.status] += 1
            continue
        if r.timing_unreliable:
            left_out["timing_unreliable"] += 1
            continue
        key = (setup_label(r), r.scenario_id, r.preset)
        held = newest.get(key)
        if held is None or (r.created_at, r.run_id) > (held.created_at, held.run_id):
            newest[key] = r
    groups: dict[tuple[str, str, str], list[Report]] = defaultdict(list)
    for (setup, _scenario, preset), r in newest.items():
        groups[(setup, r.language, preset)].append(r)
    order = sorted(
        groups,
        key=lambda k: (k[0], _language_rank(k[1]), _preset_rank(k[2]), k[2]),
    )
    cells = [_cell(*key, groups[key]) for key in order]
    return Summary(
        created_at=datetime.now(UTC).isoformat(timespec="seconds"),
        setups=sorted({c.setup for c in cells}),
        cells=cells,
        left_out=dict(sorted(left_out.items())),
    )


def _na(value: float | None, text: str) -> str:
    return "n/a" if value is None else text


def _row(c: SummaryCell) -> str:
    wer = _na(c.loose_wer_mean, f"{(c.loose_wer_mean or 0) * 100:.1f} %")
    skipped = c.script_unsupported_turns
    if skipped:
        wer += f" ({skipped} turn{'' if skipped == 1 else 's'} left out)"
    p50, p95 = c.latency_p50_ms or 0, c.latency_p95_ms or 0
    latency = _na(c.latency_p50_ms, f"{p50:.0f} / {p95:.0f} ms (n={c.latency_n})")
    stop = _na(c.stop_p50_ms, f"{c.stop_p50_ms or 0:.0f} ms")
    task = f"{c.task_pass}/{c.task_scored}" if c.task_scored else "n/a"
    judge = _na(c.judge_mean, f"{c.judge_mean or 0:.1f}")
    setup = " ".join(c.setup.splitlines()).replace("|", "\\|")
    cols = [c.preset, setup, f"{c.completed}/{c.runs}", wer, latency, stop, task, judge]
    return "| " + " | ".join(cols) + " |"


def _left_out_line(left_out: dict[str, int]) -> str:
    total = sum(left_out.values())
    reasons = ", ".join(f"{reason} {n}" for reason, n in left_out.items())
    runs = "run" if total == 1 else "runs"
    return f"Left out: {total} {runs} that did not measure the agent ({reasons})."


def render_markdown(summary: Summary) -> str:
    header = (
        "| Preset | Setup | Completed | Loose WER | Latency p50 / p95 "
        "| Stop p50 | Task pass | Judge mean |"
    )
    divider = "|---|---|---|---|---|---|---|---|"
    languages = sorted({c.language for c in summary.cells}, key=_language_rank)
    lines = ["# Parakh summary", ""]
    for language in languages:
        cells = [c for c in summary.cells if c.language == language]
        cells.sort(key=lambda c: (_preset_rank(c.preset), c.preset, c.setup))
        lines += [f"### {language}", "", header, divider, *(_row(c) for c in cells), ""]
    lines += [NOTE, ""]
    if summary.left_out:
        lines += [_left_out_line(summary.left_out), ""]
    return "\n".join(lines)


def write_summary(summary: Summary, out_dir: Path) -> Path:
    """Write summary.json and summary.md into out_dir; return the Markdown path."""
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "summary.json").write_text(
        summary.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    path = out_dir / "summary.md"
    path.write_text(render_markdown(summary), encoding="utf-8")
    return path
