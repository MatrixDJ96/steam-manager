# Development

How to work on `steam-manager`.

## Contents

- Set up the environment
- Run the tests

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
- The Textual tests carry the `tui` marker and drive the real screens.
- CI runs everything on Python 3.11, 3.12 and 3.13, on pushes and pull requests to `main`.
