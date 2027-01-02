"""Otelax Settings - Home page inspired by modern settings dashboards (GTK4 + libadwaita)."""

from __future__ import annotations

import threading
from typing import Callable

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

import system_info  # noqa: E402
import updates  # noqa: E402


class HomePage(Gtk.ScrolledWindow):
    """Dashboard overview with device card, 6 quick-access tiles, and update status card."""

    def __init__(self, navigate_cb: Callable[[str], None]) -> None:
        super().__init__(vexpand=True)
        self._navigate_cb = navigate_cb

        clamp = Adw.Clamp(
            maximum_size=920,
            margin_top=24,
            margin_bottom=24,
            margin_start=24,
            margin_end=24,
        )
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=20)

        # Page heading
        hdr_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        title = Gtk.Label(label="Configuración", xalign=0, use_markup=False)
        title.add_css_class("title-1")
        sub = Gtk.Label(
            label="Administra y personaliza tu experiencia Otelax OS.",
            xalign=0,
            use_markup=False,
        )
        sub.add_css_class("dim-label")
        hdr_box.append(title)
        hdr_box.append(sub)
        root.append(hdr_box)

        # Hero device card
        hero = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=18)
        hero.add_css_class("otelax-hero-card")
        hero_icon_box = Gtk.Box(valign=Gtk.Align.CENTER, halign=Gtk.Align.CENTER)
        hero_icon_box.add_css_class("otelax-tile-icon-box")
        hero_icon_box.set_size_request(76, 76)
        hero_icon = Gtk.Image.new_from_icon_name("computer-symbolic")
        hero_icon.set_pixel_size(40)
        hero_icon_box.append(hero_icon)
        hero.append(hero_icon_box)

        hero_meta = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, hexpand=True, valign=Gtk.Align.CENTER)
        self._device_title = Gtk.Label(label="Otelax OS", xalign=0, use_markup=False)
        self._device_title.add_css_class("title-2")
        self._device_sub = Gtk.Label(label="Fedora Atomic 45 • Hyprland / Wayland", xalign=0, use_markup=False)
        self._device_sub.add_css_class("dim-label")
        self._device_status = Gtk.Label(label="Consultando estado del sistema…", xalign=0, use_markup=False)
        self._device_status.add_css_class("otelax-status-good")
        hero_meta.append(self._device_title)
        hero_meta.append(self._device_sub)
        hero_meta.append(self._device_status)
        hero.append(hero_meta)

        details_btn = Gtk.Button(label="Ver detalles", valign=Gtk.Align.CENTER)
        details_btn.connect("clicked", lambda _b: self._navigate_cb("system"))
        hero.append(details_btn)
        root.append(hero)

        # Quick settings 3x2 grid
        quick_hdr = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        q_title = Gtk.Label(label="Configuraciones rápidas", xalign=0, use_markup=False)
        q_title.add_css_class("title-3")
        q_sub = Gtk.Label(label="Accede a los controles que utilizas con más frecuencia.", xalign=0, use_markup=False)
        q_sub.add_css_class("dim-label")
        quick_hdr.append(q_title)
        quick_hdr.append(q_sub)
        root.append(quick_hdr)

        grid = Gtk.Grid(column_spacing=12, row_spacing=12, column_homogeneous=True)
        tiles = (
            ("system", "video-display-symbolic", "Pantalla", "Brillo y monitores"),
            ("system", "audio-speakers-symbolic", "Sonido", "Salida y volumen"),
            ("network", "network-wireless-symbolic", "Wi-Fi", "Redes disponibles"),
            ("devices", "bluetooth-active-symbolic", "Bluetooth", "Dispositivos"),
            ("personalization", "preferences-desktop-appearance-symbolic", "Apariencia", "Tema y colores"),
            ("system", "battery-good-symbolic", "Energía", "Rendimiento"),
        )
        for idx, (sec_id, icon_name, label, desc) in enumerate(tiles):
            btn = self._build_quick_tile(sec_id, icon_name, label, desc)
            grid.attach(btn, idx % 3, idx // 3, 1, 1)
        root.append(grid)

        # Recommended / updates card
        rec = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=20)
        rec.add_css_class("otelax-hero-card")
        rec_left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, hexpand=True)
        rec_title = Gtk.Label(label="Recomendado para ti", xalign=0, use_markup=False)
        rec_title.add_css_class("title-4")
        rec_sub = Gtk.Label(label="Mantén Otelax OS seguro y al día.", xalign=0, use_markup=False)
        rec_sub.add_css_class("dim-label")
        self._health_bar = Gtk.LevelBar(min_value=0.0, max_value=1.0, value=0.9)
        self._health_bar.set_hexpand(True)
        self._health_caption = Gtk.Label(label="Estado del sistema • Estable", xalign=0, use_markup=False)
        self._health_caption.add_css_class("caption")
        self._health_caption.add_css_class("dim-label")
        rec_left.append(rec_title)
        rec_left.append(rec_sub)
        rec_left.append(self._health_bar)
        rec_left.append(self._health_caption)
        rec.append(rec_left)

        upd_btn = Gtk.Button(valign=Gtk.Align.CENTER)
        upd_btn.add_css_class("otelax-quick-tile")
        upd_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, margin_start=8, margin_end=8)
        upd_lbl = Gtk.Label(label="Buscar actualizaciones", xalign=0, use_markup=False)
        upd_cmd = Gtk.Label(label="bootc upgrade", xalign=0, use_markup=False)
        upd_cmd.add_css_class("dim-label")
        upd_cmd.add_css_class("caption")
        upd_box.append(upd_lbl)
        upd_box.append(upd_cmd)
        upd_btn.set_child(upd_box)
        upd_btn.connect("clicked", lambda _b: self._navigate_cb("updates"))
        rec.append(upd_btn)
        root.append(rec)

        clamp.set_child(root)
        self.set_child(clamp)
        self._load_summary_async()

    def _build_quick_tile(self, section_id: str, icon_name: str, title: str, subtitle: str) -> Gtk.Button:
        btn = Gtk.Button()
        btn.add_css_class("otelax-quick-tile")
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        icon_box = Gtk.Box(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        icon_box.add_css_class("otelax-tile-icon-box")
        img = Gtk.Image.new_from_icon_name(icon_name)
        img.set_pixel_size(20)
        icon_box.append(img)

        text_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, hexpand=True, valign=Gtk.Align.CENTER)
        t_lbl = Gtk.Label(label=title, xalign=0, use_markup=False)
        s_lbl = Gtk.Label(label=subtitle, xalign=0, use_markup=False)
        s_lbl.add_css_class("dim-label")
        s_lbl.add_css_class("caption")
        text_box.append(t_lbl)
        text_box.append(s_lbl)

        arrow = Gtk.Image.new_from_icon_name("go-next-symbolic")
        row.append(icon_box)
        row.append(text_box)
        row.append(arrow)
        btn.set_child(row)
        btn.connect("clicked", lambda _b, s=section_id: self._navigate_cb(s))
        return btn

    def _load_summary_async(self) -> None:
        def worker() -> None:
            info = system_info.collect_system_info()
            status_text = "Estado verificado (bootc)"
            channel_label = "Estable"
            bar_val = 0.85
            try:
                st = updates.get_bootc_status()
                channel_label = st.channel.capitalize()
                if st.staged_image:
                    status_text = "Actualización preparada para el próximo reinicio"
                    bar_val = 0.65
                else:
                    status_text = f"Canal {channel_label} • Imagen activa verificada"
                    bar_val = 0.92
            except updates.UpdatesError:
                status_text = f"{info.os_name} • Kernel {info.kernel}"
                bar_val = 0.75
            GLib.idle_add(self._apply_summary, info, status_text, channel_label, bar_val)

        threading.Thread(target=worker, daemon=True).start()

    def _apply_summary(
        self,
        info: system_info.SystemInfo,
        status_text: str,
        channel_label: str,
        bar_val: float,
    ) -> bool:
        self._device_title.set_text(info.os_name)
        self._device_sub.set_text(f"{info.cpu_model} • {info.ram_total_gib:.1f} GiB RAM • Hyprland / Wayland")
        self._device_status.set_text(status_text)
        self._health_bar.set_value(bar_val)
        self._health_caption.set_text(f"Estado del sistema • {channel_label}")
        return False
