"""JAJOGUA - Otelax OS Store (GTK4 + libadwaita, responsive card grid)."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Dict, List

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, GLib, Gtk, Pango  # noqa: E402

import backend  # noqa: E402
import curated  # noqa: E402

MAX_VISIBLE_CARDS = 96

JAJOGUA_CSS = b"""
.jajogua-card {
    background: rgba(255, 255, 255, 0.045);
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 14px;
    padding: 14px;
    min-width: 210px;
}
.jajogua-card:hover {
    background: rgba(51, 153, 255, 0.09);
    border-color: rgba(51, 204, 255, 0.35);
}
.jajogua-icon-frame {
    background: rgba(255, 255, 255, 0.06);
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 16px;
    min-width: 72px;
    min-height: 72px;
    padding: 8px;
}
.jajogua-app-title {
    font-weight: 700;
    font-size: 14px;
}
.jajogua-app-summary {
    font-size: 12px;
    opacity: 0.78;
}
.jajogua-badge {
    font-size: 11px;
    padding: 2px 8px;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.08);
}
"""


def _clear_flowbox(flow: Gtk.FlowBox) -> None:
    child = flow.get_first_child()
    while child is not None:
        nxt = child.get_next_sibling()
        flow.remove(child)
        child = nxt


def _make_flowbox() -> Gtk.FlowBox:
    flow = Gtk.FlowBox()
    flow.set_selection_mode(Gtk.SelectionMode.NONE)
    flow.set_homogeneous(True)
    flow.set_min_children_per_line(2)
    flow.set_max_children_per_line(4)
    flow.set_column_spacing(12)
    flow.set_row_spacing(12)
    flow.set_valign(Gtk.Align.START)
    return flow


class JajoguaWindow(Adw.ApplicationWindow):
    def __init__(self, app: Adw.Application) -> None:
        super().__init__(application=app, title="JAJOGUA", default_width=980, default_height=680)

        self._catalog: List[backend.AppEntry] = []
        self._recent: List[backend.AppEntry] = []
        self._recent_error = ""
        self._recent_loading = True
        self._curated: List[curated.CuratedCategory] = []
        self._installed: Dict[str, backend.InstallScope] = {}
        self._icon_by_id: Dict[str, str] = {}
        self._curated_blocks: List[Gtk.Widget] = []

        root_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self._stack = Adw.ViewStack(vexpand=True)

        header = Adw.HeaderBar(decoration_layout="minimize,maximize,close:")
        switcher = Adw.ViewSwitcher(stack=self._stack, policy=Adw.ViewSwitcherPolicy.WIDE)
        header.set_title_widget(switcher)

        sync_btn = Gtk.Button(label="Sincronizar")
        sync_btn.connect("clicked", lambda _b: self._sync_catalog())
        header.pack_end(sync_btn)
        root_box.append(header)

        self._banner = Adw.Banner(title="", revealed=False)
        root_box.append(self._banner)

        # Tab 1: Curadas (Programación y Gaming)
        curated_scrolled = Gtk.ScrolledWindow(vexpand=True)
        curated_clamp = Adw.Clamp(maximum_size=1080, margin_top=16, margin_bottom=16, margin_start=16, margin_end=16)
        self._curated_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=20)
        curated_clamp.set_child(self._curated_box)
        curated_scrolled.set_child(curated_clamp)
        curated_page = self._stack.add_titled(curated_scrolled, "curated", "Curadas")
        curated_page.set_icon_name("starred-symbolic")

        # Tab 2: Recientes (Flathub API v2 recently-updated)
        recent_scrolled = Gtk.ScrolledWindow(vexpand=True)
        recent_clamp = Adw.Clamp(maximum_size=1080, margin_top=16, margin_bottom=16, margin_start=16, margin_end=16)
        recent_vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        recent_hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        recent_title_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, hexpand=True)
        recent_title = Gtk.Label(label="Actualizadas recientemente en Flathub", xalign=0, use_markup=False)
        recent_title.add_css_class("title-3")
        recent_sub = Gtk.Label(
            label="Obtenido en segundo plano desde la API v2 de Flathub.",
            xalign=0,
            use_markup=False,
        )
        recent_sub.add_css_class("dim-label")
        recent_title_box.append(recent_title)
        recent_title_box.append(recent_sub)
        recent_refresh_btn = Gtk.Button(label="Actualizar", valign=Gtk.Align.CENTER)
        recent_refresh_btn.connect("clicked", lambda _b: self._load_recent())
        recent_hdr.append(recent_title_box)
        recent_hdr.append(recent_refresh_btn)
        recent_vbox.append(recent_hdr)
        self._recent_status = Gtk.Label(label="", xalign=0, wrap=True, use_markup=False, visible=False)
        self._recent_status.add_css_class("dim-label")
        recent_vbox.append(self._recent_status)
        self._recent_flow = _make_flowbox()
        recent_vbox.append(self._recent_flow)
        recent_clamp.set_child(recent_vbox)
        recent_scrolled.set_child(recent_clamp)
        recent_page = self._stack.add_titled(recent_scrolled, "recent", "Recientes")
        recent_page.set_icon_name("view-refresh-symbolic")

        # Tab 3: Explorar (catálogo completo de Flathub con búsqueda offline)
        explore_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        search_clamp = Adw.Clamp(maximum_size=1080, margin_top=14, margin_start=16, margin_end=16)
        self._search_entry = Gtk.SearchEntry(placeholder_text="Buscar aplicaciones en Flathub…")
        self._search_entry.set_hexpand(True)
        self._search_entry.connect("search-changed", self._on_search_changed)
        search_clamp.set_child(self._search_entry)
        explore_box.append(search_clamp)

        scrolled = Gtk.ScrolledWindow(vexpand=True)
        clamp = Adw.Clamp(maximum_size=1080, margin_top=8, margin_bottom=16, margin_start=16, margin_end=16)
        explore_vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self._explore_status = Gtk.Label(label="", xalign=0, wrap=True, use_markup=False, visible=False)
        self._explore_status.add_css_class("dim-label")
        explore_vbox.append(self._explore_status)
        self._explore_flow = _make_flowbox()
        explore_vbox.append(self._explore_flow)
        clamp.set_child(explore_vbox)
        scrolled.set_child(clamp)
        explore_box.append(scrolled)
        explore_page = self._stack.add_titled(explore_box, "catalog", "Explorar")
        explore_page.set_icon_name("system-search-symbolic")

        root_box.append(self._stack)
        self.set_content(root_box)
        self._render_recent()
        self._load_initial()
        self._load_recent()

    def _set_banner(self, message: str) -> bool:
        self._banner.set_title(message)
        self._banner.set_revealed(bool(message))
        return False

    def _load_initial(self) -> None:
        def worker() -> None:
            error = ""
            installed: Dict[str, backend.InstallScope] = {}
            curated_categories: List[curated.CuratedCategory] = []
            try:
                curated_categories = curated.load_curated()
            except curated.CuratedCatalogError as exc:
                error = str(exc)
            catalog = backend.load_local_catalog()
            try:
                installed = backend.list_installed_apps()
            except backend.JajoguaError as exc:
                error = error or str(exc)
            if not catalog and not error:
                error = "Catálogo AppStream local vacío. Pulsa 'Sincronizar' para descargar el índice de Flathub."
            GLib.idle_add(self._on_loaded, catalog, installed, error, curated_categories)

        threading.Thread(target=worker, daemon=True).start()

    def _load_recent(self) -> None:
        self._recent_loading = True
        self._recent_error = ""
        self._render_recent()

        def worker() -> None:
            items: List[backend.AppEntry] = []
            err = ""
            try:
                items = backend.fetch_flathub_collection("recently-updated", page=1, per_page=20)
            except backend.FlathubApiError as exc:
                err = str(exc)
            GLib.idle_add(self._on_recent_loaded, items, err)

        threading.Thread(target=worker, daemon=True).start()

    def _on_recent_loaded(self, items: List[backend.AppEntry], error: str) -> bool:
        self._recent_loading = False
        self._recent = items
        self._recent_error = error
        for item in items:
            if item.icon_url and item.app_id not in self._icon_by_id:
                self._icon_by_id[item.app_id] = item.icon_url
        self._render_recent()
        return False

    def _sync_catalog(self) -> None:
        self._set_banner("Sincronizando catálogo AppStream de Flathub…")

        def worker() -> None:
            error = ""
            try:
                backend.refresh_appstream()
            except backend.JajoguaError as exc:
                error = str(exc)
            catalog = backend.load_local_catalog()
            try:
                installed = backend.list_installed_apps()
            except backend.JajoguaError as exc:
                installed = {}
                error = error or str(exc)
            GLib.idle_add(self._on_loaded, catalog, installed, error, self._curated)

        threading.Thread(target=worker, daemon=True).start()
        self._load_recent()

    def _on_loaded(
        self,
        catalog: List[backend.AppEntry],
        installed: Dict[str, backend.InstallScope],
        error: str,
        curated_categories: List[curated.CuratedCategory] | None = None,
    ) -> bool:
        self._catalog = catalog
        self._installed = installed
        for item in catalog:
            if item.icon_url:
                self._icon_by_id[item.app_id] = item.icon_url
        if curated_categories is not None:
            self._curated = curated_categories
        self._set_banner(error)
        self._render_curated()
        self._render_recent()
        self._render_list(self._search_entry.get_text())
        return False

    def _on_search_changed(self, entry: Gtk.SearchEntry) -> None:
        self._render_list(entry.get_text())

    def _load_card_icon_async(self, image: Gtk.Image, app: backend.AppEntry) -> None:
        source = app.icon_url or self._icon_by_id.get(app.app_id, "")
        if source and not source.startswith("https://"):
            local = Path(source)
            if local.is_file():
                image.set_from_file(str(local))
                return

        def worker() -> None:
            icon_url = source
            if not icon_url:
                try:
                    details = backend.fetch_flathub_details(app.app_id)
                    icon_url = details.icon_url
                except backend.FlathubApiError:
                    return
            if not icon_url:
                return
            cached = backend.download_icon_cached(app.app_id, icon_url)
            if cached is not None and cached.is_file():
                GLib.idle_add(self._apply_icon_file, image, app.app_id, icon_url, str(cached))

        threading.Thread(target=worker, daemon=True).start()

    def _apply_icon_file(self, image: Gtk.Image, app_id: str, icon_url: str, path: str) -> bool:
        self._icon_by_id[app_id] = icon_url
        if image.get_parent() is not None:
            image.set_from_file(path)
        return False

    def _build_app_card(self, app: backend.AppEntry, extra_badge: str = "") -> Gtk.Box:
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        card.add_css_class("jajogua-card")

        # Icon box
        icon_frame = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        icon_frame.add_css_class("jajogua-icon-frame")
        icon_frame.set_halign(Gtk.Align.CENTER)
        icon_frame.set_valign(Gtk.Align.CENTER)
        img = Gtk.Image.new_from_icon_name("application-x-executable")
        img.set_pixel_size(52)
        icon_frame.append(img)
        card.append(icon_frame)
        self._load_card_icon_async(img, app)

        title = Gtk.Label(label=app.name, use_markup=False, justify=Gtk.Justification.CENTER)
        title.add_css_class("jajogua-app-title")
        title.set_wrap(True)
        title.set_lines(2)
        title.set_ellipsize(Pango.EllipsizeMode.END)
        card.append(title)

        summary = Gtk.Label(
            label=app.summary or app.app_id,
            use_markup=False,
            justify=Gtk.Justification.CENTER,
            vexpand=True,
        )
        summary.add_css_class("jajogua-app-summary")
        summary.set_wrap(True)
        summary.set_lines(2)
        summary.set_ellipsize(Pango.EllipsizeMode.END)
        summary.set_valign(Gtk.Align.START)
        card.append(summary)

        scope = self._installed.get(app.app_id, backend.InstallScope.NONE)
        badge_text = extra_badge
        if scope == backend.InstallScope.SYSTEM:
            badge_text = "Sistema (solo lectura)"
        elif scope == backend.InstallScope.USER:
            badge_text = "Instalada"
        if badge_text:
            badge = Gtk.Label(label=badge_text, use_markup=False, halign=Gtk.Align.CENTER)
            badge.add_css_class("jajogua-badge")
            badge.set_ellipsize(Pango.EllipsizeMode.END)
            card.append(badge)

        actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6, halign=Gtk.Align.CENTER)
        info_btn = Gtk.Button(label="Detalles")
        info_btn.connect("clicked", lambda _b, a=app: self._open_details(a))
        actions.append(info_btn)

        if scope == backend.InstallScope.USER:
            btn = Gtk.Button(label="Desinstalar")
            btn.add_css_class("destructive-action")
            btn.connect("clicked", lambda _b, a=app: self._run_action("uninstall", a))
            actions.append(btn)
        elif scope == backend.InstallScope.NONE:
            btn = Gtk.Button(label="Instalar")
            btn.add_css_class("suggested-action")
            btn.connect("clicked", lambda _b, a=app: self._run_action("install", a))
            actions.append(btn)

        card.append(actions)
        return card

    def _render_curated(self) -> None:
        for block in self._curated_blocks:
            self._curated_box.remove(block)
        self._curated_blocks.clear()

        if not self._curated:
            empty = Gtk.Label(
                label="No se encontraron categorías curadas en /usr/share/jajogua/curated.json.",
                xalign=0,
                wrap=True,
                use_markup=False,
            )
            empty.add_css_class("dim-label")
            self._curated_box.append(empty)
            self._curated_blocks.append(empty)
            return

        for category in self._curated:
            section = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            heading = Gtk.Label(label=category.name, xalign=0, use_markup=False)
            heading.add_css_class("title-3")
            section.append(heading)

            flow = _make_flowbox()
            for item in category.apps:
                app_entry = backend.AppEntry(
                    app_id=item.app_id,
                    name=item.name,
                    summary=item.summary,
                    categories=(category.name,),
                    icon_url=self._icon_by_id.get(item.app_id, ""),
                )
                badge_text = f"{item.license} · {curated.verification_label(item.verified)}"
                flow.append(self._build_app_card(app_entry, extra_badge=badge_text))
            section.append(flow)
            self._curated_box.append(section)
            self._curated_blocks.append(section)

    def _render_recent(self) -> None:
        _clear_flowbox(self._recent_flow)

        if self._recent_loading:
            self._recent_status.set_text("Cargando novedades actualizadas recientemente en Flathub…")
            self._recent_status.set_visible(True)
            return
        if self._recent_error:
            self._recent_status.set_text(f"Sin conexión con Flathub: {self._recent_error}")
            self._recent_status.set_visible(True)
            return
        if not self._recent:
            self._recent_status.set_text("Sin novedades disponibles. Pulsa 'Actualizar' para reintentar.")
            self._recent_status.set_visible(True)
            return

        self._recent_status.set_visible(False)
        for app in self._recent:
            self._recent_flow.append(self._build_app_card(app))

    def _render_list(self, query: str) -> None:
        _clear_flowbox(self._explore_flow)

        matches = backend.search_apps(self._catalog, query)[:MAX_VISIBLE_CARDS]
        if not matches:
            self._explore_status.set_text("Sin resultados. Prueba con otro término o sincroniza el catálogo.")
            self._explore_status.set_visible(True)
            return

        self._explore_status.set_visible(False)
        for app in matches:
            self._explore_flow.append(self._build_app_card(app))

    def _open_details(self, app: backend.AppEntry) -> None:
        def worker() -> None:
            try:
                details = backend.fetch_flathub_details(app.app_id)
            except backend.FlathubApiError:
                details = app
            GLib.idle_add(self._show_details_dialog, details)

        threading.Thread(target=worker, daemon=True).start()

    def _show_details_dialog(self, details: backend.AppEntry) -> bool:
        body_parts = [details.summary]
        if details.developer:
            body_parts.append(f"Desarrollador: {details.developer}")
        if details.description:
            body_parts.append(details.description[:400])
        body_parts.append(f"ID: {details.app_id}")

        dialog = Adw.AlertDialog(
            heading=details.name,
            body="\n\n".join(p for p in body_parts if p),
        )
        dialog.add_response("close", "Cerrar")
        dialog.set_default_response("close")
        dialog.present(self)
        return False

    def _run_action(self, action: str, app: backend.AppEntry) -> None:
        verb = "Instalando" if action == "install" else "Desinstalando"
        self._set_banner(f"{verb} {app.name}…")

        def worker() -> None:
            error = ""
            try:
                if action == "install":
                    backend.install_app(app.app_id)
                else:
                    backend.uninstall_app(app.app_id)
            except backend.JajoguaError as exc:
                error = str(exc)
            try:
                installed = backend.list_installed_apps()
            except backend.JajoguaError as exc:
                installed = self._installed
                error = error or str(exc)
            GLib.idle_add(self._on_loaded, self._catalog, installed, error)

        threading.Thread(target=worker, daemon=True).start()


class JajoguaApp(Adw.Application):
    def __init__(self) -> None:
        super().__init__(application_id="online.grupooh.Otelax.Jajogua")

    def do_startup(self) -> None:
        Adw.Application.do_startup(self)
        Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.PREFER_DARK)
        provider = Gtk.CssProvider()
        provider.load_from_data(JAJOGUA_CSS)
        display = Gdk.Display.get_default()
        if display is not None:
            Gtk.StyleContext.add_provider_for_display(
                display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )

    def do_activate(self) -> None:
        win = self.props.active_window
        if win is None:
            win = JajoguaWindow(self)
        win.present()


def main() -> int:
    app = JajoguaApp()
    return app.run(None)
