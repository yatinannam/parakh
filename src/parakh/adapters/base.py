"""The end-state adapter protocol: what Parakh needs from a system of record."""

from datetime import datetime
from typing import Any, Protocol


class AdapterError(RuntimeError):
    """The system of record could not be reached or refused a request; a one-line reason."""


class EndStateAdapter(Protocol):
    """Resets a system of record before each run and reads its final state after it.

    Every failure raises AdapterError with a one-line reason.
    """

    async def check(self) -> None:
        """Raise AdapterError unless the system answers."""
        ...

    async def reset(self, seed: dict[str, Any], clock: datetime) -> None:
        """Replace all state with the seed, and set the clock (aware)."""
        ...

    async def fetch_state(self) -> dict[str, Any]:
        """The current state, as the task scorer reads it."""
        ...
