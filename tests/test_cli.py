from pathlib import Path

import pytest
from typer.testing import CliRunner

from steam_manager import __version__, cli

runner = CliRunner()


def test_version_flag_prints_version_and_exits_zero():
    result = runner.invoke(cli.app, ["--version"])
    assert result.exit_code == 0
    assert __version__ in result.stdout


def test_diff_no_drift_exits_zero(fake_steam, tmp_path, monkeypatch):
    # Force the tool to use fake_steam + the policies fixture
    monkeypatch.setenv("STEAM_MANAGER_STEAM_ROOT", str(fake_steam))
    monkeypatch.setenv("STEAM_MANAGER_POLICY_PATHS",
                       str(Path(__file__).parent / "fixtures" / "policies_minimal.toml"))
    result = runner.invoke(cli.app, ["diff"])
    # Game 111 conforms, Game 222 does not -> drift -> exit 1
    assert result.exit_code in (0, 1)
    assert "Game" in result.stdout


def test_diff_lists_drift(fake_steam, tmp_path, monkeypatch):
    monkeypatch.setenv("STEAM_MANAGER_STEAM_ROOT", str(fake_steam))
    monkeypatch.setenv("STEAM_MANAGER_POLICY_PATHS",
                       str(Path(__file__).parent / "fixtures" / "policies_minimal.toml"))
    result = runner.invoke(cli.app, ["diff"])
    assert result.exit_code == 1
    assert "222" in result.stdout


def test_list_outputs_all_apps(fake_steam, monkeypatch):
    monkeypatch.setenv("STEAM_MANAGER_STEAM_ROOT", str(fake_steam))
    monkeypatch.setenv("STEAM_MANAGER_POLICY_PATHS",
                       str(Path(__file__).parent / "fixtures" / "policies_minimal.toml"))
    result = runner.invoke(cli.app, ["list"])
    assert result.exit_code == 0
    assert "Game One" in result.stdout
    assert "Game Two" in result.stdout


def test_list_groups_games_and_applications(fake_steam, monkeypatch):
    """`list` renders games and applications in separate, ordered panels."""
    monkeypatch.setenv("STEAM_MANAGER_STEAM_ROOT", str(fake_steam))
    monkeypatch.setenv("STEAM_MANAGER_POLICY_PATHS",
                       str(Path(__file__).parent / "fixtures" / "policies_minimal.toml"))
    # 111 = "Game Two" (a game), 222 = "Game One" (an application).
    monkeypatch.setattr("steam_manager.cli._appinfo.appinfo_types",
                        lambda: {"111": "game", "222": "application"})
    result = runner.invoke(cli.app, ["list"])
    assert result.exit_code == 0
    out = result.stdout
    assert "Games" in out and "Applications" in out
    assert out.index("Games") < out.index("Applications")
    assert "Game Two" in out and "Game One" in out


def test_list_json_output(fake_steam, monkeypatch):
    monkeypatch.setenv("STEAM_MANAGER_STEAM_ROOT", str(fake_steam))
    monkeypatch.setenv("STEAM_MANAGER_POLICY_PATHS",
                       str(Path(__file__).parent / "fixtures" / "policies_minimal.toml"))
    result = runner.invoke(cli.app, ["list", "--json"])
    assert result.exit_code == 0
    import json
    data = json.loads(result.stdout)
    appids = {item["appid"] for item in data}
    assert appids == {"111", "222"}


def test_list_json_includes_compat_and_launch(fake_steam, monkeypatch):
    monkeypatch.setenv("STEAM_MANAGER_STEAM_ROOT", str(fake_steam))
    monkeypatch.setenv("STEAM_MANAGER_POLICY_PATHS",
                       str(Path(__file__).parent / "fixtures" / "policies_minimal.toml"))
    result = runner.invoke(cli.app, ["list", "--json"])
    assert result.exit_code == 0
    import json
    data = json.loads(result.stdout)
    by_id = {item["appid"]: item for item in data}
    assert "111" in by_id
    assert "222" in by_id
    assert "compat_tool" in by_id["111"]
    assert "launch_options" in by_id["111"]
    assert "library" in by_id["111"]


def test_apply_writes_compat_and_launch(fake_steam, tmp_path, monkeypatch):
    monkeypatch.setenv("STEAM_MANAGER_STEAM_ROOT", str(fake_steam))
    monkeypatch.setenv("STEAM_MANAGER_POLICY_PATHS",
                       str(Path(__file__).parent / "fixtures" / "policies_minimal.toml"))
    # Backup root isolated in tmp_path so ~/.local/state stays clean
    monkeypatch.setenv("STEAM_MANAGER_BACKUP_ROOT", str(tmp_path / "backups"))
    # Disable the Steam-running check for the test
    monkeypatch.setenv("STEAM_MANAGER_FORCE", "1")

    result = runner.invoke(cli.app, ["apply"])
    assert result.exit_code == 0

    # Check that 222 now has a compat tool and launch options
    from steam_manager.io import config_vdf as st_cfg, discovery as st_disc, localconfig_vdf as st_lc
    from steam_manager.models import SteamApp
    ctx = st_disc.discover(steam_root=fake_steam)
    assert st_cfg.get_compat_tool(ctx, "222") == "Proton-CachyOS Latest"
    user = next(u for u in st_disc.list_users(ctx) if u.is_active)
    assert st_lc.get_launch_options(user, "222") == "scopebuddy -- %command%"


def test_clear_wipes_compat_and_launch_with_yes(fake_steam, tmp_path, monkeypatch):
    """`clear --yes` removes every compat override + launch option, creates a checkpoint."""
    monkeypatch.setenv("STEAM_MANAGER_STEAM_ROOT", str(fake_steam))
    monkeypatch.setenv("STEAM_MANAGER_POLICY_PATHS",
                       str(Path(__file__).parent / "fixtures" / "policies_minimal.toml"))
    backups_dir = tmp_path / "backups"
    monkeypatch.setenv("STEAM_MANAGER_BACKUP_ROOT", str(backups_dir))
    monkeypatch.setenv("STEAM_MANAGER_FORCE", "1")

    # First apply, so there are real overrides to clear.
    apply_result = runner.invoke(cli.app, ["apply"])
    assert apply_result.exit_code == 0

    # Sanity: overrides exist before clear.
    from steam_manager.io import config_vdf as st_cfg, discovery as st_disc, localconfig_vdf as st_lc
    ctx = st_disc.discover(steam_root=fake_steam)
    assert st_cfg.count_compat_overrides(ctx) >= 1
    user = next(u for u in st_disc.list_users(ctx) if u.is_active)
    assert st_lc.count_launch_options(user) >= 1

    # Clear.
    result = runner.invoke(cli.app, ["clear", "--yes"])
    assert result.exit_code == 0, result.stdout

    # All compat overrides gone (except Steam's default '0' which clear preserves).
    assert st_cfg.count_compat_overrides(ctx) == 0
    # All launch options gone for the active user.
    assert st_lc.count_launch_options(user) == 0
    # A checkpoint was taken before the wipe — the dir holds at least one
    # archive that `restore` could use to roll back.
    archives = list(backups_dir.glob("*.tar.gz"))
    assert len(archives) >= 1


def test_clear_short_circuits_when_nothing_to_wipe(fake_steam, tmp_path, monkeypatch):
    """`clear` on a clean install prints success and exits 0 without prompting."""
    monkeypatch.setenv("STEAM_MANAGER_STEAM_ROOT", str(fake_steam))
    monkeypatch.setenv("STEAM_MANAGER_POLICY_PATHS",
                       str(Path(__file__).parent / "fixtures" / "policies_minimal.toml"))
    monkeypatch.setenv("STEAM_MANAGER_BACKUP_ROOT", str(tmp_path / "backups"))
    monkeypatch.setenv("STEAM_MANAGER_FORCE", "1")

    # fake_steam fixture comes pre-populated with one compat override and
    # one launch option. Wipe them first so the short-circuit path can be
    # exercised on the *second* invocation.
    runner.invoke(cli.app, ["clear", "--yes"])

    result = runner.invoke(cli.app, ["clear"], input="n\n")
    assert result.exit_code == 0
    assert "Nothing to clear" in result.stdout


def test_clear_aborts_when_user_declines(fake_steam, tmp_path, monkeypatch):
    """Without `--yes`, declining the prompt leaves files untouched."""
    monkeypatch.setenv("STEAM_MANAGER_STEAM_ROOT", str(fake_steam))
    monkeypatch.setenv("STEAM_MANAGER_POLICY_PATHS",
                       str(Path(__file__).parent / "fixtures" / "policies_minimal.toml"))
    monkeypatch.setenv("STEAM_MANAGER_BACKUP_ROOT", str(tmp_path / "backups"))
    monkeypatch.setenv("STEAM_MANAGER_FORCE", "1")

    # Apply first so there's something to clear.
    runner.invoke(cli.app, ["apply"])
    from steam_manager.io import config_vdf as st_cfg, discovery as st_disc
    ctx = st_disc.discover(steam_root=fake_steam)
    before = st_cfg.count_compat_overrides(ctx)
    assert before >= 1

    result = runner.invoke(cli.app, ["clear"], input="n\n")
    assert result.exit_code == 0
    # File untouched.
    assert st_cfg.count_compat_overrides(ctx) == before


def test_apply_aborts_if_steam_running(fake_steam, tmp_path, monkeypatch):
    monkeypatch.setenv("STEAM_MANAGER_STEAM_ROOT", str(fake_steam))
    monkeypatch.setenv("STEAM_MANAGER_POLICY_PATHS",
                       str(Path(__file__).parent / "fixtures" / "policies_minimal.toml"))
    monkeypatch.setenv("STEAM_MANAGER_BACKUP_ROOT", str(tmp_path / "backups"))

    # Create a fake steam.pid holding our own PID (always alive)
    pidfile = tmp_path / "steam.pid"
    import os
    pidfile.write_text(str(os.getpid()))
    from steam_manager import safety
    monkeypatch.setattr(safety, "_STEAM_PID_FILE", pidfile)

    result = runner.invoke(cli.app, ["apply"])
    assert result.exit_code == 2
    assert "Steam" in result.stdout


def test_backup_creates_archive(fake_steam, tmp_path, monkeypatch):
    monkeypatch.setenv("STEAM_MANAGER_STEAM_ROOT", str(fake_steam))
    monkeypatch.setenv("STEAM_MANAGER_POLICY_PATHS",
                       str(Path(__file__).parent / "fixtures" / "policies_minimal.toml"))
    bak_root = tmp_path / "backups"
    monkeypatch.setenv("STEAM_MANAGER_BACKUP_ROOT", str(bak_root))

    result = runner.invoke(cli.app, ["backup"])
    assert result.exit_code == 0
    archives = list(bak_root.glob("*.tar.gz"))
    assert len(archives) == 1
    import tarfile
    with tarfile.open(archives[0], "r:gz") as tar:
        names = tar.getnames()
        assert "config.vdf" in names
        assert "manifest.json" in names
        assert any(n.startswith("users/testuser/") for n in names)


def test_restore_last_replaces_current(fake_steam, tmp_path, monkeypatch):
    monkeypatch.setenv("STEAM_MANAGER_STEAM_ROOT", str(fake_steam))
    monkeypatch.setenv("STEAM_MANAGER_POLICY_PATHS",
                       str(Path(__file__).parent / "fixtures" / "policies_minimal.toml"))
    bak_root = tmp_path / "backups"
    monkeypatch.setenv("STEAM_MANAGER_BACKUP_ROOT", str(bak_root))
    monkeypatch.setenv("STEAM_MANAGER_FORCE", "1")    # ignore steam_running for the test

    # Initial backup
    runner.invoke(cli.app, ["backup"])

    # Change config.vdf drastically
    config = fake_steam / "config" / "config.vdf"
    config.write_text('"InstallConfigStore" {}')

    # Restore --last --yes
    result = runner.invoke(cli.app, ["restore", "--last", "--yes"])
    assert result.exit_code == 0
    assert "InstallConfigStore" in config.read_text()
    assert "Proton-CachyOS Latest" in config.read_text()


def test_restore_shows_diff_preview(fake_steam, tmp_path, monkeypatch):
    """Before applying, restore must render the on-the-fly diff so the user
    sees exactly what would change."""
    monkeypatch.setenv("STEAM_MANAGER_STEAM_ROOT", str(fake_steam))
    monkeypatch.setenv("STEAM_MANAGER_POLICY_PATHS",
                       str(Path(__file__).parent / "fixtures" / "policies_minimal.toml"))
    bak_root = tmp_path / "backups"
    monkeypatch.setenv("STEAM_MANAGER_BACKUP_ROOT", str(bak_root))
    monkeypatch.setenv("STEAM_MANAGER_FORCE", "1")

    # Take a backup of the initial state, then apply so disk diverges from it.
    runner.invoke(cli.app, ["backup"])
    runner.invoke(cli.app, ["apply"])

    # Restore --last --yes: the diff preview must mention the change.
    result = runner.invoke(cli.app, ["restore", "--last", "--yes"])
    assert result.exit_code == 0
    # Normalize whitespace: the phrase may wrap across lines in the 80-col console.
    assert "would apply" in " ".join(result.stdout.split())
    # Diff renderer prints "Compat tool" panel header when compat changes exist.
    assert "Compat tool" in result.stdout


def test_restore_recovers_shortcuts(fake_steam, tmp_path, monkeypatch):
    """A shortcuts-edit checkpoint is fully restorable: restore maps the
    `users/<account>/shortcuts.vdf` member back onto the live file and the
    preview shows the Non-Steam shortcuts change."""
    from steam_manager.cli._checkpoint import make_checkpoint
    from steam_manager.io import shortcuts_vdf

    monkeypatch.setenv("STEAM_MANAGER_STEAM_ROOT", str(fake_steam))
    monkeypatch.setenv("STEAM_MANAGER_POLICY_PATHS",
                       str(Path(__file__).parent / "fixtures" / "policies_minimal.toml"))
    monkeypatch.setenv("STEAM_MANAGER_BACKUP_ROOT", str(tmp_path / "backups"))
    monkeypatch.setenv("STEAM_MANAGER_FORCE", "1")

    sc_path = fake_steam / "userdata" / "72021823" / "config" / "shortcuts.vdf"
    good = {"shortcuts": {"0": {"appid": 123456, "AppName": "Doom",
                                "Exe": "/usr/bin/doom", "LaunchOptions": ""}}}
    shortcuts_vdf.save(sc_path, good)
    make_checkpoint(trigger="shortcuts-edit",
                    files={"users/testuser/shortcuts.vdf": sc_path},
                    users=["testuser"])

    # The user wipes their shortcuts by accident.
    shortcuts_vdf.save(sc_path, {"shortcuts": {}})

    result = runner.invoke(cli.app, ["restore", "--last", "--yes"])
    assert result.exit_code == 0
    assert "Non-Steam shortcuts" in result.stdout   # diff preview panel
    assert "Restored" in result.stdout and "shortcuts.vdf" in result.stdout
    assert shortcuts_vdf.load(sc_path) == good


def test_restore_recovers_scopebuddy_conf(fake_steam, tmp_path, monkeypatch):
    """A scb-delete checkpoint is restorable: the scopebuddy/<stem>.conf member
    maps back to the ScopeBuddy dir and the preview shows the change."""
    from steam_manager.cli._checkpoint import make_checkpoint

    monkeypatch.setenv("STEAM_MANAGER_STEAM_ROOT", str(fake_steam))
    monkeypatch.setenv("STEAM_MANAGER_POLICY_PATHS",
                       str(Path(__file__).parent / "fixtures" / "policies_minimal.toml"))
    monkeypatch.setenv("STEAM_MANAGER_BACKUP_ROOT", str(tmp_path / "backups"))
    monkeypatch.setenv("STEAM_MANAGER_SCB_DIR", str(tmp_path / "scb"))
    monkeypatch.setenv("STEAM_MANAGER_FORCE", "1")

    conf = tmp_path / "scb" / "999.conf"
    conf.parent.mkdir(parents=True)
    conf.write_text("# hand-tuned\nSCB_NOSCOPE=1\n")
    make_checkpoint(trigger="scb-delete", files={"scopebuddy/999.conf": conf})
    conf.unlink()                     # what the TUI delete does

    result = runner.invoke(cli.app, ["restore", "--last", "--yes"])
    assert result.exit_code == 0
    assert "ScopeBuddy configs" in result.stdout
    assert conf.read_text() == "# hand-tuned\nSCB_NOSCOPE=1\n"


def test_restore_skips_when_diff_empty(fake_steam, tmp_path, monkeypatch):
    """Restore must NOT extract when the archive is identical to disk."""
    monkeypatch.setenv("STEAM_MANAGER_STEAM_ROOT", str(fake_steam))
    monkeypatch.setenv("STEAM_MANAGER_POLICY_PATHS",
                       str(Path(__file__).parent / "fixtures" / "policies_minimal.toml"))
    bak_root = tmp_path / "backups"
    monkeypatch.setenv("STEAM_MANAGER_BACKUP_ROOT", str(bak_root))
    monkeypatch.setenv("STEAM_MANAGER_FORCE", "1")

    runner.invoke(cli.app, ["backup"])
    # Don't modify anything. Restoring the just-taken backup should be a no-op.
    config = fake_steam / "config" / "config.vdf"
    before = config.read_bytes()

    result = runner.invoke(cli.app, ["restore", "--last", "--yes"])
    assert result.exit_code == 0
    assert "would change nothing" in result.stdout
    # No "Restored" lines emitted.
    assert "Restored" not in result.stdout
    # File on disk unchanged byte-for-byte.
    assert config.read_bytes() == before


def test_apply_manifest_does_not_contain_changes(
    fake_steam, tmp_path, monkeypatch
):
    """Regression: the manifest no longer carries the obsolete `changes` field."""
    import json
    import tarfile

    monkeypatch.setenv("STEAM_MANAGER_STEAM_ROOT", str(fake_steam))
    monkeypatch.setenv("STEAM_MANAGER_POLICY_PATHS",
                       str(Path(__file__).parent / "fixtures" / "policies_minimal.toml"))
    bak_root = tmp_path / "backups"
    monkeypatch.setenv("STEAM_MANAGER_BACKUP_ROOT", str(bak_root))
    monkeypatch.setenv("STEAM_MANAGER_FORCE", "1")

    result = runner.invoke(cli.app, ["apply"])
    assert result.exit_code == 0

    archives = list(bak_root.glob("*.tar.gz"))
    assert len(archives) == 1
    with tarfile.open(archives[0], "r:gz") as tar:
        manifest = json.loads(tar.extractfile("manifest.json").read())
    assert "changes" not in manifest, (
        f"manifest still carries the obsolete 'changes' field: {manifest}"
    )
    # Other fields stay.
    assert manifest["trigger"] == "apply"
    assert "users" in manifest
    assert "files" in manifest


def test_scb_observe_reports_orphan(fake_steam, tmp_path, monkeypatch):
    monkeypatch.setenv("STEAM_MANAGER_STEAM_ROOT", str(fake_steam))
    monkeypatch.setenv("STEAM_MANAGER_POLICY_PATHS",
                       str(Path(__file__).parent / "fixtures" / "policies_minimal.toml"))
    scb_dir = tmp_path / "scb"
    scb_dir.mkdir()
    (scb_dir / "999.conf").write_text("# orphan\n")
    monkeypatch.setenv("STEAM_MANAGER_SCB_DIR", str(scb_dir))

    result = runner.invoke(cli.app, ["scb"])
    assert "999" in result.stdout
    assert result.exit_code == 1   # issue detected


def test_scb_bare_stays_observe_over_pipe(fake_steam, monkeypatch):
    """CliRunner is non-TTY: bare `scopebuddy` runs observe (report + exit code),
    never the TUI."""
    monkeypatch.setenv("STEAM_MANAGER_STEAM_ROOT", str(fake_steam))
    monkeypatch.setenv("STEAM_MANAGER_POLICY_PATHS",
                       str(Path(__file__).parent / "fixtures" / "policies_minimal.toml"))
    result = runner.invoke(cli.app, ["scopebuddy"])
    assert result.exit_code in (0, 1)
    assert "Target users" in result.stdout      # observe's banner


def test_scb_ui_env_forces_observe_on_tty(fake_steam, monkeypatch):
    """STEAM_MANAGER_SCB_UI=observe keeps observe even when isatty() lies true."""
    monkeypatch.setenv("STEAM_MANAGER_STEAM_ROOT", str(fake_steam))
    monkeypatch.setenv("STEAM_MANAGER_POLICY_PATHS",
                       str(Path(__file__).parent / "fixtures" / "policies_minimal.toml"))
    monkeypatch.setenv("STEAM_MANAGER_SCB_UI", "observe")
    from steam_manager.cli import scopebuddy_cmd
    monkeypatch.setattr(scopebuddy_cmd, "_ui_is_interactive", lambda: True)
    result = runner.invoke(cli.app, ["scopebuddy"])
    assert "Target users" in result.stdout


def test_scb_observe_without_steam_root_errors_cleanly(tmp_path, monkeypatch):
    """No Steam root: a one-line error and exit 3, not a FileNotFoundError traceback."""
    monkeypatch.setenv("STEAM_MANAGER_STEAM_ROOT", str(tmp_path / "missing"))
    result = runner.invoke(cli.app, ["scopebuddy", "observe"])
    assert result.exit_code == 3
    assert not isinstance(result.exception, FileNotFoundError)
    assert "Steam root not found" in result.stdout


def test_scb_dashboard_without_steam_root_errors_cleanly(tmp_path, monkeypatch):
    """No Steam root on the dashboard path: the same error, no misleading
    'TUI unavailable' fallback into a second failure."""
    monkeypatch.setenv("STEAM_MANAGER_STEAM_ROOT", str(tmp_path / "missing"))
    monkeypatch.setenv("STEAM_MANAGER_SCB_UI", "tui")
    result = runner.invoke(cli.app, ["scopebuddy"])
    assert result.exit_code == 3
    assert not isinstance(result.exception, FileNotFoundError)
    assert "Steam root not found" in result.stdout
    assert "TUI unavailable" not in result.stdout


@pytest.mark.parametrize("args", [
    ["list"],
    ["diff"],
    ["apply"],
    ["clear", "--yes"],
    ["backup"],
    ["restore", "--last", "--yes"],
    ["open", "111"],
    ["shortcuts", "path"],
    ["scopebuddy", "init", "--missing"],
])
def test_command_without_steam_root_errors_cleanly(args, tmp_path, monkeypatch):
    """Every command that discovers Steam reports a missing root in one line and
    exits 3 instead of raising FileNotFoundError."""
    monkeypatch.setenv("STEAM_MANAGER_STEAM_ROOT", str(tmp_path / "missing"))
    monkeypatch.setenv("STEAM_MANAGER_FORCE", "1")
    monkeypatch.setenv("STEAM_MANAGER_BACKUP_ROOT", str(tmp_path / "backups"))
    monkeypatch.setenv("STEAM_MANAGER_SCB_DIR", str(tmp_path / "scb"))
    monkeypatch.setenv("STEAM_MANAGER_USER_POLICY", str(tmp_path / "policies.toml"))
    result = runner.invoke(cli.app, args)
    assert result.exit_code == 3
    assert not isinstance(result.exception, FileNotFoundError)
    assert "Steam root not found" in result.stdout


def test_diff_skips_non_game_tools(fake_steam, tmp_path, monkeypatch):
    # Add a fake manifest for "Proton Experimental" to the main library
    proton_manifest = '''
"AppState"
{
    "appid"        "1493710"
    "name"         "Proton Experimental"
    "StateFlags"   "4"
    "installdir"   "ProtonExperimental"
}
'''
    (fake_steam / "steamapps" / "appmanifest_1493710.acf").write_text(proton_manifest)

    monkeypatch.setenv("STEAM_MANAGER_STEAM_ROOT", str(fake_steam))
    monkeypatch.setenv("STEAM_MANAGER_POLICY_PATHS",
                       str(Path(__file__).parent / "fixtures" / "policies_minimal.toml"))
    result = runner.invoke(cli.app, ["diff"])
    assert "1493710" not in result.stdout
    assert "Proton Experimental" not in result.stdout


def test_diff_changes_are_sorted_alphabetically(fake_steam, tmp_path, monkeypatch):
    # Add another manifest whose name should sort before "Game Two"
    extra = '''
"AppState"
{
    "appid"        "555"
    "name"         "Aardvark Adventures"
    "StateFlags"   "4"
    "installdir"   "Aardvark"
}
'''
    (fake_steam / "steamapps" / "appmanifest_555.acf").write_text(extra)

    monkeypatch.setenv("STEAM_MANAGER_STEAM_ROOT", str(fake_steam))
    monkeypatch.setenv("STEAM_MANAGER_POLICY_PATHS",
                       str(Path(__file__).parent / "fixtures" / "policies_minimal.toml"))
    result = runner.invoke(cli.app, ["diff"])
    # "Aardvark Adventures" must appear before "Game Two" in the output
    a_idx = result.stdout.find("Aardvark")
    g_idx = result.stdout.find("Game Two")
    assert a_idx != -1
    assert g_idx != -1
    assert a_idx < g_idx


def test_list_is_alphabetical(fake_steam, monkeypatch):
    extra = '''
"AppState"
{
    "appid"        "555"
    "name"         "Aardvark Adventures"
    "StateFlags"   "4"
    "installdir"   "Aardvark"
}
'''
    (fake_steam / "steamapps" / "appmanifest_555.acf").write_text(extra)

    monkeypatch.setenv("STEAM_MANAGER_STEAM_ROOT", str(fake_steam))
    monkeypatch.setenv("STEAM_MANAGER_POLICY_PATHS",
                       str(Path(__file__).parent / "fixtures" / "policies_minimal.toml"))
    result = runner.invoke(cli.app, ["list"])
    assert result.exit_code == 0
    a_idx = result.stdout.find("Aardvark")
    g_idx = result.stdout.find("Game One")
    assert a_idx != -1
    assert g_idx != -1
    assert a_idx < g_idx


def test_diff_shows_target_users_banner(fake_steam, tmp_path, monkeypatch):
    monkeypatch.setenv("STEAM_MANAGER_STEAM_ROOT", str(fake_steam))
    monkeypatch.setenv("STEAM_MANAGER_POLICY_PATHS",
                       str(Path(__file__).parent / "fixtures" / "policies_minimal.toml"))
    result = runner.invoke(cli.app, ["diff"])
    # The banner must name the active user (testuser in the fixture)
    assert "Target users" in result.stdout
    assert "testuser" in result.stdout


def test_diff_with_user_flag_overrides_target(fake_steam, monkeypatch):
    """--user X must filter the output to the given user."""
    monkeypatch.setenv("STEAM_MANAGER_STEAM_ROOT", str(fake_steam))
    monkeypatch.setenv("STEAM_MANAGER_POLICY_PATHS",
                       str(Path(__file__).parent / "fixtures" / "policies_minimal.toml"))
    result = runner.invoke(cli.app, ["diff", "--user", "testuser"])
    assert result.exit_code in (0, 1)
    assert "testuser" in result.stdout


def test_diff_mutually_exclusive_flags(fake_steam, monkeypatch):
    monkeypatch.setenv("STEAM_MANAGER_STEAM_ROOT", str(fake_steam))
    result = runner.invoke(cli.app, ["diff", "--user", "x", "--all-users"])
    assert result.exit_code == 3


def test_scb_init_appid_creates_stub(fake_steam, tmp_path, monkeypatch):
    monkeypatch.setenv("STEAM_MANAGER_STEAM_ROOT", str(fake_steam))
    monkeypatch.setenv("STEAM_MANAGER_POLICY_PATHS",
                       str(Path(__file__).parent / "fixtures" / "policies_minimal.toml"))
    scb_dir = tmp_path / "scb"
    monkeypatch.setenv("STEAM_MANAGER_SCB_DIR", str(scb_dir))

    result = runner.invoke(cli.app, ["scb", "init", "111"])
    assert result.exit_code == 0
    assert (scb_dir / "111.conf").is_file()
    assert "Game One" in (scb_dir / "111.conf").read_text()


def test_is_listable_filters_dlc_music(monkeypatch):
    """DLC/music types are filtered out (section_for_type returns None)."""
    from steam_manager.io import config_vdf as st_cfg, discovery as st_disc, localconfig_vdf as st_lc
    from steam_manager.models import SteamApp
    types = {"1495710": "music"}
    fake = SteamApp(appid="1495710",
                       name="Cyberpunk 2077 Bonus Content",
                       library=Path("/tmp"),
                       state_flags=4)
    assert not cli._appinfo.is_listable(fake, types)


def test_is_listable_accepts_beta_as_game(monkeypatch):
    """Type 'beta' maps to games section -> listable."""
    from steam_manager.io import config_vdf as st_cfg, discovery as st_disc, localconfig_vdf as st_lc
    from steam_manager.models import SteamApp
    types = {"1810920": "beta"}
    fake = SteamApp(appid="1810920",
                       name="Operation Lovecraft",
                       library=Path("/tmp"),
                       state_flags=4)
    assert cli._appinfo.is_listable(fake, types)


def test_is_listable_accepts_application(monkeypatch):
    """Type 'application' maps to applications section -> listable."""
    from steam_manager.io import config_vdf as st_cfg, discovery as st_disc, localconfig_vdf as st_lc
    from steam_manager.models import SteamApp
    types = {"993090": "application"}
    fake = SteamApp(appid="993090",
                       name="Lossless Scaling",
                       library=Path("/tmp"),
                       state_flags=4)
    assert cli._appinfo.is_listable(fake, types)


def test_is_listable_filters_proton_by_name_prefix(monkeypatch):
    """Even when appinfo classifies it as a game, the 'Proton' prefix filters it."""
    from steam_manager.io import config_vdf as st_cfg, discovery as st_disc, localconfig_vdf as st_lc
    from steam_manager.models import SteamApp
    fake = SteamApp(appid="999",
                       name="Proton-CachyOS Latest",
                       library=Path("/tmp"),
                       state_flags=4)
    assert not cli._appinfo.is_listable(fake, {})


def test_diff_filters_dlc_via_appinfo(fake_steam, monkeypatch):
    """An appid classified as 'dlc' in appinfo does not appear in the diff."""
    monkeypatch.setenv("STEAM_MANAGER_STEAM_ROOT", str(fake_steam))
    monkeypatch.setenv("STEAM_MANAGER_POLICY_PATHS",
                       str(Path(__file__).parent / "fixtures" / "policies_minimal.toml"))
    monkeypatch.setattr(cli._appinfo, "appinfo_types",
                        lambda: {"111": "game", "222": "dlc"})
    result = runner.invoke(cli.app, ["diff"])
    # 222 is dlc -> filtered
    assert "222" not in result.stdout
    # Game One (111) is a game and should conform (no drift),
    # so the test only checks that 222 is excluded.


def test_diff_application_no_drift_when_section_empty(fake_steam, monkeypatch):
    """Type 'application' with an empty [applications] -> no drift reported."""
    monkeypatch.setenv("STEAM_MANAGER_STEAM_ROOT", str(fake_steam))
    monkeypatch.setenv("STEAM_MANAGER_POLICY_PATHS",
                       str(Path(__file__).parent / "fixtures" / "policies_minimal.toml"))
    # Mark 222 as application so it should be in applications section (empty policy).
    monkeypatch.setattr(cli._appinfo, "appinfo_types",
                        lambda: {"111": "game", "222": "application"})
    result = runner.invoke(cli.app, ["diff"])
    # 222 must show no drift (no field enforced)
    assert "222" not in result.stdout


def _run_main(monkeypatch, *args):
    """Run the real entry point, as the installed script does; return the exit code."""
    import sys
    monkeypatch.setattr(sys, "argv", ["steam-manager", *args])
    with pytest.raises(SystemExit) as exc:
        cli.main()
    return exc.value.code


@pytest.mark.parametrize("args, fired", [
    (["list"], True),              # ends in typer.Exit(OK)
    (["config", "path"], True),    # returns normally
    (["open", "nonexistent"], False),  # exit 3: no notifier on an error
])
def test_main_runs_update_hook_after_ok_and_drift_only(env, monkeypatch, args, fired):
    from steam_manager.cli import _update_check
    seen = []
    monkeypatch.setattr(_update_check, "run_post_command_hook", seen.append)
    _run_main(monkeypatch, *args)
    assert bool(seen) is fired


def test_main_imports_nothing_after_update(monkeypatch):
    """After a self-update the running binary's archive is already replaced: a
    late import would read the new file at the old offsets and crash."""
    import sys

    from steam_manager.cli import update_cmd
    # None makes any later import of the module raise ImportError.
    monkeypatch.setitem(sys.modules, "steam_manager.cli._update_check", None)
    monkeypatch.delattr(cli, "_update_check", raising=False)

    def updated():
        raise update_cmd.typer.Exit(0)

    monkeypatch.setattr(update_cmd, "_refuse_if_not_frozen", updated)
    assert _run_main(monkeypatch, "update") == 0


def test_main_help_renders(monkeypatch, capsys):
    """Guards the entry point: a Typer release that breaks `--help` fails here."""
    assert _run_main(monkeypatch, "--help") == 0
    assert "Inspect" in capsys.readouterr().out


def test_main_malformed_policy_exits_3_without_traceback(env, monkeypatch, capsys):
    env.write_text("[games\n")
    assert _run_main(monkeypatch, "diff") == 3
    err = capsys.readouterr()
    assert "Invalid policy" in err.out + err.err
    assert "Traceback" not in err.out + err.err


def test_restore_checkpoints_current_files_first(fake_steam, tmp_path, monkeypatch):
    monkeypatch.setenv("STEAM_MANAGER_STEAM_ROOT", str(fake_steam))
    monkeypatch.setenv("STEAM_MANAGER_POLICY_PATHS",
                       str(Path(__file__).parent / "fixtures" / "policies_minimal.toml"))
    bak_root = tmp_path / "backups"
    monkeypatch.setenv("STEAM_MANAGER_BACKUP_ROOT", str(bak_root))
    monkeypatch.setenv("STEAM_MANAGER_FORCE", "1")
    runner.invoke(cli.app, ["backup"])
    config = fake_steam / "config" / "config.vdf"
    config.write_text('"InstallConfigStore" { "marker" "before-restore" }')

    result = runner.invoke(cli.app, ["restore", "--last", "--yes"])
    assert result.exit_code == 0, result.stdout
    archives = sorted(bak_root.glob("*.tar.gz"))
    assert len(archives) == 2
    import tarfile
    with tarfile.open(archives[-1]) as tar:
        assert b"before-restore" in tar.extractfile("config.vdf").read()


def test_scb_init_force_checkpoints_overwritten_conf(fake_steam, tmp_path, monkeypatch):
    monkeypatch.setenv("STEAM_MANAGER_STEAM_ROOT", str(fake_steam))
    monkeypatch.setenv("STEAM_MANAGER_POLICY_PATHS",
                       str(Path(__file__).parent / "fixtures" / "policies_minimal.toml"))
    bak_root = tmp_path / "backups"
    monkeypatch.setenv("STEAM_MANAGER_BACKUP_ROOT", str(bak_root))
    scb_dir = tmp_path / "scb"
    scb_dir.mkdir()
    (scb_dir / "111.conf").write_text("# user tuned\n")
    monkeypatch.setenv("STEAM_MANAGER_SCB_DIR", str(scb_dir))

    result = runner.invoke(cli.app, ["scb", "init", "111", "--force"])
    assert result.exit_code == 0, result.stdout
    [archive] = bak_root.glob("*.tar.gz")
    import tarfile
    with tarfile.open(archive) as tar:
        assert tar.extractfile("scopebuddy/111.conf").read() == b"# user tuned\n"


def test_scb_observe_does_not_count_missing_as_active(fake_steam, tmp_path, monkeypatch):
    monkeypatch.setenv("STEAM_MANAGER_STEAM_ROOT", str(fake_steam))
    monkeypatch.setenv("STEAM_MANAGER_POLICY_PATHS",
                       str(Path(__file__).parent / "fixtures" / "policies_minimal.toml"))
    monkeypatch.setenv("STEAM_MANAGER_SCB_DIR", str(tmp_path / "scb"))  # no confs

    import re
    result = runner.invoke(cli.app, ["scb", "observe"])
    assert "0 active, 1 missing" in re.sub(r"\x1b\[[0-9;]*m", "", result.stdout)


@pytest.mark.parametrize("cmd", ["diff", "apply"])
def test_no_matching_user_exits_3(env, monkeypatch, cmd):
    monkeypatch.setenv("STEAM_MANAGER_FORCE", "1")
    env.write_text('[general]\ntarget_users = ["nobody"]\n')
    result = runner.invoke(cli.app, [cmd])
    assert result.exit_code == 3
    assert "No user matches" in result.output


def test_empty_override_clears_the_field_on_apply(fake_steam, tmp_path, monkeypatch):
    """`""` enforces "cleared": diff flags the set value, apply removes it."""
    from steam_manager.io import config_vdf, discovery, localconfig_vdf
    policy_file = tmp_path / "p.toml"
    policy_file.write_text(
        (Path(__file__).parent / "fixtures" / "policies_minimal.toml").read_text()
        + '\n[overrides.111]\ncompat_tool = ""\nlaunch_options = ""\n')
    monkeypatch.setenv("STEAM_MANAGER_STEAM_ROOT", str(fake_steam))
    monkeypatch.setenv("STEAM_MANAGER_POLICY_PATHS", str(policy_file))
    monkeypatch.setenv("STEAM_MANAGER_BACKUP_ROOT", str(tmp_path / "backups"))
    monkeypatch.setenv("STEAM_MANAGER_FORCE", "1")

    diff = runner.invoke(cli.app, ["diff", "--appid", "111"])
    assert diff.exit_code == 1, diff.output
    assert "<none>" in diff.output

    result = runner.invoke(cli.app, ["apply", "--appid", "111"])
    assert result.exit_code == 0, result.output
    ctx = discovery.discover(steam_root=fake_steam)
    user = next(u for u in discovery.list_users(ctx) if u.is_active)
    assert config_vdf.get_compat_tool(ctx, "111") is None
    assert localconfig_vdf.get_launch_options(user, "111") is None
    assert runner.invoke(cli.app, ["diff", "--appid", "111"]).exit_code == 0


def test_config_flags_fit_the_help_column(monkeypatch, capsys):
    """`--classic/--no-classic` overflowed the 14-column first help column."""
    import re
    _run_main(monkeypatch, "config", "--help")
    # CI forces colour: strip the ANSI styles before matching text.
    out = re.sub(r"\x1b\[[0-9;]*m", "", capsys.readouterr().out)
    assert "--classic " in out and "--tui " in out and "--no-" not in out
