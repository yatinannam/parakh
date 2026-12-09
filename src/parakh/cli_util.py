"""Small helpers shared by the command modules."""

from urllib.parse import urlsplit

import typer

from parakh.report.model import JudgeReport, Report
from parakh.transport.ws import redact_url

# Report warnings the run summary shows; the rest stay in report.json and report.html.
_SHOWN_WARNINGS = (
    "agent language",
    "agent clock",
    "agent does not report an HMS backend",
    "task success not scored",
    "HMS reset failed",
)


def fail(message: str) -> typer.Exit:
    typer.echo(message, err=True)
    return typer.Exit(2)


def describe(exc: Exception) -> str:
    """Exception type and message on one line (ffmpeg errors span several)."""
    return f"{type(exc).__name__}: {' '.join(str(exc).split())}"


def judge_detail(judge: JudgeReport) -> str:
    """One-line verdict: `ok, mean 4.2 (groq model)`, `skipped (reason)`, `judge_error (reason)`.

    The reason was scrubbed of key values when the judge produced it.
    """
    if judge.status == "ok" and judge.mean is not None:
        return f"ok, mean {judge.mean:.1f} ({judge.provider} {judge.model})"
    return f"{judge.status} ({judge.reason})" if judge.reason else judge.status


def _endpoint(url: str) -> str:
    """host:port of a ws URL, using the scheme default port when it has none."""
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        return redact_url(url)
    if parts.hostname is None:
        return redact_url(url)
    port = port or (443 if parts.scheme == "wss" else 80)
    return f"{parts.hostname}:{port}"


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:.1f}%"


def _ms(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.0f}"


def echo_summary(result: Report, agent: str, *, batched: bool) -> None:
    """Print one run's summary; called as each run finishes."""
    latency = result.metrics.latency
    if batched:
        typer.echo(f"{result.scenario_id} / {result.preset}")
    typer.echo(f"status: {result.status}")
    if result.status == "agent_unreachable":
        typer.echo(f"could not connect to {_endpoint(agent)}")
    typer.echo(f"latency p50/p95: {_ms(latency.p50_ms)} / {_ms(latency.p95_ms)} ms")
    typer.echo(f"loose WER: {_pct(result.metrics.loose_wer)}")
    if result.timing_unreliable:
        typer.echo("timing unreliable: the caller could not keep its 20 ms pace")
    for warning in result.warnings:
        if warning.startswith(_SHOWN_WARNINGS):
            typer.echo(f"warning: {warning}")
    _echo_task(result)
    for failure in result.threshold_failures:
        typer.echo(f"threshold: {failure}")
    if result.judge is not None:
        typer.echo(f"judge: {judge_detail(result.judge)}")


def _echo_task(result: Report) -> None:
    task = result.task_success
    if task is None:
        typer.echo("task: not scored")
    elif task.status == "error":
        typer.echo(f"task: error ({task.reason})")
    else:
        typer.echo(f"task: {task.status}")
        if task.status == "fail" and task.diff:
            typer.echo(f"task diff: {task.diff[0]}")
