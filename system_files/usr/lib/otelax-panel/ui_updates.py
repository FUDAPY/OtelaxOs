"""Otelax Panel - GTK4 + libadwaita System Updates & Antigravity Hub view."""

from __future__ import annotations

import threading
from typing import Callable, List, Optional

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

import updates  # noqa: E402


class UpdatesPage(Adw.PreferencesPage):
    """System updates (bootc) and Antigravity Hub status page."""

    def __init__(self) -> None:
        super().__init__(
            title="Actualizaciones y sistema",
            icon_name="software-update-available-symbolic",
        )

        self._status_group = Adw.PreferencesGroup(title="Imagen del sistema (bootc)")
        refresh_btn = Gtk.Button(label="Actualizar")
        refresh_btn.connect("clicked", lambda _b: self.refresh())
        self._status_group.set_header_suffix(refresh_btn)

        self._actions_group = Adw.PreferencesGroup(
            title="Canal y recuperación",
            description="Las operaciones de cambio de canal y rollback requieren autorización (pkexec) y se aplican al reiniciar.",
        )

        upgrade_row = Adw.ActionRow(
            title="Buscar e instalar actualizaciones",
            subtitle="Ejecuta bootc upgrade de forma atómica y aplica al reiniciar.",
        )
        upgrade_btn = Gtk.Button(label="Actualizar ahora", valign=Gtk.Align.CENTER)
        upgrade_btn.add_css_class("suggested-action")
        upgrade_btn.connect("clicked", lambda _b: self._confirm_upgrade())
        upgrade_row.add_suffix(upgrade_btn)
        self._actions_group.add(upgrade_row)

        stable_row = Adw.ActionRow(
            title="Canal estable (:stable)",
            subtitle=updates.STABLE_IMAGE_REF,
        )
        stable_btn = Gtk.Button(label="Cambiar a Stable", valign=Gtk.Align.CENTER)
        stable_btn.connect("clicked", lambda _b: self._confirm_switch("stable"))
        stable_row.add_suffix(stable_btn)
        self._actions_group.add(stable_row)

        testing_row = Adw.ActionRow(
            title="Canal de pruebas (:testing)",
            subtitle=updates.TESTING_IMAGE_REF,
        )
        testing_btn = Gtk.Button(label="Cambiar a Testing", valign=Gtk.Align.CENTER)
        testing_btn.connect("clicked", lambda _b: self._confirm_switch("testing"))
        testing_row.add_suffix(testing_btn)
        self._actions_group.add(testing_row)

        rollback_row = Adw.ActionRow(
            title="Revertir al despliegue anterior",
            subtitle="Ejecuta bootc rollback para volver a la imagen previa al reiniciar.",
        )
        rollback_btn = Gtk.Button(label="Rollback", valign=Gtk.Align.CENTER)
        rollback_btn.add_css_class("destructive-action")
        rollback_btn.connect("clicked", lambda _b: self._confirm_rollback())
        rollback_row.add_suffix(rollback_btn)
        self._actions_group.add(rollback_row)

        self._antigravity_group = Adw.PreferencesGroup(title="Antigravity Hub")

        self._status_rows: List[Gtk.Widget] = []
        self._antigravity_rows: List[Gtk.Widget] = []

        self.add(self._status_group)
        self.add(self._actions_group)
        self.add(self._antigravity_group)
        self.refresh()

    def _clear_group(self, group: Adw.PreferencesGroup, rows: List[Gtk.Widget]) -> None:
        for row in rows:
            group.remove(row)
        rows.clear()

    def refresh(self) -> None:
        def worker() -> None:
            bootc_status: Optional[updates.BootcStatus] = None
            bootc_error = ""
            try:
                bootc_status = updates.get_bootc_status()
            except updates.UpdatesError as exc:
                bootc_error = str(exc)

            ag_status = updates.get_antigravity_status()
            GLib.idle_add(self._render, bootc_status, bootc_error, ag_status)

        threading.Thread(target=worker, daemon=True).start()

    def _render(
        self,
        bootc_status: Optional[updates.BootcStatus],
        bootc_error: str,
        ag_status: updates.AntigravityStatus,
    ) -> bool:
        self._clear_group(self._status_group, self._status_rows)
        self._clear_group(self._antigravity_group, self._antigravity_rows)

        if bootc_error or bootc_status is None:
            err_row = Adw.ActionRow(
                title="No se pudo consultar bootc",
                subtitle=bootc_error or "Sin datos de estado.",
                use_markup=False,
            )
            self._status_group.add(err_row)
            self._status_rows.append(err_row)
        else:
            rows = [
                Adw.ActionRow(title="Imagen activa", subtitle=bootc_status.booted_image, use_markup=False),
                Adw.ActionRow(title="Canal activo", subtitle=bootc_status.channel, use_markup=False),
            ]
            if bootc_status.booted_digest:
                rows.append(Adw.ActionRow(title="Digest", subtitle=bootc_status.booted_digest, use_markup=False))
            if bootc_status.staged_image:
                rows.append(
                    Adw.ActionRow(
                        title="Despliegue preparado (próximo reinicio)",
                        subtitle=bootc_status.staged_image,
                        use_markup=False,
                    )
                )
            if bootc_status.rollback_image:
                rows.append(
                    Adw.ActionRow(
                        title="Despliegue disponible para rollback",
                        subtitle=bootc_status.rollback_image,
                        use_markup=False,
                    )
                )
            for row in rows:
                self._status_group.add(row)
                self._status_rows.append(row)

        if ag_status.installed:
            ver_text = ag_status.version or "versión desconocida"
            ag_row = Adw.ActionRow(
                title="Estado: Instalado",
                subtitle=f"Versión: {ver_text} ({ag_status.binary_path})",
                use_markup=False,
            )
        else:
            ag_row = Adw.ActionRow(
                title="Estado: No instalado",
                subtitle=f"No se encontró {ag_status.binary_path}.",
                use_markup=False,
            )
        self._antigravity_group.add(ag_row)
        self._antigravity_rows.append(ag_row)
        return False

    def _present_confirmation(
        self,
        heading: str,
        body: str,
        confirm_label: str,
        destructive: bool,
        on_confirm: Callable[[], None],
    ) -> None:
        dialog = Adw.AlertDialog(heading=heading, body=body)
        dialog.add_response("cancel", "Cancelar")
        dialog.add_response("confirm", confirm_label)
        if destructive:
            dialog.set_response_appearance("confirm", Adw.ResponseAppearance.DESTRUCTIVE)
        else:
            dialog.set_response_appearance("confirm", Adw.ResponseAppearance.SUGGESTED)
        dialog.set_default_response("cancel")

        def handle_response(_dlg: Adw.AlertDialog, response: str) -> None:
            if response == "confirm":
                on_confirm()

        dialog.connect("response", handle_response)
        root = self.get_root()
        if isinstance(root, Gtk.Widget):
            dialog.present(root)

    def _present_result(self, heading: str, body: str) -> bool:
        dialog = Adw.AlertDialog(heading=heading, body=body)
        dialog.add_response("close", "Cerrar")
        dialog.set_default_response("close")
        root = self.get_root()
        if isinstance(root, Gtk.Widget):
            dialog.present(root)
        return False

    def _confirm_upgrade(self) -> None:
        self._present_confirmation(
            heading="Actualizar Otelax OS",
            body=(
                "Se ejecutará `pkexec bootc upgrade`. "
                "El sistema pedirá autorización de administrador y la actualización se aplicará al reiniciar."
            ),
            confirm_label="Confirmar actualización",
            destructive=False,
            on_confirm=lambda: self._run_privileged(
                updates.run_bootc_upgrade,
                "Actualización verificada",
            ),
        )

    def _confirm_switch(self, channel: str) -> None:
        ref = updates.CHANNEL_REFS[channel]
        self._present_confirmation(
            heading=f"Cambiar al canal {channel}",
            body=(
                f"Se ejecutará `pkexec bootc switch {ref}`. "
                "El sistema pedirá autorización de administrador y el cambio se aplicará al reiniciar."
            ),
            confirm_label="Confirmar cambio",
            destructive=False,
            on_confirm=lambda: self._run_privileged(
                lambda: updates.run_bootc_switch(channel),
                f"Canal {channel} preparado",
            ),
        )

    def _confirm_rollback(self) -> None:
        self._present_confirmation(
            heading="Revertir despliegue (Rollback)",
            body=(
                "Se ejecutará `pkexec bootc rollback`. "
                "El sistema pedirá autorización de administrador y volverá al despliegue anterior al reiniciar."
            ),
            confirm_label="Confirmar rollback",
            destructive=True,
            on_confirm=lambda: self._run_privileged(
                updates.run_bootc_rollback,
                "Rollback preparado",
            ),
        )

    def _run_privileged(self, fn: Callable[[], str], ok_heading: str) -> None:
        def worker() -> None:
            try:
                msg = fn()
                GLib.idle_add(self._present_result, ok_heading, msg)
                GLib.idle_add(self.refresh)
            except updates.UpdatesError as exc:
                GLib.idle_add(self._present_result, "Operación cancelada o con error", str(exc))

        threading.Thread(target=worker, daemon=True).start()
