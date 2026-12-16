"""Read/write of per-user `localconfig.vdf` — holds launch options per app.

Writes go through `_atomic_write_vdf` (tmp file + `os.replace`) for the same
reason as `io/config_vdf.py`: a partial write leaves Steam unable to load
the file and the user loses every launch option set for that account.
"""
from __future__ import annotations

import os
from pathlib import Path

import vdf

from steam_manager.io._vdf_util import ci_get
from steam_manager.models import SteamUser


def _localconfig_path(user: SteamUser) -> Path:
    return user.userdata_dir / "config" / "localconfig.vdf"


def _atomic_write_vdf(path: Path, data: dict) -> None:
    """Atomic VDF text write: serialize to a sibling `.tmp`, then rename."""
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        vdf.dump(data, f, pretty=True)
    os.replace(tmp, path)


def _load_apps_section(user: SteamUser) -> tuple[dict, dict]:
    """Return (root_data, apps_dict) from
    UserLocalConfigStore.Software.Valve.Steam.apps."""
    path = _localconfig_path(user)
    with path.open(encoding="utf-8") as fh:
        data = vdf.load(fh)
    section = data
    for key in ["UserLocalConfigStore", "Software", "Valve", "Steam"]:
        section = ci_get(section, key)
        if section is None:
            return data, {}
    apps_key = None
    for k in section.keys():
        if k.lower() == "apps":
            apps_key = k
            break
    if apps_key is None:
        apps_key = "apps"
        section[apps_key] = {}
    return data, section[apps_key]


def get_launch_options(user: SteamUser, appid: str) -> str | None:
    _, apps = _load_apps_section(user)
    entry = apps.get(appid)
    if not isinstance(entry, dict):
        return None
    return entry.get("LaunchOptions")


def set_launch_options(user: SteamUser, appid: str, opts: str) -> None:
    """Set the app's LaunchOptions; an empty string removes the key."""
    data, apps = _load_apps_section(user)
    entry = apps.get(appid)
    if not isinstance(entry, dict):
        entry = {}
    if opts:
        entry["LaunchOptions"] = opts
    else:
        entry.pop("LaunchOptions", None)
    apps[appid] = entry
    _atomic_write_vdf(_localconfig_path(user), data)


def count_launch_options(user: SteamUser) -> int:
    """Number of apps in this user's localconfig with a non-empty LaunchOptions."""
    _, apps = _load_apps_section(user)
    return sum(
        1 for entry in apps.values()
        if isinstance(entry, dict) and "LaunchOptions" in entry
    )


def load_apps_section_from_file(path: Path) -> dict[str, dict]:
    """Read the apps section (with LaunchOptions etc.) directly from a
    localconfig.vdf path.

    Returns `{appid: {"LaunchOptions": ..., ...}}`. Used by the
    restore-preview to read an *archived* localconfig.vdf without faking a
    SteamUser. On parse failure or shape mismatch returns `{}`.
    """
    try:
        with path.open(encoding="utf-8") as fh:
            data = vdf.load(fh)
    except (OSError, SyntaxError):
        return {}
    section = data
    for key in ["UserLocalConfigStore", "Software", "Valve", "Steam"]:
        section = ci_get(section, key)
        if section is None:
            return {}
    for k in section.keys():
        if k.lower() == "apps":
            return section[k] if isinstance(section[k], dict) else {}
    return {}


def clear_all_launch_options(user: SteamUser) -> list[str]:
    """Remove LaunchOptions from every app entry in this user's localconfig.
    Other fields (LastPlayed, Playtime, ...) are preserved. Returns the list
    of appids whose LaunchOptions was removed."""
    data, apps = _load_apps_section(user)
    removed: list[str] = []
    for appid, entry in apps.items():
        if isinstance(entry, dict) and "LaunchOptions" in entry:
            del entry["LaunchOptions"]
            removed.append(appid)
    if removed:
        _atomic_write_vdf(_localconfig_path(user), data)
    return removed
