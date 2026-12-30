"""Otelax Panel - GTK4 + libadwaita About System & Devices view."""

from __future__ import annotations

import subprocess
import threading

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

import system_info  # noqa: E402


class AboutPage(Adw.PreferencesPage):
    """Read-only hardware, OS, user/sudo status, and CUPS printer overview."""

    def __init__(self) -> None:
        super().__init__(
            title="Acerca de este sistema",
            icon_name="help-about-symbolic",
        )

        self._sys_group = Adw.PreferencesGroup(
            title="Sistema y hardware",
            description="Información de solo lectura de este equipo.",
        )
        refresh_btn = Gtk.Button(label="Actualizar")
        refresh_btn.connect("clicked", lambda _b: self.refresh())
        self._sys_group.set_header_suffix(refresh_btn)

        self._os_row = Adw.ActionRow(title="Sistema operativo", subtitle="Cargando…", use_markup=False)
        self._kernel_row = Adw.ActionRow(title="Kernel Linux", subtitle="Cargando…", use_markup=False)
        self._cpu_row = Adw.ActionRow(title="Procesador (CPU)", subtitle="Cargando…", use_markup=False)
        self._ram_row = Adw.ActionRow(title="Memoria RAM total", subtitle="Cargando…", use_markup=False)
        self._user_row = Adw.ActionRow(title="Usuario y permisos sudo", subtitle="Cargando…", use_markup=False)

        for row in (self._os_row, self._kernel_row, self._cpu_row, self._ram_row, self._user_row):
            self._sys_group.add(row)
        self.add(self._sys_group)

        self._printers_group = Adw.PreferencesGroup(
            title="Impresoras (CUPS)",
            description="Colas de impresión configuradas en este equipo.",
        )
        add_printer_btn = Gtk.Button(label="Agregar impresora")
        add_printer_btn.connect("clicked", self._on_add_printer)
        self._printers_group.set_header_suffix(add_printer_btn)
        self._printer_rows: list[Gtk.Widget] = []
        self.add(self._printers_group)

        self.refresh()

    def _on_add_printer(self, _btn: Gtk.Button) -> None:
        try:
            subprocess.Popen(
                ["system-config-printer"],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        except OSError:
            pass

    def refresh(self) -> None:
        def worker() -> None:
            info = system_info.collect_system_info()
            GLib.idle_add(self._render, info)

        threading.Thread(target=worker, daemon=True).start()

    def _render(self, info: system_info.SystemInfo) -> bool:
        self._os_row.set_subtitle(info.os_name)
        self._kernel_row.set_subtitle(info.kernel)
        self._cpu_row.set_subtitle(info.cpu_model)
        self._ram_row.set_subtitle(f"{info.ram_total_gib:.1f} GiB")
        sudo_text = "Administrador (sudo habilitado)" if info.has_sudo else "Usuario estándar"
        self._user_row.set_subtitle(f"{info.username} · {sudo_text}")

        for row in self._printer_rows:
            self._printers_group.remove(row)
        self._printer_rows.clear()

        if not info.printers:
            empty = Adw.ActionRow(
                title="Sin impresoras configuradas",
                subtitle="CUPS no reportó impresoras activas.",
                use_markup=False,
            )
            self._printers_group.add(empty)
            self._printer_rows.append(empty)
        else:
            for printer in info.printers:
                row = Adw.ActionRow(
                    title=printer,
                    subtitle="Impresora detectada por CUPS.",
                    use_markup=False,
                )
                self._printers_group.add(row)
                self._printer_rows.append(row)
        return False
