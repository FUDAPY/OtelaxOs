"""Otelax Panel - GTK4 + libadwaita GPU detection view."""

from __future__ import annotations

import threading
from typing import List, Optional

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

import gpu_parse  # noqa: E402


class GpuPage(Adw.PreferencesPage):
    """GPU detection and offload strategy page using /usr/bin/gpu-run."""

    def __init__(self) -> None:
        super().__init__(title="GPU", icon_name="video-display-symbolic")

        self._group = Adw.PreferencesGroup(
            title="Detección de GPU",
            description="Estado reportado por /usr/bin/gpu-run sin privilegios de administrador.",
        )
        refresh_btn = Gtk.Button(label="Actualizar")
        refresh_btn.connect("clicked", lambda _b: self.refresh())
        self._group.set_header_suffix(refresh_btn)

        self._rows: List[Gtk.Widget] = []
        self.add(self._group)
        self.refresh()

    def _clear_rows(self) -> None:
        for row in self._rows:
            self._group.remove(row)
        self._rows.clear()

    def refresh(self) -> None:
        def worker() -> None:
            info: Optional[gpu_parse.GpuInfo] = None
            error = ""
            try:
                info = gpu_parse.detect_gpu()
            except gpu_parse.GpuDetectError as exc:
                error = str(exc)
            GLib.idle_add(self._render, info, error)

        threading.Thread(target=worker, daemon=True).start()

    def _render(self, info: Optional[gpu_parse.GpuInfo], error: str) -> bool:
        self._clear_rows()
        if error or info is None:
            row = Adw.ActionRow(
                title="Error al detectar GPU",
                subtitle=error or "No se obtuvo respuesta de gpu-run.",
                use_markup=False,
            )
            self._group.add(row)
            self._rows.append(row)
            return False

        rows = [
            Adw.ActionRow(title="Configuración detectada", subtitle=info.summary, use_markup=False),
            Adw.ActionRow(title="Modo", subtitle=info.mode, use_markup=False),
            Adw.ActionRow(title="Estrategia activa", subtitle=info.strategy, use_markup=False),
            Adw.ActionRow(title="Variables / Wrapper de descarga", subtitle=info.offload, use_markup=False),
        ]
        for row in rows:
            self._group.add(row)
            self._rows.append(row)
        return False
