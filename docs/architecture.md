# Architecture

How the code of `steam-manager` is organised and why, for people who change it. The
[reference](reference.md) describes the behaviour users see; [Development](development.md) covers
tests, build and release.

## Contents

- Reconciliation
- Layers
- Finding games and tools
- The two interfaces of `config`
- The ScopeBuddy dashboard
- Writes and backups
- Command line
- Self-update

## Reconciliation

The program compares two states. The desired one is the policy: `policy.load()` merges the
factory `policies.toml` with the user's, and `policy.resolve()` gives the values for one app. The
actual one is on disk, in Steam's own files.

`cli/_drift.compute_drift()` returns the difference as a list of changes, and three commands use
that list: `list` marks the rows it touches, `diff` prints it, `apply` writes it. A preview
therefore cannot disagree with the write that follows.

## Layers

Dependencies point downward only:

```text
cli/tui/                              Textual screens
cli/*_cmd.py                          one module per command or command group
cli/_*.py                             helpers the commands share
render.py  policy.py  safety.py       tables and prompts, policy engine, Steam process probe
io/                                   files, GitHub releases
models.py                             dataclasses shared by every layer
```

`tests/test_architecture.py` reads the imports of every module and fails when one of these rules
is broken:

- `io/` imports nothing from `cli/`, `render`, `policy` or `safety`.
- `policy.py` imports nothing from `cli/`, `io/` or `render`; `safety.py` nothing from those three
  or from `policy`.
- `render.py` imports no project module but `models`; `models.py` imports none at all.
- `cli/` uses the public names of `io/`; `io/_vdf_util` is the one private module it may import.
- `cli/_wizard_core.py` and `cli/_scb_core.py` import neither `render`, `_drift` and `_targets`
  nor questionary and Textual, so their logic is tested without a terminal.
- Only `cli/tui/` imports `textual`, and nothing outside it imports `cli.tui` at module level, so
  the other commands start without loading Textual.

## Finding games and tools

- Installed apps come from the `appmanifest_*.acf` files of every library in
  `libraryfolders.vdf` (`io/discovery.py`).
- What counts as a game comes from the app types in Steam's binary `appinfo.vdf` cache, read by a
  parser of its own (`io/appinfo.py`). A cache that cannot be parsed gives an empty map: every app
  then counts as a game, and the name prefixes in `cli/_appinfo.py` still leave Proton and the
  runtimes out. All commands share one filter, `cli/_appinfo.is_listable()`.
- Compatibility tools (`io/compat_tools.py`) are the custom ones described by a
  `compatibilitytool.vdf`, in the Steam root and in the system directories where distributions
  package them, plus the official Proton builds, which Steam installs as apps. A tool in the
  Steam root hides a system one of the same name. The runtimes no game can use directly are
  filtered out of the pickers.
- Text VDF goes through the `vdf` package. Section names are looked up with
  `io/_vdf_util.ci_get()`, since their case varies between installs.

## The two interfaces of `config`

The full-screen editor (`cli/tui/app.py`) and the prompt wizard (`cli/_wizard.py`) are front-ends
of one core, `cli/_wizard_core.py`:

- `load_state()` reads the policy and the installed games once. Without a Steam install it still
  returns a state that can edit the policy.
- The `set_*` functions return a new state with the edit queued; setting a value back to the one
  on disk drops the edit.
- `apply()` is the one function that writes the file, through `tomlkit`, which keeps the user's
  comments.

The core does not compute the drift, because `cli/_drift.py` reaches `render` and would bring
questionary with it. The full-screen editor computes it in a background thread instead.

`cli/_config_entry.py` chooses the interface. Without a terminal, or when Textual fails to start,
it prints the scriptable commands and exits 2.

## The ScopeBuddy dashboard

It has the same split. `cli/_scb_core.load_rows()` turns games, launch options and config files
into rows, each `active`, `missing`, `inactive` or `orphan`; `cli/tui/scb_app.py` shows them and
reloads them from disk after every action, so the screen never drifts from the files.

## Writes and backups

Steam keeps `config.vdf`, `localconfig.vdf` and `shortcuts.vdf` in memory and rewrites them on
exit, which would undo an edit made while it runs. `cli/_steam_guard.check_steam_closed()` stops
the commands that write them.

Every destructive command first calls `cli/_checkpoint.make_checkpoint()`, the one place that
builds the manifest, since `restore` finds its way by those fields. The archive is written to a
temporary file and renamed, so an interrupted backup leaves no partial archive. The format is in
the [reference](reference.md#backup-archives).

The manifest does not store the changes a command made. `restore` extracts the archive into a
temporary directory and compares it with the files on disk
(`cli/_restore_diff.compute_restore_diff()`), which stays right when something else wrote them
since. The backup `restore` takes does no pruning, because pruning could delete the archive being
restored.

`shortcuts.vdf` is binary, and each value in it has an explicit type. `shortcuts edit` goes
through JSON because it keeps numbers and strings apart, where text VDF would lose the
difference.

## Command line

Each module in `cli/` registers its command when it is imported, and `cli/__init__.py` imports
them in the order `--help` shows them. `cli/app.py` holds the Typer object apart, so that a
command module can import it without importing the package that imports the command.

Typer 0.26 and later carry their own copy of Click. The code imports nothing from `click` and
uses no private Typer name; `main()` sets the public `typer.rich_utils.MAX_WIDTH` alone, to limit
the width of the help.

## Self-update

`update` reads the latest release from the GitHub API, then downloads `scripts/install.sh` at
that release's tag and runs it: the download, the checksum and the atomic replacement live in one
script, shared with a first install. Taking the script from the tag and not from `main` keeps a
later commit from changing what an update runs. The trust rests on TLS and on the GitHub account;
the script then checks the binary against the published SHA-256.

After an update `main()` imports nothing more: a PyInstaller binary loads its modules from its own
file, and the installer has just replaced it.

`cli/_update_check.py` prints the notice of a newer release. It asks GitHub at most once every 24
hours, with a two-second timeout, and ignores every error.
