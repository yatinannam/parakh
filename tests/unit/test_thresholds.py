from parakh.report.model import Report, TaskResult
from parakh.thresholds import Thresholds, threshold_failures
from tests.fakes import make_report


def _with_task(report: Report, task: TaskResult | None) -> Report:
    return report.model_copy(update={"task_success": task})


def test_p95_and_wer_limits():
    report = make_report(loose_wer=0.063, p50=900.0)
    t = Thresholds(max_p95_ms=800, max_loose_wer=0.05)
    assert threshold_failures(report, t) == [
        "latency p95 900 ms above 800 ms",
        "loose WER 6.3% above 5%",
    ]
    ok = Thresholds(max_p95_ms=900, max_loose_wer=0.063)
    assert threshold_failures(report, ok) == []
    assert threshold_failures(report, Thresholds(max_p95_ms=1000, max_loose_wer=0.1)) == []


def test_missing_metric_fails_threshold():
    report = make_report(loose_wer=None, p50=None)
    t = Thresholds(max_p95_ms=800, max_loose_wer=0.3, require_task_success=True)
    assert threshold_failures(report, t) == [
        "latency p95 unavailable",
        "loose WER unavailable",
        "task success not scored",
    ]


def test_task_failure_message():
    task = TaskResult(status="fail", diff=["missing appointment dr-rao 2026-11-20 10:30", "x"])
    report = _with_task(make_report(), task)
    got = threshold_failures(report, Thresholds(require_task_success=True))
    assert got == ["task failed: missing appointment dr-rao 2026-11-20 10:30"]
    passed = _with_task(make_report(), TaskResult(status="pass"))
    assert threshold_failures(passed, Thresholds(require_task_success=True)) == []
    error = _with_task(make_report(), TaskResult(status="error", reason="HMS state read failed: x"))
    assert threshold_failures(error, Thresholds(require_task_success=True)) == []


def test_no_thresholds_no_failures():
    t = Thresholds()
    assert not t.active
    assert threshold_failures(make_report(loose_wer=None, p50=None), t) == []
    assert Thresholds(require_task_success=True).active
