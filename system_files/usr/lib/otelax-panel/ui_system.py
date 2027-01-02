"""Otelax Settings - System page (display, audio, notifications, storage, power, workspaces)."""

from __future__ import annotations

import threading
from typing import Callable, Optional

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

import config_store  # noqa: E402
import display_audio  # noqa: E402
import storage_power  # noqa: E402
import system_info  # noqa: E402


class SystemPage(Gtk.ScrolledWindow):
    """Unified Sistema view combining device info, displays, audio, DND, storage, power, and workspaces."""

    def __init__(self, navigate_cb: Optional[Callable[[str], None]] = None) -> None:
        super().__init__(vexpand=True)
        self._navigate_cb = navigate_cb
        self._cfg = config_store.load_config(persist_migration=False)

        clamp = Adw.Clamp(
            maximum_size=900,
            margin_top=20,
            margin_bottom=20,
            margin_start=20,
            margin_end=20,
        )
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)

        # Device info summary
        info_group = Adw.PreferencesGroup(title="Información del sistema")
        self._os_row = Adw.ActionRow(title="Sistema operativo", subtitle="Cargando…", use_markup=False)
        self._kernel_row = Adw.ActionRow(title="Kernel", subtitle="Cargando…", use_markup=False)
        self._hw_row = Adw.ActionRow(title="Procesador y memoria", subtitle="Cargando…", use_markup=False)
        info_group.add(self._os_row)
        info_group.add(self._kernel_row)
        info_group.add(self._hw_row)
        root.append(info_group)

        # Displays & Audio
        self._monitors_group = Adw.PreferencesGroup(
            title="Pantallas y monitores",
            description="Resolución, frecuencia de actualización y escala reportadas por Hyprland.",
        )
        self._monitor_rows: list[Gtk.Widget] = []
        root.append(self._monitors_group)

        self._audio_group = Adw.PreferencesGroup(
            title="Sonido (PipeWire / WirePlumber)",
            description="Salidas de audio, volumen y silencio.",
        )
        self._audio_rows: list[Gtk.Widget] = []
        root.append(self._audio_group)

        # Notifications (DND)
        notif_group = Adw.PreferencesGroup(title="Notificaciones")
        self._dnd_row = Adw.SwitchRow(
            title="No molestar",
            subtitle="Silencia temporalmente las notificaciones emergentes de mako.",
        )
        self._dnd_row.set_active(self._cfg.do_not_disturb)
        self._dnd_row.connect("notify::active", self._on_dnd_toggled)
        notif_group.add(self._dnd_row)
        root.append(notif_group)

        # Storage
        self._storage_group = Adw.PreferencesGroup(title="Almacenamiento")
        self._storage_rows: list[Gtk.Widget] = []
        root.append(self._storage_group)

        # Power & Battery
        power_group = Adw.PreferencesGroup(title="Energía y suspensión")
        self._battery_row = Adw.ActionRow(title="Batería", subtitle="Detectando…", use_markup=False)
        power_group.add(self._battery_row)

        profiles = Gtk.StringList.new(["Ahorro de energía", "Equilibrado", "Rendimiento"])
        self._profile_ids = ("power-saver", "balanced", "performance")
        self._profile_row = Adw.ComboRow(title="Perfil de energía", model=profiles)
        cur_idx = self._profile_ids.index(self._cfg.power_profile) if self._cfg.power_profile in self._profile_ids else 1
        self._profile_row.set_selected(cur_idx)
        self._profile_row.connect("notify::selected", self._on_profile_changed)
        power_group.add(self._profile_row)
        root.append(power_group)

        # Multitasking & workspaces
        self._ws_group = Adw.PreferencesGroup(
            title="Multitarea y escritorios virtuales",
            description="Espacios de trabajo activos en Hyprland.",
        )
        self._ws_rows: list[Gtk.Widget] = []
        root.append(self._ws_group)

        refresh_btn = Gtk.Button(label="Actualizar información", halign=Gtk.Align.START)
        refresh_btn.connect("clicked", lambda _b: self._refresh_async())
        root.append(refresh_btn)

        clamp.set_child(root)
        self.set_child(clamp)
        self._refresh_async()

    def _on_dnd_toggled(self, row: Adw.SwitchRow, _pspec: object) -> None:
        enabled = bool(row.get_active())
        cfg = config_store.load_config(persist_migration=False)
        new_cfg = config_store.OtelaxSettingsConfig(
            version=cfg.version,
            appearance=cfg.appearance,
            input=cfg.input,
            do_not_disturb=enabled,
            audit_logging=cfg.audit_logging,
            locale=cfg.locale,
            power_profile=cfg.power_profile,
        )
        config_store.save_config(new_cfg)
        threading.Thread(target=storage_power.set_do_not_disturb, args=(enabled,), daemon=True).start()

    def _on_profile_changed(self, row: Adw.ComboRow, _pspec: object) -> None:
        idx = int(row.get_selected())
        profile = self._profile_ids[idx] if 0 <= idx < len(self._profile_ids) else "balanced"
        cfg = config_store.load_config(persist_migration=False)
        new_cfg = config_store.OtelaxSettingsConfig(
            version=cfg.version,
            appearance=cfg.appearance,
            input=cfg.input,
            do_not_disturb=cfg.do_not_disturb,
            audit_logging=cfg.audit_logging,
            locale=cfg.locale,
            power_profile=profile,
        )
        config_store.save_config(new_cfg)
        threading.Thread(target=storage_power.set_power_profile, args=(profile,), daemon=True).start()

    def _refresh_async(self) -> None:
        def worker() -> None:
            info = system_info.collect_system_info()
            volumes = storage_power.get_storage_volumes()
            battery = storage_power.get_battery_status()
            workspaces = storage_power.get_workspaces()
            monitors = []
            mon_err = ""
            try:
                monitors = display_audio.get_monitors()
            except display_audio.DisplayAudioError as exc:
                mon_err = str(exc)
            audio = None
            aud_err = ""
            try:
                audio = display_audio.get_audio_status()
            except display_audio.DisplayAudioError as exc:
                aud_err = str(exc)
            GLib.idle_add(self._apply_data, info, volumes, battery, workspaces, monitors, mon_err, audio, aud_err)

        threading.Thread(target=worker, daemon=True).start()

    def _replace_rows(self, group: Adw.PreferencesGroup, holder: list[Gtk.Widget], new_rows: list[Gtk.Widget]) -> None:
        for w in holder:
            group.remove(w)
        holder.clear()
        for w in new_rows:
            group.add(w)
            holder.append(w)

    def _apply_data(
        self,
        info: system_info.SystemInfo,
        volumes: tuple[storage_power.StorageVolume, ...],
        battery: storage_power.BatteryStatus,
        workspaces: tuple[storage_power.WorkspaceInfo, ...],
        monitors: list[display_audio.MonitorInfo],
        mon_err: str,
        audio: Optional[display_audio.AudioStatus],
        aud_err: str,
    ) -> bool:
        self._os_row.set_subtitle(info.os_name)
        self._kernel_row.set_subtitle(info.kernel)
        self._hw_row.set_subtitle(f"{info.cpu_model} · {info.ram_total_gib:.1f} GiB RAM")

        mon_rows: list[Gtk.Widget] = []
        if mon_err or not monitors:
            mon_rows.append(
                Adw.ActionRow(
                    title="Monitores no disponibles",
                    subtitle=mon_err or "Sin sesión Hyprland activa.",
                    use_markup=False,
                )
            )
        else:
            for mon in monitors:
                sub = f"{mon.width}×{mon.height} @ {mon.refresh_rate:.1f} Hz · Escala {mon.scale}"
                mon_rows.append(Adw.ActionRow(title=mon.name, subtitle=sub, use_markup=False))
        self._replace_rows(self._monitors_group, self._monitor_rows, mon_rows)

        aud_rows: list[Gtk.Widget] = []
        if aud_err or audio is None or not audio.sinks:
            aud_rows.append(
                Adw.ActionRow(
                    title="Salidas de audio no disponibles",
                    subtitle=aud_err or "No se detectaron salidas en PipeWire.",
                    use_markup=False,
                )
            )
        else:
            for sink in audio.sinks:
                pct = int(round(sink.volume * 100))
                state = "Silenciado" if sink.muted else f"{pct}%"
                prefix = "Predeterminada · " if sink.is_default else ""
                row = Adw.ActionRow(title=sink.name, subtitle=f"{prefix}{state}", use_markup=False)
                mute_btn = Gtk.Button(label="Activar" if sink.muted else "Silenciar", valign=Gtk.Align.CENTER)
                mute_btn.connect(
                    "clicked",
                    lambda _b, nid=sink.node_id, m=not sink.muted: self._toggle_mute(nid, m),
                )
                row.add_suffix(mute_btn)
                aud_rows.append(row)
        self._replace_rows(self._audio_group, self._audio_rows, aud_rows)

        st_rows: list[Gtk.Widget] = []
        if not volumes:
            st_rows.append(Adw.ActionRow(title="Sin volúmenes detectados", use_markup=False))
        else:
            for vol in volumes:
                row = Adw.ActionRow(
                    title=vol.mountpoint,
                    subtitle=f"{vol.used_gib:.1f} / {vol.size_gib:.1f} GiB ({vol.use_percent}%) · {vol.fstype}",
                    use_markup=False,
                )
                bar = Gtk.LevelBar(min_value=0, max_value=100, value=vol.use_percent, valign=Gtk.Align.CENTER)
                bar.set_size_request(110, -1)
                row.add_suffix(bar)
                st_rows.append(row)
        self._replace_rows(self._storage_group, self._storage_rows, st_rows)

        if battery.present:
            self._battery_row.set_subtitle(f"{battery.percentage}% ({battery.state})")
        else:
            self._battery_row.set_subtitle("Equipo de escritorio o sin batería detectada")

        ws_rows: list[Gtk.Widget] = []
        if not workspaces:
            ws_rows.append(Adw.ActionRow(title="Sin espacios de trabajo activos", use_markup=False))
        else:
            for ws in workspaces:
                ws_rows.append(
                    Adw.ActionRow(
                        title=f"Escritorio {ws.name}",
                        subtitle=f"{ws.windows} ventana(s)",
                        use_markup=False,
                    )
                )
        self._replace_rows(self._ws_group, self._ws_rows, ws_rows)
        return False

    def _toggle_mute(self, node_id: int, muted: bool) -> None:
        def worker() -> None:
            try:
                display_audio.set_audio_mute(node_id, muted)
            except display_audio.DisplayAudioError:
                pass
            self._refresh_async()

        threading.Thread(target=worker, daemon=True).start()
