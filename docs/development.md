# Development

How to work on `steam-manager`.

## Contents

- Set up the environment

## Set up the environment

Python 3.11 or later:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,build]"
```

`dev` brings pytest, `build` PyInstaller.
