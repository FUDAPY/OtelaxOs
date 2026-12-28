#!/usr/bin/env python3
"""Large Spanish desktop clock overlay using GTK4 and gtk4-layer-shell."""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

LIB_DIR = Path(__file__).resolve().parent
if str(LIB_DIR) not in sys.path:
    sys.path.insert(0, str(LIB_DIR))

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")
from gi.repository import Gdk, GLib, Gtk, Gtk4LayerShell as LayerShell  # noqa: E402

from clock_format import format_spanish_clock  # noqa: E402

CLOCK_CSS = b"""
window.otelax-clock-window {
    background: transparent;
}
.otelax-clock-weekday {
    font-family: "JetBrains Mono", sans-serif;
    font-size: 38px;
    font-weight: 700;
    letter-spacing: 10px;
    color: rgba(230, 236, 245, 0.94);
    text-shadow: 0 2px 14px rgba(0, 0, 0, 0.55);
}
.otelax-clock-date {
    font-family: "JetBrains Mono", sans-serif;
    font-size: 14px;
    font-weight: 500;
    letter-spacing: 4px;
    color: rgba(210, 220, 235, 0.88);
    text-shadow: 0 1px 8px rgba(0, 0, 0, 0.55);
}
.otelax-clock-time {
    font-family: "JetBrains Mono", sans-serif;
    font-size: 15px;
    font-weight: 600;
    letter-spacing: 3px;
    color: rgba(230, 236, 245, 0.90);
    text-shadow: 0 1px 8px rgba(0, 0, 0, 0.55);
}
"""


def _on_activate(app: Gtk.Application) -> None:
    provider = Gtk.CssProvider()
    provider.load_from_data(CLOCK_CSS)
    display = Gdk.Display.get_default()
    if display is not None:
        Gtk.StyleContext.add_provider_for_display(
            display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

    win = Gtk.ApplicationWindow(application=app, title="Otelax Clock")
    win.add_css_class("otelax-clock-window")
    win.set_decorated(False)
    win.set_resizable(False)
    win.set_can_target(False)

    LayerShell.init_for_window(win)
    LayerShell.set_namespace(win, "otelax-clock")
    LayerShell.set_layer(win, LayerShell.Layer.BOTTOM)
    LayerShell.set_anchor(win, LayerShell.Edge.TOP, True)
    LayerShell.set_margin(win, LayerShell.Edge.TOP, 56)
    LayerShell.set_keyboard_mode(win, LayerShell.KeyboardMode.NONE)

    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    box.set_halign(Gtk.Align.CENTER)
    box.set_can_target(False)

    weekday_lbl = Gtk.Label(use_markup=False)
    weekday_lbl.add_css_class("otelax-clock-weekday")
    date_lbl = Gtk.Label(use_markup=False)
    date_lbl.add_css_class("otelax-clock-date")
    time_lbl = Gtk.Label(use_markup=False)
    time_lbl.add_css_class("otelax-clock-time")

    box.append(weekday_lbl)
    box.append(date_lbl)
    box.append(time_lbl)
    win.set_child(box)

    def refresh() -> bool:
        parts = format_spanish_clock(datetime.now())
        weekday_lbl.set_text(parts["weekday"])
        date_lbl.set_text(parts["date"])
        time_lbl.set_text(parts["time"])
        return GLib.SOURCE_CONTINUE

    refresh()
    GLib.timeout_add_seconds(1, refresh)
    win.present()


def main() -> int:
    app = Gtk.Application(application_id="org.otelax.DesktopClock")
    app.connect("activate", _on_activate)
    return app.run(None)


if __name__ == "__main__":
    raise SystemExit(main())
