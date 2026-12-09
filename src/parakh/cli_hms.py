"""The `parakh hms` commands. Registered on the main app."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated

import typer

from parakh.cli_util import fail
from parakh.scenario import ScenarioError

IST = timezone(timedelta(hours=5, minutes=30))


def serve(
    host: Annotated[str, typer.Option(help="Interface to bind.")] = "127.0.0.1",
    port: Annotated[int, typer.Option(help="Port to listen on.")] = 8770,
    seed: Annotated[Path, typer.Option(help="HMS seed YAML.")] = Path("seeds/clinic_basic.yaml"),
    clock: Annotated[
        str | None, typer.Option(help="ISO 8601 clock with an offset (default: now, IST).")
    ] = None,
) -> None:
    """Serve the mock hospital management system until Ctrl+C."""
    import uvicorn

    from parakh.hms.app import create_app
    from parakh.hms.seed import load_seed

    try:
        hms_seed = load_seed(seed)
    except ScenarioError as e:
        raise fail(str(e)) from e
    try:
        start = datetime.fromisoformat(clock) if clock else datetime.now(IST)
    except ValueError as e:
        raise fail(f"--clock must be ISO 8601: {clock}") from e
    if start.utcoffset() is None:
        raise fail("--clock needs a UTC offset, such as +05:30")
    typer.echo(f"mock HMS on http://{host}:{port}")
    uvicorn.run(create_app(hms_seed, start), host=host, port=port, log_level="warning")


def register(app: typer.Typer) -> None:
    hms_app = typer.Typer(help="The mock hospital management system.", no_args_is_help=True)
    hms_app.command("serve")(serve)
    app.add_typer(hms_app, name="hms")
