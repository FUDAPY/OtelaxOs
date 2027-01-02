"""Otelax Settings - Section and category registry (pure Python, no GTK dependency)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Tuple


@dataclass(frozen=True)
class PanelSection:
    section_id: str
    title: str
    icon_name: str
    enabled: bool = True
    badge: str = ""
    category: str = ""


# Preserved for backward compatibility with existing Otelax Panel checks
PANEL_SECTIONS: Tuple[PanelSection, ...] = (
    PanelSection(
        section_id="appearance",
        title="Ajustes rápidos",
        icon_name="preferences-desktop-appearance-symbolic",
        enabled=True,
        category="Aspecto y estilo",
    ),
    PanelSection(
        section_id="input",
        title="Ratón y teclado",
        icon_name="input-keyboard-symbolic",
        enabled=True,
        category="Entrada y salida",
    ),
    PanelSection(
        section_id="network",
        title="Red y Wi-Fi",
        icon_name="network-wireless-symbolic",
        enabled=True,
        category="Redes",
    ),
    PanelSection(
        section_id="display_audio",
        title="Pantalla y audio",
        icon_name="audio-speakers-symbolic",
        enabled=True,
        category="Hardware y dispositivos",
    ),
    PanelSection(
        section_id="gpu",
        title="GPU",
        icon_name="video-display-symbolic",
        enabled=True,
        category="Hardware y dispositivos",
    ),
    PanelSection(
        section_id="datetime",
        title="Fecha y hora",
        icon_name="preferences-system-time-symbolic",
        enabled=True,
        category="Idioma y hora",
    ),
    PanelSection(
        section_id="updates",
        title="Actualizaciones y sistema",
        icon_name="software-update-available-symbolic",
        enabled=True,
        category="Sistema",
    ),
    PanelSection(
        section_id="about",
        title="Acerca de este sistema",
        icon_name="help-about-symbolic",
        enabled=True,
        category="Sistema",
    ),
)


# Official 13 categories for Otelax Settings
SETTINGS_CATEGORIES: Tuple[PanelSection, ...] = (
    PanelSection("home", "Inicio", "go-home-symbolic", True, "", "Principal"),
    PanelSection("system", "Sistema", "computer-symbolic", True, "", "Sistema y dispositivos"),
    PanelSection("devices", "Bluetooth y dispositivos", "bluetooth-active-symbolic", True, "", "Sistema y dispositivos"),
    PanelSection("network", "Red e Internet", "network-wireless-symbolic", True, "", "Sistema y dispositivos"),
    PanelSection("personalization", "Personalización", "preferences-desktop-appearance-symbolic", True, "", "Entorno"),
    PanelSection("apps", "Aplicaciones", "view-app-grid-symbolic", True, "", "Entorno"),
    PanelSection("accounts", "Cuentas", "avatar-default-symbolic", True, "", "Entorno"),
    PanelSection("datetime", "Hora e idioma", "preferences-system-time-symbolic", True, "", "Entorno"),
    PanelSection("gaming", "Gaming", "input-gaming-symbolic", True, "", "Experiencia y seguridad"),
    PanelSection("accessibility", "Accesibilidad", "preferences-desktop-accessibility-symbolic", True, "", "Experiencia y seguridad"),
    PanelSection("security", "Privacidad y seguridad", "security-high-symbolic", True, "", "Experiencia y seguridad"),
    PanelSection("updates", "Actualizaciones y sistema", "software-update-available-symbolic", True, "", "Administración"),
    PanelSection("advanced", "Herramientas avanzadas", "utilities-terminal-symbolic", True, "", "Administración"),
)

LEGACY_SECTION_MAP: Dict[str, str] = {
    "appearance": "personalization",
    "input": "devices",
    "display_audio": "system",
    "gpu": "gaming",
    "about": "system",
}
