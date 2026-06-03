# steam-manager

[![CI](https://github.com/MatrixDJ96/steam-manager/actions/workflows/ci.yml/badge.svg)](https://github.com/MatrixDJ96/steam-manager/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/MatrixDJ96/steam-manager)](https://github.com/MatrixDJ96/steam-manager/releases/latest)
[![License](https://img.shields.io/github/license/MatrixDJ96/steam-manager)](LICENSE)

A command-line tool for Linux that sets the Proton version and the launch options of every
game in a local Steam library from one policy file. The Steam client does the same one game at
a time.

## Contents

- Limits
- Documentation
- License

## Limits

- It never launches games, never signs in, and never talks to Steam's servers. Its only network
  access is to GitHub, for its own updates.
- It never modifies game files, saves or `appmanifest_*.acf`.
- It does not validate a Proton name typed by hand: Steam silently ignores one it does not
  know. The editor offers valid names only.

## Documentation

- [Architecture](docs/architecture.md): how the code is organised, and why.
- [Development](docs/development.md): how to work on the code.

## License

MIT, in [LICENSE](LICENSE).
