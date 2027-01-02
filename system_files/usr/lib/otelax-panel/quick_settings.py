#!/usr/bin/env python3
"""Otelax Quick Settings - Floating control center (GTK4 + gtk4-layer-shell)."""

from __future__ import annotations

import dataclasses
import subprocess
import sys
import threading
from pathlib import Path
from typing import List, Optional

LIB_DIR = Path(__file__).resolve().parent
if str(LIB_DIR) not in sys.path:
    sys.path.insert(0, str(LIB_DIR))

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Gtk4LayerShell", "1.0")
from gi.repository import Adw, Gdk, GLib, Gtk, Gtk4LayerShell as LayerShell  # noqa: E402

import appearance  # noqa: E402
import config_store  # noqa: E402
import display_audio  # noqa: E402
import network  # noqa: E402
import quick_settings_model as qs_model  # noqa: E402
import storage_power  # noqa: E402

QS_CSS = b"""
window.otelax-qs-window {
    background: transparent;
}
box.otelax-qs-card {
    background: rgba(18, 22, 31, 0.96);
    border: 1px solid rgba(51, 204, 255, 0.28);
    border-radius: 16px;
    padding: 16px;
    min-width: 340px;
}
togglebutton.otelax-qs-tile {
    background: rgba(255, 255, 255, 0.06);
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 12px;
    padding: 10px 12px;
}
togglebutton.otelax-qs-tile:checked {
    background: #2f7ae5;
    border-color: rgba(51, 204, 255, 0.6);
    color: #ffffff;
}
"""


def _run_bg(cmd: List[str]) -> None:
    def worker() -> None:
        try:
            subprocess.run(cmd, capture_output=True, text=True, check=False, timeout=8)
        except (FileNotFoundError, OSError, subprocess.SubprocessError):
            pass

    threading.Thread(target=worker, daemon=True).start()


def _spawn_clean(cmd: List[str]) -> None:
    try:
        subprocess.Popen(
            cmd,
            env=qs_model.clean_subprocess_env(),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError:
        pass


class QuickSettingsWindow(Gtk.ApplicationWindow):
    def __init__(self, app: Gtk.Application) -> None:
        super().__init__(application=app, title="Otelax Quick Settings")
        self.add_css_class("otelax-qs-window")
        self.set_decorated(False)
        self.set_resizable(False)

        LayerShell.init_for_window(self)
        LayerShell.set_namespace(self, "otelax-quick-settings")
        LayerShell.set_layer(self, LayerShell.Layer.OVERLAY)
        LayerShell.set_anchor(self, LayerShell.Edge.TOP, True)
        LayerShell.set_anchor(self, LayerShell.Edge.RIGHT, True)
        LayerShell.set_margin(self, LayerShell.Edge.TOP, 50)
        LayerShell.set_margin(self, LayerShell.Edge.RIGHT, 16)
        LayerShell.set_keyboard_mode(self, LayerShell.KeyboardMode.EXCLUSIVE)

        key_ctrl = Gtk.EventControllerKey()
        key_ctrl.connect("key-pressed", self._on_key_pressed)
        self.add_controller(key_ctrl)

        self._cfg = config_store.load_config(persist_migration=False)
        self._syncing = False

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        card.add_css_class("otelax-qs-card")

        # Header
        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        title = Gtk.Label(label="Controles rápidos", xalign=0, hexpand=True, use_markup=False)
        title.add_css_class("title-4")
        self._conn_lbl = Gtk.Label(label="Cargando…", use_markup=False)
        self._conn_lbl.add_css_class("dim-label")
        self._conn_lbl.add_css_class("caption")
        hdr.append(title)
        hdr.append(self._conn_lbl)
        card.append(hdr)

        # Toggle grid (2x3)
        grid = Gtk.Grid(column_spacing=8, row_spacing=8, column_homogeneous=True)
        self._wifi_btn = self._make_tile("network-wireless-symbolic", "Wi-Fi", self._on_wifi_toggled)
        self._bt_btn = self._make_tile("bluetooth-active-symbolic", "Bluetooth", self._on_bt_toggled)
        self._dark_btn = self._make_tile("weather-clear-night-symbolic", "Modo oscuro", self._on_dark_toggled)
        self._dnd_btn = self._make_tile("notifications-disabled-symbolic", "No molestar", self._on_dnd_toggled)
        self._vpn_btn = self._make_tile("network-vpn-symbolic", "VPN", self._on_vpn_clicked)
        self._air_btn = self._make_tile("airplane-mode-symbolic", "Modo avión", self._on_airplane_toggled)
        for idx, btn in enumerate(
            (self._wifi_btn, self._bt_btn, self._dark_btn, self._dnd_btn, self._vpn_btn, self._air_btn)
        ):
            grid.attach(btn, idx % 2, idx // 2, 1, 1)
        card.append(grid)

        # Sliders: Volume, Mic mute, Brightness
        self._vol_scale = self._add_slider(card, "audio-volume-high-symbolic", 0, 150, 75, self._on_volume_changed, qs_model.build_sink_mute_command)
        self._mic_btn = Gtk.Button(label="Alternar micrófono")
        self._mic_btn.connect("clicked", lambda _b: _run_bg(qs_model.build_mic_mute_command()))
        card.append(self._mic_btn)

        self._bri_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8, visible=False)
        bri_icon = Gtk.Image.new_from_icon_name("display-brightness-symbolic")
        self._bri_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 5, 100, 5)
        self._bri_scale.set_hexpand(True)
        self._bri_scale.connect("value-changed", self._on_brightness_changed)
        self._bri_row.append(bri_icon)
        self._bri_row.append(self._bri_scale)
        card.append(self._bri_row)

        # Footer: battery + open full Otelax Settings + lock
        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self._bat_lbl = Gtk.Label(label="", xalign=0, hexpand=True, use_markup=False)
        self._bat_lbl.add_css_class("dim-label")
        lock_btn = Gtk.Button(icon_name="system-lock-screen-symbolic", tooltip_text="Bloquear sesión")
        lock_btn.connect("clicked", lambda _b: self._launch_and_close(["hyprlock"]))
        settings_btn = Gtk.Button(label="Otelax Settings")
        settings_btn.add_css_class("suggested-action")
        settings_btn.connect("clicked", lambda _b: self._launch_and_close(["otelax-panel"]))
        footer.append(self._bat_lbl)
        footer.append(lock_btn)
        footer.append(settings_btn)
        card.append(footer)

        self.set_child(card)
        self._refresh_async()

    def _make_tile(self, icon_name: str, label: str, cb) -> Gtk.ToggleButton:
        btn = Gtk.ToggleButton()
        btn.add_css_class("otelax-qs-tile")
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        box.append(Gtk.Image.new_from_icon_name(icon_name))
        box.append(Gtk.Label(label=label, xalign=0, use_markup=False))
        btn.set_child(box)
        btn.connect("toggled", cb)
        return btn

    def _add_slider(self, parent: Gtk.Box, icon_name: str, lo: float, hi: float, val: float, on_change, mute_cmd_fn) -> Gtk.Scale:
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        mute_btn = Gtk.Button(icon_name=icon_name, tooltip_text="Silenciar")
        mute_btn.add_css_class("flat")
        mute_btn.connect("clicked", lambda _b: _run_bg(mute_cmd_fn()))
        scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, lo, hi, 5)
        scale.set_value(val)
        scale.set_hexpand(True)
        scale.connect("value-changed", on_change)
        row.append(mute_btn)
        row.append(scale)
        parent.append(row)
        return scale

    def _refresh_async(self) -> None:
        def worker() -> None:
            wifi_on = False
            conn_label = "Desconectado"
            vpn_on = False
            try:
                devs = network.get_device_status()
                active = [d for d in devs if d.state == "connected"]
                if active:
                    conn_label = active[0].connection or active[0].device
                    wifi_on = any(d.device_type == "wifi" for d in active)
                saved = network.list_saved_connections()
                vpn_on = any(c.is_vpn and c.device for c in saved)
            except network.NetworkError:
                pass

            bt_on = False
            try:
                bt_on = display_audio.get_bluetooth_status().powered
            except display_audio.DisplayAudioError:
                pass

            vol_pct = 50
            try:
                aud = display_audio.get_audio_status()
                if aud.default_sink is not None:
                    vol_pct = int(round(aud.default_sink.volume * 100))
            except display_audio.DisplayAudioError:
                pass

            bri: Optional[int] = qs_model.get_brightness_percent()
            bat = storage_power.get_battery_status()
            bat_text = f"Batería {bat.percentage}%" if bat.present else "CA"

            state = qs_model.QuickSettingsState(
                wifi_connected=wifi_on,
                wifi_label=conn_label,
                bluetooth_powered=bt_on,
                dark_mode=(self._cfg.appearance.theme_mode == "dark"),
                do_not_disturb=self._cfg.do_not_disturb,
                volume_percent=vol_pct,
                brightness_percent=bri,
                battery_text=bat_text,
                vpn_active=vpn_on,
            )
            GLib.idle_add(self._apply_state, state)

        threading.Thread(target=worker, daemon=True).start()

    def _apply_state(self, st: qs_model.QuickSettingsState) -> bool:
        self._syncing = True
        self._conn_lbl.set_text(st.wifi_label)
        self._wifi_btn.set_active(st.wifi_connected)
        self._bt_btn.set_active(st.bluetooth_powered)
        self._dark_btn.set_active(st.dark_mode)
        self._dnd_btn.set_active(st.do_not_disturb)
        self._vpn_btn.set_active(st.vpn_active)
        self._vol_scale.set_value(st.volume_percent)
        self._bat_lbl.set_text(st.battery_text)
        if st.brightness_percent is not None:
            self._bri_scale.set_value(st.brightness_percent)
            self._bri_row.set_visible(True)
        self._syncing = False
        return False

    def _on_wifi_toggled(self, btn: Gtk.ToggleButton) -> None:
        if not self._syncing:
            _run_bg(qs_model.build_wifi_radio_command(btn.get_active()))

    def _on_bt_toggled(self, btn: Gtk.ToggleButton) -> None:
        if not self._syncing:
            _run_bg(["bluetoothctl", "power", "on" if btn.get_active() else "off"])

    def _on_dark_toggled(self, btn: Gtk.ToggleButton) -> None:
        if self._syncing:
            return
        mode = "dark" if btn.get_active() else "light"
        new_ap = dataclasses.replace(self._cfg.appearance, theme_mode=mode)
        self._cfg = dataclasses.replace(self._cfg, appearance=new_ap)
        threading.Thread(target=lambda: (appearance.apply_theme_system(mode), config_store.save_config(self._cfg)), daemon=True).start()

    def _on_dnd_toggled(self, btn: Gtk.ToggleButton) -> None:
        if self._syncing:
            return
        enabled = bool(btn.get_active())
        self._cfg = dataclasses.replace(self._cfg, do_not_disturb=enabled)
        threading.Thread(target=lambda: (storage_power.set_do_not_disturb(enabled), config_store.save_config(self._cfg)), daemon=True).start()

    def _on_vpn_clicked(self, _btn: Gtk.ToggleButton) -> None:
        if not self._syncing:
            self._launch_and_close(["otelax-panel"])

    def _on_airplane_toggled(self, btn: Gtk.ToggleButton) -> None:
        if not self._syncing:
            _run_bg(qs_model.build_rfkill_airplane_command(btn.get_active()))

    def _on_volume_changed(self, scale: Gtk.Scale) -> None:
        if not self._syncing:
            _run_bg(qs_model.build_volume_command(int(scale.get_value())))

    def _on_brightness_changed(self, scale: Gtk.Scale) -> None:
        if not self._syncing:
            _run_bg(qs_model.build_brightness_command(int(scale.get_value())))

    def _launch_and_close(self, cmd: List[str]) -> None:
        _spawn_clean(cmd)
        app = self.get_application()
        self.close()
        if app is not None:
            app.quit()

    def _on_key_pressed(self, _ctrl: Gtk.EventControllerKey, keyval: int, _kc: int, _st: Gdk.ModifierType) -> bool:
        if keyval == Gdk.KEY_Escape:
            app = self.get_application()
            self.close()
            if app is not None:
                app.quit()
            return True
        return False


class QuickSettingsApp(Adw.Application):
    def __init__(self) -> None:
        super().__init__(application_id="online.grupooh.Otelax.QuickSettings")
        self._win: Optional[QuickSettingsWindow] = None

    def do_startup(self) -> None:
        Adw.Application.do_startup(self)
        Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.PREFER_DARK)
        provider = Gtk.CssProvider()
        provider.load_from_data(QS_CSS)
        display = Gdk.Display.get_default()
        if display is not None:
            Gtk.StyleContext.add_provider_for_display(display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    def do_activate(self) -> None:
        if self._win is not None:
            self._win.close()
            self._win = None
            self.quit()
            return
        self._win = QuickSettingsWindow(self)
        self._win.present()


def main() -> int:
    return QuickSettingsApp().run(None)


if __name__ == "__main__":
    raise SystemExit(main())
