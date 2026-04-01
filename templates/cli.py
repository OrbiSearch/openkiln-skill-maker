from __future__ import annotations

import json
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table
from rich import print as rprint

from openkiln import db
from openkiln.skills.<name>.api import get_client, <Service>Error
from openkiln.skills.<name> import queries

app = typer.Typer(
    name="<name>",
    help="<Skill name> — short description.",
    no_args_is_help=True,
)

console = Console()


def _handle_api_error(e: <Service>Error) -> None:
    """Print an API error and exit."""
    rprint(f"[red]\u2717 {e}[/red]")
    raise typer.Exit(code=1)


# ── Read Commands ────────────────────────────────────────────
# Start with read-only commands. These are safe and let you
# verify the API client works.


# @app.command("list")
# def list_things(
#     output_json: bool = typer.Option(False, "--json", help="Output as JSON."),
# ) -> None:
#     """List all things."""
#     try:
#         client = get_client()
#         data = client.list_things()
#     except <Service>Error as e:
#         _handle_api_error(e)
#
#     if output_json:
#         typer.echo(json.dumps(data, indent=2))
#         return
#
#     # Rich table output
#     table = Table(title="Things")
#     table.add_column("ID", style="cyan")
#     table.add_column("Name")
#     for item in data:
#         table.add_row(str(item.get("id")), item.get("name", ""))
#     console.print(table)


# ── Write Commands ───────────────────────────────────────────
# Add write commands after read commands work.
# Always require --apply for state changes.
# Always require --yes for destructive operations.


# @app.command("create")
# def create_thing(
#     name: str = typer.Argument(..., help="Thing name."),
#     output_json: bool = typer.Option(False, "--json"),
# ) -> None:
#     """Create a new thing."""
#     ...


# @app.command("delete")
# def delete_thing(
#     thing_id: int = typer.Argument(..., help="Thing ID."),
#     yes: bool = typer.Option(False, "--yes", "-y", help="Skip confirmation."),
# ) -> None:
#     """Delete a thing."""
#     if not yes:
#         confirm = typer.confirm(f"Delete thing {thing_id}?")
#         if not confirm:
#             raise typer.Abort()
#     ...


# ── Push Command ─────────────────────────────────────────────
# Push contacts from another skill to this service.
# Uses db.connection(attach_skills=[...]) — NEVER import other skills.


# @app.command("push")
# def push(
#     target_id: int = typer.Argument(..., help="Target ID."),
#     skill: str = typer.Option("crm", "--skill", help="Skill to read contacts from."),
#     apply: bool = typer.Option(False, "--apply", help="Actually push. Default is dry run."),
#     force: bool = typer.Option(False, "--force", help="Bypass dedup."),
#     output_json: bool = typer.Option(False, "--json"),
# ) -> None:
#     """Push contacts to <service>."""
#     ...
