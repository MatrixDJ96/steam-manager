# steam-manager: CLI that audits and applies policies on a local Steam library

## Build & run

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,build]"       # dev: the pytest stack; build: PyInstaller
pytest                              # full suite, hermetic
pytest -m "not tui"                 # fast lane: skips the Textual Pilot tests
```

CI (`.github/workflows/ci.yml`) runs `pytest` on Python 3.11, 3.12 and 3.13 for pushes and
pull requests to `main`. `scripts/build.sh` activates `.venv` unless a venv is already active.

## Layout

- `src/steam_manager/io/`: VDF, policy TOML, backup, ScopeBuddy and compat-tool file I/O and
  the GitHub releases client, no Typer or Rich.
- `src/steam_manager/{models,policy,safety,render}.py`: shared dataclasses, the policy merge
  engine, the Steam pid probe, the shared Rich tables, messages and questionary prompts.
- `src/steam_manager/policies.toml`: the factory policy, bundled as package data.
- `tests/conftest.py`: the `fake_steam` fixture, a synthetic Steam tree under `tmp_path`.

## Conventions

- A new destructive operation takes its checkpoint through `cli/_checkpoint.make_checkpoint()`
  with its own `trigger`, never a hand-built manifest: `restore` reads that one schema.
- A new VDF reader looks keys up case-insensitively (`io/_vdf_util.ci_get()`): Steam writes
  `Apps` or `apps` depending on the install.
- A dependency PyInstaller cannot trace is declared in `scripts/build.sh` with
  `--hidden-import` or `--collect-submodules`, as the lazy `textual.widgets` modules are.
- A version bump changes `pyproject.toml` `[project] version` and `__version__` in
  `src/steam_manager/__init__.py` together: `tests/test_smoke.py` fails when they differ.
- A `requires-python` change updates the Python matrix in `.github/workflows/ci.yml`.

## Gotchas

- Without `--collect-submodules textual` in `scripts/build.sh`, importing `Tab`, `TabPane` or
  `MarkdownViewer` from `textual.widgets` fails only in the frozen binary: their loader
  modules are not traced. Keep the flag.
- Typer 0.26 and later vendor their own Click: import nothing from `click` and touch no
  private Typer name (`typer._click`, `_`-prefixed helpers).
- `shortcuts.vdf` is binary VDF with explicit int/string types (`io/shortcuts_vdf.py`); text
  VDF drops them, which is why `shortcuts edit` round-trips through JSON.

## Docs

- [README.md](README.md): what the program is and is not.
- [docs/architecture.md](docs/architecture.md): layers, data flow and the reason for each
  choice; read it before moving code between modules.
- [docs/development.md](docs/development.md): the environment and the project's procedures.
