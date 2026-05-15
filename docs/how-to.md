# How-to guide

Recipes for people who already have `steam-manager` installed ([README](../README.md)) and a
Steam library on Linux. Every key, option and exit code is listed in the
[reference](reference.md).

## Contents

- Policy: set one Proton for every game · edit the policy on screen · edit the policy with
  prompts · edit the policy from a script · edit the policy file by hand · make an exception
  for one game · clear one game's settings · reset the policy
- Library: check for drift in a script · choose the Steam account · roll back a write · edit
  non-Steam shortcuts
- ScopeBuddy: create the missing configs · manage the configs on screen
- Installation: install a specific version · install into another directory · update

## Set one Proton for every game

1. Write the policy:

   ```bash
   steam-manager config set games.compat_tool proton-cachyos-slr
   steam-manager config set games.launch_options "scopebuddy -- %command%"
   ```

2. Preview it, then write it with Steam closed:

   ```bash
   steam-manager diff
   steam-manager apply
   ```

`compat_tool` takes the internal name of the tool (`proton-cachyos-slr`,
`proton_experimental`), never its display name («Proton-CachyOS Latest»): Steam silently
ignores a name it does not know. The on-screen editor lists the installed tools and writes the
right name.

## Edit the policy on screen

```bash
steam-manager config
```

1. Select a game with `↑` and `↓` (`/` filters the list) and press `Enter` to set its Proton,
   its launch options or to ignore it.
2. Press `e` for the defaults of all games and applications, the target accounts and the number
   of backups to keep.
3. Check the Pending pane and press `s` to save.
4. Run `steam-manager apply`: saving writes the policy file alone.

The drift line compares the saved policy with Steam and is recomputed after a save or a reset.

## Edit the policy with prompts

On a terminal where the full-screen editor misbehaves, over SSH for instance, use the
step-by-step wizard:

```bash
steam-manager config --classic
```

1. Choose an action from the menu. `Esc` in a picker returns to the menu.
2. Pick the value. The edit is queued, and several can be queued before writing.
3. Choose «Apply pending changes» to write them to the policy file, or «Discard pending
   changes» to drop them.
4. Run `steam-manager apply`.

`STEAM_MANAGER_CONFIG_UI=classic` makes the wizard the default.

## Edit the policy from a script

```bash
steam-manager config set games.compat_tool proton_experimental
steam-manager config get games.compat_tool
steam-manager config unset overrides.1495710.ignore
```

`true` and `false` become booleans, digits an integer, anything else a string. Comments in the
file are kept.

## Edit the policy file by hand

```bash
$EDITOR "$(steam-manager config path)"
```

## Make an exception for one game

1. Find its AppID:

   ```bash
   steam-manager list | grep HELLDIVERS
   ```

2. Exclude the game from `diff` and `apply`:

   ```bash
   steam-manager config set overrides.1495710.ignore true
   ```

   or give it a value of its own, leaving the other field on the default:

   ```bash
   steam-manager config set overrides.2183900.launch_options "DXVK_FRAME_RATE=0 scopebuddy -- %command%"
   ```

## Clear one game's settings

An empty value removes the setting from Steam, so Steam's default applies:

```bash
steam-manager config set overrides.2183900.compat_tool ""
steam-manager config set overrides.2183900.launch_options ""
steam-manager apply --appid 2183900
```

Set only one of the two to keep the other on the policy default. `steam-manager clear` removes
both from every app.

## Reset the policy

Delete the user file; the factory policy inside the binary then applies alone:

```bash
rm "$(steam-manager config path)"
```

## Check for drift in a script

`diff` writes nothing and exits 0 when Steam matches the policy, 1 when it does not:

```bash
steam-manager diff > /dev/null
case $? in
    0) echo "in sync" ;;
    1) echo "drift: run steam-manager apply" ;;
    *) echo "diff failed" ;;
esac
```

## Choose the Steam account

Launch options belong to an account. By default the commands act on the active one:

```bash
steam-manager diff --user alice
steam-manager apply --all-users
```

To change the default, set `target_users` in the policy ([schema](reference.md#policy-schema)).

## Roll back a write

1. Close Steam.
2. Restore the latest backup, or choose one from the list:

   ```bash
   steam-manager restore --last
   steam-manager restore
   ```

3. Check the preview (`To` is the value that comes back) and confirm.

The files being overwritten are backed up first, so a restore can be rolled back too.

## Edit non-Steam shortcuts

1. Close Steam, which rewrites `shortcuts.vdf` on exit.
2. Open the file as JSON in `$EDITOR`:

   ```bash
   steam-manager shortcuts edit
   ```

3. Change the fields you need, such as `LaunchOptions` or `Exe`, then save and quit. Keep
   `appid` a number.

The file is backed up, then written back in its binary format. `steam-manager shortcuts show`
prints it without changing it.

## Create the missing ScopeBuddy configs

```bash
steam-manager scopebuddy observe
steam-manager scopebuddy init --missing
```

The first command lists the games whose launch options use `scopebuddy` without a config of
their own; the second creates a stub for each, two comment lines to fill in by hand.

## Manage the ScopeBuddy configs on screen

```bash
steam-manager scopebuddy
```

- `Enter` on a row creates its stub, opens its config in `$EDITOR` or deletes an orphaned one,
  after a backup.
- `i` creates every missing stub.
- `/` filters, `r` reloads from disk, `q` quits.

An orphaned config is one whose game is not installed. A `<name>.local.conf` gets a row only
when its `<name>.conf` is missing.

## Install a specific version

```bash
curl -fsSL https://raw.githubusercontent.com/MatrixDJ96/steam-manager/main/scripts/install.sh \
    | STEAM_MANAGER_VERSION=v1.2.0 bash
```

Put the variable before `bash`, which runs the installer: before `curl` it has no effect and
the latest version is installed.

## Install into another directory

```bash
curl -fsSL https://raw.githubusercontent.com/MatrixDJ96/steam-manager/main/scripts/install.sh \
    | STEAM_MANAGER_INSTALL_DIR="$HOME/bin" bash
```

## Update

```bash
steam-manager update --check    # is there a newer release?
steam-manager update            # show its notes, ask, then install it
```

`--yes` skips the question and `--force` reinstalls the current version. A copy installed from
source is updated with `git pull`.

When a newer release exists, the other commands say so on stderr. To silence the notice, set
`STEAM_MANAGER_NO_UPDATE_NOTIFIER=1`.
