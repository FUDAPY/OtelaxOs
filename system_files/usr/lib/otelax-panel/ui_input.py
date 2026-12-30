"""Otelax Panel - GTK4 + libadwaita Mouse, Touchpad, and Keyboard settings."""

from __future__ import annotations

import dataclasses
import threading
from typing import Callable, Optional

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

import system_info  # noqa: E402


class InputPage(Adw.PreferencesPage):
    """Input customization (keyboard layout, test box, sensitivity, accel, scroll, left-handed)."""

    def __init__(self) -> None:
        super().__init__(
            title="Ratón y teclado",
            icon_name="input-keyboard-symbolic",
        )
        self._settings = system_info.load_input_settings()

        # Group 1: Teclado
        kb_group = Adw.PreferencesGroup(
            title="Teclado",
            description="Elige la distribución y prueba teclas especiales (ñ, tildes, @).",
        )
        kb_row = Adw.ActionRow(
            title="Distribución de teclado",
            subtitle="Se aplica al instante en Hyprland.",
            use_markup=False,
        )
        kb_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, valign=Gtk.Align.CENTER)
        kb_box.add_css_class("linked")
        first_btn: Optional[Gtk.ToggleButton] = None
        for code, label in (("latam", "LATAM"), ("es", "ES"), ("us", "US")):
            btn = Gtk.ToggleButton(label=label)
            if first_btn is not None:
                btn.set_group(first_btn)
            else:
                first_btn = btn
            btn.set_active(self._settings.kb_layout == code)
            btn.connect(
                "toggled",
                lambda b, c=code: self._on_kb_layout(c) if b.get_active() else None,
            )
            kb_box.append(btn)
        kb_row.add_suffix(kb_box)
        kb_group.add(kb_row)

        test_row = Adw.ActionRow(
            title="Área de prueba",
            subtitle="Escribe aquí para comprobar ñ, acentos y símbolos.",
            use_markup=False,
        )
        test_entry = Gtk.Entry(placeholder_text="Prueba aquí…", valign=Gtk.Align.CENTER, width_chars=22)
        test_row.add_suffix(test_entry)
        kb_group.add(test_row)
        self.add(kb_group)

        # Group 2: Ratón y panel táctil
        mouse_group = Adw.PreferencesGroup(
            title="Ratón y panel táctil",
            description="Ajusta sensibilidad, aceleración, desplazamiento y botones.",
        )

        sens_row = Adw.ActionRow(
            title="Sensibilidad del puntero",
            subtitle=f"Actual: {self._settings.pointer_sensitivity:.2f}",
            use_markup=False,
        )
        self._sens_row = sens_row
        adj = Gtk.Adjustment(
            value=self._settings.pointer_sensitivity,
            lower=-1.0,
            upper=1.0,
            step_increment=0.1,
            page_increment=0.25,
        )
        scale = Gtk.Scale(
            orientation=Gtk.Orientation.HORIZONTAL,
            adjustment=adj,
            hexpand=False,
            valign=Gtk.Align.CENTER,
        )
        scale.set_size_request(190, -1)
        scale.set_digits(2)
        scale.set_draw_value(True)
        scale.connect("value-changed", self._on_sensitivity_changed)
        sens_row.add_suffix(scale)
        mouse_group.add(sens_row)

        accel_row = Adw.ActionRow(
            title="Aceleración del puntero",
            subtitle="Adaptativa (escritorio) o plana (juegos).",
            use_markup=False,
        )
        accel_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, valign=Gtk.Align.CENTER)
        accel_box.add_css_class("linked")
        first_accel: Optional[Gtk.ToggleButton] = None
        for prof, label in (("adaptive", "Adaptativa"), ("flat", "Plana")):
            btn = Gtk.ToggleButton(label=label)
            if first_accel is not None:
                btn.set_group(first_accel)
            else:
                first_accel = btn
            btn.set_active(self._settings.accel_profile == prof)
            btn.connect(
                "toggled",
                lambda b, p=prof: self._on_accel_profile(p) if b.get_active() else None,
            )
            accel_box.append(btn)
        accel_row.add_suffix(accel_box)
        mouse_group.add(accel_row)

        scroll_row = Adw.SwitchRow(
            title="Desplazamiento natural (panel táctil)",
            subtitle="Invierte la dirección de desplazamiento como en pantallas táctiles.",
            active=self._settings.natural_scroll,
        )
        scroll_row.connect("notify::active", self._on_natural_scroll)
        mouse_group.add(scroll_row)

        left_row = Adw.SwitchRow(
            title="Intercambiar botones (modo zurdos)",
            subtitle="Asigna el clic principal al botón derecho.",
            active=self._settings.left_handed,
        )
        left_row.connect("notify::active", self._on_left_handed)
        mouse_group.add(left_row)

        self._status_row = Adw.ActionRow(
            title="Estado",
            subtitle="Configuración de entrada lista.",
            use_markup=False,
        )
        mouse_group.add(self._status_row)
        self.add(mouse_group)

    def _set_status(self, message: str) -> bool:
        self._status_row.set_subtitle(message)
        return False

    def _persist_and_run(
        self,
        new_settings: system_info.InputSettings,
        cmd_builder: Callable[[], list[str]],
        message: str,
    ) -> None:
        self._settings = new_settings
        self._set_status(message)

        def worker() -> None:
            system_info._safe_run(cmd_builder())
            try:
                system_info.save_input_settings(self._settings)
            except (OSError, ValueError) as exc:
                GLib.idle_add(self._set_status, f"No se pudo guardar: {exc}")

        threading.Thread(target=worker, daemon=True).start()

    def _on_kb_layout(self, layout: str) -> None:
        self._persist_and_run(
            dataclasses.replace(self._settings, kb_layout=layout),
            lambda: system_info.build_kb_layout_command(layout),
            f"Teclado aplicado: {layout.upper()}.",
        )

    def _on_sensitivity_changed(self, scale: Gtk.Scale) -> None:
        val = round(float(scale.get_value()), 2)
        self._sens_row.set_subtitle(f"Actual: {val:.2f}")
        self._persist_and_run(
            dataclasses.replace(self._settings, pointer_sensitivity=val),
            lambda: system_info.build_sensitivity_command(val),
            f"Sensibilidad aplicada: {val:.2f}.",
        )

    def _on_accel_profile(self, profile: str) -> None:
        self._persist_and_run(
            dataclasses.replace(self._settings, accel_profile=profile),
            lambda: system_info.build_accel_profile_command(profile),
            f"Perfil de aceleración: {profile}.",
        )

    def _on_natural_scroll(self, row: Adw.SwitchRow, _param: object) -> None:
        enabled = bool(row.get_active())
        self._persist_and_run(
            dataclasses.replace(self._settings, natural_scroll=enabled),
            lambda: system_info.build_natural_scroll_command(enabled),
            "Desplazamiento natural activado." if enabled else "Desplazamiento natural desactivado.",
        )

    def _on_left_handed(self, row: Adw.SwitchRow, _param: object) -> None:
        enabled = bool(row.get_active())
        self._persist_and_run(
            dataclasses.replace(self._settings, left_handed=enabled),
            lambda: system_info.build_left_handed_command(enabled),
            "Modo para zurdos activado." if enabled else "Modo para zurdos desactivado.",
        )
