"""Otelax Settings - Unified configuration store with atomic writes and migration (no GTK)."""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Optional

DEFAULT_CONFIG_PATH = Path.home() / ".config" / "otelax-settings" / "config.json"
LEGACY_APPEARANCE_PATH = Path.home() / ".config" / "otelax-panel" / "appearance.json"
LEGACY_INPUT_PATH = Path.home() / ".config" / "otelax-panel" / "input.json"
DEFAULT_WALLPAPER = "/usr/share/backgrounds/otelax/wallpaper.png"

VALID_THEME_MODES = ("dark", "light", "auto")
VALID_KB_LAYOUTS = ("latam", "es", "us")
VALID_ROUNDINGS = (0, 6, 12)
VALID_GAPS_PRESETS = ("compact", "normal", "wide")
VALID_ACCENT_PRESETS = ("otelax", "blue", "violet", "amber")
VALID_BUTTON_SIDES = ("left", "right")
VALID_ACCEL_PROFILES = ("adaptive", "flat")
VALID_ICON_THEMES = ("Papirus-Dark", "Papirus", "Adwaita")
VALID_CURSOR_SIZES = (20, 24, 32)
VALID_TEXT_SCALES = (0.9, 1.0, 1.15, 1.25, 1.4)
CONFIG_VERSION = 1


@dataclass(frozen=True)
class OtelaxAppearanceConfig:
    theme_mode: str = "dark"
    accent_preset: str = "otelax"
    wallpaper_path: str = DEFAULT_WALLPAPER
    rounding: int = 6
    gaps_preset: str = "normal"
    animations_enabled: bool = True
    window_buttons_side: str = "left"
    icon_theme: str = "Papirus-Dark"
    cursor_size: int = 24
    font_family: str = "Sans"
    active_opacity: float = 1.0
    inactive_opacity: float = 0.96
    sounds_enabled: bool = True
    waybar_visible: bool = True
    dock_visible: bool = True


@dataclass(frozen=True)
class OtelaxInputConfig:
    kb_layout: str = "latam"
    pointer_sensitivity: float = 0.0
    accel_profile: str = "adaptive"
    natural_scroll: bool = True
    left_handed: bool = False


@dataclass(frozen=True)
class OtelaxAccessibilityConfig:
    text_scale: float = 1.0
    high_contrast: bool = False
    large_cursor: bool = False
    reduce_motion: bool = False


@dataclass(frozen=True)
class OtelaxSettingsConfig:
    version: int = CONFIG_VERSION
    appearance: OtelaxAppearanceConfig = field(default_factory=OtelaxAppearanceConfig)
    input: OtelaxInputConfig = field(default_factory=OtelaxInputConfig)
    do_not_disturb: bool = False
    audit_logging: bool = True
    locale: str = "es_PY.UTF-8"
    power_profile: str = "balanced"


def _clamp(value: float, lo: float, hi: float) -> float:
    return round(max(lo, min(hi, float(value))), 2)


def _read_json_dict(path: Path) -> Optional[Dict[str, Any]]:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _parse_appearance(raw: Dict[str, Any]) -> OtelaxAppearanceConfig:
    theme_mode = raw.get("theme_mode", "dark")
    if theme_mode not in VALID_THEME_MODES:
        theme_mode = "dark"
    accent_preset = raw.get("accent_preset", "otelax")
    if accent_preset not in VALID_ACCENT_PRESETS:
        accent_preset = "otelax"
    wallpaper = raw.get("wallpaper_path", DEFAULT_WALLPAPER)
    if not isinstance(wallpaper, str) or not wallpaper.strip():
        wallpaper = DEFAULT_WALLPAPER
    rounding = raw.get("rounding", 6)
    if isinstance(rounding, bool) or rounding not in VALID_ROUNDINGS:
        rounding = 6
    gaps_preset = raw.get("gaps_preset", "normal")
    if gaps_preset not in VALID_GAPS_PRESETS:
        gaps_preset = "normal"
    animations = raw.get("animations_enabled", True)
    if not isinstance(animations, bool):
        animations = True
    btn_side = raw.get("window_buttons_side", "left")
    if btn_side not in VALID_BUTTON_SIDES:
        btn_side = "left"
    icon_theme = raw.get("icon_theme", "Papirus-Dark")
    if icon_theme not in VALID_ICON_THEMES:
        icon_theme = "Papirus-Dark"
    cursor_size = raw.get("cursor_size", 24)
    if isinstance(cursor_size, bool) or cursor_size not in VALID_CURSOR_SIZES:
        cursor_size = 24
    font_family = raw.get("font_family", "Sans")
    if not isinstance(font_family, str) or not font_family.strip() or len(font_family) > 64:
        font_family = "Sans"
    try:
        active_opacity = _clamp(raw.get("active_opacity", 1.0), 0.7, 1.0)
    except (TypeError, ValueError):
        active_opacity = 1.0
    try:
        inactive_opacity = _clamp(raw.get("inactive_opacity", 0.96), 0.6, 1.0)
    except (TypeError, ValueError):
        inactive_opacity = 0.96
    sounds = raw.get("sounds_enabled", True)
    if not isinstance(sounds, bool):
        sounds = True
    waybar_visible = raw.get("waybar_visible", True)
    if not isinstance(waybar_visible, bool):
        waybar_visible = True
    dock_visible = raw.get("dock_visible", True)
    if not isinstance(dock_visible, bool):
        dock_visible = True
    return OtelaxAppearanceConfig(
        theme_mode=theme_mode,
        accent_preset=accent_preset,
        wallpaper_path=wallpaper.strip(),
        rounding=rounding,
        gaps_preset=gaps_preset,
        animations_enabled=animations,
        window_buttons_side=btn_side,
        icon_theme=icon_theme,
        cursor_size=cursor_size,
        font_family=font_family.strip(),
        active_opacity=active_opacity,
        inactive_opacity=inactive_opacity,
        sounds_enabled=sounds,
        waybar_visible=waybar_visible,
        dock_visible=dock_visible,
    )


def _parse_input(raw: Dict[str, Any]) -> OtelaxInputConfig:
    kb_layout = raw.get("kb_layout", "latam")
    if kb_layout not in VALID_KB_LAYOUTS:
        kb_layout = "latam"
    raw_sens = raw.get("pointer_sensitivity", 0.0)
    try:
        sens = _clamp(raw_sens, -1.0, 1.0) if not isinstance(raw_sens, bool) else 0.0
    except (TypeError, ValueError):
        sens = 0.0
    accel = raw.get("accel_profile", "adaptive")
    if accel not in VALID_ACCEL_PROFILES:
        accel = "adaptive"
    nat_scroll = raw.get("natural_scroll", True)
    if not isinstance(nat_scroll, bool):
        nat_scroll = True
    left_handed = raw.get("left_handed", False)
    if not isinstance(left_handed, bool):
        left_handed = False
    return OtelaxInputConfig(
        kb_layout=kb_layout,
        pointer_sensitivity=sens,
        accel_profile=accel,
        natural_scroll=nat_scroll,
        left_handed=left_handed,
    )


def config_to_dict(cfg: OtelaxSettingsConfig) -> Dict[str, Any]:
    return {
        "version": CONFIG_VERSION,
        "appearance": {
            "theme_mode": cfg.appearance.theme_mode,
            "accent_preset": cfg.appearance.accent_preset,
            "wallpaper_path": cfg.appearance.wallpaper_path,
            "rounding": cfg.appearance.rounding,
            "gaps_preset": cfg.appearance.gaps_preset,
            "animations_enabled": cfg.appearance.animations_enabled,
            "window_buttons_side": cfg.appearance.window_buttons_side,
            "icon_theme": cfg.appearance.icon_theme,
            "cursor_size": cfg.appearance.cursor_size,
            "font_family": cfg.appearance.font_family,
            "active_opacity": cfg.appearance.active_opacity,
            "inactive_opacity": cfg.appearance.inactive_opacity,
            "sounds_enabled": cfg.appearance.sounds_enabled,
            "waybar_visible": cfg.appearance.waybar_visible,
            "dock_visible": cfg.appearance.dock_visible,
        },
        "input": {
            "kb_layout": cfg.input.kb_layout,
            "pointer_sensitivity": cfg.input.pointer_sensitivity,
            "accel_profile": cfg.input.accel_profile,
            "natural_scroll": cfg.input.natural_scroll,
            "left_handed": cfg.input.left_handed,
        },
        "notifications": {
            "do_not_disturb": bool(cfg.do_not_disturb),
        },
        "privacy": {
            "audit_logging": bool(cfg.audit_logging),
        },
        "locale": cfg.locale,
        "power_profile": cfg.power_profile,
    }


def validate_config(cfg: OtelaxSettingsConfig) -> None:
    if cfg.appearance.theme_mode not in VALID_THEME_MODES:
        raise ValueError(f"Modo de tema inválido: '{cfg.appearance.theme_mode}'")
    if cfg.appearance.accent_preset not in VALID_ACCENT_PRESETS:
        raise ValueError(f"Acento inválido: '{cfg.appearance.accent_preset}'")
    if cfg.appearance.rounding not in VALID_ROUNDINGS:
        raise ValueError(f"Redondeo inválido: '{cfg.appearance.rounding}'")
    if cfg.appearance.gaps_preset not in VALID_GAPS_PRESETS:
        raise ValueError(f"Preset de gaps inválido: '{cfg.appearance.gaps_preset}'")
    if cfg.appearance.window_buttons_side not in VALID_BUTTON_SIDES:
        raise ValueError(f"Posición de botones inválida: '{cfg.appearance.window_buttons_side}'")
    if cfg.appearance.icon_theme not in VALID_ICON_THEMES:
        raise ValueError(f"Tema de iconos inválido: '{cfg.appearance.icon_theme}'")
    if cfg.appearance.cursor_size not in VALID_CURSOR_SIZES:
        raise ValueError(f"Tamaño de cursor inválido: '{cfg.appearance.cursor_size}'")
    if cfg.input.kb_layout not in VALID_KB_LAYOUTS:
        raise ValueError(f"Distribución de teclado inválida: '{cfg.input.kb_layout}'")
    if cfg.input.accel_profile not in VALID_ACCEL_PROFILES:
        raise ValueError(f"Perfil de aceleración inválido: '{cfg.input.accel_profile}'")
    if not -1.0 <= cfg.input.pointer_sensitivity <= 1.0:
        raise ValueError(f"Sensibilidad fuera de rango: {cfg.input.pointer_sensitivity}")
    if cfg.power_profile not in ("power-saver", "balanced", "performance"):
        raise ValueError(f"Perfil de energía inválido: '{cfg.power_profile}'")


def save_config(cfg: OtelaxSettingsConfig, path: Optional[Path] = None) -> Path:
    """Validate and atomically write Otelax Settings configuration."""
    validate_config(cfg)
    target = Path(path) if path is not None else DEFAULT_CONFIG_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(config_to_dict(cfg), indent=2, ensure_ascii=False) + "\n"
    fd, tmp_name = tempfile.mkstemp(dir=str(target.parent), prefix=".otelax-cfg-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(payload)
        os.replace(tmp_name, target)
    except OSError:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
    return target


def load_config(
    path: Optional[Path] = None,
    *,
    legacy_appearance_path: Optional[Path] = None,
    legacy_input_path: Optional[Path] = None,
    persist_migration: bool = True,
) -> OtelaxSettingsConfig:
    """Load unified config, migrating seamlessly from legacy appearance.json/input.json."""
    target = Path(path) if path is not None else DEFAULT_CONFIG_PATH
    raw = _read_json_dict(target)
    if raw is not None:
        app_raw = raw.get("appearance") if isinstance(raw.get("appearance"), dict) else {}
        inp_raw = raw.get("input") if isinstance(raw.get("input"), dict) else {}
        notif_raw = raw.get("notifications") if isinstance(raw.get("notifications"), dict) else {}
        priv_raw = raw.get("privacy") if isinstance(raw.get("privacy"), dict) else {}
        locale = raw.get("locale", "es_PY.UTF-8")
        if not isinstance(locale, str) or not locale.strip():
            locale = "es_PY.UTF-8"
        power_profile = raw.get("power_profile", "balanced")
        if power_profile not in ("power-saver", "balanced", "performance"):
            power_profile = "balanced"
        dnd = notif_raw.get("do_not_disturb", False)
        audit = priv_raw.get("audit_logging", True)
        return OtelaxSettingsConfig(
            version=CONFIG_VERSION,
            appearance=_parse_appearance(app_raw),
            input=_parse_input(inp_raw),
            do_not_disturb=bool(dnd) if isinstance(dnd, bool) else False,
            audit_logging=bool(audit) if isinstance(audit, bool) else True,
            locale=locale.strip(),
            power_profile=power_profile,
        )

    # One-time migration from legacy files (input.json takes precedence for kb_layout)
    leg_app_path = Path(legacy_appearance_path) if legacy_appearance_path is not None else LEGACY_APPEARANCE_PATH
    leg_inp_path = Path(legacy_input_path) if legacy_input_path is not None else LEGACY_INPUT_PATH
    leg_app = _read_json_dict(leg_app_path)
    leg_inp = _read_json_dict(leg_inp_path)

    if leg_app is None and leg_inp is None:
        return OtelaxSettingsConfig()

    merged_input: Dict[str, Any] = {}
    if leg_app and "kb_layout" in leg_app:
        merged_input["kb_layout"] = leg_app["kb_layout"]
    if leg_inp:
        merged_input.update(leg_inp)

    migrated = OtelaxSettingsConfig(
        version=CONFIG_VERSION,
        appearance=_parse_appearance(leg_app or {}),
        input=_parse_input(merged_input),
    )
    if persist_migration:
        try:
            save_config(migrated, target)
        except OSError:
            pass
    return migrated
