# Architecture

How the code of `steam-manager` is organised and why, for people who change it.

## Contents

- Finding games and tools

## Finding games and tools

- Installed apps come from the `appmanifest_*.acf` files of every library in
  `libraryfolders.vdf` (`io/discovery.py`).
- Text VDF goes through the `vdf` package. Section names are looked up with
  `io/_vdf_util.ci_get()`, since their case varies between installs.
