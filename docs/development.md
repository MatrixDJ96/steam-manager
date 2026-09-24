# Development

How to work on `steam-manager`: environment, tests, build and release. The layers and the reasons
behind them are in [Architecture](architecture.md).

## Contents

- Set up the environment
- Run the tests
- Try a command without touching Steam
- Build the binary
- Publish a release

## Set up the environment

Python 3.11 or later:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,build]"
```

`dev` brings pytest, `build` PyInstaller.

## Run the tests

```bash
pytest                  # everything
pytest -m "not tui"     # without the Textual tests, which take most of the time
```

- No test touches the real Steam: the `fake_steam` fixture in `tests/conftest.py` builds an
  install in a temporary directory from the files in `tests/fixtures/`.
- Commands are run through Typer's `CliRunner`, whose output has no colors: assert on the text.
- The Textual tests carry the `tui` marker and drive the real screens.
- CI runs everything on Python 3.11, 3.12 and 3.13, on pushes and pull requests to `main`.

## Try a command without touching Steam

Point the paths the command writes to a scratch directory:

```bash
export STEAM_MANAGER_STEAM_ROOT=/tmp/sm/Steam
export STEAM_MANAGER_USER_POLICY=/tmp/sm/policies.toml
export STEAM_MANAGER_BACKUP_ROOT=/tmp/sm/backups
export STEAM_MANAGER_SCB_DIR=/tmp/sm/scopebuddy
```

The scratch Steam root needs a copy of `steamapps/libraryfolders.vdf`, `config/` and `userdata/`.
`STEAM_MANAGER_FORCE=1` lets the write commands run while the real Steam is open. The
[reference](reference.md#environment-variables) lists every variable.

## Build the binary

```bash
./scripts/build.sh        # dist/steam-manager and dist/steam-manager.sha256
./scripts/smoke-tui.py    # open and close both full-screen interfaces of that binary
```

Run the second command too: the tests use the source tree and cannot see a module missing from
the binary. It works on a throwaway Steam install and takes another binary as an argument.

`build.sh` passes PyInstaller what it cannot find by itself:

- `--collect-data steam_manager`: the factory policy and the Textual stylesheet.
- `--collect-submodules textual`: `textual.widgets` loads its classes by a computed name. Without
  the flag the binary lacks `_tab`, `_tab_pane` and `_markdown_viewer`, so a screen importing
  `Tab`, `TabPane` or `MarkdownViewer` fails in the binary alone (measured 2026-12-16 with
  PyInstaller 6.22.3 and Textual 8.2.8).
- `--hidden-import` for `vdf`, `questionary`, `tomlkit` and `platformdirs`.

## Publish a release

1. Set the same version in `pyproject.toml` and in `src/steam_manager/__init__.py`.
2. Merge into `main` and wait for CI.
3. Build and check the binary, as above.
4. Tag the commit and push the tag.
5. Publish, with the release notes in a file:

   ```bash
   ./scripts/release.sh v1.2.0 --notes-file notes.md
   ```

The script attaches the binary and its checksum, and appends an «Install» section that pins the
release's own version; notes that already have one are refused. `--draft` leaves the release
unpublished.
