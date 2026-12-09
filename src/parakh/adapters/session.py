"""One run's end-state steps: load the seed, reset before the call, score the state after it."""

from pathlib import Path
from typing import Any

from parakh.adapters.base import AdapterError, EndStateAdapter
from parakh.hms.seed import HmsSeed, load_seed
from parakh.report.model import TaskResult
from parakh.scenario import Scenario
from parakh.score.task import score_task

NO_HMS_WARNING = "task success not scored: no HMS (--hms)"
BACKEND_WARNING = "agent does not report an HMS backend; its bookings may not reach the HMS"


def seed_for(scenario: Scenario, adapter: EndStateAdapter | None) -> HmsSeed | None:
    """The scenario's seed when there is an adapter to send it to.

    hms_seed is a path relative to the working directory (the repository root). A file
    that is missing or invalid raises ScenarioError naming it.
    """
    if adapter is None or scenario.hms_seed is None:
        return None
    return load_seed(Path(scenario.hms_seed))


async def reset_for(
    scenario: Scenario, seed: HmsSeed | None, adapter: EndStateAdapter | None
) -> str | None:
    """Reset the system to the seed at the scenario's clock; the warning on failure, else None.

    Without an adapter or a seed there is nothing to reset.
    """
    if adapter is None or seed is None:
        return None
    try:
        await adapter.reset(seed.model_dump(mode="json"), scenario.clock)
    except Exception as exc:
        return f"HMS reset failed: {_reason(exc)}"
    return None


async def end_state(
    scenario: Scenario, adapter: EndStateAdapter | None
) -> tuple[TaskResult | None, list[str]]:
    """Task success for a scenario with `expect`, and any warnings.

    No adapter leaves it unscored, with a warning. A failed state read is a task error
    (an infrastructure failure, exit 2), never a failed task.
    """
    if scenario.expect is None:
        return None, []
    if adapter is None:
        return None, [NO_HMS_WARNING]
    try:
        state = await adapter.fetch_state()
    except Exception as exc:
        return TaskResult(status="error", reason=f"HMS state read failed: {_reason(exc)}"), []
    return score_task(scenario.expect.hms, state), []


def backend_warnings(
    scenario: Scenario, agent_info: dict[str, Any], adapter: EndStateAdapter | None
) -> list[str]:
    """Warn when the agent does not say it books through the HMS.

    Only with an adapter, a seeded scenario and an agent that sent agent_info: without
    agent_info (an unreachable agent) the missing backend says nothing.
    """
    if adapter is None or scenario.hms_seed is None or not agent_info:
        return []
    if agent_info.get("backend") == "hms":
        return []
    return [BACKEND_WARNING]


def _reason(exc: Exception) -> str:
    """An AdapterError's one-line reason; any other exception (an adapter bug) with its type."""
    text = " ".join(str(exc).split())
    return text if isinstance(exc, AdapterError) else f"{type(exc).__name__}: {text}"
