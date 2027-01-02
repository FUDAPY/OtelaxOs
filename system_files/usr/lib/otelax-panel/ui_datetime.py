"""Otelax Panel - GTK4 + libadwaita Date, Time, and Timezone settings."""

from __future__ import annotations

import threading

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

import system_info  # noqa: E402


class DateTimePage(Adw.PreferencesPage):
    """Displays current timezone/NTP status and applies changes with pkexec confirmation."""

    def __init__(self) -> None:
        super().__init__(
            title="Fecha y hora",
            icon_name="preferences-system-time-symbolic",
        )
        self._status = system_info.DateTimeStatus(timezone="UTC", ntp_enabled=False, local_time="")
        self._syncing_switch = False

        group = Adw.PreferencesGroup(
            title="Fecha, hora y zona horaria",
            description="Los cambios del reloj del sistema requieren autenticación (pkexec).",
        )
        refresh_btn = Gtk.Button(label="Actualizar")
        refresh_btn.connect("clicked", lambda _b: self.refresh())
        group.set_header_suffix(refresh_btn)

        self._time_row = Adw.ActionRow(title="Hora actual", subtitle="Consultando…", use_markup=False)
        self._tz_row = Adw.ActionRow(title="Zona horaria activa", subtitle="Consultando…", use_markup=False)

        self._ntp_switch = Adw.SwitchRow(
            title="Sincronización automática (NTP)",
            subtitle="Mantiene la hora exacta usando servidores de red.",
            active=False,
        )
        self._ntp_switch.connect("notify::active", self._on_ntp_toggled)

        group.add(self._time_row)
        group.add(self._tz_row)
        group.add(self._ntp_switch)
        self.add(group)

        tz_group = Adw.PreferencesGroup(title="Cambiar zona horaria")
        self._tz_dropdown = Gtk.DropDown.new_from_strings(list(system_info.COMMON_TIMEZONES))
        self._tz_dropdown.set_valign(Gtk.Align.CENTER)
        pick_row = Adw.ActionRow(
            title="Zona horaria",
            subtitle="Selecciona una región y pulsa Aplicar.",
            use_markup=False,
        )
        apply_btn = Gtk.Button(label="Aplicar", valign=Gtk.Align.CENTER)
        apply_btn.add_css_class("suggested-action")
        apply_btn.connect("clicked", self._on_apply_tz_clicked)
        pick_row.add_suffix(self._tz_dropdown)
        pick_row.add_suffix(apply_btn)
        tz_group.add(pick_row)

        self._feedback_row = Adw.ActionRow(title="Estado", subtitle="Listo.", use_markup=False)
        tz_group.add(self._feedback_row)
        self.add(tz_group)

        locale_group = Adw.PreferencesGroup(
            title="Idioma y región",
            description="Cambia el idioma del sistema mediante localectl y pkexec.",
        )
        self._locale_dropdown = Gtk.DropDown.new_from_strings(list(system_info.COMMON_LOCALES))
        self._locale_dropdown.set_valign(Gtk.Align.CENTER)
        locale_row = Adw.ActionRow(title="Idioma del sistema", subtitle="Selecciona y aplica.", use_markup=False)
        locale_btn = Gtk.Button(label="Aplicar", valign=Gtk.Align.CENTER)
        locale_btn.connect("clicked", self._on_apply_locale_clicked)
        locale_row.add_suffix(self._locale_dropdown)
        locale_row.add_suffix(locale_btn)
        locale_group.add(locale_row)
        self.add(locale_group)

        self.refresh()

    def refresh(self) -> None:
        self._time_row.set_subtitle("Consultando…")
        self._tz_row.set_subtitle("Consultando…")

        def worker() -> None:
            st = system_info.get_datetime_status()
            GLib.idle_add(self._render, st)

        threading.Thread(target=worker, daemon=True).start()

    def _render(self, st: system_info.DateTimeStatus) -> bool:
        self._status = st
        self._time_row.set_subtitle(st.local_time or "No disponible")
        self._tz_row.set_subtitle(st.timezone)
        if st.timezone in system_info.COMMON_TIMEZONES:
            self._tz_dropdown.set_selected(system_info.COMMON_TIMEZONES.index(st.timezone))
        self._syncing_switch = True
        self._ntp_switch.set_active(st.ntp_enabled)
        self._syncing_switch = False
        return False

    def _set_feedback(self, message: str) -> bool:
        self._feedback_row.set_subtitle(message)
        return False

    def _confirm_and_run(self, heading: str, body: str, fn) -> None:
        dialog = Adw.AlertDialog(heading=heading, body=body)
        dialog.add_response("cancel", "Cancelar")
        dialog.add_response("confirm", "Continuar")
        dialog.set_response_appearance("confirm", Adw.ResponseAppearance.SUGGESTED)
        dialog.set_default_response("cancel")

        def on_response(_dlg: Adw.AlertDialog, response: str) -> None:
            if response != "confirm":
                self.refresh()
                return

            def worker() -> None:
                try:
                    proc = fn()
                    if proc.returncode == 0:
                        GLib.idle_add(self._set_feedback, "Cambio aplicado correctamente.")
                    else:
                        detail = (proc.stderr or proc.stdout).strip() or f"exit {proc.returncode}"
                        GLib.idle_add(self._set_feedback, f"Error: {detail}")
                except (OSError, ValueError) as exc:
                    GLib.idle_add(self._set_feedback, f"Error: {exc}")
                GLib.idle_add(self.refresh)

            threading.Thread(target=worker, daemon=True).start()

        dialog.connect("response", on_response)
        root = self.get_root()
        dialog.present(root if isinstance(root, Gtk.Widget) else None)

    def _on_apply_tz_clicked(self, _btn: Gtk.Button) -> None:
        idx = self._tz_dropdown.get_selected()
        if idx >= len(system_info.COMMON_TIMEZONES):
            return
        tz = system_info.COMMON_TIMEZONES[idx]
        self._confirm_and_run(
            "Cambiar zona horaria",
            f"Se ejecutará pkexec timedatectl set-timezone {tz}.",
            lambda: system_info.run_set_timezone(tz),
        )

    def _on_apply_locale_clicked(self, _btn: Gtk.Button) -> None:
        idx = self._locale_dropdown.get_selected()
        if idx >= len(system_info.COMMON_LOCALES):
            return
        locale = system_info.COMMON_LOCALES[idx]
        self._confirm_and_run(
            "Cambiar idioma del sistema",
            f"Se ejecutará pkexec localectl set-locale LANG={locale}.",
            lambda: system_info._default_runner(system_info.build_set_locale_command(locale)),
        )

    def _on_ntp_toggled(self, row: Adw.SwitchRow, _param: object) -> None:
        if self._syncing_switch:
            return
        enabled = bool(row.get_active())
        state = "activar" if enabled else "desactivar"
        self._confirm_and_run(
            "Sincronización NTP",
            f"¿Deseas {state} la sincronización automática de hora mediante pkexec?",
            lambda: system_info.run_set_ntp(enabled),
        )
