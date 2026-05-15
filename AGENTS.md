# steam-manager: CLI that audits and applies policies on a local Steam library

## Build & run

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,build]"       # dev: the pytest stack; build: PyInstaller
```

CI (`.github/workflows/ci.yml`) runs `pytest` on Python 3.11, 3.12 and 3.13 for pushes and
pull requests to `main`. `scripts/build.sh` activates `.venv` unless a venv is already active.

## Conventions

- A version bump changes `pyproject.toml` `[project] version` and `__version__` in
  `src/steam_manager/__init__.py` together: no test compares the two.
- A `requires-python` change updates the Python matrix in `.github/workflows/ci.yml`.

## Docs

- [README.md](README.md): what the program is and is not.
- [docs/development.md](docs/development.md): the environment and the project's procedures.
