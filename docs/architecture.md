# Architecture

How the code of `steam-manager` is organised and why, for people who change it.

## Contents

- Finding games and tools

## Finding games and tools

- Installed apps come from the `appmanifest_*.acf` files of every library in
  `libraryfolders.vdf` (`io/discovery.py`).
- Compatibility tools (`io/compat_tools.py`) are the custom ones described by a
  `compatibilitytool.vdf`, in the Steam root and in the system directories where distributions
  package them, plus the official Proton builds, which Steam installs as apps. A tool in the
  Steam root hides a system one of the same name. The runtimes no game can use directly are
  filtered out of the pickers.
- Text VDF goes through the `vdf` package. Section names are looked up with
  `io/_vdf_util.ci_get()`, since their case varies between installs.
