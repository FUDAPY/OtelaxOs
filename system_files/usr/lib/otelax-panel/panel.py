"""Otelax Settings - Unified GTK4 + libadwaita Control Center for Otelax OS."""

from __future__ import annotations

import getpass
from pathlib import Path
from typing import Callable, Optional

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gtk  # noqa: E402

import config_store  # noqa: E402
import search_index  # noqa: E402
import sections  # noqa: E402
import system_info  # noqa: E402
import ui_about  # noqa: E402
import ui_appearance  # noqa: E402
import ui_datetime  # noqa: E402
import ui_display_audio  # noqa: E402
import ui_gpu  # noqa: E402
import ui_input  # noqa: E402
import ui_network  # noqa: E402
import ui_updates  # noqa: E402

OTELAX_LOGO_PATH = Path("/usr/share/pixmaps/otelax-logo.png")

SETTINGS_CSS = b"""
.otelax-settings-sidebar {
    background: alpha(@window_bg_color, 0.96);
}
.otelax-brand-title {
    font-weight: 800;
    font-size: 15px;
    letter-spacing: 0.04em;
}
.otelax-brand-subtitle {
    font-size: 10px;
    letter-spacing: 0.08em;
    opacity: 0.68;
}
.otelax-user-footer {
    border-top: 1px solid alpha(currentColor, 0.08);
    padding: 10px 12px;
}
.otelax-user-avatar {
    background: #3399ff;
    color: #ffffff;
    border-radius: 999px;
    min-width: 34px;
    min-height: 34px;
    font-weight: 700;
}
.otelax-hero-card {
    background: alpha(currentColor, 0.045);
    border: 1px solid alpha(currentColor, 0.09);
    border-radius: 16px;
    padding: 18px 20px;
}
.otelax-quick-tile {
    background: alpha(currentColor, 0.04);
    border: 1px solid alpha(currentColor, 0.08);
    border-radius: 14px;
    padding: 14px 16px;
}
.otelax-quick-tile:hover {
    background: rgba(51, 153, 255, 0.12);
    border-color: rgba(51, 204, 255, 0.35);
}
.otelax-tile-icon-box {
    background: rgba(51, 153, 255, 0.16);
    border-radius: 10px;
    min-width: 40px;
    min-height: 40px;
}
.otelax-status-good {
    color: #34c78a;
    font-weight: 600;
}
.otelax-search-results {
    background: alpha(currentColor, 0.04);
    border: 1px solid alpha(currentColor, 0.08);
    border-radius: 12px;
}
"""


def _build_placeholder_page(title: str, subtitle: str) -> Gtk.Widget:
    page = Adw.StatusPage(
        title=title,
        description=subtitle,
        icon_name="applications-system-symbolic",
    )
    return page


def _optional_page(factory: Callable[[], Gtk.Widget], fallback_title: str, fallback_desc: str) -> Gtk.Widget:
    try:
        return factory()
    except Exception:
        return _build_placeholder_page(fallback_title, fallback_desc)


def _apply_color_scheme(theme_mode: str) -> None:
    manager = Adw.StyleManager.get_default()
    if theme_mode == "light":
        manager.set_color_scheme(Adw.ColorScheme.PREFER_LIGHT)
    elif theme_mode == "auto":
        manager.set_color_scheme(Adw.ColorScheme.DEFAULT)
    else:
        manager.set_color_scheme(Adw.ColorScheme.PREFER_DARK)


class OtelaxPanelWindow(Adw.ApplicationWindow):
    """Main split-view window hosting the 13 Otelax Settings categories and global search."""

    def __init__(self, app: Adw.Application, initial_section: str = "home") -> None:
        super().__init__(
            application=app,
            title="Otelax Settings",
            default_width=1120,
            default_height=700,
        )

        self._rows_by_id: dict[str, Gtk.ListBoxRow] = {}
        self._stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        self._register_pages()

        # Sidebar
        sidebar_toolbar = Adw.ToolbarView()
        sidebar_toolbar.add_css_class("otelax-settings-sidebar")
        cfg = config_store.load_config(persist_migration=False)
        if cfg.appearance.window_buttons_side == "left":
            sidebar_header = Adw.HeaderBar(
                decoration_layout="minimize,maximize,close:",
                show_start_title_buttons=True,
                show_end_title_buttons=False,
            )
            btn_layout = "minimize,maximize,close:"
        else:
            sidebar_header = Adw.HeaderBar(
                decoration_layout=":minimize,maximize,close",
                show_start_title_buttons=False,
                show_end_title_buttons=False,
            )
            btn_layout = ":minimize,maximize,close"
        sidebar_toolbar.add_top_bar(sidebar_header)

        sidebar_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)

        # Brand header with official Otelax OS logo
        brand_box = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=10,
            margin_top=2,
            margin_bottom=6,
            margin_start=14,
            margin_end=14,
        )
        if OTELAX_LOGO_PATH.is_file():
            logo = Gtk.Image.new_from_file(str(OTELAX_LOGO_PATH))
            logo.set_pixel_size(34)
        else:
            logo = Gtk.Image.new_from_icon_name("preferences-system")
            logo.set_pixel_size(32)
        brand_text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
        brand_title = Gtk.Label(label="OTELAX", xalign=0, use_markup=False)
        brand_title.add_css_class("otelax-brand-title")
        brand_sub = Gtk.Label(label="OS • CONFIGURACIÓN", xalign=0, use_markup=False)
        brand_sub.add_css_class("otelax-brand-subtitle")
        brand_text.append(brand_title)
        brand_text.append(brand_sub)
        brand_box.append(logo)
        brand_box.append(brand_text)
        sidebar_box.append(brand_box)

        # Global search
        self._search_entry = Gtk.SearchEntry(
            placeholder_text="Buscar configuración…",
            margin_top=2,
            margin_bottom=4,
            margin_start=12,
            margin_end=12,
        )
        self._search_entry.connect("search-changed", self._on_search_changed)
        sidebar_box.append(self._search_entry)

        self._search_results_list = Gtk.ListBox(visible=False)
        self._search_results_list.add_css_class("otelax-search-results")
        self._search_results_list.set_selection_mode(Gtk.SelectionMode.NONE)
        self._search_results_list.set_margin_start(12)
        self._search_results_list.set_margin_end(12)
        self._search_results_list.connect("row-activated", self._on_search_result_activated)
        sidebar_box.append(self._search_results_list)

        # Navigation sidebar (13 categories)
        self._listbox = Gtk.ListBox()
        self._listbox.add_css_class("navigation-sidebar")
        self._listbox.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self._listbox.set_header_func(self._update_row_header)
        self._listbox.connect("row-selected", self._on_row_selected)

        for sec in sections.SETTINGS_CATEGORIES:
            row = Gtk.ListBoxRow()
            row.section_id = sec.section_id  # type: ignore[attr-defined]
            row.section_title = sec.title  # type: ignore[attr-defined]
            row.section_category = sec.category  # type: ignore[attr-defined]

            box = Gtk.Box(
                orientation=Gtk.Orientation.HORIZONTAL,
                spacing=10,
                margin_top=7,
                margin_bottom=7,
                margin_start=10,
                margin_end=10,
            )
            icon = Gtk.Image.new_from_icon_name(sec.icon_name)
            label = Gtk.Label(label=sec.title, xalign=0, hexpand=True, use_markup=False)
            box.append(icon)
            box.append(label)
            row.set_child(box)

            self._rows_by_id[sec.section_id] = row
            self._listbox.append(row)

        sidebar_scroll = Gtk.ScrolledWindow(vexpand=True)
        sidebar_scroll.set_child(self._listbox)
        sidebar_box.append(sidebar_scroll)

        # User profile card pinned at sidebar footer
        username = getpass.getuser()
        role_label = "Administrador" if system_info._detect_user_has_sudo(username) else "Usuario estándar"
        user_btn = Gtk.Button()
        user_btn.add_css_class("flat")
        user_btn.add_css_class("otelax-user-footer")
        user_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        avatar = Gtk.Label(label=(username[:1] or "U").upper(), use_markup=False)
        avatar.add_css_class("otelax-user-avatar")
        avatar.set_halign(Gtk.Align.CENTER)
        avatar.set_valign(Gtk.Align.CENTER)
        user_meta = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
        u_name = Gtk.Label(label=username, xalign=0, use_markup=False)
        u_role = Gtk.Label(label=role_label, xalign=0, use_markup=False)
        u_role.add_css_class("dim-label")
        u_role.add_css_class("caption")
        user_meta.append(u_name)
        user_meta.append(u_role)
        user_row.append(avatar)
        user_row.append(user_meta)
        user_btn.set_child(user_row)
        user_btn.connect("clicked", lambda _b: self.select_section("accounts"))
        sidebar_box.append(user_btn)

        sidebar_toolbar.set_content(sidebar_box)

        # Content area
        self._content_title = Adw.WindowTitle(title="Inicio")
        content_header = Adw.HeaderBar(
            decoration_layout=btn_layout,
            show_start_title_buttons=False,
            show_end_title_buttons=(cfg.appearance.window_buttons_side == "right"),
        )
        content_header.set_title_widget(self._content_title)

        content_toolbar = Adw.ToolbarView()
        content_toolbar.add_top_bar(content_header)
        content_toolbar.set_content(self._stack)

        split = Adw.NavigationSplitView(
            sidebar=Adw.NavigationPage.new(sidebar_toolbar, "Otelax Settings"),
            content=Adw.NavigationPage.new(content_toolbar, "Inicio"),
            min_sidebar_width=245,
            max_sidebar_width=300,
        )
        self.set_content(split)

        target = sections.LEGACY_SECTION_MAP.get(initial_section, initial_section)
        self.select_section(target if target in self._rows_by_id else "home")

    def _register_pages(self) -> None:
        self._stack.add_named(
            _optional_page(
                lambda: __import__("ui_home").HomePage(navigate_cb=self.select_section),
                "Inicio",
                "Resumen del sistema y accesos rápidos (se activa en Fase 2).",
            ),
            "home",
        )
        self._stack.add_named(
            _optional_page(
                lambda: __import__("ui_system").SystemPage(navigate_cb=self.select_section),
                "Sistema",
                "Pantallas, sonido, almacenamiento y energía.",
            ),
            "system",
        )
        self._stack.add_named(
            _optional_page(
                lambda: __import__("ui_devices").DevicesPage(),
                "Bluetooth y dispositivos",
                "Bluetooth, entrada, impresoras y periféricos.",
            ),
            "devices",
        )
        self._stack.add_named(ui_network.NetworkPage(), "network")
        self._stack.add_named(
            ui_appearance.AppearancePage(navigate_cb=self.select_section),
            "personalization",
        )
        self._stack.add_named(
            _optional_page(
                lambda: __import__("ui_apps").AppsPage(),
                "Aplicaciones",
                "Aplicaciones instaladas, predeterminadas y JAJOGUA.",
            ),
            "apps",
        )
        self._stack.add_named(
            _optional_page(
                lambda: __import__("ui_accounts").AccountsPage(),
                "Cuentas",
                "Usuario actual, grupos, contraseñas e inicio de sesión.",
            ),
            "accounts",
        )
        self._stack.add_named(ui_datetime.DateTimePage(), "datetime")
        self._stack.add_named(
            _optional_page(
                lambda: __import__("ui_gaming").GamingPage(),
                "Gaming",
                "GPU, Steam, Proton, GameMode y MangoHud.",
            ),
            "gaming",
        )
        self._stack.add_named(
            _optional_page(
                lambda: __import__("ui_accessibility").AccessibilityPage(),
                "Accesibilidad",
                "Tamaño de texto, alto contraste y asistencia.",
            ),
            "accessibility",
        )
        self._stack.add_named(
            _optional_page(
                lambda: __import__("ui_security").SecurityPage(),
                "Privacidad y seguridad",
                "Firewall, permisos, SSH y auditoría.",
            ),
            "security",
        )
        self._stack.add_named(ui_updates.UpdatesPage(), "updates")
        self._stack.add_named(
            _optional_page(
                lambda: __import__("ui_advanced").AdvancedPage(),
                "Herramientas avanzadas",
                "Servicios, procesos, hardware y registros.",
            ),
            "advanced",
        )

    def _update_row_header(self, row: Gtk.ListBoxRow, before: Optional[Gtk.ListBoxRow]) -> None:
        cat = getattr(row, "section_category", "")
        prev_cat = getattr(before, "section_category", "") if before is not None else ""
        if cat and cat != prev_cat and cat != "Principal":
            hdr = Gtk.Label(
                label=cat,
                xalign=0,
                margin_top=10 if before is not None else 4,
                margin_bottom=3,
                margin_start=12,
                margin_end=8,
                use_markup=False,
            )
            hdr.add_css_class("caption-heading")
            hdr.add_css_class("dim-label")
            row.set_header(hdr)
        else:
            row.set_header(None)

    def _on_search_changed(self, entry: Gtk.SearchEntry) -> None:
        child = self._search_results_list.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            self._search_results_list.remove(child)
            child = nxt

        query = entry.get_text().strip()
        if not query:
            self._search_results_list.set_visible(False)
            return

        results = search_index.search_settings(query)[:6]
        if not results:
            row = Gtk.ListBoxRow(activatable=False, selectable=False)
            lbl = Gtk.Label(
                label="Sin coincidencias",
                xalign=0,
                margin_top=6,
                margin_bottom=6,
                margin_start=10,
                margin_end=10,
                use_markup=False,
            )
            lbl.add_css_class("dim-label")
            row.set_child(lbl)
            self._search_results_list.append(row)
        else:
            for item in results:
                row = Gtk.ListBoxRow(activatable=True)
                row.target_section = item.section_id  # type: ignore[attr-defined]
                box = Gtk.Box(
                    orientation=Gtk.Orientation.VERTICAL,
                    spacing=1,
                    margin_top=6,
                    margin_bottom=6,
                    margin_start=10,
                    margin_end=10,
                )
                title = Gtk.Label(label=item.title, xalign=0, use_markup=False)
                sub = Gtk.Label(label=item.subtitle, xalign=0, use_markup=False)
                sub.add_css_class("dim-label")
                sub.add_css_class("caption")
                sub.set_ellipsize(3)
                box.append(title)
                box.append(sub)
                row.set_child(box)
                self._search_results_list.append(row)
        self._search_results_list.set_visible(True)

    def _on_search_result_activated(self, _lb: Gtk.ListBox, row: Gtk.ListBoxRow) -> None:
        target = getattr(row, "target_section", None)
        if target:
            self.select_section(target)
            self._search_entry.set_text("")
            self._search_results_list.set_visible(False)

    def select_section(self, section_id: str) -> None:
        resolved = sections.LEGACY_SECTION_MAP.get(section_id, section_id)
        row = self._rows_by_id.get(resolved)
        if row is not None and row.get_sensitive():
            self._listbox.select_row(row)

    def _on_row_selected(self, _listbox: Gtk.ListBox, row: Optional[Gtk.ListBoxRow]) -> None:
        if row is None or not row.get_sensitive():
            return
        section_id = getattr(row, "section_id", None)
        section_title = getattr(row, "section_title", "Otelax Settings")
        if section_id and self._stack.get_child_by_name(section_id) is not None:
            self._stack.set_visible_child_name(section_id)
            self._content_title.set_title(section_title)


class OtelaxPanelApp(Adw.Application):
    def __init__(self) -> None:
        super().__init__(application_id="online.grupooh.Otelax.Panel")

    def do_startup(self) -> None:
        Adw.Application.do_startup(self)
        cfg = config_store.load_config(persist_migration=True)
        _apply_color_scheme(cfg.appearance.theme_mode)
        provider = Gtk.CssProvider()
        provider.load_from_data(SETTINGS_CSS)
        display = Gdk.Display.get_default()
        if display is not None:
            Gtk.StyleContext.add_provider_for_display(
                display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )

    def do_activate(self) -> None:
        win = self.props.active_window
        if win is None:
            win = OtelaxPanelWindow(self)
        win.present()


def main() -> int:
    app = OtelaxPanelApp()
    return app.run(None)
