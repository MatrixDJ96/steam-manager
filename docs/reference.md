# Reference

Every setting, command, exit code, file and environment variable of `steam-manager`. The
[how-to guide](how-to.md) shows them at work.

## Contents

- Policy file: policy schema · target accounts · which section an app follows
- Commands: common options · `list` · `diff` · `apply` · `clear` · `backup` · `restore` ·
  `scopebuddy` · `shortcuts` · `open` · `config` · `update`
- Keys: `config` editor keys · `scopebuddy` dashboard keys
- Exit codes
- Backup archives
- Files
- Environment variables
- Terminal output

## Policy file

The user policy is `~/.config/steam-manager/policies.toml`. It is merged over the factory policy
bundled in the binary: tables merge key by key, any other value replaces the factory one.

### Policy schema

| Key                                | Type            | Factory value             | Effect                                          |
| ---------------------------------- | --------------- | ------------------------- | ----------------------------------------------- |
| `general.target_users`             | list of strings | `["active"]`              | Accounts the commands act on                    |
| `general.max_backups`              | integer, min. 1 | `10`                      | Archives kept when pruning                      |
| `games.compat_tool`                | string          | unset                     | Compatibility tool of every game                |
| `games.launch_options`             | string          | `scopebuddy -- %command%` | Launch options of every game                    |
| `applications.compat_tool`         | string          | unset                     | Compatibility tool of every application         |
| `applications.launch_options`      | string          | unset                     | Launch options of every application             |
| `overrides.<appid>.compat_tool`    | string          | unset                     | Replaces the section value for one app          |
| `overrides.<appid>.launch_options` | string          | unset                     | Replaces the section value for one app          |
| `overrides.<appid>.ignore`         | boolean         | unset                     | `true` leaves the app out of `diff` and `apply` |

```toml
[general]
max_backups  = 10
target_users = ["active"]

[games]
compat_tool    = "proton-cachyos-slr"
launch_options = "scopebuddy -- %command%"

[overrides.1495710]
ignore = true

[overrides.2183900]
launch_options = "DXVK_FRAME_RATE=0 scopebuddy -- %command%"
```

- An unset field is not enforced: `diff` and `apply` leave it alone, `list` still shows the app.
- An empty string enforces an empty field: `apply` removes the setting from Steam.
- `compat_tool` is the tool's internal name, written to Steam as it is and never validated.
- A key that contains a literal dot cannot be reached by `config get`, `set` and `unset`.

### Target accounts

`general.target_users` takes one of these forms:

- `["active"]`: the active account. It is the one marked `MostRecent` in `loginusers.vdf`; else
  `AutoLoginUser` in `~/.steam/registry.vdf`, read for the default Steam root only; else the one
  with the newest `timestamp`.
- `["*"]`: every local account.
- `["alice", "bob"]`: the accounts named.

`scopebuddy` reads the launch options of the first matching account only.

### Which section an app follows

The type is `common.type` in Steam's `appinfo.vdf` cache.

| Type                                                                                              | Section          |
| ------------------------------------------------------------------------------------------------- | ---------------- |
| `game`, `beta`                                                                                    | `[games]`        |
| `application`                                                                                     | `[applications]` |
| `dlc`, `music`, `tool`, `demo`, `video`, `config`, `hardware`, `series`, `mod`, `plugin`, `media` | none, left out   |
| any other, or missing                                                                             | `[games]`        |

An app whose name starts with `Proton`, `Steam Linux Runtime`, `Steamworks Common`, `SteamVR` or
`Source SDK` is left out whatever its type.

## Commands

`steam-manager --version` prints the version, and `--help` works on every command.

### Common options

| Option             | Commands                                                             | Effect                                      |
| ------------------ | -------------------------------------------------------------------- | ------------------------------------------- |
| `--user <account>` | `list`, `diff`, `apply`, `clear`, `scopebuddy`, `shortcuts`          | Act on this account, whatever the policy    |
| `--all-users`      | `list`, `diff`, `apply`, `clear`, `scopebuddy`                       | Act on every local account                  |
| `--appid <id>`     | `diff`, `apply`                                                      | Act on one app                              |
| `--force`          | `apply`, `clear`, `restore`, `shortcuts edit`                        | Run even while Steam is open                |
| `--yes`            | `clear`, `restore`, `update`                                         | Skip the confirmation                       |

`--user` and `--all-users` exclude each other. `apply`, `clear`, `restore` and `shortcuts edit`
refuse to run while Steam is open, which they read from `~/.steam/steam.pid`.

### `list`

Lists the installed games and applications with their compatibility tool and launch options. A
bold row differs from the policy, a dim one conforms or has no policy.

- `--json`: prints one flat JSON list with `appid`, `name`, `library`, `library_path`,
  `compat_tool` and `launch_options` (by account).

### `diff`

Shows what `apply` would change. Writes nothing. Exits 1 when there is something to change.

### `apply`

Backs up the Steam files, then writes the policy to `config.vdf` and to each target account's
`localconfig.vdf`.

### `clear`

Backs up the Steam files, then removes every compatibility tool, and every launch option of the
target accounts, for all app types.

### `backup`

Backs up `config.vdf` and every account's `localconfig.vdf`.

### `restore`

Shows what an archive would change, asks for confirmation, backs up the files it is about to
overwrite and restores them. An archive that would change nothing is not extracted. Accounts that
no longer exist locally are skipped.

- `--last`: takes the newest archive instead of asking.

### `scopebuddy`

Alias `scb`. With no subcommand it opens the dashboard on a terminal and runs `observe`
otherwise.

- `observe`: reports the games that use `scopebuddy` without a config, and the configs without an
  installed game. Exits 1 when there are any.
- `init <appid>`: creates the config stub of one game. With no AppID it asks for the games.
  - `--missing`: takes every game `observe` reports as missing.
  - `--force`: overwrites existing configs, after a backup.

### `shortcuts`

Alias `sct`. Acts on `shortcuts.vdf`, where Steam keeps the non-Steam games of one account: the
one given by `--user`, else the active one, else the one you pick.

- `path`: prints the path of the file.
- `show`: prints the file as JSON.
- `edit`: opens the file as JSON in `$EDITOR`, else the first of `vi`, `nano` and `nvim` found on
  `PATH`, then backs up the original and writes the result.

### `open`

`open <appid>` opens the install folder of a game with `xdg-open`.

- `--compat`: opens its Proton `compatdata` folder instead.

### `config`

With no subcommand it opens the policy editor. The editor is the one given by `--tui` (full
screen) or `--classic` (prompts), else by `STEAM_MANAGER_CONFIG_UI`, else the full-screen one.
Without a terminal it opens nothing and exits 2.

- `get <key>`: prints the value in force, factory policy included.
- `set <key> <value>`: writes a value to the user policy. `true` and `false` become booleans,
  digits an integer, anything else a string.
- `unset <key>`: removes a key from the user policy, and its table when left empty.
- `path`: prints the path of the user policy.
- `wizard`: the same as `config` alone, with the same two options.

### `update`

Installs the latest GitHub release over the running binary. A copy run from source refuses.

- `--check`: reports whether a newer release exists, without installing it.
- `--force`: reinstalls the current version.

## Keys

### `config` editor keys

| Key      | Action                                               |
| -------- | ---------------------------------------------------- |
| `Enter`  | Edit the selected game                               |
| `Space`  | Ignore the selected game, or stop ignoring it        |
| `c`, `l` | Set the selected game's Proton, launch options       |
| `g`, `G` | Set the games' default Proton, launch options        |
| `p`, `P` | Set the applications' default Proton, launch options |
| `e`      | Open the settings                                    |
| `u`, `b` | Set the target accounts, the number of backups       |
| `/`      | Filter the games                                     |
| `s`      | Save                                                 |
| `d`      | Discard the pending edits                            |
| `r`      | Reset to the factory policy                          |
| `q`      | Quit                                                 |

### `scopebuddy` dashboard keys

| Key     | Action                                              |
| ------- | --------------------------------------------------- |
| `Enter` | Open the actions of the selected row                |
| `i`     | Create every missing config                         |
| `/`     | Filter the games                                    |
| `r`     | Reload from disk                                    |
| `q`     | Quit                                                |

## Exit codes

- `0`: success; for `diff`, nothing to change.
- `1`: `diff` found changes, or `scopebuddy observe` found missing or orphaned configs.
- `2`: Steam is open, `config` has no terminal or its full-screen editor did not start, or the
  command line is wrong (an unknown option, `--tui` with `--classic`, no editor for
  `shortcuts edit`).
- `3`: something the command needs is missing or invalid: no Steam install, no matching account
  (`list` and `clear` go on without one), an invalid policy file, an unknown key or AppID,
  `--user` with `--all-users`, `update` run from source, an aborted `shortcuts edit`.
- `4`: `apply` failed while writing (`restore --last` brings the files back), or `update` could
  not reach GitHub or install the release.

## Backup archives

One `.tar.gz` per backup, named after its local time, in
`~/.local/state/steam-manager/backups/` and readable by its owner alone. It holds `manifest.json`
and the files saved:

| Member                            | Saved by                                                        |
| --------------------------------- | --------------------------------------------------------------- |
| `config.vdf`                      | `backup`, `apply`, `clear`, `restore`                           |
| `users/<account>/localconfig.vdf` | `backup`, `apply`, `clear`, `restore`                           |
| `users/<account>/shortcuts.vdf`   | `shortcuts edit`, `restore`                                     |
| `scopebuddy/<name>.conf`          | `scopebuddy init --force`, a dashboard deletion, `restore`      |

`backup`, `apply` and `clear` then delete the oldest archives beyond `general.max_backups`.

The manifest has these fields:

- `created_at`: local time in ISO 8601, without an offset.
- `trigger`: `manual`, `apply`, `clear`, `restore`, `shortcuts-edit`, `scb-init` or `scb-delete`.
- `system`: whether `config.vdf` is in the archive.
- `users`: the accounts with a file in the archive.
- `files`: the members, `manifest.json` excluded.

## Files

| Path                                              | Content                                  |
| ------------------------------------------------- | ---------------------------------------- |
| `~/.config/steam-manager/policies.toml`           | User policy                              |
| `~/.local/state/steam-manager/backups/`           | Backup archives                          |
| `~/.local/state/steam-manager/update_check.json`  | Last release check, reused for 24 hours  |
| `~/.config/scopebuddy/games/steam/<appid>.conf`   | ScopeBuddy config of one game            |

## Environment variables

| Variable                           | Effect                                                                                                                            |
| ---------------------------------- | --------------------------------------------------------------------------------------------------------------------------------- |
| `STEAM_MANAGER_STEAM_ROOT`         | Steam root, instead of `~/.local/share/Steam`                                                                                     |
| `STEAM_MANAGER_POLICY_PATHS`       | Colon-separated policy files, instead of the factory and user ones                                                                |
| `STEAM_MANAGER_USER_POLICY`        | Path of the user policy                                                                                                           |
| `STEAM_MANAGER_BACKUP_ROOT`        | Directory of the backup archives                                                                                                  |
| `STEAM_MANAGER_SCB_DIR`            | Directory of the ScopeBuddy configs                                                                                               |
| `STEAM_MANAGER_COMPAT_DIRS`        | Colon-separated system `compatibilitytools.d` directories, instead of those under `/usr/share/steam` and `/usr/local/share/steam` |
| `STEAM_MANAGER_FORCE`              | `1` is the same as `--force` on the commands that check for a running Steam                                                       |
| `STEAM_MANAGER_CONFIG_UI`          | `tui` or `classic`: the default `config` editor                                                                                   |
| `STEAM_MANAGER_SCB_UI`             | `tui` or `observe`: what `scopebuddy` alone does, terminal or not                                                                 |
| `STEAM_MANAGER_NO_UPDATE_NOTIFIER` | Any value silences the notice of a newer release                                                                                  |
| `STEAM_MANAGER_UPDATE_REPO`        | GitHub repository `update` reads its releases from                                                                                |
| `STEAM_MANAGER_UPDATE_STATE`       | Path of the last release check                                                                                                    |
| `CI`                               | Any value silences the notice of a newer release                                                                                  |
| `EDITOR`                           | Editor of `shortcuts edit` and of the ScopeBuddy dashboard                                                                        |
| `NO_COLOR`                         | Any value removes the colors; bold, dim and boxes stay                                                                            |

An unknown value in `STEAM_MANAGER_CONFIG_UI` or `STEAM_MANAGER_SCB_UI` is ignored. `NO_COLOR`
does not reach the messages of `config get`, `set` and `unset`, nor the wizard's header.

The installer (`scripts/install.sh`) reads three variables of its own:

- `STEAM_MANAGER_VERSION`: release tag to install, instead of the latest.
- `STEAM_MANAGER_INSTALL_DIR`: destination, instead of `~/.local/bin`.
- `STEAM_MANAGER_QUIET`: `1` hides the closing hints; `update` sets it.

## Terminal output

- In the tables of `list` and `scopebuddy observe`, the AppID links to the game's `compatdata`
  folder, the name to its install folder and an orphaned config to its file. The links are OSC 8:
  a click in Ptyxis, Kitty, WezTerm, Alacritty and iTerm2, Ctrl+click in GNOME Terminal and
  Konsole. Konsole also needs `file://` among the link schemes allowed in its profile.
- A table is as wide as its content, cut at the width of the terminal. `--help` stops at 120
  columns.
- The notice of a newer release goes to stderr after a command that exits 0 or 1. `update`, a
  piped stderr and a copy run from source never show it.
