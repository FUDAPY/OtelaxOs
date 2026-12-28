"""Otelax Panel - Pure appearance & quick-settings helpers (no GTK dependency)."""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, List, Optional, Sequence

DEFAULT_WALLPAPER = "/usr/share/backgrounds/otelax/wallpaper.png"
DEFAULT_APPEARANCE_PATH = Path.home() / ".config" / "otelax-panel" / "appearance.json"
DEFAULT_PCMANFM_CONF = Path.home() / ".config" / "pcmanfm-qt" / "default" / "settings.conf"

VALID_THEME_MODES = ("dark", "light", "auto")
_GSETTINGS_SCHEME = {
    "dark": "prefer-dark",
    "light": "prefer-light",
    "auto": "default",
}

Runner = Callable[[Sequence[str]], subprocess.CompletedProcess]


@dataclass(frozen=True)
class AppearanceSettings:
    theme_mode: str = "dark"
    animations_enabled: bool = True
    wallpaper_path: str = DEFAULT_WALLPAPER


def load_appearance(path: Optional[Path | str] = None) -> AppearanceSettings:
    target = Path(path) if path is not None else DEFAULT_APPEARANCE_PATH
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return AppearanceSettings()
    if not isinstance(data, dict):
        return AppearanceSettings()

    theme_mode = data.get("theme_mode", "dark")
    if theme_mode not in VALID_THEME_MODES:
        theme_mode = "dark"

    animations_enabled = data.get("animations_enabled", True)
    if not isinstance(animations_enabled, bool):
        animations_enabled = True

    wallpaper_path = data.get("wallpaper_path", DEFAULT_WALLPAPER)
    if not isinstance(wallpaper_path, str) or not wallpaper_path.strip():
        wallpaper_path = DEFAULT_WALLPAPER

    return AppearanceSettings(
        theme_mode=theme_mode,
        animations_enabled=animations_enabled,
        wallpaper_path=wallpaper_path.strip(),
    )


def save_appearance(settings: AppearanceSettings, path: Optional[Path | str] = None) -> None:
    if settings.theme_mode not in VALID_THEME_MODES:
        raise ValueError(f"Modo de tema inválido: '{settings.theme_mode}'")
    target = Path(path) if path is not None else DEFAULT_APPEARANCE_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "theme_mode": settings.theme_mode,
        "animations_enabled": bool(settings.animations_enabled),
        "wallpaper_path": settings.wallpaper_path,
    }
    target.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def build_hyprland_animations_command(enabled: bool) -> List[str]:
    return ["hyprctl", "keyword", "animations:enabled", "1" if enabled else "0"]


def build_gsettings_color_scheme_command(mode: str) -> List[str]:
    if mode not in _GSETTINGS_SCHEME:
        raise ValueError(f"Modo de tema inválido: '{mode}'")
    return ["gsettings", "set", "org.gnome.desktop.interface", "color-scheme", _GSETTINGS_SCHEME[mode]]


def update_pcmanfm_wallpaper(conf_path: Path | str, wallpaper_path: str) -> None:
    clean_path = wallpaper_path.strip()
    if not clean_path:
        raise ValueError("La ruta del fondo de escritorio no puede estar vacía.")
    target = Path(conf_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        target.write_text(f"[Desktop]\nWallpaper={clean_path}\n", encoding="utf-8")
        return

    lines = target.read_text(encoding="utf-8").splitlines()
    out: List[str] = []
    in_desktop = False
    replaced = False
    saw_desktop = False

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            if in_desktop and not replaced:
                out.append(f"Wallpaper={clean_path}")
                replaced = True
            in_desktop = stripped == "[Desktop]"
            if in_desktop:
                saw_desktop = True
            out.append(line)
            continue
        if in_desktop and stripped.startswith("Wallpaper="):
            out.append(f"Wallpaper={clean_path}")
            replaced = True
        else:
            out.append(line)

    if in_desktop and not replaced:
        out.append(f"Wallpaper={clean_path}")
        replaced = True
    if not saw_desktop:
        if out and out[-1] != "":
            out.append("")
        out.append("[Desktop]")
        out.append(f"Wallpaper={clean_path}")

    target.write_text("\n".join(out) + "\n", encoding="utf-8")


def _default_runner(cmd: Sequence[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        list(cmd),
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )


def apply_theme_system(mode: str, runner: Optional[Runner] = None) -> None:
    cmd = build_gsettings_color_scheme_command(mode)
    exec_fn = runner or _default_runner
    try:
        exec_fn(cmd)
    except (FileNotFoundError, OSError, subprocess.SubprocessError):
        pass


def apply_hyprland_animations(enabled: bool, runner: Optional[Runner] = None) -> None:
    cmd = build_hyprland_animations_command(enabled)
    exec_fn = runner or _default_runner
    try:
        exec_fn(cmd)
    except (FileNotFoundError, OSError, subprocess.SubprocessError):
        pass


def apply_pcmanfm_wallpaper(wallpaper_path: str, runner: Optional[Runner] = None) -> None:
    update_pcmanfm_wallpaper(DEFAULT_PCMANFM_CONF, wallpaper_path)
    exec_fn = runner or _default_runner
    try:
        exec_fn(["pcmanfm-qt", "-w", wallpaper_path])
    except (FileNotFoundError, OSError, subprocess.SubprocessError):
        pass
