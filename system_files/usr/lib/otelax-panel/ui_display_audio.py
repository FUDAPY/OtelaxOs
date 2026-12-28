"""Otelax Panel - GTK4 + libadwaita Display, Audio, and Bluetooth view."""

from __future__ import annotations

import threading
from typing import Callable, List, Optional

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

import display_audio  # noqa: E402


class DisplayAudioPage(Adw.PreferencesPage):
    """Display (Hyprland), Audio (wpctl), and Bluetooth (bluetoothctl) page."""

    def __init__(self) -> None:
        super().__init__(title="Pantalla y audio", icon_name="audio-speakers-symbolic")

        self._audio_group = Adw.PreferencesGroup(title="Audio (PipeWire / WirePlumber)")
        refresh_btn = Gtk.Button(label="Actualizar")
        refresh_btn.connect("clicked", lambda _b: self.refresh())
        self._audio_group.set_header_suffix(refresh_btn)

        self._display_group = Adw.PreferencesGroup(title="Pantalla (Hyprland)")
        self._bt_group = Adw.PreferencesGroup(title="Bluetooth")

        self._audio_rows: List[Gtk.Widget] = []
        self._display_rows: List[Gtk.Widget] = []
        self._bt_rows: List[Gtk.Widget] = []

        self.add(self._audio_group)
        self.add(self._display_group)
        self.add(self._bt_group)
        self.refresh()

    def _clear_group(self, group: Adw.PreferencesGroup, rows: List[Gtk.Widget]) -> None:
        for row in rows:
            group.remove(row)
        rows.clear()

    def _run_action(self, fn: Callable[[], None], error_group: Adw.PreferencesGroup, rows: List[Gtk.Widget]) -> None:
        def worker() -> None:
            try:
                fn()
                GLib.idle_add(self.refresh)
            except (display_audio.DisplayAudioError, ValueError) as exc:
                GLib.idle_add(self._show_error, error_group, rows, str(exc))

        threading.Thread(target=worker, daemon=True).start()

    def _show_error(
        self,
        group: Adw.PreferencesGroup,
        rows: List[Gtk.Widget],
        message: str,
    ) -> bool:
        row = Adw.ActionRow(title="Error", subtitle=message, use_markup=False)
        group.add(row)
        rows.append(row)
        return False

    def _show_loading(self) -> None:
        for group, rows, label in (
            (self._audio_group, self._audio_rows, "Consultando PipeWire / WirePlumber…"),
            (self._display_group, self._display_rows, "Consultando monitores de Hyprland…"),
            (self._bt_group, self._bt_rows, "Consultando Bluetooth…"),
        ):
            self._clear_group(group, rows)
            row = Adw.ActionRow(title="Cargando…", subtitle=label, use_markup=False)
            group.add(row)
            rows.append(row)

    def refresh(self) -> None:
        self._show_loading()

        def worker() -> None:
            audio_status: Optional[display_audio.AudioStatus] = None
            audio_error = ""
            try:
                audio_status = display_audio.get_audio_status()
            except display_audio.DisplayAudioError as exc:
                audio_error = str(exc)

            monitors: List[display_audio.MonitorInfo] = []
            display_error = ""
            try:
                monitors = display_audio.get_monitors()
            except display_audio.DisplayAudioError as exc:
                display_error = str(exc)

            bt_status: Optional[display_audio.BluetoothStatus] = None
            bt_error = ""
            try:
                bt_status = display_audio.get_bluetooth_status()
            except display_audio.DisplayAudioError as exc:
                bt_error = str(exc)

            GLib.idle_add(self._render, audio_status, audio_error, monitors, display_error, bt_status, bt_error)

        threading.Thread(target=worker, daemon=True).start()

    def _render(
        self,
        audio_status: Optional[display_audio.AudioStatus],
        audio_error: str,
        monitors: List[display_audio.MonitorInfo],
        display_error: str,
        bt_status: Optional[display_audio.BluetoothStatus],
        bt_error: str,
    ) -> bool:
        self._render_audio(audio_status, audio_error)
        self._render_display(monitors, display_error)
        self._render_bluetooth(bt_status, bt_error)
        return False

    def _render_audio(self, status: Optional[display_audio.AudioStatus], error: str) -> None:
        self._clear_group(self._audio_group, self._audio_rows)
        if error or status is None:
            row = Adw.ActionRow(
                title="Audio no disponible",
                subtitle=error or "No se pudo consultar wpctl.",
                use_markup=False,
            )
            self._audio_group.add(row)
            self._audio_rows.append(row)
            return

        if status.default_sink is not None:
            sink = status.default_sink
            pct = int(round(sink.volume * 100))
            mute_tag = " · Silenciado" if sink.muted else ""
            ctrl_row = Adw.ActionRow(
                title=f"Salida activa: {sink.name}",
                subtitle=f"Volumen: {pct}%{mute_tag}",
                use_markup=False,
            )
            dec_btn = Gtk.Button(label="-10%", valign=Gtk.Align.CENTER)
            dec_val = max(0.0, round(sink.volume - 0.1, 2))
            dec_btn.connect(
                "clicked",
                lambda _b, nid=sink.node_id, v=dec_val: self._run_action(
                    lambda: display_audio.set_audio_volume(nid, v),
                    self._audio_group,
                    self._audio_rows,
                ),
            )
            inc_btn = Gtk.Button(label="+10%", valign=Gtk.Align.CENTER)
            inc_val = min(1.5, round(sink.volume + 0.1, 2))
            inc_btn.connect(
                "clicked",
                lambda _b, nid=sink.node_id, v=inc_val: self._run_action(
                    lambda: display_audio.set_audio_volume(nid, v),
                    self._audio_group,
                    self._audio_rows,
                ),
            )
            mute_label = "Activar" if sink.muted else "Silenciar"
            mute_btn = Gtk.Button(label=mute_label, valign=Gtk.Align.CENTER)
            mute_btn.connect(
                "clicked",
                lambda _b, nid=sink.node_id: self._run_action(
                    lambda: display_audio.set_audio_mute(nid, "toggle"),
                    self._audio_group,
                    self._audio_rows,
                ),
            )
            ctrl_row.add_suffix(dec_btn)
            ctrl_row.add_suffix(inc_btn)
            ctrl_row.add_suffix(mute_btn)
            self._audio_group.add(ctrl_row)
            self._audio_rows.append(ctrl_row)

        if not status.sinks:
            empty_row = Adw.ActionRow(
                title="Sin salidas de audio detectadas",
                subtitle="Verifica que PipeWire y WirePlumber estén activos.",
                use_markup=False,
            )
            self._audio_group.add(empty_row)
            self._audio_rows.append(empty_row)
            return

        for node in status.sinks:
            pct = int(round(node.volume * 100))
            state = "Predeterminada" if node.is_default else "Disponible"
            row = Adw.ActionRow(
                title=node.name,
                subtitle=f"ID {node.node_id} · {pct}% · {state}",
                use_markup=False,
            )
            if not node.is_default:
                use_btn = Gtk.Button(label="Usar", valign=Gtk.Align.CENTER)
                use_btn.connect(
                    "clicked",
                    lambda _b, nid=node.node_id: self._run_action(
                        lambda: display_audio.set_default_audio_node(nid),
                        self._audio_group,
                        self._audio_rows,
                    ),
                )
                row.add_suffix(use_btn)
            self._audio_group.add(row)
            self._audio_rows.append(row)

    def _render_display(self, monitors: List[display_audio.MonitorInfo], error: str) -> None:
        self._clear_group(self._display_group, self._display_rows)
        if error:
            row = Adw.ActionRow(
                title="Hyprland no disponible",
                subtitle=error,
                use_markup=False,
            )
            self._display_group.add(row)
            self._display_rows.append(row)
            return

        if not monitors:
            row = Adw.ActionRow(
                title="Sin monitores detectados",
                subtitle="No se reportaron salidas activas en Hyprland.",
                use_markup=False,
            )
            self._display_group.add(row)
            self._display_rows.append(row)
            return

        for mon in monitors:
            focus_tag = " · Activo" if mon.focused else ""
            row = Adw.ActionRow(
                title=mon.name,
                subtitle=f"{mon.width}x{mon.height} @ {mon.refresh_rate:.2f} Hz · escala {mon.scale:.2f} · pos {mon.x},{mon.y}{focus_tag}",
                use_markup=False,
            )
            self._display_group.add(row)
            self._display_rows.append(row)

    def _render_bluetooth(self, status: Optional[display_audio.BluetoothStatus], error: str) -> None:
        self._clear_group(self._bt_group, self._bt_rows)
        if error or status is None:
            row = Adw.ActionRow(
                title="Bluetooth no disponible",
                subtitle=error or "No se pudo consultar bluetoothctl.",
                use_markup=False,
            )
            self._bt_group.add(row)
            self._bt_rows.append(row)
            return

        power_text = "Encendido" if status.powered else "Apagado"
        toggle_label = "Apagar" if status.powered else "Encender"
        power_row = Adw.ActionRow(
            title="Adaptador Bluetooth",
            subtitle=f"Estado: {power_text}",
            use_markup=False,
        )
        toggle_btn = Gtk.Button(label=toggle_label, valign=Gtk.Align.CENTER)
        target_power = not status.powered
        toggle_btn.connect(
            "clicked",
            lambda _b, enabled=target_power: self._run_action(
                lambda: display_audio.set_bluetooth_power(enabled),
                self._bt_group,
                self._bt_rows,
            ),
        )
        power_row.add_suffix(toggle_btn)
        self._bt_group.add(power_row)
        self._bt_rows.append(power_row)

        if not status.devices:
            empty_row = Adw.ActionRow(
                title="Sin dispositivos emparejados",
                subtitle="Empareja dispositivos desde bluetoothctl.",
                use_markup=False,
            )
            self._bt_group.add(empty_row)
            self._bt_rows.append(empty_row)
            return

        for dev in status.devices:
            state = "Conectado" if dev.connected else "Desconectado"
            row = Adw.ActionRow(
                title=dev.name,
                subtitle=f"{dev.mac} · {state}",
                use_markup=False,
            )
            btn_label = "Desconectar" if dev.connected else "Conectar"
            target_conn = not dev.connected
            btn = Gtk.Button(label=btn_label, valign=Gtk.Align.CENTER)
            btn.connect(
                "clicked",
                lambda _b, mac=dev.mac, c=target_conn: self._run_action(
                    lambda: display_audio.set_bluetooth_device_connected(mac, connect=c),
                    self._bt_group,
                    self._bt_rows,
                ),
            )
            row.add_suffix(btn)
            self._bt_group.add(row)
            self._bt_rows.append(row)
