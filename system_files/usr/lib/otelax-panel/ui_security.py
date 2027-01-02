"""Otelax Settings - Privacy & Security page (GTK4 + libadwaita)."""

from __future__ import annotations

import threading

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

import security_backend  # noqa: E402


class SecurityPage(Gtk.ScrolledWindow):
    """Firewall, SSH, camera privacy, privileged users, and local Polkit audit log."""

    def __init__(self) -> None:
        super().__init__(vexpand=True)
        clamp = Adw.Clamp(maximum_size=900, margin_top=20, margin_bottom=20, margin_start=20, margin_end=20)
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)

        status_group = Adw.PreferencesGroup(title="Protección y privacidad")
        refresh_btn = Gtk.Button(label="Actualizar", valign=Gtk.Align.CENTER)
        refresh_btn.connect("clicked", lambda _b: self._refresh_async())
        status_group.set_header_suffix(refresh_btn)

        self._fw_row = Adw.ActionRow(title="Firewall (firewalld)", subtitle="Consultando…", use_markup=False)
        self._ssh_row = Adw.ActionRow(title="Servicio SSH (sshd)", subtitle="Consultando…", use_markup=False)
        self._cam_row = Adw.ActionRow(title="Cámaras detectadas", subtitle="Consultando…", use_markup=False)
        self._admin_row = Adw.ActionRow(title="Usuarios privilegiados (wheel/sudo)", subtitle="Consultando…", use_markup=False)
        for r in (self._fw_row, self._ssh_row, self._cam_row, self._admin_row):
            status_group.add(r)
        root.append(status_group)

        self._audit_group = Adw.PreferencesGroup(
            title="Registro de auditoría administrativa",
            description="Últimas acciones ejecutadas vía Polkit (sin contraseñas ni secretos).",
        )
        self._audit_rows: list[Gtk.Widget] = []
        root.append(self._audit_group)

        clamp.set_child(root)
        self.set_child(clamp)
        self._refresh_async()

    def _refresh_async(self) -> None:
        def worker() -> None:
            summary = security_backend.collect_security_summary()
            GLib.idle_add(self._apply, summary)

        threading.Thread(target=worker, daemon=True).start()

    def _apply(self, summary: security_backend.SecuritySummary) -> bool:
        self._fw_row.set_subtitle(summary.firewall_state)
        self._ssh_row.set_subtitle(summary.ssh_state)
        self._cam_row.set_subtitle(f"{summary.cameras_count} dispositivo(s) /dev/video*")
        self._admin_row.set_subtitle(", ".join(summary.admin_users) if summary.admin_users else "Ninguno detectado")

        for w in self._audit_rows:
            self._audit_group.remove(w)
        self._audit_rows.clear()

        if not summary.audit_events:
            row = Adw.ActionRow(title="Sin eventos registrados aún", use_markup=False)
            self._audit_group.add(row)
            self._audit_rows.append(row)
        else:
            for ev in summary.audit_events:
                title = f"{ev.get('action_id', 'accion')} · {ev.get('result', '?')}"
                sub = f"{ev.get('timestamp', '')} · {ev.get('user', '')} · {ev.get('summary', '')}"
                row = Adw.ActionRow(title=title, subtitle=sub, use_markup=False)
                self._audit_group.add(row)
                self._audit_rows.append(row)
        return False
