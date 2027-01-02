"""Otelax Panel - Unified GTK4 + libadwaita Control Panel for Otelax OS."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk  # noqa: E402

import appearance  # noqa: E402
import sections  # noqa: E402
import ui_about  # noqa: E402
import ui_appearance  # noqa: E402
import ui_datetime  # noqa: E402
import ui_display_audio  # noqa: E402
import ui_gpu  # noqa: E402
import ui_input  # noqa: E402
import ui_network  # noqa: E402
import ui_updates  # noqa: E402


class OtelaxPanelWindow(Adw.ApplicationWindow):
    """Main split-view window grouping Quick Settings, Network, Display/Audio, GPU, and Updates."""

    def __init__(self, app: Adw.Application) -> None:
        super().__init__(
            application=app,
            title="Otelax Panel",
            default_width=1020,
            default_height=660,
        )

        self._rows_by_id: dict[str, Gtk.ListBoxRow] = {}
        self._stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        self._stack.add_named(ui_appearance.AppearancePage(navigate_cb=self.select_section), "appearance")
        self._stack.add_named(ui_input.InputPage(), "input")
        self._stack.add_named(ui_network.NetworkPage(), "network")
        self._stack.add_named(ui_display_audio.DisplayAudioPage(), "display_audio")
        self._stack.add_named(ui_gpu.GpuPage(), "gpu")
        self._stack.add_named(ui_datetime.DateTimePage(), "datetime")
        self._stack.add_named(ui_updates.UpdatesPage(), "updates")
        self._stack.add_named(ui_about.AboutPage(), "about")

        sidebar_toolbar = Adw.ToolbarView()
        sidebar_header = Adw.HeaderBar(
            decoration_layout="minimize,maximize,close:",
            show_start_title_buttons=True,
            show_end_title_buttons=False,
        )
        sidebar_toolbar.add_top_bar(sidebar_header)

        sidebar_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)

        self._search_entry = Gtk.SearchEntry(
            placeholder_text="Buscar ajustes…",
            margin_top=6,
            margin_bottom=4,
            margin_start=10,
            margin_end=10,
        )
        self._search_entry.connect("search-changed", self._on_search_changed)
        sidebar_box.append(self._search_entry)

        self._listbox = Gtk.ListBox()
        self._listbox.add_css_class("navigation-sidebar")
        self._listbox.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self._listbox.set_header_func(self._update_row_header)
        self._listbox.set_filter_func(self._filter_row)
        self._listbox.connect("row-selected", self._on_row_selected)

        first_enabled_row: Gtk.ListBoxRow | None = None
        for sec in sections.PANEL_SECTIONS:
            row = Gtk.ListBoxRow()
            row.section_id = sec.section_id  # type: ignore[attr-defined]
            row.section_title = sec.title  # type: ignore[attr-defined]
            row.section_category = sec.category  # type: ignore[attr-defined]

            box = Gtk.Box(
                orientation=Gtk.Orientation.HORIZONTAL,
                spacing=10,
                margin_top=8,
                margin_bottom=8,
                margin_start=8,
                margin_end=8,
            )
            icon = Gtk.Image.new_from_icon_name(sec.icon_name)
            label = Gtk.Label(label=sec.title, xalign=0, hexpand=True)
            box.append(icon)
            box.append(label)

            if sec.badge:
                badge = Gtk.Label(label=sec.badge)
                badge.add_css_class("dim-label")
                box.append(badge)

            row.set_child(box)
            if not sec.enabled:
                row.set_sensitive(False)
                row.set_activatable(False)
                row.set_selectable(False)
            elif first_enabled_row is None:
                first_enabled_row = row

            self._rows_by_id[sec.section_id] = row
            self._listbox.append(row)

        sidebar_scroll = Gtk.ScrolledWindow(vexpand=True)
        sidebar_scroll.set_child(self._listbox)
        sidebar_box.append(sidebar_scroll)
        sidebar_toolbar.set_content(sidebar_box)

        self._content_title = Adw.WindowTitle(title="Ajustes rápidos")
        content_header = Adw.HeaderBar(
            show_start_title_buttons=False,
            show_end_title_buttons=False,
        )
        content_header.set_title_widget(self._content_title)

        content_toolbar = Adw.ToolbarView()
        content_toolbar.add_top_bar(content_header)
        content_toolbar.set_content(self._stack)

        split = Adw.NavigationSplitView(
            sidebar=Adw.NavigationPage.new(sidebar_toolbar, "Otelax Panel"),
            content=Adw.NavigationPage.new(content_toolbar, "Ajustes rápidos"),
        )
        self.set_content(split)

        if first_enabled_row is not None:
            self._listbox.select_row(first_enabled_row)

    def _update_row_header(self, row: Gtk.ListBoxRow, before: Gtk.ListBoxRow | None) -> None:
        cat = getattr(row, "section_category", "")
        prev_cat = getattr(before, "section_category", "") if before is not None else ""
        if cat and cat != prev_cat:
            hdr = Gtk.Label(
                label=cat,
                xalign=0,
                margin_top=12 if before is not None else 4,
                margin_bottom=4,
                margin_start=12,
                margin_end=8,
            )
            hdr.add_css_class("caption-heading")
            hdr.add_css_class("dim-label")
            row.set_header(hdr)
        else:
            row.set_header(None)

    def _filter_row(self, row: Gtk.ListBoxRow) -> bool:
        query = self._search_entry.get_text().strip().lower()
        if not query:
            return True
        title = getattr(row, "section_title", "").lower()
        category = getattr(row, "section_category", "").lower()
        return query in title or query in category

    def _on_search_changed(self, _entry: Gtk.SearchEntry) -> None:
        self._listbox.invalidate_filter()
        self._listbox.invalidate_headers()

    def select_section(self, section_id: str) -> None:
        row = self._rows_by_id.get(section_id)
        if row is not None and row.get_sensitive():
            self._listbox.select_row(row)

    def _on_row_selected(self, _listbox: Gtk.ListBox, row: Gtk.ListBoxRow | None) -> None:
        if row is None or not row.get_sensitive():
            return
        section_id = getattr(row, "section_id", None)
        section_title = getattr(row, "section_title", "Otelax Panel")
        if section_id and self._stack.get_child_by_name(section_id) is not None:
            self._stack.set_visible_child_name(section_id)
            self._content_title.set_title(section_title)


class OtelaxPanelApp(Adw.Application):
    def __init__(self) -> None:
        super().__init__(application_id="online.grupooh.Otelax.Panel")

    def do_startup(self) -> None:
        Adw.Application.do_startup(self)
        settings = appearance.load_appearance()
        ui_appearance.apply_adw_color_scheme(settings.theme_mode)

    def do_activate(self) -> None:
        win = self.props.active_window
        if win is None:
            win = OtelaxPanelWindow(self)
        win.present()


def main() -> int:
    app = OtelaxPanelApp()
    return app.run(None)
