"""Warnings from comparing what the agent reports about itself with the scenario."""

from datetime import datetime
from typing import Any

from parakh.scenario import Scenario


def agent_warnings(scenario: Scenario, agent_info: dict[str, Any]) -> list[str]:
    """Warn when the agent's language profile or clock is not the scenario's."""
    return [*_language(scenario, agent_info), *_clock(scenario, agent_info)]


def _language(scenario: Scenario, agent_info: dict[str, Any]) -> list[str]:
    agent = agent_info.get("language")
    if agent is None or agent == scenario.language.split("-")[0]:
        return []
    return [f"agent language {agent} does not match scenario language {scenario.language}"]


def _clock(scenario: Scenario, agent_info: dict[str, Any]) -> list[str]:
    """Compared as aware datetimes, so one instant in two offsets matches.

    A clock without an offset, or one that is not ISO 8601, cannot match.
    """
    agent = agent_info.get("clock")
    if agent is None:
        return []
    try:
        when = datetime.fromisoformat(str(agent))
        if when.utcoffset() is not None and when == scenario.clock:
            return []
    except ValueError:
        pass
    return [f"agent clock {agent} does not match scenario clock {scenario.clock.isoformat()}"]
