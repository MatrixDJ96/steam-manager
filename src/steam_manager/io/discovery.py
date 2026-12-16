"""Steam installation discovery: libraryfolders.vdf, loginusers.vdf, appmanifest_*.acf."""
from __future__ import annotations

from pathlib import Path

import vdf

from steam_manager.io._vdf_util import ci_get
from steam_manager.models import SteamApp, SteamContext, SteamUser

DEFAULT_STEAM_ROOT = Path.home() / ".local" / "share" / "Steam"
STEAMID64_BASE = 76561197960265728
REGISTRY_VDF = Path.home() / ".steam" / "registry.vdf"


def discover(steam_root: Path | None = None) -> SteamContext:
    """Find Steam library folders. Users and apps are loaded elsewhere."""
    root = steam_root or DEFAULT_STEAM_ROOT
    if not root.is_dir():
        raise FileNotFoundError(f"Steam root not found at {root}")

    libfile = root / "steamapps" / "libraryfolders.vdf"
    with libfile.open(encoding="utf-8") as fh:
        data = vdf.load(fh)
    libs = data.get("libraryfolders", {})

    libraries: list[Path] = []
    labels: dict[str, str] = {}
    for _, entry in libs.items():
        path = entry.get("path")
        if not path:
            continue
        libraries.append(Path(path))
        # `label` may be missing on the default library — fall back to "Linux"
        # for the steam root, else use the directory name.
        lbl = entry.get("label")
        if not lbl:
            if str(Path(path).resolve()) == str(root.resolve()):
                lbl = "Linux"
            else:
                lbl = Path(path).name or path
        labels[path] = lbl

    return SteamContext(root=root, libraries=libraries, library_labels=labels)


def library_label(ctx: SteamContext, path: Path) -> str:
    """Return the library label for a given app library Path. Falls back to dir name."""
    key = str(path)
    if key in ctx.library_labels:
        return ctx.library_labels[key]
    resolved = str(path.resolve())
    for k, v in ctx.library_labels.items():
        if str(Path(k).resolve()) == resolved:
            return v
    return path.name or str(path)


def list_apps(ctx: SteamContext) -> list[SteamApp]:
    """Enumerate apps by scanning appmanifest_*.acf in every library."""
    apps: list[SteamApp] = []
    for lib in ctx.libraries:
        steamapps = lib / "steamapps"
        if not steamapps.is_dir():
            continue
        for acf in steamapps.glob("appmanifest_*.acf"):
            with acf.open(encoding="utf-8") as fh:
                data = vdf.load(fh)
            state = data.get("AppState", {})
            appid = state.get("appid")
            if not appid:
                continue
            try:
                flags = int(state.get("StateFlags", "0"))
            except ValueError:
                flags = 0
            apps.append(SteamApp(
                appid=appid,
                name=state.get("name", "?"),
                library=lib,
                state_flags=flags,
                installdir=state.get("installdir", ""),
            ))
    return apps


def list_users(ctx: SteamContext) -> list[SteamUser]:
    """Read loginusers.vdf and return one SteamUser per local account."""
    loginfile = ctx.root / "config" / "loginusers.vdf"
    with loginfile.open(encoding="utf-8") as fh:
        data = vdf.load(fh)
    raw = data.get("users", {})

    active = _active_steamid(ctx, raw)
    users: list[SteamUser] = []
    for steamid64, entry in raw.items():
        sid3 = str(int(steamid64) - STEAMID64_BASE)
        users.append(SteamUser(
            account_name=entry.get("AccountName", ""),
            steamid64=steamid64,
            steamid3=sid3,
            userdata_dir=ctx.root / "userdata" / sid3,
            is_active=steamid64 == active,
        ))
    return users


def _active_steamid(ctx: SteamContext, raw: dict) -> str | None:
    """The SteamID64 of the active account.

    `MostRecent "1"` in loginusers.vdf when present; current Steam no longer
    writes it, so then `AutoLoginUser` in ~/.steam/registry.vdf (read for the
    default Steam root only: an overridden root is another install, or a test
    tree), then the newest `timestamp`.
    """
    for steamid64, entry in raw.items():
        if entry.get("MostRecent") == "1":
            return steamid64
    if ctx.root == DEFAULT_STEAM_ROOT:
        auto = _auto_login_user()
        for steamid64, entry in raw.items():
            if auto and entry.get("AccountName") == auto:
                return steamid64

    def _ts(entry: dict) -> int:
        try:
            return int(ci_get(entry, "timestamp") or 0)
        except ValueError:
            return 0

    newest = max(raw.items(), key=lambda kv: _ts(kv[1]), default=None)
    return newest[0] if newest and _ts(newest[1]) > 0 else None


def _auto_login_user() -> str | None:
    """`AutoLoginUser` from ~/.steam/registry.vdf, or None when unreadable."""
    try:
        with REGISTRY_VDF.open(encoding="utf-8", errors="replace") as fh:
            node = vdf.load(fh)
    except (OSError, SyntaxError):
        return None
    for key in ("Registry", "HKCU", "Software", "Valve", "Steam", "AutoLoginUser"):
        node = ci_get(node, key)
    return node if isinstance(node, str) and node else None
