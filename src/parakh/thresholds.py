"""Threshold flags (D12): limits on a run that turn the exit code to 1."""

from dataclasses import dataclass

from parakh.report.model import Report


@dataclass(frozen=True)
class Thresholds:
    max_p95_ms: float | None = None
    max_loose_wer: float | None = None  # a fraction: 0.30 is 30 %
    require_task_success: bool = False

    @property
    def active(self) -> bool:
        return (
            self.max_p95_ms is not None
            or self.max_loose_wer is not None
            or self.require_task_success
        )


def threshold_failures(report: Report, thresholds: Thresholds) -> list[str]:
    """One message per threshold the report breaks; a metric the run lacks also breaks it.

    A task `error` adds nothing: it is already exit 2.
    """
    failures: list[str] = []
    limit_ms = thresholds.max_p95_ms
    if limit_ms is not None:
        p95 = report.metrics.latency.p95_ms
        if p95 is None:
            failures.append("latency p95 unavailable")
        elif p95 > limit_ms:
            failures.append(f"latency p95 {p95:.0f} ms above {limit_ms:g} ms")
    limit_wer = thresholds.max_loose_wer
    if limit_wer is not None:
        wer = report.metrics.loose_wer
        if wer is None:
            failures.append("loose WER unavailable")
        elif wer > limit_wer:
            failures.append(f"loose WER {wer * 100:.1f}% above {limit_wer * 100:g}%")
    if thresholds.require_task_success:
        task = report.task_success
        if task is None:
            failures.append("task success not scored")
        elif task.status == "fail":
            first = task.diff[0] if task.diff else "no detail"
            failures.append(f"task failed: {first}")
    return failures
