"""Otelax Settings - Accessibility page (GTK4 + libadwaita)."""

from __future__ import annotations

import shutil
import subprocess
import threading

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk  # noqa: E402


def _set_gsetting(schema: str, key: str, value: str) -> None:
    try:
        subprocess.run(
            ["gsettings", "set", schema, key, value],
            capture_output=True,
            text=True,
            check=False,
            timeout=5,
        )
    except (FileNotFoundError, OSError, subprocess.SubprocessError):
        pass


class AccessibilityPage(Gtk.ScrolledWindow):
    """Text scaling, high contrast, screen reader, magnifier, and pointer accessibility."""

    def __init__(self) -> None:
        super().__init__(vexpand=True)
        clamp = Adw.Clamp(maximum_size=900, margin_top=20, margin_bottom=20, margin_start=20, margin_end=20)
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)

        vis_group = Adw.PreferencesGroup(title="Visión y lectura")
        scale_row = Adw.ActionRow(
            title="Tamaño de texto",
            subtitle="Ajusta el factor de escala tipográfica en aplicaciones GTK.",
            use_markup=False,
        )
        scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0.85, 1.50, 0.05)
        scale.set_size_request(160, -1)
        scale.set_value(1.0)
        scale.set_valign(Gtk.Align.CENTER)
        scale.connect("value-changed", self._on_text_scale_changed)
        scale_row.add_suffix(scale)
        vis_group.add(scale_row)

        hc_row = Adw.SwitchRow(
            title="Alto contraste",
            subtitle="Solicita el tema de alto contraste en aplicaciones compatibles.",
        )
        hc_row.connect("notify::active", self._on_high_contrast_toggled)
        vis_group.add(hc_row)
        root.append(vis_group)

        tools_group = Adw.PreferencesGroup(title="Herramientas de asistencia")
        orca_state = "Disponible" if shutil.which("orca") else "No incluido en la imagen base"
        tools_group.add(Adw.ActionRow(title="Lector de pantalla (Orca)", subtitle=orca_state, use_markup=False))
        tools_group.add(
            Adw.ActionRow(
                title="Lupa y zoom de pantalla",
                subtitle="Disponible en Hyprland ajustando escala de monitor en Sistema.",
                use_markup=False,
            )
        )
        tools_group.add(
            Adw.ActionRow(
                title="Teclado en pantalla y puntero",
                subtitle="Configurable según necesidades de entrada en Bluetooth y dispositivos.",
                use_markup=False,
            )
        )
        root.append(tools_group)

        clamp.set_child(root)
        self.set_child(clamp)

    def _on_text_scale_changed(self, scale: Gtk.Scale) -> None:
        val = f"{round(float(scale.get_value()), 2):.2f}"
        threading.Thread(
            target=_set_gsetting,
            args=("org.gnome.desktop.interface", "text-scaling-factor", val),
            daemon=True,
        ).start()

    def _on_high_contrast_toggled(self, row: Adw.SwitchRow, _pspec: object) -> None:
        val = "true" if row.get_active() else "false"
        threading.Thread(
            target=_set_gsetting,
            args=("org.gnome.desktop.a11y.interface", "high-contrast", val),
            daemon=True,
        ).start()
