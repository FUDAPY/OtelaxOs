"""Otelax Panel - Pure appearance & Hyprland customization helpers (no GTK)."""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, List, Optional, Sequence

DEFAULT_WALLPAPER = "/usr/share/backgrounds/otelax/wallpaper.png"
DEFAULT_APPEARANCE_PATH = Path.home() / ".config" / "otelax-panel" / "appearance.json"
DEFAULT_PCMANFM_CONF = Path.home() / ".config" / "pcmanfm-qt" / "default" / "settings.conf"
DEFAULT_HYPRLAND_CONFIG = Path.home() / ".config" / "hypr" / "hyprland.lua"

VALID_THEME_MODES = ("dark", "light", "auto")
VALID_KB_LAYOUTS = ("latam", "es", "us")
VALID_ROUNDINGS = (0, 6, 12)
GAPS_PRESETS: dict[str, tuple[int, int]] = {
    "compact": (2, 4),
    "normal": (4, 8),
    "wide": (8, 16),
}
ACCENT_PRESETS: dict[str, str] = {
    "otelax": "rgba(33ccffee) rgba(00ff99ee) 45deg",
    "blue": "rgba(5384e4ee) rgba(33ccffee) 45deg",
    "violet": "rgba(c792eaee) rgba(82aaffee) 45deg",
    "amber": "rgba(ffcb6bee) rgba(ff5572ee) 45deg",
}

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
    kb_layout: str = "latam"
    rounding: int = 6
    gaps_preset: str = "normal"
    accent_preset: str = "otelax"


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

    kb_layout = data.get("kb_layout", "latam")
    if kb_layout not in VALID_KB_LAYOUTS:
        kb_layout = "latam"

    rounding = data.get("rounding", 6)
    if isinstance(rounding, bool) or rounding not in VALID_ROUNDINGS:
        rounding = 6

    gaps_preset = data.get("gaps_preset", "normal")
    if gaps_preset not in GAPS_PRESETS:
        gaps_preset = "normal"

    accent_preset = data.get("accent_preset", "otelax")
    if accent_preset not in ACCENT_PRESETS:
        accent_preset = "otelax"

    return AppearanceSettings(
        theme_mode=theme_mode,
        animations_enabled=animations_enabled,
        wallpaper_path=wallpaper_path.strip(),
        kb_layout=kb_layout,
        rounding=rounding,
        gaps_preset=gaps_preset,
        accent_preset=accent_preset,
    )


def save_appearance(settings: AppearanceSettings, path: Optional[Path | str] = None) -> None:
    if settings.theme_mode not in VALID_THEME_MODES:
        raise ValueError(f"Modo de tema inválido: '{settings.theme_mode}'")
    if settings.kb_layout not in VALID_KB_LAYOUTS:
        raise ValueError(f"Distribución de teclado inválida: '{settings.kb_layout}'")
    if settings.rounding not in VALID_ROUNDINGS:
        raise ValueError(f"Valor de redondeo inválido: '{settings.rounding}'")
    if settings.gaps_preset not in GAPS_PRESETS:
        raise ValueError(f"Preset de espaciado inválido: '{settings.gaps_preset}'")
    if settings.accent_preset not in ACCENT_PRESETS:
        raise ValueError(f"Preset de color de acento inválido: '{settings.accent_preset}'")
    target = Path(path) if path is not None else DEFAULT_APPEARANCE_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "theme_mode": settings.theme_mode,
        "animations_enabled": bool(settings.animations_enabled),
        "wallpaper_path": settings.wallpaper_path,
        "kb_layout": settings.kb_layout,
        "rounding": settings.rounding,
        "gaps_preset": settings.gaps_preset,
        "accent_preset": settings.accent_preset,
    }
    target.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def build_hyprland_animations_command(enabled: bool) -> List[str]:
    return ["hyprctl", "keyword", "animations:enabled", "1" if enabled else "0"]


def build_hyprland_kb_layout_command(layout: str) -> List[str]:
    if layout not in VALID_KB_LAYOUTS:
        raise ValueError(f"Distribución de teclado inválida: '{layout}'")
    return ["hyprctl", "keyword", "input:kb_layout", layout]


def build_hyprland_rounding_command(rounding: int) -> List[str]:
    if isinstance(rounding, bool) or rounding not in VALID_ROUNDINGS:
        raise ValueError(f"Valor de redondeo inválido: '{rounding}'")
    return ["hyprctl", "keyword", "decoration:rounding", str(rounding)]


def build_hyprland_gaps_commands(preset: str) -> List[List[str]]:
    if preset not in GAPS_PRESETS:
        raise ValueError(f"Preset de espaciado inválido: '{preset}'")
    gaps_in, gaps_out = GAPS_PRESETS[preset]
    return [
        ["hyprctl", "keyword", "general:gaps_in", str(gaps_in)],
        ["hyprctl", "keyword", "general:gaps_out", str(gaps_out)],
    ]


def build_hyprland_accent_command(preset: str) -> List[str]:
    if preset not in ACCENT_PRESETS:
        raise ValueError(f"Preset de color de acento inválido: '{preset}'")
    return ["hyprctl", "keyword", "general:col.active_border", ACCENT_PRESETS[preset]]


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


def _safe_run(cmd: Sequence[str], runner: Optional[Runner] = None) -> None:
    exec_fn = runner or _default_runner
    try:
        exec_fn(cmd)
    except (FileNotFoundError, OSError, subprocess.SubprocessError):
        pass


def apply_theme_system(mode: str, runner: Optional[Runner] = None) -> None:
    _safe_run(build_gsettings_color_scheme_command(mode), runner=runner)


def apply_hyprland_animations(enabled: bool, runner: Optional[Runner] = None) -> None:
    _safe_run(build_hyprland_animations_command(enabled), runner=runner)


def apply_hyprland_kb_layout(layout: str, runner: Optional[Runner] = None) -> None:
    _safe_run(build_hyprland_kb_layout_command(layout), runner=runner)


def apply_hyprland_rounding(rounding: int, runner: Optional[Runner] = None) -> None:
    _safe_run(build_hyprland_rounding_command(rounding), runner=runner)


def apply_hyprland_gaps(preset: str, runner: Optional[Runner] = None) -> None:
    for cmd in build_hyprland_gaps_commands(preset):
        _safe_run(cmd, runner=runner)


def apply_hyprland_accent(preset: str, runner: Optional[Runner] = None) -> None:
    _safe_run(build_hyprland_accent_command(preset), runner=runner)


def apply_pcmanfm_wallpaper(wallpaper_path: str, runner: Optional[Runner] = None) -> None:
    update_pcmanfm_wallpaper(DEFAULT_PCMANFM_CONF, wallpaper_path)
    _safe_run(["pcmanfm-qt", "-w", wallpaper_path], runner=runner)


def apply_all_saved_appearance(
    path: Optional[Path | str] = None,
    runner: Optional[Runner] = None,
) -> AppearanceSettings:
    settings = load_appearance(path)
    apply_theme_system(settings.theme_mode, runner=runner)
    apply_hyprland_animations(settings.animations_enabled, runner=runner)
    apply_hyprland_kb_layout(settings.kb_layout, runner=runner)
    apply_hyprland_rounding(settings.rounding, runner=runner)
    apply_hyprland_gaps(settings.gaps_preset, runner=runner)
    apply_hyprland_accent(settings.accent_preset, runner=runner)
    return settings


def build_gsettings_icon_theme_command(icon_theme: str) -> List[str]:
    if icon_theme not in ("Papirus-Dark", "Papirus", "Adwaita"):
        raise ValueError(f"Tema de iconos inválido: '{icon_theme}'")
    return ["gsettings", "set", "org.gnome.desktop.interface", "icon-theme", icon_theme]


def build_hyprland_cursor_command(size: int) -> List[str]:
    if isinstance(size, bool) or size not in (20, 24, 32):
        raise ValueError(f"Tamaño de cursor inválido: '{size}'")
    return ["hyprctl", "setcursor", "default", str(size)]


def build_hyprland_opacity_commands(active: float, inactive: float) -> List[List[str]]:
    act = max(0.7, min(1.0, float(active)))
    inact = max(0.6, min(1.0, float(inactive)))
    return [
        ["hyprctl", "keyword", "decoration:active_opacity", f"{act:.2f}"],
        ["hyprctl", "keyword", "decoration:inactive_opacity", f"{inact:.2f}"],
    ]


def update_gtk_decoration_layout(ini_path: Path | str, side: str) -> None:
    """Update gtk-decoration-layout inside a user GTK3/GTK4 settings.ini file."""
    if side not in ("left", "right"):
        raise ValueError(f"Posición de botones inválida: '{side}'")
    layout = "minimize,maximize,close:" if side == "left" else ":minimize,maximize,close"
    target = Path(ini_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        target.write_text(f"[Settings]\ngtk-decoration-layout={layout}\n", encoding="utf-8")
        return

    lines = target.read_text(encoding="utf-8").splitlines()
    out: List[str] = []
    replaced = False
    has_settings = False
    for line in lines:
        if line.strip() == "[Settings]":
            has_settings = True
        if line.strip().startswith("gtk-decoration-layout="):
            out.append(f"gtk-decoration-layout={layout}")
            replaced = True
        else:
            out.append(line)
    if not has_settings:
        out.insert(0, "[Settings]")
    if not replaced:
        out.append(f"gtk-decoration-layout={layout}")
    target.write_text("\n".join(out) + "\n", encoding="utf-8")


def apply_window_button_side(side: str) -> None:
    for rel in ("gtk-3.0/settings.ini", "gtk-4.0/settings.ini"):
        update_gtk_decoration_layout(Path.home() / ".config" / rel, side)


def apply_from_config_store(runner: Optional[Runner] = None) -> None:
    """Apply all saved personalization and input options from unified config_store."""
    import config_store

    cfg = config_store.load_config(persist_migration=True)
    ap = cfg.appearance
    apply_theme_system(ap.theme_mode, runner=runner)
    apply_hyprland_animations(ap.animations_enabled, runner=runner)
    apply_hyprland_kb_layout(cfg.input.kb_layout, runner=runner)
    apply_hyprland_rounding(ap.rounding, runner=runner)
    apply_hyprland_gaps(ap.gaps_preset, runner=runner)
    apply_hyprland_accent(ap.accent_preset, runner=runner)
    _safe_run(build_gsettings_icon_theme_command(ap.icon_theme), runner=runner)
    for cmd in build_hyprland_opacity_commands(ap.active_opacity, ap.inactive_opacity):
        _safe_run(cmd, runner=runner)
