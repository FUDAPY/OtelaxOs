"""Pure desktop-entry discovery, search, recent apps, and power commands (no GTK)."""

from __future__ import annotations

import configparser
import os
import re
import shlex
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

_FIELD_CODE_RE = re.compile(r"%[fFuUdDnNickvm]")

POWER_ACTIONS: dict[str, Tuple[str, ...]] = {
    "suspend": ("systemctl", "suspend"),
    "reboot": ("systemctl", "reboot"),
    "poweroff": ("systemctl", "poweroff"),
}

USER_APP_DIRS: Tuple[Path, ...] = (
    Path.home() / ".local" / "share" / "applications",
    Path.home() / ".local" / "share" / "flatpak" / "exports" / "share" / "applications",
)

SYSTEM_APP_DIRS: Tuple[Path, ...] = (
    Path("/usr/share/applications"),
    Path("/var/lib/flatpak/exports/share/applications"),
)


@dataclass(frozen=True)
class DesktopApp:
    app_id: str
    name: str
    comment: str
    icon: str
    exec_cmd: Tuple[str, ...]
    categories: Tuple[str, ...] = ()
    mtime: float = 0.0
    is_user: bool = False


def _clean_exec(raw_exec: str) -> Tuple[str, ...]:
    cleaned = _FIELD_CODE_RE.sub("", raw_exec.replace("%%", "\x00"))
    cleaned = cleaned.replace("\x00", "%").strip()
    if not cleaned:
        return ()
    try:
        parts = shlex.split(cleaned)
    except ValueError:
        return ()
    return tuple(p for p in parts if p)


def parse_desktop_file(path: Path, *, is_user: bool = False) -> Optional[DesktopApp]:
    parser = configparser.ConfigParser(interpolation=None)
    try:
        read_files = parser.read(path, encoding="utf-8")
    except (OSError, configparser.Error, UnicodeDecodeError):
        return None
    if not read_files or not parser.has_section("Desktop Entry"):
        return None

    entry = parser["Desktop Entry"]
    if entry.get("Type", "").strip() != "Application":
        return None
    if entry.get("NoDisplay", "").strip().lower() == "true":
        return None
    if entry.get("Hidden", "").strip().lower() == "true":
        return None

    name = entry.get("Name", "").strip()
    exec_cmd = _clean_exec(entry.get("Exec", ""))
    if not name or not exec_cmd:
        return None

    comment = entry.get("Comment", "").strip()
    icon = entry.get("Icon", "").strip() or "application-x-executable"
    raw_cats = entry.get("Categories", "").strip()
    categories = tuple(c.strip() for c in raw_cats.split(";") if c.strip())

    try:
        mtime = path.stat().st_mtime
    except OSError:
        mtime = 0.0

    return DesktopApp(
        app_id=path.stem,
        name=name,
        comment=comment,
        icon=icon,
        exec_cmd=exec_cmd,
        categories=categories,
        mtime=mtime,
        is_user=is_user,
    )


def discover_applications(
    search_dirs: Optional[Sequence[Path]] = None,
) -> List[DesktopApp]:
    apps_by_id: dict[str, DesktopApp] = {}
    if search_dirs is not None:
        dir_specs = [(Path(d), False) for d in search_dirs]
    else:
        dir_specs = [(d, False) for d in SYSTEM_APP_DIRS] + [(d, True) for d in USER_APP_DIRS]

    for directory, is_user in dir_specs:
        if not directory.is_dir():
            continue
        for desktop_file in sorted(directory.glob("*.desktop")):
            if not desktop_file.is_file():
                continue
            app = parse_desktop_file(desktop_file, is_user=is_user)
            if app is None:
                continue
            # User entries override system entries with the same desktop ID
            if app.app_id not in apps_by_id or is_user:
                apps_by_id[app.app_id] = app

    return sorted(apps_by_id.values(), key=lambda a: a.name.lower())


def get_recent_applications(apps: Iterable[DesktopApp], limit: int = 6) -> List[DesktopApp]:
    safe_limit = max(0, int(limit))
    if safe_limit == 0:
        return []
    ranked = sorted(
        apps,
        key=lambda a: (1 if a.is_user else 0, a.mtime, a.name.lower()),
        reverse=True,
    )
    return ranked[:safe_limit]


def search_applications(apps: Iterable[DesktopApp], query: str) -> List[DesktopApp]:
    q = query.strip().lower()
    if not q:
        return list(apps)
    return [
        app
        for app in apps
        if q in app.name.lower()
        or q in app.comment.lower()
        or q in app.app_id.lower()
        or any(q in cat.lower() for cat in app.categories)
    ]


def build_power_command(action: str) -> List[str]:
    if action not in POWER_ACTIONS:
        raise ValueError(f"Acción de energía inválida: '{action}'")
    return list(POWER_ACTIONS[action])


def clean_subprocess_env(base_env: Optional[Mapping[str, str]] = None) -> Dict[str, str]:
    """Return a copy of env with libgtk4-layer-shell removed from LD_PRELOAD.

    Prevents GTK4 layer-shell preloading from crashing GTK3/Electron/Chromium apps
    such as Firefox and VSCodium when launched from the dock or start menu.
    """
    env = dict(os.environ if base_env is None else base_env)
    raw_preload = env.get("LD_PRELOAD", "")
    if not raw_preload:
        return env
    tokens = [tok for tok in re.split(r"[:\s]+", raw_preload.strip()) if tok]
    filtered = [tok for tok in tokens if "libgtk4-layer-shell" not in tok]
    if filtered:
        env["LD_PRELOAD"] = ":".join(filtered)
    else:
        env.pop("LD_PRELOAD", None)
    return env


def compute_menu_geometry(
    monitor_width: int,
    monitor_height: int,
    *,
    waybar_reserve: int = 50,
    dock_reserve: int = 82,
    margin: int = 16,
) -> Tuple[int, int]:
    """Compute an adaptive (width, height) for Otelax Menu that fits the monitor."""
    safe_w = max(480, int(monitor_width))
    safe_h = max(480, int(monitor_height))
    available_h = safe_h - waybar_reserve - dock_reserve - margin
    width = min(640, max(420, safe_w - 48))
    height = min(560, max(320, available_h))
    return width, height
