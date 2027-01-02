"""Otelax Settings - Bluetooth & Devices page (GTK4 + libadwaita)."""

from __future__ import annotations

import subprocess
import threading

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

import devices  # noqa: E402
import display_audio  # noqa: E402
import system_info  # noqa: E402


class DevicesPage(Gtk.ScrolledWindow):
    """Unified Bluetooth, mouse/touchpad/keyboard, printers, USB, cameras, and gamepads view."""

    def __init__(self) -> None:
        super().__init__(vexpand=True)
        clamp = Adw.Clamp(maximum_size=900, margin_top=20, margin_bottom=20, margin_start=20, margin_end=20)
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)

        # Bluetooth
        self._bt_group = Adw.PreferencesGroup(title="Bluetooth")
        self._bt_rows: list[Gtk.Widget] = []
        root.append(self._bt_group)

        # Input devices
        inp_group = Adw.PreferencesGroup(
            title="Mouse, touchpad y teclado",
            description="Ajustes aplicados en Hyprland.",
        )
        inp_cfg = system_info.load_input_settings()
        kb_row = Adw.ActionRow(title="Distribución de teclado", subtitle=inp_cfg.kb_layout.upper(), use_markup=False)
        inp_group.add(kb_row)
        sens_row = Adw.ActionRow(
            title="Sensibilidad y aceleración",
            subtitle=f"{inp_cfg.pointer_sensitivity:.2f} · Perfil {inp_cfg.accel_profile}",
            use_markup=False,
        )
        inp_group.add(sens_row)
        root.append(inp_group)

        # Printers
        self._printers_group = Adw.PreferencesGroup(title="Impresoras (CUPS)")
        add_btn = Gtk.Button(label="Agregar impresora", valign=Gtk.Align.CENTER)
        add_btn.connect("clicked", self._on_add_printer)
        self._printers_group.set_header_suffix(add_btn)
        self._printer_rows: list[Gtk.Widget] = []
        root.append(self._printers_group)

        # USB / Thunderbolt / Cameras / Gamepads
        self._periph_group = Adw.PreferencesGroup(title="USB, Thunderbolt, cámaras y mandos")
        refresh_btn = Gtk.Button(label="Actualizar", valign=Gtk.Align.CENTER)
        refresh_btn.connect("clicked", lambda _b: self._refresh_async())
        self._periph_group.set_header_suffix(refresh_btn)
        self._periph_rows: list[Gtk.Widget] = []
        root.append(self._periph_group)

        clamp.set_child(root)
        self.set_child(clamp)
        self._refresh_async()

    def _on_add_printer(self, _btn: Gtk.Button) -> None:
        try:
            subprocess.Popen(
                ["system-config-printer"],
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
            bt_err = ""
            bt_status = None
            try:
                bt_status = display_audio.get_bluetooth_status()
            except display_audio.DisplayAudioError as exc:
                bt_err = str(exc)
            sys_info = system_info.collect_system_info()
            summary = devices.collect_connected_devices()
            GLib.idle_add(self._apply, bt_status, bt_err, sys_info, summary)

        threading.Thread(target=worker, daemon=True).start()

    def _apply(
        self,
        bt_status: object,
        bt_err: str,
        sys_info: system_info.SystemInfo,
        summary: devices.ConnectedDevicesSummary,
    ) -> bool:
        bt_rows: list[Gtk.Widget] = []
        if bt_err or bt_status is None:
            bt_rows.append(
                Adw.ActionRow(
                    title="Bluetooth no disponible",
                    subtitle=bt_err or "Sin adaptador detectado.",
                    use_markup=False,
                )
            )
        else:
            st = bt_status  # type: ignore[assignment]
            bt_rows.append(
                Adw.ActionRow(
                    title="Adaptador Bluetooth",
                    subtitle="Encendido" if st.powered else "Apagado",
                    use_markup=False,
                )
            )
            for dev in st.devices:
                bt_rows.append(
                    Adw.ActionRow(
                        title=dev.name,
                        subtitle=f"{dev.mac} · {'Conectado' if dev.connected else 'Emparejado'}",
                        use_markup=False,
                    )
                )
        self._replace(self._bt_group, self._bt_rows, bt_rows)

        p_rows: list[Gtk.Widget] = []
        if not sys_info.printers:
            p_rows.append(Adw.ActionRow(title="Sin impresoras configuradas", use_markup=False))
        else:
            for name in sys_info.printers:
                p_rows.append(Adw.ActionRow(title=name, subtitle="Configurada en CUPS", use_markup=False))
        self._replace(self._printers_group, self._printer_rows, p_rows)

        periph_rows: list[Gtk.Widget] = []
        for dev in summary.usb:
            periph_rows.append(
                Adw.ActionRow(title=dev.description, subtitle=f"USB {dev.usb_id} (Bus {dev.bus})", use_markup=False)
            )
        for tb_name in summary.thunderbolt:
            periph_rows.append(Adw.ActionRow(title=tb_name, subtitle="USB4 / Thunderbolt", use_markup=False))
        if summary.cameras:
            periph_rows.append(
                Adw.ActionRow(title="Cámaras", subtitle=", ".join(summary.cameras), use_markup=False)
            )
        if summary.gamepads:
            periph_rows.append(
                Adw.ActionRow(title="Mandos / joysticks", subtitle=", ".join(summary.gamepads), use_markup=False)
            )
        if not periph_rows:
            periph_rows.append(
                Adw.ActionRow(title="Sin periféricos externos detectados", use_markup=False)
            )
        self._replace(self._periph_group, self._periph_rows, periph_rows)
        return False
