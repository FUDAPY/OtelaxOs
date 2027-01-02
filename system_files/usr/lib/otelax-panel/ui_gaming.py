"""Otelax Settings - Gaming & GPU page (GTK4 + libadwaita)."""

from __future__ import annotations

import threading

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

import gaming_backend  # noqa: E402


class GamingPage(Gtk.ScrolledWindow):
    """Steam, ProtonUp-Qt, GameMode, MangoHud, GPU detection, and gamepads."""

    def __init__(self) -> None:
        super().__init__(vexpand=True)
        clamp = Adw.Clamp(maximum_size=900, margin_top=20, margin_bottom=20, margin_start=20, margin_end=20)
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)

        gpu_group = Adw.PreferencesGroup(title="GPU y rendimiento")
        self._gpu_row = Adw.ActionRow(title="Estrategia GPU activa", subtitle="Detectando…", use_markup=False)
        self._launch_row = Adw.ActionRow(
            title="Opciones recomendadas en Steam",
            subtitle="gpu-run gamemoderun mangohud %command%",
            use_markup=False,
        )
        gpu_group.add(self._gpu_row)
        gpu_group.add(self._launch_row)
        root.append(gpu_group)

        stack_group = Adw.PreferencesGroup(title="Componentes gaming")
        self._steam_row = Adw.ActionRow(title="Steam", subtitle="Consultando…", use_markup=False)
        self._gm_row = Adw.ActionRow(title="GameMode (gamemoderun)", subtitle="Consultando…", use_markup=False)
        self._mh_row = Adw.ActionRow(title="MangoHud (overlay FPS)", subtitle="Consultando…", use_markup=False)
        self._pad_row = Adw.ActionRow(title="Mandos conectados", subtitle="Consultando…", use_markup=False)
        for r in (self._steam_row, self._gm_row, self._mh_row, self._pad_row):
            stack_group.add(r)
        root.append(stack_group)

        refresh_btn = Gtk.Button(label="Actualizar estado", halign=Gtk.Align.START)
        refresh_btn.connect("clicked", lambda _b: self._refresh_async())
        root.append(refresh_btn)

        clamp.set_child(root)
        self.set_child(clamp)
        self._refresh_async()

    def _refresh_async(self) -> None:
        def worker() -> None:
            st = gaming_backend.collect_gaming_status()
            GLib.idle_add(self._apply, st)

        threading.Thread(target=worker, daemon=True).start()

    def _apply(self, st: gaming_backend.GamingStatus) -> bool:
        self._gpu_row.set_subtitle(f"{st.gpu_summary} ({st.gpu_strategy})")
        self._steam_row.set_subtitle("Instalado" if st.steam_installed else "No detectado")
        self._gm_row.set_subtitle("Instalado" if st.gamemode_installed else "No detectado")
        self._mh_row.set_subtitle("Instalado" if st.mangohud_installed else "No detectado")
        self._pad_row.set_subtitle(", ".join(st.gamepads) if st.gamepads else "Ningún mando detectado")
        return False
