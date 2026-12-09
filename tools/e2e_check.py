"""Check that an e2e smoke batch produced valid reports.

Usage: python -m tools.e2e_check RUNS_DIR --expect-runs N
Gates on the pipeline, not on the agent: a failed task is fine, an unscored one is not.
A batch needs at least one completed run, and a rate_limited run is a failure.
Exit 0 ok, 1 on any problem.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from parakh.report.model import load_report

INFRA_STATUSES = {
    "protocol_error",
    "internal_error",
    "interrupted",
    "hms_error",
    "real_data_refused",
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="e2e_check", description=__doc__)
    parser.add_argument("runs_dir", type=Path)
    parser.add_argument("--expect-runs", type=int, required=True)
    args = parser.parse_args(argv)
    paths = sorted(args.runs_dir.rglob("report.json"))
    problems: list[str] = []
    statuses: list[str] = []
    if len(paths) != args.expect_runs:
        problems.append(f"expected {args.expect_runs} reports, found {len(paths)}")
    for path in paths:
        try:
            report = load_report(path)
        except (OSError, ValueError) as exc:
            problems.append(f"{path}: unreadable report ({type(exc).__name__})")
            continue
        task = report.task_success.status if report.task_success else "missing"
        print(f"{report.scenario_id} {report.preset} {report.status} task {task}")
        name = f"{report.scenario_id}/{report.preset}"
        statuses.append(report.status)
        if report.status == "rate_limited":
            problems.append(f"{name}: rate limited: Groq budget exhausted")
        elif report.status in INFRA_STATUSES:
            problems.append(f"{name}: infrastructure status {report.status}")
        if task not in ("pass", "fail"):
            problems.append(f"{name}: task success not scored ({task})")
        backend = report.agent_info.get("backend")
        if backend != "hms":
            problems.append(f"{name}: agent backend is {backend!r}, not 'hms'")
    if paths and "completed" not in statuses:
        problems.append("no run completed: no call reached the end of its script")
    for problem in problems:
        print(f"FAIL: {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
