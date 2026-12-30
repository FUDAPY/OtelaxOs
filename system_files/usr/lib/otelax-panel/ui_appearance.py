"""Otelax Panel - GTK4 + libadwaita Quick Settings & Hyprland Customization page."""

from __future__ import annotations

import dataclasses
import subprocess
import threading
from pathlib import Path
from typing import Callable, Optional, Sequence, Tuple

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
    """Quick settings & live Hyprland/Wayland customization page."""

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
            description="Personaliza el tema, bordes, espaciado, teclado y fondo de Hyprland sin editar archivos.",
        )

        theme_group.add(
            self._make_toggle_row(
                "Tema del sistema",
                "Elige entre modo oscuro, claro o automático.",
                (("dark", "Oscuro"), ("light", "Claro"), ("auto", "Automático")),
                self._settings.theme_mode,
                self._on_theme_selected,
            )
        )

        theme_group.add(
            self._make_toggle_row(
                "Distribución de teclado",
                "Aplica al instante el mapa de teclado en Hyprland.",
                (("latam", "LATAM"), ("es", "ES"), ("us", "US")),
                self._settings.kb_layout,
                self._on_kb_layout_selected,
            )
        )

        theme_group.add(
            self._make_toggle_row(
                "Redondeo de ventanas",
                "Radio de esquinas de ventanas en Hyprland.",
                (("0", "0 px"), ("6", "6 px"), ("12", "12 px")),
                str(self._settings.rounding),
                lambda val: self._on_rounding_selected(int(val)),
            )
        )

        theme_group.add(
            self._make_toggle_row(
                "Espaciado (Gaps)",
                "Separación entre ventanas y bordes de pantalla.",
                (("compact", "Compacto"), ("normal", "Normal"), ("wide", "Amplio")),
                self._settings.gaps_preset,
                self._on_gaps_selected,
            )
        )

        theme_group.add(
            self._make_toggle_row(
                "Color de borde activo",
                "Degradado del marco en la ventana seleccionada.",
                (
                    ("otelax", "Otelax"),
                    ("blue", "Azul"),
                    ("violet", "Violeta"),
                    ("amber", "Ámbar"),
                ),
                self._settings.accent_preset,
                self._on_accent_selected,
            )
        )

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

        adv_row = Adw.ActionRow(
            title="Configuración avanzada (Hyprland Lua)",
            subtitle="Abre ~/.config/hypr/hyprland.lua en VSCodium.",
            use_markup=False,
        )
        edit_btn = Gtk.Button(label="Editar", valign=Gtk.Align.CENTER)
        edit_btn.connect("clicked", self._on_open_hyprland_config)
        adv_row.add_suffix(edit_btn)
        theme_group.add(adv_row)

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

    def _make_toggle_row(
        self,
        title: str,
        subtitle: str,
        options: Sequence[Tuple[str, str]],
        active_value: str,
        on_selected: Callable[[str], None],
    ) -> Adw.ActionRow:
        row = Adw.ActionRow(title=title, subtitle=subtitle, use_markup=False)
        btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, valign=Gtk.Align.CENTER)
        btn_box.add_css_class("linked")
        first_btn: Optional[Gtk.ToggleButton] = None
        for value, label in options:
            btn = Gtk.ToggleButton(label=label)
            if first_btn is not None:
                btn.set_group(first_btn)
            else:
                first_btn = btn
            btn.set_active(active_value == value)
            btn.connect(
                "toggled",
                lambda b, v=value: on_selected(v) if b.get_active() else None,
            )
            btn_box.append(btn)
        row.add_suffix(btn_box)
        return row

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

    def _update_async(self, new_settings: appearance.AppearanceSettings, action: Callable[[], None], message: str) -> None:
        self._settings = new_settings
        self._set_status(message)

        def worker() -> None:
            action()
            self._persist()

        threading.Thread(target=worker, daemon=True).start()

    def _on_theme_selected(self, mode: str) -> None:
        apply_adw_color_scheme(mode)
        self._update_async(
            dataclasses.replace(self._settings, theme_mode=mode),
            lambda: appearance.apply_theme_system(mode),
            f"Tema aplicado: {mode}.",
        )

    def _on_kb_layout_selected(self, layout: str) -> None:
        self._update_async(
            dataclasses.replace(self._settings, kb_layout=layout),
            lambda: appearance.apply_hyprland_kb_layout(layout),
            f"Teclado aplicado: {layout.upper()}.",
        )

    def _on_rounding_selected(self, rounding: int) -> None:
        self._update_async(
            dataclasses.replace(self._settings, rounding=rounding),
            lambda: appearance.apply_hyprland_rounding(rounding),
            f"Redondeo de ventanas: {rounding} px.",
        )

    def _on_gaps_selected(self, preset: str) -> None:
        self._update_async(
            dataclasses.replace(self._settings, gaps_preset=preset),
            lambda: appearance.apply_hyprland_gaps(preset),
            f"Espaciado aplicado: {preset}.",
        )

    def _on_accent_selected(self, preset: str) -> None:
        self._update_async(
            dataclasses.replace(self._settings, accent_preset=preset),
            lambda: appearance.apply_hyprland_accent(preset),
            f"Color de borde activo: {preset}.",
        )

    def _on_animations_toggled(self, row: Adw.SwitchRow, _param: object) -> None:
        enabled = bool(row.get_active())
        state_text = "activadas" if enabled else "desactivadas"
        self._update_async(
            dataclasses.replace(self._settings, animations_enabled=enabled),
            lambda: appearance.apply_hyprland_animations(enabled),
            f"Animaciones {state_text}.",
        )

    def _on_open_hyprland_config(self, _btn: Gtk.Button) -> None:
        cfg_path = str(appearance.DEFAULT_HYPRLAND_CONFIG)
        try:
            subprocess.Popen(
                ["codium", cfg_path],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            self._set_status("Abriendo hyprland.lua en VSCodium…")
        except OSError as exc:
            self._set_status(f"No se pudo abrir VSCodium: {exc}")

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
        self._settings = dataclasses.replace(self._settings, wallpaper_path=path)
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
