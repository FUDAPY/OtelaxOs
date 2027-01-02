"""Otelax Settings - Applications page integrated with JAJOGUA (GTK4 + libadwaita)."""

from __future__ import annotations

import subprocess
import threading
from typing import Dict, Tuple

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

import apps_backend  # noqa: E402


class AppsPage(Gtk.ScrolledWindow):
    """Installed apps, defaults, autostart, Flatpak overview, and direct JAJOGUA integration."""

    def __init__(self) -> None:
        super().__init__(vexpand=True)
        clamp = Adw.Clamp(maximum_size=900, margin_top=20, margin_bottom=20, margin_start=20, margin_end=20)
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)

        # JAJOGUA Store bridge
        store_group = Adw.PreferencesGroup(title="Tienda de aplicaciones")
        store_row = Adw.ActionRow(
            title="JAJOGUA (Flathub)",
            subtitle="Instala, actualiza o desinstala aplicaciones en modo usuario sin permisos root.",
            use_markup=False,
        )
        open_btn = Gtk.Button(label="Abrir JAJOGUA", valign=Gtk.Align.CENTER)
        open_btn.add_css_class("suggested-action")
        open_btn.connect("clicked", self._on_open_jajogua)
        store_row.add_suffix(open_btn)
        store_group.add(store_row)
        root.append(store_group)

        # Default apps
        self._defaults_group = Adw.PreferencesGroup(title="Aplicaciones predeterminadas")
        self._defaults_rows: list[Gtk.Widget] = []
        root.append(self._defaults_group)

        # Flatpak apps
        self._flatpak_group = Adw.PreferencesGroup(
            title="Aplicaciones Flatpak instaladas",
            description="Las aplicaciones de sistema se muestran en solo lectura.",
        )
        self._flatpak_rows: list[Gtk.Widget] = []
        root.append(self._flatpak_group)

        # Autostart
        self._auto_group = Adw.PreferencesGroup(title="Aplicaciones de inicio de usuario")
        self._auto_rows: list[Gtk.Widget] = []
        root.append(self._auto_group)

        clamp.set_child(root)
        self.set_child(clamp)
        self._refresh_async()

    def _on_open_jajogua(self, _btn: Gtk.Button) -> None:
        try:
            subprocess.Popen(
                ["jajogua"],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        except OSError:
            pass

    def _replace(self, group: Adw.PreferencesGroup, holder: list[Gtk.Widget], rows: list[Gtk.Widget]) -> None:
        for w in holder:
            group.remove(w)
        holder.clear()
        for w in rows:
            group.add(w)
            holder.append(w)

    def _refresh_async(self) -> None:
        def worker() -> None:
            defaults = apps_backend.get_default_apps()
            flatpaks = apps_backend.list_flatpak_apps()
            autostart = apps_backend.list_autostart_entries()
            GLib.idle_add(self._apply, defaults, flatpaks, autostart)

        threading.Thread(target=worker, daemon=True).start()

    def _apply(
        self,
        defaults: Dict[str, str],
        flatpaks: Tuple[apps_backend.FlatpakAppInfo, ...],
        autostart: Tuple[str, ...],
    ) -> bool:
        self._replace(
            self._defaults_group,
            self._defaults_rows,
            [Adw.ActionRow(title=k, subtitle=v, use_markup=False) for k, v in defaults.items()],
        )

        fp_rows: list[Gtk.Widget] = []
        if not flatpaks:
            fp_rows.append(Adw.ActionRow(title="No hay aplicaciones Flatpak instaladas", use_markup=False))
        else:
            for item in flatpaks[:40]:
                scope_label = "Usuario" if item.scope == "user" else "Sistema (solo lectura)"
                fp_rows.append(
                    Adw.ActionRow(title=item.name, subtitle=f"{item.app_id} · {scope_label}", use_markup=False)
                )
        self._replace(self._flatpak_group, self._flatpak_rows, fp_rows)

        auto_rows: list[Gtk.Widget] = []
        if not autostart:
            auto_rows.append(
                Adw.ActionRow(
                    title="Sin entradas en ~/.config/autostart",
                    subtitle="Los servicios base del escritorio se gestionan desde Hyprland.",
                    use_markup=False,
                )
            )
        else:
            for name in autostart:
                auto_rows.append(Adw.ActionRow(title=name, use_markup=False))
        self._replace(self._auto_group, self._auto_rows, auto_rows)
        return False
