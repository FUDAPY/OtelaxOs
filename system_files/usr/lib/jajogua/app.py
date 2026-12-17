"""JAJOGUA - Otelax OS Store MVP (GTK4 + libadwaita)."""

from __future__ import annotations

import threading
from typing import Dict, List

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

import backend  # noqa: E402
import curated  # noqa: E402

MAX_VISIBLE_ROWS = 100


class JajoguaWindow(Adw.ApplicationWindow):
    def __init__(self, app: Adw.Application) -> None:
        super().__init__(application=app, title="JAJOGUA", default_width=900, default_height=640)

        self._catalog: List[backend.AppEntry] = []
        self._curated: List[curated.CuratedCategory] = []
        self._installed: Dict[str, backend.InstallScope] = {}
        self._rows: List[Gtk.Widget] = []
        self._curated_groups: List[Gtk.Widget] = []

        root_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)

        self._stack = Adw.ViewStack(vexpand=True)

        header = Adw.HeaderBar()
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
        curated_clamp = Adw.Clamp(maximum_size=760, margin_top=12, margin_bottom=12, margin_start=12, margin_end=12)
        self._curated_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        curated_clamp.set_child(self._curated_box)
        curated_scrolled.set_child(curated_clamp)
        curated_page = self._stack.add_titled(curated_scrolled, "curated", "Curadas")
        curated_page.set_icon_name("starred-symbolic")

        # Tab 2: Explorar (catálogo completo de Flathub con búsqueda offline)
        explore_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        search_clamp = Adw.Clamp(maximum_size=760, margin_top=12, margin_start=12, margin_end=12)
        self._search_entry = Gtk.SearchEntry(placeholder_text="Buscar aplicaciones en Flathub…")
        self._search_entry.set_hexpand(True)
        self._search_entry.connect("search-changed", self._on_search_changed)
        search_clamp.set_child(self._search_entry)
        explore_box.append(search_clamp)

        scrolled = Gtk.ScrolledWindow(vexpand=True)
        clamp = Adw.Clamp(maximum_size=760, margin_top=12, margin_bottom=12, margin_start=12, margin_end=12)
        self._list_group = Adw.PreferencesGroup(title="Aplicaciones de Flathub")
        clamp.set_child(self._list_group)
        scrolled.set_child(clamp)
        explore_box.append(scrolled)
        explore_page = self._stack.add_titled(explore_box, "catalog", "Explorar")
        explore_page.set_icon_name("system-search-symbolic")

        root_box.append(self._stack)

        self.set_content(root_box)
        self._load_initial()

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

    def _on_loaded(
        self,
        catalog: List[backend.AppEntry],
        installed: Dict[str, backend.InstallScope],
        error: str,
        curated_categories: List[curated.CuratedCategory] | None = None,
    ) -> bool:
        self._catalog = catalog
        self._installed = installed
        if curated_categories is not None:
            self._curated = curated_categories
        self._set_banner(error)
        self._render_curated()
        self._render_list(self._search_entry.get_text())
        return False

    def _on_search_changed(self, entry: Gtk.SearchEntry) -> None:
        self._render_list(entry.get_text())

    def _attach_scope_controls(self, row: Adw.ActionRow, app: backend.AppEntry) -> None:
        scope = self._installed.get(app.app_id, backend.InstallScope.NONE)
        if scope == backend.InstallScope.SYSTEM:
            badge = Gtk.Label(label="Sistema", valign=Gtk.Align.CENTER)
            badge.add_css_class("dim-label")
            row.add_suffix(badge)
        elif scope == backend.InstallScope.USER:
            badge = Gtk.Label(label="Instalada", valign=Gtk.Align.CENTER)
            badge.add_css_class("dim-label")
            row.add_suffix(badge)
            btn = Gtk.Button(label="Desinstalar", valign=Gtk.Align.CENTER)
            btn.add_css_class("destructive-action")
            btn.connect("clicked", lambda _b, a=app: self._run_action("uninstall", a))
            row.add_suffix(btn)
        else:
            btn = Gtk.Button(label="Instalar", valign=Gtk.Align.CENTER)
            btn.add_css_class("suggested-action")
            btn.connect("clicked", lambda _b, a=app: self._run_action("install", a))
            row.add_suffix(btn)

    def _render_curated(self) -> None:
        for group in self._curated_groups:
            self._curated_box.remove(group)
        self._curated_groups.clear()

        if not self._curated:
            empty_group = Adw.PreferencesGroup(title="Curadas")
            empty_group.add(
                Adw.ActionRow(
                    title="Catálogo curado no disponible",
                    subtitle="No se encontraron categorías curadas en /usr/share/jajogua/curated.json.",
                )
            )
            self._curated_box.append(empty_group)
            self._curated_groups.append(empty_group)
            return

        for category in self._curated:
            group = Adw.PreferencesGroup(title=category.name)
            for item in category.apps:
                app_entry = backend.AppEntry(
                    app_id=item.app_id,
                    name=item.name,
                    summary=item.summary,
                    categories=(category.name,),
                )
                verified_label = curated.verification_label(item.verified)
                subtitle = f"{item.summary} ({item.license} · {verified_label})"
                row = Adw.ActionRow(title=item.name, subtitle=subtitle)
                row.set_activatable(True)
                row.connect("activated", lambda _r, a=app_entry: self._open_details(a))
                self._attach_scope_controls(row, app_entry)
                group.add(row)
            self._curated_box.append(group)
            self._curated_groups.append(group)

    def _render_list(self, query: str) -> None:
        for row in self._rows:
            self._list_group.remove(row)
        self._rows.clear()

        matches = backend.search_apps(self._catalog, query)[:MAX_VISIBLE_ROWS]
        if not matches:
            empty_row = Adw.ActionRow(title="Sin resultados", subtitle="Prueba con otro término o sincroniza el catálogo.")
            self._list_group.add(empty_row)
            self._rows.append(empty_row)
            return

        for app in matches:
            row = Adw.ActionRow(title=app.name, subtitle=app.summary or app.app_id)
            row.set_activatable(True)
            row.connect("activated", lambda _r, a=app: self._open_details(a))
            self._attach_scope_controls(row, app)
            self._list_group.add(row)
            self._rows.append(row)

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

    def do_activate(self) -> None:
        win = self.props.active_window
        if win is None:
            win = JajoguaWindow(self)
        win.present()


def main() -> int:
    app = JajoguaApp()
    return app.run(None)
