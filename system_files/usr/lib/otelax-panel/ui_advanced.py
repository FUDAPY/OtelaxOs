"""Otelax Settings - Advanced Tools page (GTK4 + libadwaita)."""

from __future__ import annotations

import subprocess
import threading
from typing import Tuple

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

import advanced_backend  # noqa: E402


class AdvancedPage(Gtk.ScrolledWindow):
    """System services, developer tools, logs, and quick terminal access."""

    def __init__(self) -> None:
        super().__init__(vexpand=True)
        clamp = Adw.Clamp(maximum_size=900, margin_top=20, margin_bottom=20, margin_start=20, margin_end=20)
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)

        term_group = Adw.PreferencesGroup(title="Terminal y herramientas de desarrollador")
        term_row = Adw.ActionRow(
            title="Abrir terminal (foot)",
            subtitle="Inicia una consola para tareas técnicas o monitoreo.",
            use_markup=False,
        )
        term_btn = Gtk.Button(label="Abrir terminal", valign=Gtk.Align.CENTER)
        term_btn.connect("clicked", self._on_open_terminal)
        term_row.add_suffix(term_btn)
        term_group.add(term_row)
        self._dev_row = Adw.ActionRow(title="Toolchains detectadas", subtitle="Consultando…", use_markup=False)
        term_group.add(self._dev_row)
        root.append(term_group)

        self._svc_group = Adw.PreferencesGroup(title="Servicios del sistema (systemd)")
        refresh_btn = Gtk.Button(label="Actualizar", valign=Gtk.Align.CENTER)
        refresh_btn.connect("clicked", lambda _b: self._refresh_async())
        self._svc_group.set_header_suffix(refresh_btn)
        self._svc_rows: list[Gtk.Widget] = []
        root.append(self._svc_group)

        self._logs_group = Adw.PreferencesGroup(
            title="Registros recientes (advertencias y errores)",
            description="Salida de journalctl truncada de solo lectura.",
        )
        self._log_rows: list[Gtk.Widget] = []
        root.append(self._logs_group)

        clamp.set_child(root)
        self.set_child(clamp)
        self._refresh_async()

    def _on_open_terminal(self, _btn: Gtk.Button) -> None:
        try:
            subprocess.Popen(
                ["foot"],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        except OSError:
            pass

    def _refresh_async(self) -> None:
        def worker() -> None:
            svcs = advanced_backend.list_key_services()
            logs = advanced_backend.get_recent_journal_lines(20)
            devs = advanced_backend.detect_dev_tools()
            GLib.idle_add(self._apply, svcs, logs, devs)

        threading.Thread(target=worker, daemon=True).start()

    def _apply(
        self,
        svcs: Tuple[advanced_backend.ServiceUnit, ...],
        logs: Tuple[str, ...],
        devs: Tuple[Tuple[str, bool], ...],
    ) -> bool:
        present = [name for name, ok in devs if ok]
        self._dev_row.set_subtitle(", ".join(present) if present else "Ninguna detectada")

        for w in self._svc_rows:
            self._svc_group.remove(w)
        self._svc_rows.clear()
        if not svcs:
            r = Adw.ActionRow(title="No se pudo consultar systemd", use_markup=False)
            self._svc_group.add(r)
            self._svc_rows.append(r)
        else:
            for s in svcs:
                r = Adw.ActionRow(title=s.unit, subtitle=f"{s.active} ({s.sub}) · {s.description}", use_markup=False)
                self._svc_group.add(r)
                self._svc_rows.append(r)

        for w in self._log_rows:
            self._logs_group.remove(w)
        self._log_rows.clear()
        if not logs:
            r = Adw.ActionRow(title="Sin advertencias recientes", use_markup=False)
            self._logs_group.add(r)
            self._log_rows.append(r)
        else:
            for line in logs[:12]:
                r = Adw.ActionRow(title=line[:140], use_markup=False)
                self._logs_group.add(r)
                self._log_rows.append(r)
        return False
