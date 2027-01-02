#!/usr/bin/env python3
"""Floating bottom dock for Otelax OS using GTK4 and gtk4-layer-shell."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

LIB_DIR = Path(__file__).resolve().parent
if str(LIB_DIR) not in sys.path:
    sys.path.insert(0, str(LIB_DIR))

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")
from gi.repository import Gdk, Gtk, Gtk4LayerShell as LayerShell  # noqa: E402

from dock_model import DockItem, load_pinned_items  # noqa: E402
from menu_model import clean_subprocess_env  # noqa: E402

DOCK_CSS = b"""
window.otelax-dock-window {
    background: transparent;
}
box.otelax-dock-container {
    background: rgba(20, 23, 31, 0.88);
    border: 1px solid rgba(255, 255, 255, 0.10);
    border-radius: 16px;
    padding: 6px 10px;
}
button.otelax-dock-button {
    background: transparent;
    border: none;
    border-radius: 11px;
    padding: 6px;
    min-width: 44px;
    min-height: 44px;
    transition: background-color 140ms ease;
}
button.otelax-dock-button:hover {
    background: rgba(51, 204, 255, 0.18);
}
button.otelax-dock-button:active {
    background: rgba(51, 204, 255, 0.30);
}
"""


def _launch(command: tuple[str, ...]) -> None:
    try:
        subprocess.Popen(
            list(command),
            env=clean_subprocess_env(),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError as exc:
        print(f"otelax-dock: failed to launch {command[0]!r}: {exc}", file=sys.stderr)


def _on_activate(app: Gtk.Application) -> None:
    gtk_settings = Gtk.Settings.get_default()
    if gtk_settings is not None:
        gtk_settings.set_property("gtk-application-prefer-dark-theme", True)

    provider = Gtk.CssProvider()
    provider.load_from_data(DOCK_CSS)
    display = Gdk.Display.get_default()
    if display is not None:
        Gtk.StyleContext.add_provider_for_display(
            display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

    win = Gtk.ApplicationWindow(application=app, title="Otelax Dock")
    win.add_css_class("otelax-dock-window")
    win.set_decorated(False)
    win.set_resizable(False)

    LayerShell.init_for_window(win)
    LayerShell.set_namespace(win, "otelax-dock")
    LayerShell.set_layer(win, LayerShell.Layer.TOP)
    LayerShell.set_anchor(win, LayerShell.Edge.BOTTOM, True)
    LayerShell.set_margin(win, LayerShell.Edge.BOTTOM, 10)
    LayerShell.auto_exclusive_zone_enable(win)
    LayerShell.set_keyboard_mode(win, LayerShell.KeyboardMode.NONE)

    container = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    container.add_css_class("otelax-dock-container")

    items: tuple[DockItem, ...] = load_pinned_items()
    for item in items:
        btn = Gtk.Button()
        btn.add_css_class("otelax-dock-button")
        btn.set_tooltip_text(item.label)
        img = Gtk.Image.new_from_icon_name(item.icon)
        img.set_pixel_size(32)
        btn.set_child(img)
        btn.connect("clicked", lambda _b, cmd=item.command: _launch(cmd))
        container.append(btn)

    win.set_child(container)
    win.present()


def main() -> int:
    app = Gtk.Application(application_id="org.otelax.Dock")
    app.connect("activate", _on_activate)
    return app.run(None)


if __name__ == "__main__":
    raise SystemExit(main())
