"""Otelax OS Control Panel - Minimal GTK4 + libadwaita Network & Wi-Fi view."""

from __future__ import annotations

import threading
from typing import List

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

import network  # noqa: E402


class NetworkPage(Adw.PreferencesPage):
    """Minimal Network & Wi-Fi page for Otelax OS Control Panel."""

    def __init__(self) -> None:
        super().__init__(title="Red y Wi-Fi", icon_name="network-wireless-symbolic")

        self._devices_group = Adw.PreferencesGroup(title="Dispositivos de red")
        self._wifi_group = Adw.PreferencesGroup(title="Redes Wi-Fi visibles")
        self._saved_group = Adw.PreferencesGroup(title="Perfiles guardados, VPN y firewall")

        refresh_btn = Gtk.Button(label="Actualizar")
        refresh_btn.connect("clicked", lambda _btn: self.refresh())
        self._wifi_group.set_header_suffix(refresh_btn)

        self._device_rows: List[Gtk.Widget] = []
        self._wifi_rows: List[Gtk.Widget] = []
        self._saved_rows: List[Gtk.Widget] = []
        self._error_row: Gtk.Widget | None = None

        self.add(self._devices_group)
        self.add(self._wifi_group)
        self.add(self._saved_group)
        self.refresh()

    def _clear_group(self, group: Adw.PreferencesGroup, rows: List[Gtk.Widget]) -> None:
        for row in rows:
            group.remove(row)
        rows.clear()

    def _show_error(self, message: str) -> bool:
        self._clear_error()
        self._error_row = Adw.ActionRow(title="Error de red", subtitle=message, use_markup=False)
        self._devices_group.add(self._error_row)
        return False

    def _clear_error(self) -> None:
        if self._error_row is not None:
            self._devices_group.remove(self._error_row)
            self._error_row = None

    def refresh(self) -> None:
        self._clear_error()

        def worker() -> None:
            devices: List[network.NetworkDevice] = []
            wifi_list: List[network.WifiNetwork] = []
            error_msg = ""
            try:
                devices = network.get_device_status()
                try:
                    wifi_list = network.list_wifi_networks()
                except network.NoWifiAdapterError as exc:
                    error_msg = str(exc)
            except network.NetworkError as exc:
                error_msg = str(exc)

            GLib.idle_add(self._render, devices, wifi_list, error_msg)

        threading.Thread(target=worker, daemon=True).start()

    def _render(
        self,
        devices: List[network.NetworkDevice],
        wifi_list: List[network.WifiNetwork],
        error_msg: str,
    ) -> bool:
        self._clear_group(self._devices_group, self._device_rows)
        self._clear_group(self._wifi_group, self._wifi_rows)

        if error_msg:
            row = Adw.ActionRow(title="Aviso", subtitle=error_msg, use_markup=False)
            self._devices_group.add(row)
            self._device_rows.append(row)

        for dev in devices:
            subtitle = f"{dev.device_type} · {dev.state}"
            if dev.connection:
                subtitle += f" ({dev.connection})"
            row = Adw.ActionRow(title=dev.device, subtitle=subtitle, use_markup=False)
            if dev.state == "connected":
                disc_btn = Gtk.Button(label="Desconectar", valign=Gtk.Align.CENTER)
                disc_btn.connect("clicked", lambda _b, d=dev.device: self._disconnect(d))
                row.add_suffix(disc_btn)
            self._devices_group.add(row)
            self._device_rows.append(row)

        for net in wifi_list:
            sec_label = net.security if net.is_secured else "Abierta"
            active_tag = " · Conectada" if net.in_use else ""
            row = Adw.ActionRow(
                title=net.ssid,
                subtitle=f"Señal {net.signal}% · {sec_label}{active_tag}",
                use_markup=False,
            )
            if not net.in_use:
                conn_btn = Gtk.Button(label="Conectar", valign=Gtk.Align.CENTER)
                conn_btn.connect("clicked", lambda _b, n=net: self._on_connect_clicked(n))
                row.add_suffix(conn_btn)
            self._wifi_group.add(row)
            self._wifi_rows.append(row)

        self._refresh_saved_async()
        return False

    def _refresh_saved_async(self) -> None:
        def worker() -> None:
            saved = network.list_saved_connections()
            fw = network.get_firewall_state()
            GLib.idle_add(self._apply_saved, saved, fw)

        threading.Thread(target=worker, daemon=True).start()

    def _apply_saved(self, saved: List[network.SavedConnection], fw_state: str) -> bool:
        self._clear_group(self._saved_group, self._saved_rows)
        fw_row = Adw.ActionRow(title="Firewall", subtitle=fw_state, use_markup=False)
        self._saved_group.add(fw_row)
        self._saved_rows.append(fw_row)
        for conn in saved[:12]:
            kind = "VPN" if conn.is_vpn else conn.conn_type
            sub = f"{kind}" + (f" · {conn.device}" if conn.device else "")
            row = Adw.ActionRow(title=conn.name, subtitle=sub, use_markup=False)
            self._saved_group.add(row)
            self._saved_rows.append(row)
        return False

    def _on_connect_clicked(self, net: network.WifiNetwork) -> None:
        if not net.is_secured:
            self._connect_async(net.ssid, None)
            return

        dialog = Adw.AlertDialog(
            heading=f"Conectar a {net.ssid}",
            body="Ingresa la contraseña de la red Wi-Fi:",
        )
        entry = Gtk.PasswordEntry(show_peek_icon=True)
        dialog.set_extra_child(entry)
        dialog.add_response("cancel", "Cancelar")
        dialog.add_response("connect", "Conectar")
        dialog.set_default_response("connect")

        def on_response(_dlg: Adw.AlertDialog, response: str) -> None:
            if response == "connect":
                self._connect_async(net.ssid, entry.get_text())

        dialog.connect("response", on_response)
        root = self.get_root()
        if isinstance(root, Gtk.Widget):
            dialog.present(root)

    def _connect_async(self, ssid: str, password: str | None) -> None:
        def worker() -> None:
            try:
                network.connect_wifi(ssid, password=password)
                GLib.idle_add(self.refresh)
            except network.NetworkError as exc:
                GLib.idle_add(self._show_error, str(exc))

        threading.Thread(target=worker, daemon=True).start()

    def _disconnect(self, device: str) -> None:
        def worker() -> None:
            try:
                network.disconnect_device(device)
                GLib.idle_add(self.refresh)
            except network.NetworkError as exc:
                GLib.idle_add(self._show_error, str(exc))

        threading.Thread(target=worker, daemon=True).start()
