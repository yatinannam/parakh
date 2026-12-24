"""Commands that read finished runs: compare, report, judge, rescore. Registered on the main app."""

import asyncio
import os
from pathlib import Path
from typing import Annotated

import typer

from parakh.cli_util import fail, judge_detail
from parakh.judge.providers import load_config
from parakh.report.compare import build_comparison, write_comparison
from parakh.report.html import write_report_html
from parakh.report.model import JudgeReport, Report, load_report, write_report_json
from parakh.report.rescore import rescore_report
from parakh.report.summary import SummaryError, collect_reports, summarize, write_summary
from parakh.scenario import ScenarioError, load_scenario
from parakh.tts.recordings import (
    REAL_ROOT,
    RecordingError,
    check_recordings,
    recording_status,
)


def _default_compare_dir(run_dirs: list[Path]) -> Path:
    """Common parent of the run directories; one level up when it is itself a run."""
    resolved = [d.resolve() for d in run_dirs]
    try:
        common = Path(os.path.commonpath(resolved))
    except ValueError as exc:
        raise fail("run directories are on different drives; pass --out") from exc
    return common.parent if common in resolved else common


def compare(
    run_dirs: Annotated[list[Path], typer.Argument(help="Run directories with report.json.")],
    out: Annotated[
        Path | None,
        typer.Option(help="Where compare.html goes (default: the common parent of the runs)."),
    ] = None,
) -> None:
    """Build compare.html and compare.json from existing run directories."""
    runs: list[tuple[Report, Path]] = []
    for run_dir in run_dirs:
        try:
            runs.append((load_report(run_dir / "report.json"), run_dir))
        # ValueError covers non-UTF-8 text and pydantic's ValidationError.
        except (OSError, ValueError) as exc:
            raise fail(f"cannot read report.json in {run_dir}: {exc}") from exc
    target = out if out is not None else _default_compare_dir(run_dirs)
    typer.echo(str(write_comparison(build_comparison(runs, target), target)))


def report(
    run_dir: Annotated[Path, typer.Argument(help="Run directory with report.json.")],
) -> None:
    """Re-render report.html from report.json."""
    try:
        loaded = load_report(run_dir / "report.json")
    # ValueError covers a file that is not UTF-8 (UnicodeDecodeError) and pydantic's
    # ValidationError for JSON that is not a valid report.
    except (OSError, ValueError) as exc:
        raise fail(f"cannot read report.json in {run_dir}: {exc}") from exc
    typer.echo(str(write_report_html(loaded, run_dir)))


def judge(
    run_dirs: Annotated[list[Path], typer.Argument(help="Run directories with report.json.")],
    force: Annotated[bool, typer.Option(help="Ask again even when a verdict is cached.")] = False,
) -> None:
    """Judge finished runs, then rewrite report.json and report.html.

    Exits 2 when any run ends judge_error or rate_limited, or a report.json is unreadable.
    """
    from parakh import cli  # late: cli registers this module, and tests patch cli.make_judge

    runner = cli.make_judge()
    failed = False

    async def run_all() -> None:
        nonlocal failed
        for run_dir in run_dirs:
            try:
                loaded = load_report(run_dir / "report.json")
            except (OSError, ValueError) as exc:
                typer.echo(f"cannot read report.json in {run_dir}: {exc}", err=True)
                failed = True
                continue
            try:
                verdict = await runner.judge(loaded, force=force)
            except Exception as exc:
                verdict = JudgeReport(
                    status="judge_error",
                    prompt_version=load_config().prompt_version,
                    reason=f"internal: {type(exc).__name__}",
                )
            updated = loaded.model_copy(update={"judge": verdict})
            try:
                write_report_json(updated, run_dir / "report.json")
                write_report_html(updated, run_dir)
            except OSError as exc:
                typer.echo(f"cannot write the report in {run_dir}: {type(exc).__name__}", err=True)
                failed = True
                continue
            typer.echo(f"{run_dir}: {judge_detail(verdict)}")
            if verdict.status in ("judge_error", "rate_limited"):
                failed = True

    try:
        asyncio.run(run_all())
    except KeyboardInterrupt:
        typer.echo("interrupted", err=True)
        raise typer.Exit(2) from None
    if failed:
        raise typer.Exit(2)


def _scenario_map(root: Path) -> dict[str, Path]:
    found: dict[str, Path] = {}
    for file in sorted(root.rglob("*.yaml")):
        try:
            found.setdefault(load_scenario(file).id, file)
        except (ScenarioError, OSError, ValueError) as exc:
            typer.echo(f"skipping {file}: {exc}", err=True)
    return found


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.1%}"


def rescore(
    run_dirs: Annotated[list[Path], typer.Argument(help="Run directories with report.json.")],
    scenarios: Annotated[
        Path, typer.Option(help="Scenario directory, searched recursively by id.")
    ] = Path("scenarios"),
) -> None:
    """Recompute WER from stored transcripts and the scenarios' current references."""
    by_id = _scenario_map(scenarios)
    for run_dir in run_dirs:
        try:
            loaded = load_report(run_dir / "report.json")
        except (OSError, ValueError) as exc:
            raise fail(f"cannot read report.json in {run_dir}: {exc}") from exc
        file = by_id.get(loaded.scenario_id)
        if file is None:
            raise fail(f"no scenario with id {loaded.scenario_id} under {scenarios}")
        updated = rescore_report(loaded, load_scenario(file))
        try:
            write_report_json(updated, run_dir / "report.json")
            write_report_html(updated, run_dir)
        except OSError as exc:
            raise fail(f"cannot write the report in {run_dir}: {type(exc).__name__}") from exc
        old, new = loaded.metrics.loose_wer, updated.metrics.loose_wer
        typer.echo(f"{run_dir}: loose WER {_pct(old)} -> {_pct(new)}")


def recordings_status(
    paths: Annotated[list[Path], typer.Argument(help="Scenario files or directories.")],
    real_dir: Annotated[Path, typer.Option(help="Where the recordings live.")] = REAL_ROOT,
) -> None:
    """Show which turns have a recording under data/real, and check each one locally.

    Exits 2 when a turn has no recording, or one that is silent or cannot be decoded. A clip
    whose length does not fit its line gets a CHECK line but does not change the exit code.
    """
    files: list[Path] = []
    for path in paths:
        files.extend(sorted(path.rglob("*.yaml")) if path.is_dir() else [path])
    complete = True
    for file in files:
        try:
            scenario = load_scenario(file)
            status = recording_status(scenario, real_dir)
            checks = check_recordings(scenario, real_dir)
        except (ScenarioError, RecordingError, OSError) as exc:
            raise fail(str(exc)) from exc
        if len(files) > 1:
            typer.echo(scenario.id)
        for turn in status.turns:
            found = "found" if turn.path is not None else "MISSING"
            typer.echo(f'turn {turn.index + 1:02d}: {found}  {turn.expected}  "{turn.say}"')
        for number, check in enumerate(checks, start=1):
            if check is not None and check.error is not None:
                typer.echo(f"turn {number:02d}: ERROR  {check.error}")
                complete = False
            elif check is not None and check.warning is not None:
                typer.echo(f"turn {number:02d}: CHECK  {check.warning}")
        for extra in status.unused:
            typer.echo(f"unused: {extra}")
        complete = complete and status.complete
    if not complete:
        raise typer.Exit(2)


def summary(
    paths: Annotated[list[Path], typer.Argument(help="Run directories or any parent of them.")],
    out: Annotated[Path, typer.Option(help="Where summary.md and summary.json go.")],
) -> None:
    """Aggregate finished runs by setup, language and preset into summary.md and summary.json."""
    try:
        reports = collect_reports(paths)
    except SummaryError as exc:
        raise fail(str(exc)) from exc
    if not reports:
        raise fail("no report.json under " + ", ".join(str(p) for p in paths))
    result = summarize(reports)
    try:
        path = write_summary(result, out)
    except OSError as exc:
        raise fail(f"cannot write the summary in {out}: {type(exc).__name__}") from exc
    typer.echo(str(path))


def register(app: typer.Typer) -> None:
    recordings_app = typer.Typer(
        help="Your real recordings of the caller turns.", no_args_is_help=True
    )
    recordings_app.command("status")(recordings_status)
    app.add_typer(recordings_app, name="recordings")
    app.command()(compare)
    app.command()(report)
    app.command()(judge)
    app.command()(rescore)
    app.command()(summary)
