"""Otelax Panel - Section registry (pure Python, no GTK dependency)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple


@dataclass(frozen=True)
class PanelSection:
    section_id: str
    title: str
    icon_name: str
    enabled: bool = True
    badge: str = ""


PANEL_SECTIONS: Tuple[PanelSection, ...] = (
    PanelSection(
        section_id="network",
        title="Red y Wi-Fi",
        icon_name="network-wireless-symbolic",
        enabled=True,
    ),
    PanelSection(
        section_id="gpu",
        title="GPU",
        icon_name="video-display-symbolic",
        enabled=True,
    ),
    PanelSection(
        section_id="updates",
        title="Actualizaciones y sistema",
        icon_name="software-update-available-symbolic",
        enabled=True,
    ),
    PanelSection(
        section_id="display_audio",
        title="Pantalla y audio",
        icon_name="audio-speakers-symbolic",
        enabled=False,
        badge="Próximamente",
    ),
)
