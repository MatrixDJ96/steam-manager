# steam-manager — Architecture & Internals

This document covers the architecture, module APIs, backup format, build
pipeline, and testing approach. For end-user installation and commands see
the [README](../README.md); for common scenarios see
[`docs/HOWTO.md`](HOWTO.md); for the full configuration schema, exit codes,
and operator reference see [`docs/REFERENCE.md`](REFERENCE.md).

Contents: 1 overview · 2 goals and non-goals · 3 project layout · 4 module reference ·
5 backup format · 6 build pipeline · 7 testing.

## 1. Overview

`steam-manager` is a command-line tool that brings declarative configuration
to a local Steam install on Linux. It scans every Steam library folder on the
machine, reads the Steam VDF configuration files, and reconciles the current
state with a policy described in `policies.toml`.

The tool never talks to Steam's servers, never launches games, and never
modifies game files or `appmanifest_*.acf`.

## 2. Goals and non-goals

### Goals

- Discover installed games across every registered Steam library folder.
- Read and write the per-app compatibility tool (`config.vdf`).
- Read and write per-user launch options (`localconfig.vdf`).
- Express the desired state declaratively in `policies.toml`, with per
  app-type sections and per-AppID overrides.
- Take an atomic `.tar.gz` checkpoint of the affected files before every
  destructive operation, with an interactive restore command.
- Multi-user aware: operate on the active local account, on all local
  accounts, or on an explicit list.
- ScopeBuddy integration: passively observe whether per-game stubs exist for
  games that opt into `scopebuddy` via launch options, and generate stubs on
  demand.

### Non-goals

- Not a Steam client. Does not launch games, does not authenticate, does not
  talk to Steam's web services.
- Not a Pyroveil manager. Per-game shader/runtime hacks live in
  `~/.pyroveil/` and stay out of scope.
- Does not resolve or validate Proton names. The `compat_tool` value is
  written to Steam verbatim; Steam silently ignores an unrecognized name, so
  policies carry the *tech name* (e.g. `proton-cachyos-slr`).
- Does not write `appmanifest_*.acf`. Those files are parsed only to
  enumerate installed apps.

## 3. Project layout

The source tree is layered into `cli/` (Typer commands) and `io/` (filesystem
reads/writes), with a thin core of `policy.py`/`safety.py`/`render.py`/
`models.py` between them. Dependency direction is strictly downward — `cli/`
imports from `io/`, never the reverse. `tests/test_architecture.py` enforces
this with AST inspection.

```text
<repo>/
├── pyproject.toml
├── README.md                        # user-facing quickstart
├── AGENTS.md                        # agent instructions: commands, conventions, gotchas
├── scripts/
│   ├── build.sh                     # PyInstaller --onefile build (emits SHA256)
│   ├── install.sh                   # one-line installer with version pin + SHA256 verify
│   ├── release.sh                   # GitHub release publisher (pinned Install section)
│   └── smoke-tui.py                 # PTY smoke of both TUIs in the frozen binary
├── src/steam_manager/
│   ├── __init__.py                  # __version__ (paired with pyproject.toml)
│   ├── __main__.py                  # python -m steam_manager → cli.main()
│   ├── models.py                    # SteamUser, SteamApp, SteamContext, ShortcutsFile, CompatTool
│   ├── policy.py                    # policies.toml merge engine + per-AppID resolve
│   ├── safety.py                    # steam_running() pid-file probe
│   ├── render.py                    # Rich tables, panels, prompts, OSC 8 link helper
│   ├── policies.toml                # factory policy (bundled with package)
│   ├── io/                          # filesystem I/O — no Typer, no Rich
│   │   ├── __init__.py
│   │   ├── _vdf_util.py             # ci_get() — case-insensitive VDF lookups
│   │   ├── discovery.py             # libraryfolders, loginusers, appmanifest_*.acf
│   │   ├── config_vdf.py            # compat-tool R/W on config.vdf
│   │   ├── localconfig_vdf.py       # launch-options R/W on localconfig.vdf
│   │   ├── shortcuts_vdf.py         # binary VDF R/W on shortcuts.vdf
│   │   ├── policies_toml.py         # user policy file R/W (tomlkit-based)
│   │   ├── appinfo.py               # binary appinfo.vdf parser
│   │   ├── scopebuddy.py            # ScopeBuddy observe + stub init
│   │   ├── compat_tools.py          # discovery of installed compat tools (Proton custom + official)
│   │   ├── github_releases.py       # GitHub Releases API discovery (self-update)
│   │   └── backups.py               # atomic .tar.gz checkpoints
│   └── cli/                         # Typer entry + each command in its own file
│       ├── __init__.py              # wires side-effect imports + main()
│       ├── app.py                   # Typer() singleton + root callback
│       ├── _common.py               # ExitCode, path helpers, env-var overrides
│       ├── _editor.py               # choose_editor() used by `shortcuts edit`
│       ├── _checkpoint.py           # make_checkpoint() — single manifest schema
│       ├── _steam_guard.py          # check_steam_closed() refuses writes while alive
│       ├── _appinfo.py              # appinfo_types (lru_cache per root) + is_listable filter
│       ├── _update_check.py         # passive newer-release notifier (24h cache, stderr)
│       ├── _drift.py                # compute_drift() used by list/diff/apply
│       ├── _restore_diff.py         # compute_restore_diff() — archive-vs-live preview
│       ├── _targets.py              # --user/--all-users resolution + banner
│       ├── _wizard_core.py          # pure, render-free config core (Change model, load_state, reducers, apply)
│       ├── _wizard.py               # classic questionary `config --classic` flow (drives _wizard_core)
│       ├── _config_entry.py         # config dispatch: TUI vs classic vs scriptable + non-TTY guard
│       ├── _scb_core.py             # pure, render-free ScopeBuddy dashboard core (load_rows → ScbRow)
│       ├── tui/                     # Textual TUI (the only package importing textual)
│       │   ├── __init__.py          #   run()/run_scb(): lazy entry points of the two Apps
│       │   ├── app.py               #   ConfigApp on _wizard_core: one-screen editor + async drift
│       │   ├── scb_app.py           #   ScbApp on _scb_core: ScopeBuddy dashboard (status, init, delete)
│       │   ├── widgets.py           #   modal screens (game editor, settings hub, pickers, confirm, scb row)
│       │   └── app.tcss             #   stylesheet (package data)
│       ├── _list_render.py          # render_app_groups() — list's Games/Applications panels
│       ├── list_cmd.py              # `list` — game inventory with compat tool + per-user launch options
│       ├── diff_cmd.py              # `diff` — preview policy drift (read-only; exit 1 if drift)
│       ├── apply_cmd.py             # `apply` — write policy drift to disk (auto-backup, no dry-run)
│       ├── clear_cmd.py             # `clear` — wipe all compat overrides + launch options (auto-backup)
│       ├── open_cmd.py              # `open` — open game install dir (or compatdata) via xdg-open
│       ├── backup_cmd.py            # `backup` — manually create a full checkpoint archive
│       ├── restore_cmd.py           # `restore` — interactive restore from a previous checkpoint
│       ├── update_cmd.py            # `update` — self-update binary from GitHub releases
│       ├── config_cmd.py            # `config` sub-typer (get/set/unset/path/wizard); bare/wizard delegate to _config_entry
│       ├── scopebuddy_cmd.py        # `scopebuddy` sub-typer: dashboard TUI default + observe/init
│       └── shortcuts_cmd.py         # `shortcuts` sub-typer for the binary shortcuts.vdf of non-Steam games (path/show/edit)
├── tests/
│   ├── fixtures/                    # synthetic VDF + TOML fixtures
│   ├── conftest.py                  # fake_steam fixture
│   ├── tui_helpers.py               # shared helpers for the Textual Pilot suites
│   ├── test_architecture.py         # AST-based layering invariants
│   └── test_*.py                    # test modules (Textual Pilot tests marked `tui`)
└── docs/
    ├── HOWTO.md                     # cookbook for common scenarios
    ├── REFERENCE.md                 # operator reference (schema, exit codes, env vars)
    └── ARCHITECTURE.md              # this document
```

External paths used at runtime:

```text
~/.config/steam-manager/policies.toml             # user override
~/.local/state/steam-manager/backups/<ts>.tar.gz  # checkpoint archives
~/.local/state/steam-manager/update_check.json    # update notifier cache
~/.config/scopebuddy/games/steam/<appid>.conf     # ScopeBuddy per-game configs
```

## 4. Module reference

### Core (project root)

- **`models.py`** — `SteamUser`, `SteamApp`, `SteamContext`, `ShortcutsFile`,
  `CompatTool`. Dependency-free dataclasses that cross every layer.
- **`policy.py`** — `Policy`, `PolicyEngine`, `load(paths)`,
  `section_for_type(app_type)`, `resolve(engine, appid, app_type)`. The
  deep-merge engine: `load` reads the TOML files with `tomllib`, the rest is
  pure logic with no project imports.
- **`safety.py`** — `steam_running() -> int | None`. Probes
  `~/.steam/steam.pid`.
- **`render.py`** — Rich-based: `_make_inner_table`, `_panel`,
  `simple_table_str`, `diff_table_str`, `link_cell` (OSC 8), `success`/
  `warning`/`error`/`info`, `menu` / `multiselect` (+ the `BACK` sentinel —
  the uniform back-navigable single- and multi-select used by the wizard; Esc
  yields `BACK`, and `menu` also appends a Back/Exit entry), `dim` (styled
  secondary-text fragment, e.g. a dimmed AppID), `select_one_interactive`,
  `select_apps_interactive`, `effective_max_width`. Uses ANSI named colors
  only, so the terminal theme controls the actual rendering.

### `io/` — filesystem reads/writes

All modules use PyPI `vdf >= 3.4` for text VDF (`io/{discovery,config_vdf,
localconfig_vdf,compat_tools}.py`) and `vdf.binary_load`/`vdf.binary_dump`
for binary VDF (`io/shortcuts_vdf.py`); `io/appinfo.py` parses Steam's
`appinfo.vdf` cache with its own custom binary parser. Case-insensitive
section lookups go through `io/_vdf_util.ci_get()`.

- **`discovery.py`** — `discover(steam_root)`, `list_users(ctx)`,
  `list_apps(ctx)`, `library_label(ctx, path)`. Parses `libraryfolders.vdf`,
  `loginusers.vdf`, `appmanifest_*.acf`. The active account is
  `MostRecent "1"`, else `AutoLoginUser` in `~/.steam/registry.vdf` (default
  Steam root only), else the newest `timestamp`.
- **`config_vdf.py`** — `get_compat_tool`, `set_compat_tool`,
  `clear_all_compat`. Writes `~/.local/share/Steam/config/config.vdf`.
- **`localconfig_vdf.py`** — `get_launch_options`, `set_launch_options`,
  `clear_all_launch_options`. Per-user `localconfig.vdf`.
- **`shortcuts_vdf.py`** — `load`, `save`, `validate`, `shortcuts_path`,
  `discover`. Binary VDF for non-Steam shortcuts.
- **`policies_toml.py`** — `user_path`, `load_doc`, `save_doc`,
  `validate_toml`, `get_dotted`/`set_dotted`/`unset_dotted`,
  `render_effective_doc`. `tomlkit`-based to preserve user comments.
- **`appinfo.py`** — `parse(path) -> dict[str, str]`. Custom parser for
  Steam's binary `appinfo.vdf` cache (v29 indexed format + legacy fallback).
  Returns `{}` on parse error so callers can fall back gracefully.
- **`scopebuddy.py`** — `observe(configs_dir, installed_appids,
  launch_options)` returns a `ScopeBuddyObservation` with
  `games_with_scb_launch` / `missing_configs` / `orphan_configs`.
  `init_stub(target, name, force)` writes a minimal two-line stub.
  `delete_config(path)` removes one per-game config file (used by the
  dashboard's orphan delete; propagates `FileNotFoundError`).
- **`compat_tools.py`** — `list_compat_tools(ctx) -> list[CompatTool]`.
  Discovers Proton/GE-Proton/etc. from two sources: custom tools (one
  `compatibilitytool.vdf` each) found across every `compatibilitytools.d/`
  Steam scans — the per-install `<steam_root>/compatibilitytools.d/` plus the
  system-wide `/usr/share/steam` and `/usr/local/share/steam` dirs where
  distro packages land (Arch/CachyOS `proton-cachyos`), with the per-install
  root shadowing same-named system entries — and `appmanifest_*.acf` filtered
  by `name.startswith("Proton")` (official Proton builds Steam installs as
  apps). The system dirs are overridable via `STEAM_MANAGER_COMPAT_DIRS`. Used
  by the `config wizard` picker so the user never types a tech_name by hand.
- **`github_releases.py`** — GitHub Releases API discovery for self-update:
  stdlib `urllib.request` + `json` only, returns plain dataclasses for the
  CLI layer to render. Used by `update` and the passive update notifier.
- **`backups.py`** — `create_checkpoint(root, timestamp, files, manifest)`,
  `list_checkpoints(root)`, `extract_checkpoint(archive, targets)`,
  `prune_checkpoints(root, limit)`. Atomic via temp file + rename.

### `cli/` — Typer commands

Each top-level command (`list`, `diff`, `apply`, `clear`, `open`, `backup`,
`restore`, `update`) lives in its own `<verb>_cmd.py`. Each sub-typer family
(`config`, `scopebuddy`, `shortcuts`) lives in `<name>_cmd.py`. The Typer app
singleton is in `cli/app.py`; everything is wired in `cli/__init__.py` via
side-effect imports. `--help` is Typer's own Rich rendering: each command
names its `rich_help_panel`, and Typer lists commands and panels in
registration order, so the import order in `cli/__init__.py` is the help
order (sub-typers always come after the plain commands). Typer 0.26 and later
vendor their own Click (`typer._click`): code that imports `click` or touches
a private Typer name is how the old rich-click integration broke. `main()`
sets only `typer.rich_utils.MAX_WIDTH`, the public cap Typer reads from
`TERMINAL_WIDTH`, to bound the help at `render.MAX_HELP_WIDTH`.

Shared CLI helpers (private to the cli/ layer):

- **`_common.py`** — `ExitCode`, `steam_root()`,
  `discover_steam()`, `policy_paths()`, `backup_root()`, `scb_dir()`,
  `config_ui_mode()`, `scb_ui_mode()`, `iso_timestamp()`,
  `update_state_path()`. Honors the `STEAM_MANAGER_*` env-var overrides used
  by tests. `discover_steam()` is how every command that reads Steam, except
  `config`, finds it: a missing root prints one error line and exits 3.
- **`_editor.py`** — `choose_editor()`: `$EDITOR` → `vi`/`nano`/`nvim`.
- **`_checkpoint.py`** — `make_checkpoint(trigger, files, users,
  max_backups)` + `build_steam_files(ctx, users)`. The single source of
  truth for the checkpoint manifest schema; every destructive command goes
  through here.
- **`_restore_diff.py`** — `compute_restore_diff(archive_path, ctx, users,
  users_in_archive)`. Extracts the archive into a tempdir and returns a
  change list compatible with `render.diff_table_str`. Used by `restore`
  to show a preview before extracting.
- **`_steam_guard.py`** — `check_steam_closed(force)`: exits with
  `STEAM_RUNNING` when Steam is alive and `--force` isn't set.
- **`_update_check.py`** — the passive newer-release notifier: fired by
  `main()` after a command exits 0 or 1, 24h JSON cache, single 2s-timeout GitHub call,
  stderr-only banner; active only in the frozen binary and disabled by
  `STEAM_MANAGER_NO_UPDATE_NOTIFIER`.
- **`_appinfo.py`** — `appinfo_types()` (cached per Steam root through an
  `@lru_cache` helper), `is_listable`, `NON_GAME_NAME_PREFIXES`. The "what
  counts as a game" filter shared by list/diff/apply/scopebuddy.
- **`_drift.py`** — `compute_drift(ctx, apps, users, engine, target_spec)`:
  the diff between on-disk state and resolved policy. Used by `list` (to
  mark drifting rows bold), `diff` (read-only preview), and `apply` (which
  writes the drift away).
- **`_targets.py`** — `effective_target_spec`, `resolve_target_users`,
  `target_users_banner`: turn `--user`/`--all-users` flags into a concrete
  user list and a Rich-markup banner.
- **`_list_render.py`** — `render_app_groups(console, ctx, listable, types,
  target_users, drift_appids)`: the Games/Applications panels `list` prints.
  Keeps `list_cmd` a thin orchestrator; grouping mirrors
  `policy.section_for_type`.

The `config` editor is a **shared pure core with two front-ends**:

- **`_wizard_core.py`** — the front-end-agnostic core. `Change` (frozen
  key/old/new), `load_state(ctx)` (the single merged read; degrades to a
  policy-only state with `steam_found=False` when no Steam is present), pure
  `set_*` reducers returning a new `WizardState` (folded through
  `_merge_pending`/`_is_noop`), and the single `apply(state)` write point.
  Imports only `policy`, `io`, `models`, and UI-free `cli` siblings — **no
  questionary, Rich, Typer, or Textual** — so the edit logic is unit-testable
  without a terminal. **Drift is deliberately NOT computed here**: `_drift`
  reaches `render` (→ questionary) via `_targets`, which would taint the pure
  core, so the TUI computes drift in a UI-layer async worker instead.
- **`_config_entry.py`** — `dispatch(classic, tui)`: chooses the front-end by
  flag > `STEAM_MANAGER_CONFIG_UI` > default (`tui`). A non-TTY stream prints
  the scriptable hint and exits 2 (never spins a UI into a dead pipe); a Textual
  startup failure falls through to the same hint. `cli.tui` is imported lazily
  here so non-TUI commands never load Textual.
- **`tui/`** — the Textual front-end (`ConfigApp` + modal pickers + `app.tcss`),
  the only package that imports `textual` (enforced by `test_architecture.py`).
  One screen drives the `_wizard_core` reducers; **Save** calls `apply()` once.
- **`_wizard.py`** — the classic questionary flow (`--classic`), also driving
  `_wizard_core`.

The `scopebuddy` dashboard mirrors that split with its own pure core and
Textual front-end:

- **`_scb_core.py`** — the front-end-agnostic core. `load_rows(scb_dir, games,
  launch_options)` turns the installed games plus their launch options into an
  ordered list of frozen `ScbRow` values (game rows first by name, then orphan
  rows), deriving each row's `active`/`missing`/`inactive`/`orphan` status
  through `io.scopebuddy.observe`. It imports only dataclasses/pathlib,
  `io.scopebuddy`, and `models` — **no Rich, Typer, Textual, or questionary** —
  so the classification is unit-testable without a terminal.
- **`tui/scb_app.py`** — `ScbApp`, the full-screen dashboard the bare
  `scopebuddy` command launches on an interactive terminal (a second Textual
  front-end under `tui/`). It drives `_scb_core.load_rows`, reloading the row
  model after every mutation so the display mirrors disk. `i` bulk-creates
  missing stubs; the per-row modal (`tui.widgets.ScbRowScreen`) inits a stub,
  opens the `.conf` in `$EDITOR`, or deletes an orphan config — the delete
  routes through `_checkpoint.make_checkpoint(trigger="scb-delete")` before
  `io.scopebuddy.delete_config`.

## 5. Backup format

Each checkpoint is a single `.tar.gz` produced atomically (written to a
`.tmp` file then renamed) and contains:

```text
manifest.json
config.vdf                            # system-wide compat config (apply/clear/manual/restore)
users/<account>/localconfig.vdf       # one per affected user (apply/clear/manual/restore)
users/<account>/shortcuts.vdf         # shortcuts-edit
scopebuddy/<stem>.conf                # scb-delete, scb-init
```

`manifest.json` records:

- `created_at` — ISO-8601 local timestamp (naive, no timezone offset).
- `trigger` — `manual`, `apply`, `clear`, `shortcuts-edit`, `scb-delete`,
  `scb-init` (`scopebuddy init --force`), or `restore` (the live files a
  restore overwrites, any member kind).
- `system` — bool, whether `config.vdf` is in the archive.
- `users` — list of account names whose `localconfig.vdf` or
  `shortcuts.vdf` is in the archive.
- `files` — the archive contents.

The schema is intentionally minimal: it stores no drift snapshot, because
the restore preview is computed on the fly by extracting the archive into a
tempdir and diffing against the live state. `restore` ignores any other
manifest field, a `changes` list included.

Restore flow (in `cli/restore_cmd.py`):

1. Pick a checkpoint (`--last` or interactive single-select).
2. Compute a preview via `cli/_restore_diff.compute_restore_diff()`:
   extract the archive into a `tempfile.TemporaryDirectory`, parse each
   Steam file with the by-path readers in `io/config_vdf.py`,
   `io/localconfig_vdf.py` and `io/shortcuts_vdf.py`, compare ScopeBuddy
   configs byte for byte, and diff each against the live state.
3. If the diff is empty — the archive is identical to disk — print
   `would change nothing — already in this state.` and exit OK without
   extracting.
4. Otherwise render the diff with `render.diff_table_str()` (same renderer
   as the `diff` command), prompt for confirmation unless `--yes`, then
   extract for real.

The archive layout, retention policy (`[general] max_backups`), and the user
restore flow are documented in [`docs/REFERENCE.md`](REFERENCE.md#backups).

## 6. Build pipeline

`scripts/build.sh` produces `dist/steam-manager` — a single-file standalone
Linux x86_64 binary (~27 MB) via PyInstaller `--onefile`. The binary bundles
the Python runtime and every dependency, including the factory
`policies.toml`. It requires no Python or pip on the target system, only
glibc.

Textual imports `platformdirs` at module scope in `textual.app`, which
PyInstaller follows, so `--hidden-import platformdirs` is only a safeguard;
the build also keeps `--collect-submodules textual` as one. `textual.widgets`
loads each widget class through a package `__getattr__` that imports
`textual.widgets._<snake_name>`, which static analysis cannot follow; the
package's `TYPE_CHECKING` block names the modules that define the widgets, and
PyInstaller follows those imports without running them. Measured 2026-12-16
with PyInstaller 6.22.3, pyinstaller-hooks-contrib 2026.7, Textual 8.2.8 and
Python 3.14.11: a build without the flag bundles all 39 of them, and both TUIs
pass `scripts/smoke-tui.py` in it. It lacks the three
modules the loader reaches under another name, `_tab`, `_tab_pane` and
`_markdown_viewer` (for `Tab`, `TabPane` and `MarkdownViewer`), so a TUI that
imports one of those widgets from `textual.widgets` would fail only in the
frozen binary without the flag. The flag also covers a Textual release or hook
set that no longer lists every widget module.

The TUI stylesheet `app.tcss` is package data and rides the wheel via the
existing `--collect-data steam_manager`. `scripts/build.sh` also declares
`vdf`, `questionary` and `tomlkit` as hidden imports.

`pytest` runs the editable install and cannot catch a packaging-only failure,
so a build is verified by opening both TUIs from the frozen binary in a
pseudo-terminal:

```bash
./scripts/smoke-tui.py                        # checks dist/steam-manager
./scripts/smoke-tui.py path/to/steam-manager  # checks another build
```

`scripts/smoke-tui.py` (stdlib Python, no extra package) starts `config` and
`scopebuddy` against a throwaway Steam tree with one account and no games,
waits for each header (`steam-manager · config`, `steam-manager · scopebuddy`),
sends `q`, and exits 1 on a missing header, a traceback, a non-zero exit or a
20-second timeout. Its `STEAM_MANAGER_*` overrides point every path the binary
writes into its throwaway directory, so the live install is never touched.

`scripts/install.sh` is the one-line installer published at
`raw.githubusercontent.com/MatrixDJ96/steam-manager/main/scripts/install.sh`.
It downloads the latest GitHub release asset into `~/.local/bin/` (override
with `STEAM_MANAGER_INSTALL_DIR`), runs a smoke test (`--version`), and warns
if the install dir is not on `PATH`.

`scripts/release.sh` is the publisher. It reads release notes from
`--notes-file` (or stdin), appends a `## Install` section pinned to the tag
(`STEAM_MANAGER_VERSION=vX.Y.Z bash`), and calls `gh release create` with
the binary + `.sha256` attached. The pinned section exists so that
copy-pasting the install command from an older release page installs *that*
release, not whatever `latest` resolves to weeks later. The script refuses
if the supplied notes already contain an `## Install` heading — it owns
that section.

## 7. Testing

The tests under `tests/` are driven by `pytest` with synthetic VDF and TOML
fixtures. The `fake_steam` fixture in `conftest.py` builds a self-contained
Steam tree in `tmp_path` so tests never touch the real Steam install.

The Textual Pilot interaction tests (`tests/test_tui.py`,
`tests/test_tui_journey.py`, `tests/test_scb_tui.py`) carry the `tui` marker
and need `pytest-asyncio`; they drive the real `ConfigApp` and `ScbApp` via
`app.run_test()`. `pytest -m 'not tui'` is the fast, Textual-free lane
(sub-2s); CI runs the full suite. The pure config core (`_wizard_core`) is
tested directly in `test_wizard_core.py` — no asyncio, no Textual — and the
dispatch ladder in `test_config_entry.py`.

Tests that need to bypass production paths set env vars honored by
`cli/_common.py`, `cli/_steam_guard.py` (`STEAM_MANAGER_FORCE`),
`io/policies_toml.py` (`STEAM_MANAGER_USER_POLICY`) and `io/compat_tools.py`
(`STEAM_MANAGER_COMPAT_DIRS`):

- `STEAM_MANAGER_STEAM_ROOT` — overrides the discovered Steam root.
- `STEAM_MANAGER_POLICY_PATHS` — colon-separated list of TOML paths.
- `STEAM_MANAGER_BACKUP_ROOT` — overrides the backup directory.
- `STEAM_MANAGER_USER_POLICY` — overrides the user policy file path.
- `STEAM_MANAGER_SCB_DIR` — overrides the ScopeBuddy configs dir.
- `STEAM_MANAGER_SCB_UI` — picks the bare `scopebuddy` front-end (`tui`/`observe`).
- `STEAM_MANAGER_COMPAT_DIRS` — colon-separated system-wide
  `compatibilitytools.d/` dirs (an autouse fixture sets it empty so real
  system Proton builds never leak into tests).
- `STEAM_MANAGER_FORCE=1` — equivalent to passing `--force`.
- `STEAM_MANAGER_CONFIG_UI` — picks the `config` editor front-end (`tui`/`classic`).
- `STEAM_MANAGER_UPDATE_STATE` — overrides the update notifier's cache file path.

Commands are exercised through `typer.testing.CliRunner` against `cli.app`.
Rich output goes to a `StringIO` in tests, which strips ANSI; substring
assertions on table content work, but assertions on colors/styles do not.

### Architectural tests

`tests/test_architecture.py` uses AST inspection to enforce these dependency
rules:

- `io/*.py` may not import from `cli/`, `render`, `policy`, `safety`
- `policy.py` may not import from `cli/`, `io/`, `render`
- `render.py` must not import any project module (only `models`, optional)
- `safety.py` may not import from `cli/`, `io/`, `render`, `policy`
- `models.py` must not import any project module
- `cli/` must consume `io/` only through its public (non-`_`) API;
  `io/_vdf_util` is the one private module it may import
- `cli/_wizard_core.py` stays render-free: none of `_drift`/`_targets`/
  `render`/questionary/textual (the shared edit core works without a terminal)
- `cli/_scb_core.py` stays render-free on the same rule: none of `render`/
  `_drift`/`_targets`/questionary/textual (the ScopeBuddy dashboard core works
  without a terminal)
- `textual` may be imported **only** under `cli/tui/`, and nothing outside
  `cli/tui/` may import `cli.tui` at module scope (so non-TUI commands never
  load Textual at startup)

Sibling helpers in `cli/_*.py` may import each other freely; only the
boundaries above are enforced.

A future refactor that accidentally introduces a layer-crossing import
(e.g. `io/scopebuddy.py` reaching for `render.error` "for convenience")
fails this test — a much cleaner signal than chasing the resulting runtime
error.
