#!/usr/bin/env python3
"""Windows 11 style floating start menu for Otelax OS (GTK4 + gtk4-layer-shell)."""

from __future__ import annotations

import getpass
import subprocess
import sys
from pathlib import Path
from typing import List

LIB_DIR = Path(__file__).resolve().parent
if str(LIB_DIR) not in sys.path:
    sys.path.insert(0, str(LIB_DIR))

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")
from gi.repository import Gdk, Gtk, Gtk4LayerShell as LayerShell  # noqa: E402

from menu_model import (  # noqa: E402
    DesktopApp,
    build_power_command,
    clean_subprocess_env,
    compute_menu_geometry,
    discover_applications,
    get_recent_applications,
    search_applications,
)

MENU_CSS = b"""
window.otelax-menu-window {
    background: transparent;
}
box.otelax-menu-card {
    background: rgba(20, 23, 31, 0.94);
    border: 1px solid rgba(51, 204, 255, 0.35);
    border-radius: 16px;
    padding: 18px 20px 14px 20px;
}
.otelax-menu-heading {
    font-size: 12.5px;
    font-weight: 700;
    color: #9aa5b8;
    margin-top: 6px;
    margin-bottom: 4px;
}
button.otelax-app-tile {
    background: transparent;
    border: none;
    border-radius: 10px;
    padding: 8px 6px;
    min-width: 112px;
    min-height: 74px;
    color: #e6ecf5;
}
button.otelax-app-tile:hover {
    background: rgba(51, 204, 255, 0.16);
}
button.otelax-app-tile:active {
    background: rgba(51, 204, 255, 0.28);
}
.otelax-app-label {
    font-size: 11.5px;
    color: #e6ecf5;
}
box.otelax-menu-footer {
    border-top: 1px solid rgba(255, 255, 255, 0.08);
    padding-top: 10px;
    margin-top: 6px;
}
.otelax-user-label {
    font-size: 13px;
    font-weight: 600;
    color: #e6ecf5;
}
button.otelax-power-btn {
    background: rgba(255, 255, 255, 0.06);
    border: none;
    border-radius: 9px;
    padding: 7px 10px;
    min-width: 38px;
    min-height: 36px;
    color: #e6ecf5;
}
button.otelax-power-btn:hover {
    background: rgba(51, 204, 255, 0.22);
}
button.otelax-power-btn.danger:hover {
    background: rgba(224, 27, 36, 0.55);
}
"""


def _spawn(command: List[str]) -> None:
    try:
        subprocess.Popen(
            command,
            env=clean_subprocess_env(),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError as exc:
        print(f"otelax-menu: failed to execute {command[0]!r}: {exc}", file=sys.stderr)


def _detect_monitor_size() -> tuple[int, int]:
    display = Gdk.Display.get_default()
    if display is None:
        return 1280, 720
    monitors = display.get_monitors()
    if monitors.get_n_items() > 0:
        mon = monitors.get_item(0)
        if mon is not None:
            geom = mon.get_geometry()
            if geom.width > 0 and geom.height > 0:
                return int(geom.width), int(geom.height)
    return 1280, 720


class StartMenuWindow(Gtk.ApplicationWindow):
    def __init__(self, app: Gtk.Application) -> None:
        super().__init__(application=app, title="Otelax Menu")
        self.add_css_class("otelax-menu-window")
        self.set_decorated(False)
        self.set_resizable(False)
        mon_w, mon_h = _detect_monitor_size()
        menu_w, menu_h = compute_menu_geometry(mon_w, mon_h)
        self.set_default_size(menu_w, menu_h)

        LayerShell.init_for_window(self)
        LayerShell.set_namespace(self, "otelax-menu")
        LayerShell.set_layer(self, LayerShell.Layer.OVERLAY)
        LayerShell.set_anchor(self, LayerShell.Edge.BOTTOM, True)
        LayerShell.set_margin(self, LayerShell.Edge.BOTTOM, 76)
        LayerShell.set_keyboard_mode(self, LayerShell.KeyboardMode.EXCLUSIVE)

        key_ctrl = Gtk.EventControllerKey()
        key_ctrl.connect("key-pressed", self._on_key_pressed)
        self.add_controller(key_ctrl)

        self._all_apps: List[DesktopApp] = discover_applications()
        self._recent_apps: List[DesktopApp] = get_recent_applications(self._all_apps, limit=6)

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        card.add_css_class("otelax-menu-card")
        card.set_size_request(menu_w - 20, menu_h - 12)

        # 1. Fixed search bar at top
        self._search_entry = Gtk.SearchEntry(placeholder_text="Buscar aplicaciones…")
        self._search_entry.connect("search-changed", self._on_search_changed)
        card.append(self._search_entry)

        # 2. Scrollable body containing Recent / Installed and All Applications
        scroll = Gtk.ScrolledWindow(vexpand=True)
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_propagate_natural_height(False)
        scroll.set_propagate_natural_width(False)

        body_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)

        self._recent_heading = Gtk.Label(label="Recientes / Instaladas", xalign=0, use_markup=False)
        self._recent_heading.add_css_class("otelax-menu-heading")
        body_box.append(self._recent_heading)

        self._recent_grid = Gtk.Grid(column_spacing=8, row_spacing=6, column_homogeneous=True)
        for idx, desktop_app in enumerate(self._recent_apps):
            tile = self._make_app_tile(desktop_app, icon_size=32, max_chars=16)
            self._recent_grid.attach(tile, idx % 3, idx // 3, 1, 1)
        body_box.append(self._recent_grid)

        all_heading = Gtk.Label(label="Todas las aplicaciones", xalign=0, use_markup=False)
        all_heading.add_css_class("otelax-menu-heading")
        body_box.append(all_heading)

        self._flow = Gtk.FlowBox()
        self._flow.set_selection_mode(Gtk.SelectionMode.NONE)
        self._flow.set_min_children_per_line(3)
        self._flow.set_max_children_per_line(4)
        self._flow.set_homogeneous(True)
        self._flow.set_row_spacing(6)
        self._flow.set_column_spacing(6)
        body_box.append(self._flow)

        scroll.set_child(body_box)
        card.append(scroll)

        # 4. Windows 11 style footer (user + power actions)
        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        footer.add_css_class("otelax-menu-footer")

        user_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8, hexpand=True)
        user_box.set_valign(Gtk.Align.CENTER)
        user_icon = Gtk.Image.new_from_icon_name("avatar-default-symbolic")
        user_icon.set_pixel_size(24)
        user_label = Gtk.Label(label=getpass.getuser(), xalign=0, use_markup=False)
        user_label.add_css_class("otelax-user-label")
        user_box.append(user_icon)
        user_box.append(user_label)
        footer.append(user_box)

        for action, icon_name, tooltip, extra_cls in (
            ("suspend", "system-suspend-symbolic", "Suspender", ""),
            ("reboot", "system-reboot-symbolic", "Reiniciar", ""),
            ("poweroff", "system-shutdown-symbolic", "Apagar", "danger"),
        ):
            btn = Gtk.Button()
            btn.add_css_class("otelax-power-btn")
            if extra_cls:
                btn.add_css_class(extra_cls)
            btn.set_tooltip_text(tooltip)
            img = Gtk.Image.new_from_icon_name(icon_name)
            img.set_pixel_size(18)
            btn.set_child(img)
            btn.connect("clicked", self._on_power_clicked, action)
            footer.append(btn)

        card.append(footer)
        self.set_child(card)
        self._render_all_apps("")

    def _make_app_tile(self, desktop_app: DesktopApp, icon_size: int = 36, max_chars: int = 14) -> Gtk.Button:
        btn = Gtk.Button()
        btn.add_css_class("otelax-app-tile")
        btn.set_tooltip_text(desktop_app.comment or desktop_app.name)

        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        vbox.set_halign(Gtk.Align.CENTER)
        vbox.set_valign(Gtk.Align.CENTER)

        img = Gtk.Image.new_from_icon_name(desktop_app.icon)
        img.set_pixel_size(icon_size)

        lbl = Gtk.Label(label=desktop_app.name, use_markup=False, justify=Gtk.Justification.CENTER)
        lbl.add_css_class("otelax-app-label")
        lbl.set_max_width_chars(max_chars)
        lbl.set_ellipsize(3)  # Pango.EllipsizeMode.END

        vbox.append(img)
        vbox.append(lbl)
        btn.set_child(vbox)
        btn.connect("clicked", self._on_app_clicked, desktop_app)
        return btn

    def _render_all_apps(self, query: str) -> None:
        child = self._flow.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            self._flow.remove(child)
            child = nxt

        has_query = bool(query.strip())
        self._recent_heading.set_visible(not has_query and bool(self._recent_apps))
        self._recent_grid.set_visible(not has_query and bool(self._recent_apps))

        for desktop_app in search_applications(self._all_apps, query):
            self._flow.append(self._make_app_tile(desktop_app))

    def _on_search_changed(self, entry: Gtk.SearchEntry) -> None:
        self._render_all_apps(entry.get_text())

    def _on_app_clicked(self, _btn: Gtk.Button, desktop_app: DesktopApp) -> None:
        _spawn(list(desktop_app.exec_cmd))
        app = self.get_application()
        self.close()
        if app is not None:
            app.quit()

    def _on_power_clicked(self, _btn: Gtk.Button, action: str) -> None:
        _spawn(build_power_command(action))
        app = self.get_application()
        self.close()
        if app is not None:
            app.quit()

    def _on_key_pressed(
        self,
        _ctrl: Gtk.EventControllerKey,
        keyval: int,
        _keycode: int,
        _state: Gdk.ModifierType,
    ) -> bool:
        if keyval == Gdk.KEY_Escape:
            app = self.get_application()
            self.close()
            if app is not None:
                app.quit()
            return True
        return False

    def focus_search(self) -> None:
        self._search_entry.grab_focus()


class StartMenuApp(Gtk.Application):
    def __init__(self) -> None:
        super().__init__(application_id="online.grupooh.Otelax.StartMenu")
        self._window: StartMenuWindow | None = None

    def do_startup(self) -> None:
        Gtk.Application.do_startup(self)
        settings = Gtk.Settings.get_default()
        if settings is not None:
            settings.set_property("gtk-application-prefer-dark-theme", True)
        provider = Gtk.CssProvider()
        provider.load_from_data(MENU_CSS)
        display = Gdk.Display.get_default()
        if display is not None:
            Gtk.StyleContext.add_provider_for_display(
                display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )

    def do_activate(self) -> None:
        # Toggle behavior: re-running otelax-menu closes the open start menu
        if self._window is not None:
            self._window.close()
            self._window = None
            self.quit()
            return
        self._window = StartMenuWindow(self)
        self._window.present()
        self._window.focus_search()


def main() -> int:
    app = StartMenuApp()
    return app.run(None)


if __name__ == "__main__":
    raise SystemExit(main())
