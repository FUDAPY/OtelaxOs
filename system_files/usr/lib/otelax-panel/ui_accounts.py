"""Otelax Settings - Accounts page (GTK4 + libadwaita, safe Polkit operations)."""

from __future__ import annotations

import getpass
import subprocess
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk  # noqa: E402

import accounts_backend  # noqa: E402


class AccountsPage(Gtk.ScrolledWindow):
    """User account summary, local accounts list, greetd status, and Polkit password change."""

    def __init__(self) -> None:
        super().__init__(vexpand=True)
        clamp = Adw.Clamp(maximum_size=900, margin_top=20, margin_bottom=20, margin_start=20, margin_end=20)
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)

        current_user = getpass.getuser()
        accounts = accounts_backend.list_local_accounts()
        current_acc = next((a for a in accounts if a.username == current_user), None)

        # Current user card
        cur_group = Adw.PreferencesGroup(title="Tu cuenta")
        role = "Administrador (sudo / wheel)" if (current_acc and current_acc.is_admin) else "Usuario estándar"
        cur_row = Adw.ActionRow(title=current_user, subtitle=role, use_markup=False)
        pwd_btn = Gtk.Button(label="Cambiar contraseña", valign=Gtk.Align.CENTER)
        pwd_btn.connect("clicked", lambda _b: self._confirm_password_change(current_user))
        cur_row.add_suffix(pwd_btn)
        cur_group.add(cur_row)
        root.append(cur_group)

        # All local human users
        users_group = Adw.PreferencesGroup(title="Usuarios del sistema")
        if not accounts:
            users_group.add(Adw.ActionRow(title="No se pudieron leer las cuentas locales", use_markup=False))
        else:
            for acc in accounts:
                tag = "Administrador" if acc.is_admin else "Estándar"
                users_group.add(
                    Adw.ActionRow(
                        title=acc.username,
                        subtitle=f"UID {acc.uid} · {tag} · {acc.home}",
                        use_markup=False,
                    )
                )
        root.append(users_group)

        # Login manager
        login_group = Adw.PreferencesGroup(title="Inicio de sesión")
        greetd_conf = Path("/etc/greetd/config.toml")
        status = "greetd + tuigreet configurado" if greetd_conf.is_file() else "Gestor de sesión del sistema"
        login_group.add(
            Adw.ActionRow(title="Gestor de inicio de sesión", subtitle=status, use_markup=False)
        )
        root.append(login_group)

        clamp.set_child(root)
        self.set_child(clamp)

    def _confirm_password_change(self, username: str) -> None:
        dialog = Adw.AlertDialog(
            heading="Cambiar contraseña",
            body=f"Se abrirá una terminal segura con pkexec para cambiar la contraseña de '{username}'.",
        )
        dialog.add_response("cancel", "Cancelar")
        dialog.add_response("proceed", "Continuar")
        dialog.set_default_response("cancel")

        def on_resp(_dlg: Adw.AlertDialog, response: str) -> None:
            if response == "proceed":
                try:
                    cmd = accounts_backend.build_change_password_terminal_command(username)
                    subprocess.Popen(cmd, start_new_session=True)
                except (OSError, ValueError):
                    pass

        dialog.connect("response", on_resp)
        root = self.get_root()
        if isinstance(root, Gtk.Widget):
            dialog.present(root)
