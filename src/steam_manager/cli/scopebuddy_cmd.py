"""`steam-manager scopebuddy` — dashboard, observe and init for ScopeBuddy per-game configs.

ScopeBuddy is an external tool with per-game `.conf` files under
`~/.config/scopebuddy/games/steam/<appid>.conf`. This sub-typer opens the
dashboard TUI by default on an interactive terminal, reports
missing/orphan configs (`scopebuddy observe`, the default over a pipe)
and seeds new stubs (`scopebuddy init`). The `scb` hidden alias is
registered as a short shortcut — `scopebuddy` is the canonical name.
"""
from __future__ import annotations

import typer

from steam_manager import policy, render
from steam_manager.cli import _appinfo
from steam_manager.cli._appinfo import is_listable
from steam_manager.cli._checkpoint import make_checkpoint
from steam_manager.cli._common import (
    ExitCode,
    discover_steam,
    policy_paths,
    scb_dir,
    scb_ui_mode,
)
from steam_manager.cli._config_entry import _ui_is_interactive
from steam_manager.cli._targets import (
    effective_target_spec,
    resolve_target_users,
    target_users_banner,
)
from steam_manager.io import discovery, localconfig_vdf
from steam_manager.io import scopebuddy as scb_mod


scopebuddy_app = typer.Typer(
    help="ScopeBuddy: dashboard (default on a terminal), observe, init of base configs."
)


@scopebuddy_app.callback(invoke_without_command=True)
def scb_default(
    ctx: typer.Context,
    user: str | None = typer.Option(
        None, "--user",
        help="Target only this account (overrides target_users)",
    ),
    all_users: bool = typer.Option(
        False, "--all-users",
        help="Target all local accounts",
    ),
):
    if ctx.invoked_subcommand is not None:
        return
    # Default action: the dashboard TUI on an interactive terminal, the plain
    # observe report otherwise. STEAM_MANAGER_SCB_UI (tui|observe) overrides.
    # Explicit `scopebuddy observe`/`init` never reach this callback.
    mode = scb_ui_mode() or ("tui" if _ui_is_interactive() else "observe")
    if mode == "tui":
        try:
            games, launch = _resolve_scb_games(user=user, all_users=all_users)
            from steam_manager.cli import tui as _tui
            _tui.run_scb(scb_dir(), games, launch)
            raise typer.Exit(ExitCode.OK)
        except typer.Exit:
            raise
        except Exception:  # noqa: BLE001 — never wedge the terminal on a TUI failure
            render.warning("TUI unavailable, falling back to observe.")
    _scb_observe(user=user, all_users=all_users)


def _resolve_scb_games(
    user: str | None = None, all_users: bool = False
) -> tuple[list, dict[str, str | None]]:
    """Resolve the target user's installed games and their launch options for
    the dashboard, using the same discovery/policy/target code as observe.
    Raises typer.Exit(PARSE_ERROR) when no account matches the target spec."""
    ctx = discover_steam()
    apps = discovery.list_apps(ctx)
    users = discovery.list_users(ctx)
    engine = policy.load(policy_paths())

    target_spec = effective_target_spec(engine.target_users, user, all_users)
    targets = resolve_target_users(users, target_spec)
    if not targets:
        render.error(f"No user matches {target_spec!r}.")
        raise typer.Exit(ExitCode.PARSE_ERROR)

    primary = targets[0]
    types = _appinfo.appinfo_types()
    games = [a for a in apps if a.installed and is_listable(a, types)]
    launch = {a.appid: localconfig_vdf.get_launch_options(primary, a.appid) for a in games}
    return games, launch


@scopebuddy_app.command("observe")
def scb_observe_cmd(
    user: str | None = typer.Option(
        None, "--user",
        help="Target only this account (overrides target_users)",
    ),
    all_users: bool = typer.Option(
        False, "--all-users",
        help="Target all local accounts",
    ),
):
    """Report missing/orphan ScopeBuddy configs."""
    _scb_observe(user=user, all_users=all_users)


def _scb_observe(user: str | None = None, all_users: bool = False):
    ctx = discover_steam()
    apps = discovery.list_apps(ctx)
    users = discovery.list_users(ctx)
    engine = policy.load(policy_paths())

    target_spec = effective_target_spec(engine.target_users, user, all_users)
    targets = resolve_target_users(users, target_spec)
    if not targets:
        render.error(f"No user matches {target_spec!r}.")
        raise typer.Exit(ExitCode.PARSE_ERROR)

    render.info(target_users_banner(users, target_spec))

    primary = targets[0]
    types = _appinfo.appinfo_types()
    games = [a for a in apps if a.installed and is_listable(a, types)]
    launch = {a.appid: localconfig_vdf.get_launch_options(primary, a.appid) for a in games}
    installed_ids = [a.appid for a in games]
    by_id = {a.appid: a for a in games}

    obs = scb_mod.observe(scb_dir(), installed_ids, launch)

    missing_rows = sorted(
        [(
            render.link_cell(str(by_id[appid].compatdata_path), appid)
            if appid in by_id else appid,
            render.link_cell(str(by_id[appid].install_path),
                             by_id[appid].name) if appid in by_id else "?",
         )
         for appid in obs.missing_configs],
        key=lambda r: r[1].lower(),
    )
    orphan_rows = sorted(
        [(
            appid,
            render.link_cell(str(scb_dir() / f"{appid}.conf"),
                             str(scb_dir() / f"{appid}.conf")),
         )
         for appid in obs.orphan_configs],
        key=lambda r: (int(r[0]) if r[0].isdigit() else 10**18, r[0]),
    )

    if missing_rows:
        typer.echo(render.simple_table_str(
            f"Missing configs [bold]({len(missing_rows)})[/bold]",
            [("AppID", "right"), "Name"],
            missing_rows,
            border_style="yellow",
        ))
    if orphan_rows:
        typer.echo(render.simple_table_str(
            f"Orphan configs [bold]({len(orphan_rows)})[/bold]",
            [("AppID", "right"), "Path"],
            orphan_rows,
            border_style="yellow",
        ))

    issues = len(missing_rows) + len(orphan_rows)
    # missing_configs is a subset of games_with_scb_launch; the dashboard
    # counts a missing game as missing only, never as active too.
    active = len(obs.games_with_scb_launch) - len(obs.missing_configs)
    if not issues:
        render.success(
            f"All good. [bold]{active}[/bold] "
            f"games with scopebuddy active."
        )
    else:
        render.info(
            f"[bold]{active}[/bold] active, "
            f"[bold]{len(missing_rows)}[/bold] missing, "
            f"[bold]{len(orphan_rows)}[/bold] orphans."
        )

    raise typer.Exit(ExitCode.DRIFT if issues else ExitCode.OK)


@scopebuddy_app.command("init")
def scb_init_cmd(
    appid: str | None = typer.Argument(None),
    missing: bool = typer.Option(False, "--missing", help="Init all missing configs"),
    force: bool = typer.Option(False, "--force", help="Overwrite without prompting"),
    user: str | None = typer.Option(
        None, "--user",
        help="Target only this account (overrides target_users)",
    ),
    all_users: bool = typer.Option(
        False, "--all-users",
        help="Target all local accounts",
    ),
):
    """Create L1 stub for one or more games."""
    ctx = discover_steam()
    apps = discovery.list_apps(ctx)
    types = _appinfo.appinfo_types()
    games = [a for a in apps if a.installed and is_listable(a, types)]
    by_id = {a.appid: a for a in games}

    if appid:
        targets = [appid]
    elif missing:
        users_list = discovery.list_users(ctx)
        engine = policy.load(policy_paths())
        target_spec = effective_target_spec(engine.target_users, user, all_users)
        target_users = resolve_target_users(users_list, target_spec)
        if not target_users:
            render.error(f"No user matches {target_spec!r}.")
            raise typer.Exit(ExitCode.PARSE_ERROR)
        primary = target_users[0]
        launch = {a.appid: localconfig_vdf.get_launch_options(primary, a.appid) for a in games}
        obs = scb_mod.observe(scb_dir(), list(by_id.keys()), launch)
        targets = obs.missing_configs
    else:
        games_sorted = sorted(games, key=lambda a: a.name.lower())
        choices = []
        all_exist = True
        for a in games_sorted:
            exists = (scb_dir() / f"{a.appid}.conf").exists()
            if not exists:
                all_exist = False
            choices.append((a.appid, f"{a.name} ({a.appid})", exists))

        if all_exist:
            render.info("All games already have a scopebuddy config.")
            raise typer.Exit(ExitCode.OK)

        targets = render.select_apps_interactive(choices)

    if not targets:
        render.info("No games to initialize.")
        raise typer.Exit(ExitCode.OK)

    if force:
        overwritten = {f"scopebuddy/{tid}.conf": scb_dir() / f"{tid}.conf"
                       for tid in targets
                       if tid in by_id and (scb_dir() / f"{tid}.conf").is_file()}
        if overwritten:
            archive = make_checkpoint(trigger="scb-init", files=overwritten)
            render.success(
                f"Backup checkpoint [bold cyan]{archive.name.removesuffix('.tar.gz')}"
                "[/bold cyan] created"
            )

    for tid in targets:
        if tid not in by_id:
            render.warning(
                f"AppID [bold]{tid}[/bold] not installed or not a game, skipping."
            )
            continue
        target_path = scb_dir() / f"{tid}.conf"
        try:
            scb_mod.init_stub(target_path, by_id[tid].name, force=force)
            render.success(f"Created [dim]{target_path}[/dim]")
        except FileExistsError:
            render.warning(
                f"[dim]{target_path}[/dim] already exists. Use --force to overwrite."
            )

    raise typer.Exit(ExitCode.OK)
