# steam-manager

[![CI](https://github.com/MatrixDJ96/steam-manager/actions/workflows/ci.yml/badge.svg)](https://github.com/MatrixDJ96/steam-manager/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/MatrixDJ96/steam-manager)](https://github.com/MatrixDJ96/steam-manager/releases/latest)
[![License](https://img.shields.io/github/license/MatrixDJ96/steam-manager)](LICENSE)

A command-line tool for Linux that sets the Proton version and the launch options of every
game in a local Steam library from one policy file. The Steam client does the same one game at
a time.

```text
$ steam-manager diff
ⓘ Target users: user:matrixdj96 (active)
╭─ Compat tool ────────────────────────────────────────────────────────────────╮
│      AppID    Name            From         To                                │
│        222    Game Two        <none>       proton-cachyos-slr                │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Launch options ─────────────────────────────────────────────────────────────╮
│      AppID    Name            From         To                                │
│        222    Game Two        <none>       scopebuddy -- %command%           │
╰──────────────────────────────────────────────────────────────────────────────╯

ⓘ 2 changes planned. Run `steam-manager apply` to apply.
```

## Contents

- Features
- Install
- First run
- Limits
- Documentation
- License

## Features

- One policy for all games and one for applications, with exceptions per AppID.
- A preview of every change (`diff`), and a backup archive before every write.
- A full-screen policy editor that lists the Proton builds installed on the machine.
- One Steam account, a list of them, or all the local ones.
- [ScopeBuddy](https://github.com/OpenGamingCollective/ScopeBuddy) per-game configs: which are missing,
  which are orphaned, and a dashboard to create and delete them.
- Non-Steam shortcuts (the binary `shortcuts.vdf`) edited as JSON.

## Install

Linux x86_64 with `curl` or `wget`. The binary is self-contained (~27 MB): it needs neither
Python nor `pip`.

```bash
curl -fsSL https://raw.githubusercontent.com/MatrixDJ96/steam-manager/main/scripts/install.sh | bash
```

```bash
wget -qO- https://raw.githubusercontent.com/MatrixDJ96/steam-manager/main/scripts/install.sh | bash
```

The installer verifies the published SHA-256, puts the binary in `~/.local/bin/` and prints the
line to add to the shell profile when that directory is not on `PATH`. To uninstall:
`rm ~/.local/bin/steam-manager`.

## First run

```bash
steam-manager config     # choose a Proton and the launch options, then save
steam-manager diff       # preview the changes; writes nothing
steam-manager apply      # back up the Steam files, then write the changes
```

The factory policy runs every game through ScopeBuddy (`scopebuddy -- %command%`). Without
ScopeBuddy installed, change the games' launch options in the editor before the first `apply`.

Close Steam before `apply`: it keeps these files in memory and rewrites them on exit, so the
command refuses to run while Steam is open. `steam-manager restore --last` undoes the last
write.

## Limits

- It never launches games, never signs in, and never talks to Steam's servers. Its only network
  access is to GitHub, for its own updates.
- It never modifies game files, saves or `appmanifest_*.acf`.
- It does not validate a Proton name typed by hand: Steam silently ignores one it does not
  know. The editor offers valid names only.

## Documentation

- [How-to guide](docs/how-to.md): a recipe per task.
- [Reference](docs/reference.md): policy schema, commands, exit codes, environment variables.
- [Architecture](docs/architecture.md): how the code is organised, and why.
- [Development](docs/development.md): environment, tests, build and release.

## License

MIT, in [LICENSE](LICENSE).
