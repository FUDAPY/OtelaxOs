"""Otelax Panel - GTK4 + libadwaita Quick Settings & Appearance page."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Callable, Optional

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Gtk  # noqa: E402

import appearance  # noqa: E402


def apply_adw_color_scheme(mode: str) -> None:
    manager = Adw.StyleManager.get_default()
    if mode == "light":
        manager.set_color_scheme(Adw.ColorScheme.PREFER_LIGHT)
    elif mode == "auto":
        manager.set_color_scheme(Adw.ColorScheme.DEFAULT)
    else:
        manager.set_color_scheme(Adw.ColorScheme.PREFER_DARK)


class AppearancePage(Adw.PreferencesPage):
    """Quick settings page inspired by modern dark system control centers."""

    def __init__(self, navigate_cb: Optional[Callable[[str], None]] = None) -> None:
        super().__init__(
            title="Ajustes rápidos",
            icon_name="preferences-desktop-appearance-symbolic",
        )
        self._navigate_cb = navigate_cb
        self._settings = appearance.load_appearance()

        # Group 1: Tema y estilo
        theme_group = Adw.PreferencesGroup(
            title="Aspecto y estilo",
            description="Tema visual, animaciones de Hyprland y fondo de escritorio.",
        )

        theme_row = Adw.ActionRow(
            title="Tema del sistema",
            subtitle="Elige entre modo oscuro, claro o automático.",
            use_markup=False,
        )
        btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, valign=Gtk.Align.CENTER)
        btn_box.add_css_class("linked")

        self._theme_buttons: dict[str, Gtk.ToggleButton] = {}
        first_btn: Optional[Gtk.ToggleButton] = None
        for mode, label in (("dark", "Oscuro"), ("light", "Claro"), ("auto", "Automático")):
            btn = Gtk.ToggleButton(label=label)
            if first_btn is not None:
                btn.set_group(first_btn)
            else:
                first_btn = btn
            btn.set_active(self._settings.theme_mode == mode)
            btn.connect("toggled", self._on_theme_toggled, mode)
            btn_box.append(btn)
            self._theme_buttons[mode] = btn

        theme_row.add_suffix(btn_box)
        theme_group.add(theme_row)

        anim_row = Adw.SwitchRow(
            title="Animaciones de Hyprland",
            subtitle="Activa o desactiva transiciones para mayor fluidez.",
            active=self._settings.animations_enabled,
        )
        anim_row.connect("notify::active", self._on_animations_toggled)
        theme_group.add(anim_row)

        self._wallpaper_row = Adw.ActionRow(
            title="Fondo de escritorio",
            subtitle=Path(self._settings.wallpaper_path).name,
            use_markup=False,
        )
        choose_btn = Gtk.Button(label="Elegir imagen…", valign=Gtk.Align.CENTER)
        choose_btn.connect("clicked", self._on_choose_wallpaper)
        self._wallpaper_row.add_suffix(choose_btn)
        theme_group.add(self._wallpaper_row)

        self._status_row = Adw.ActionRow(
            title="Estado",
            subtitle="Configuración lista.",
            use_markup=False,
        )
        theme_group.add(self._status_row)
        self.add(theme_group)

        # Group 2: Accesos rápidos
        shortcuts_group = Adw.PreferencesGroup(title="Accesos rápidos")
        shortcuts = (
            ("network", "Red y Wi-Fi", "Gestiona conexiones Ethernet e inalámbricas.", "network-wireless-symbolic"),
            ("display_audio", "Pantalla y audio", "Monitores, PipeWire y Bluetooth.", "audio-speakers-symbolic"),
            ("gpu", "GPU", "Detección Intel, AMD, NVIDIA y estrategia activa.", "video-display-symbolic"),
            ("updates", "Actualizaciones y sistema", "Canal bootc, rollback y Antigravity Hub.", "software-update-available-symbolic"),
        )
        for sec_id, title, subtitle, icon_name in shortcuts:
            row = Adw.ActionRow(title=title, subtitle=subtitle, use_markup=False)
            row.add_prefix(Gtk.Image.new_from_icon_name(icon_name))
            row.add_suffix(Gtk.Image.new_from_icon_name("go-next-symbolic"))
            row.set_activatable(True)
            row.connect("activated", lambda _r, target=sec_id: self._go_to(target))
            shortcuts_group.add(row)
        self.add(shortcuts_group)

    def _go_to(self, section_id: str) -> None:
        if self._navigate_cb is not None:
            self._navigate_cb(section_id)

    def _set_status(self, message: str) -> bool:
        self._status_row.set_subtitle(message)
        return False

    def _persist(self) -> None:
        try:
            appearance.save_appearance(self._settings)
        except (OSError, ValueError) as exc:
            GLib.idle_add(self._set_status, f"No se pudo guardar: {exc}")

    def _on_theme_toggled(self, btn: Gtk.ToggleButton, mode: str) -> None:
        if not btn.get_active():
            return
        self._settings = appearance.AppearanceSettings(
            theme_mode=mode,
            animations_enabled=self._settings.animations_enabled,
            wallpaper_path=self._settings.wallpaper_path,
        )
        apply_adw_color_scheme(mode)
        self._set_status(f"Tema aplicado: {btn.get_label()}.")

        def worker() -> None:
            appearance.apply_theme_system(mode)
            self._persist()

        threading.Thread(target=worker, daemon=True).start()

    def _on_animations_toggled(self, row: Adw.SwitchRow, _param: object) -> None:
        enabled = bool(row.get_active())
        self._settings = appearance.AppearanceSettings(
            theme_mode=self._settings.theme_mode,
            animations_enabled=enabled,
            wallpaper_path=self._settings.wallpaper_path,
        )
        state_text = "activadas" if enabled else "desactivadas"
        self._set_status(f"Animaciones {state_text}.")

        def worker() -> None:
            appearance.apply_hyprland_animations(enabled)
            self._persist()

        threading.Thread(target=worker, daemon=True).start()

    def _on_choose_wallpaper(self, _btn: Gtk.Button) -> None:
        dialog = Gtk.FileDialog(title="Seleccionar fondo de escritorio")
        img_filter = Gtk.FileFilter()
        img_filter.set_name("Imágenes")
        img_filter.add_mime_type("image/png")
        img_filter.add_mime_type("image/jpeg")
        img_filter.add_mime_type("image/webp")
        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(img_filter)
        dialog.set_filters(filters)
        dialog.set_default_filter(img_filter)

        root = self.get_root()
        parent = root if isinstance(root, Gtk.Window) else None
        dialog.open(parent, None, self._on_wallpaper_chosen)

    def _on_wallpaper_chosen(self, dialog: Gtk.FileDialog, result: Gio.AsyncResult) -> None:
        try:
            gfile = dialog.open_finish(result)
        except GLib.Error:
            return
        path = gfile.get_path() if gfile is not None else None
        if not path:
            return
        self._settings = appearance.AppearanceSettings(
            theme_mode=self._settings.theme_mode,
            animations_enabled=self._settings.animations_enabled,
            wallpaper_path=path,
        )
        self._wallpaper_row.set_subtitle(Path(path).name)
        self._set_status(f"Aplicando fondo: {Path(path).name}…")

        def worker() -> None:
            try:
                appearance.apply_pcmanfm_wallpaper(path)
                self._persist()
                GLib.idle_add(self._set_status, f"Fondo actualizado: {Path(path).name}.")
            except (OSError, ValueError) as exc:
                GLib.idle_add(self._set_status, f"Error al cambiar fondo: {exc}")

        threading.Thread(target=worker, daemon=True).start()
