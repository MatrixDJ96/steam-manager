# Architecture

How the code of `steam-manager` is organised and why, for people who change it.

## Contents

- Reconciliation
- Finding games and tools

## Reconciliation

The program compares two states. The desired one is the policy: `policy.load()` merges the
factory `policies.toml` with the user's, and `policy.resolve()` gives the values for one app. The
actual one is on disk, in Steam's own files.

`cli/_drift.compute_drift()` returns the difference as a list of changes, and three commands use
that list: `list` marks the rows it touches, `diff` prints it, `apply` writes it. A preview
therefore cannot disagree with the write that follows.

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
