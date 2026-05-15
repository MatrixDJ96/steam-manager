"""CLI entry point: assembles the Typer `app` and exposes `main()`.

Layout follows the pip/pipx convention: each top-level command lives in its
own `<verb>_cmd.py` module (list, diff, apply, clear, open, backup, restore,
update) and each sub-typer family lives in `<name>_cmd.py` (config,
shortcuts, scopebuddy).
Every command registers itself via the `@app.command()` decorator at import
time; this module imports each module purely for that side effect.

Dependency rules (see docs/architecture.md § Layers):
- cli/ imports from io/, policy, safety, render, models — never the reverse
- io/ is import-free of CLI concerns
- _helpers (cli/_*.py) may import each other; *_cmd.py modules import them
"""
from __future__ import annotations

from steam_manager.cli._common import ExitCode
from steam_manager.cli.app import app


# --- Register top-level commands by importing their modules -----------------
#
# Each *_cmd module's @app.command() decorator runs at import time, attaching
# the command to `app`. Import order is `--help` order: Typer lists commands,
# and their rich_help_panel groups, as registered (sub-typers come last).
from steam_manager.cli import (  # noqa: E402, F401, I001  side-effect imports
    list_cmd,
    diff_cmd,
    apply_cmd,
    clear_cmd,
    backup_cmd,
    restore_cmd,
    open_cmd,
    update_cmd,
)

# --- Register sub-typer families -------------------------------------------
from steam_manager.cli.config_cmd import config_app  # noqa: E402
from steam_manager.cli.scopebuddy_cmd import scopebuddy_app  # noqa: E402
from steam_manager.cli.shortcuts_cmd import shortcuts_app  # noqa: E402

app.add_typer(config_app, name="config", rich_help_panel="Manage")
app.add_typer(scopebuddy_app, name="scopebuddy", rich_help_panel="Steam tools")
app.add_typer(shortcuts_app, name="shortcuts", rich_help_panel="Steam tools")

# Short hidden aliases (functional, omitted from `--help`).
app.add_typer(scopebuddy_app, name="scb", hidden=True)
app.add_typer(shortcuts_app, name="sct", hidden=True)


def main() -> None:
    """Entry point. Caps the `--help` width then dispatches the CLI.

    Standalone Click always ends in SystemExit. The passive update notifier
    runs after exit code 0 (OK) or 1 (DRIFT, also Ctrl-C's Abort), never after
    an error code or an uncaught exception: don't spam a notifier when the
    user has a real problem. A policy file that fails to load ends in a
    one-line error and exit 3 instead of a traceback.
    """
    import sys

    import typer.main
    import typer.rich_utils

    from steam_manager import render
    from steam_manager.models import PolicyError

    # Typer reads this module global when it builds the help console.
    typer.rich_utils.MAX_WIDTH = min(render.effective_max_width(), render.MAX_HELP_WIDTH)
    click_app = typer.main.get_command(app)
    try:
        click_app()
    except PolicyError as exc:
        render.error(f"Invalid policy: {exc}")
        sys.exit(ExitCode.PARSE_ERROR)
    except SystemExit as exc:
        if exc.code in (None, ExitCode.OK, ExitCode.DRIFT):
            # Best-effort: first non-flag arg from argv is the invoked sub-command.
            invoked = next((a for a in sys.argv[1:] if not a.startswith("-")), None)
            # `update` has replaced the binary that lazy imports read from.
            if invoked != "update":
                from steam_manager.cli._update_check import run_post_command_hook
                run_post_command_hook(invoked)
        raise
