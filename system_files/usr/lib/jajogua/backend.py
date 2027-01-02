"""JAJOGUA - Otelax OS Flathub store backend (pure Python, no GTK dependency).

Hybrid catalog:
- Local AppStream XML(.gz) synchronized by `flatpak update --appstream` for fast offline search.
- Flathub API v2 (HTTPS only) for rich details, screenshots, and icon URLs.
Flatpak scope:
- Manages user applications (`--user`) without requiring root.
- Displays system applications (`--system`) as read-only ("Sistema").
"""

from __future__ import annotations

import enum
import gzip
import json
import os
import re
import subprocess
import tempfile
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

FLATPAK_BIN = "flatpak"
FLATHUB_REMOTE = "flathub"
FLATHUB_REPO_URL = "https://dl.flathub.org/repo/flathub.flatpakrepo"
FLATHUB_API_BASE = "https://flathub.org/api/v2/appstream"
FLATHUB_COLLECTION_BASE = "https://flathub.org/api/v2/collection"
VALID_FLATHUB_COLLECTIONS = ("recently-updated", "popular", "trending")
HTTP_TIMEOUT_SECONDS = 15
DEFAULT_ICON_CACHE_DIR = Path.home() / ".cache" / "jajogua" / "icons"
MAX_ICON_BYTES = 2 * 1024 * 1024

APP_ID_RE = re.compile(r"^[A-Za-z0-9_-]+(\.[A-Za-z0-9_-]+)+$")
HTML_TAG_RE = re.compile(r"<[^>]+>")

Runner = Callable[[Sequence[str]], subprocess.CompletedProcess]
HttpGet = Callable[[str], str]
BytesGet = Callable[[str], bytes]


class InstallScope(str, enum.Enum):
    NONE = "none"
    USER = "user"
    SYSTEM = "system"


class JajoguaError(Exception):
    """Base error for JAJOGUA operations."""


class FlatpakNotFoundError(JajoguaError):
    """Raised when the flatpak binary is missing."""


class FlatpakCommandError(JajoguaError):
    """Raised when a flatpak CLI operation fails."""


class SystemAppReadOnlyError(JajoguaError):
    """Raised when attempting to uninstall a system-scoped Flatpak app."""


class FlathubApiError(JajoguaError):
    """Raised when querying Flathub API v2 fails or returns invalid data."""


@dataclass(frozen=True)
class AppEntry:
    app_id: str
    name: str
    summary: str
    categories: Tuple[str, ...] = ()
    description: str = ""
    developer: str = ""
    icon_url: str = ""
    screenshots: Tuple[str, ...] = ()


def validate_app_id(app_id: str) -> str:
    """Validate that an application ID follows reverse-DNS format without shell metacharacters."""
    if not app_id or not APP_ID_RE.match(app_id):
        raise ValueError(f"Identificador de aplicación Flatpak inválido: '{app_id}'")
    return app_id


def _strip_html(text: str) -> str:
    cleaned = HTML_TAG_RE.sub(" ", text or "")
    return " ".join(cleaned.split())


def _default_runner(cmd: Sequence[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        list(cmd),
        capture_output=True,
        text=True,
        check=False,
        timeout=600,
    )


def _run_flatpak(args: Sequence[str], runner: Optional[Runner] = None) -> subprocess.CompletedProcess:
    exec_fn = runner or _default_runner
    try:
        return exec_fn([FLATPAK_BIN, *args])
    except FileNotFoundError as exc:
        raise FlatpakNotFoundError(
            "No se encontró 'flatpak'. Verifica que Flatpak esté instalado."
        ) from exc


def _default_http_get(url: str) -> str:
    if not url.startswith("https://"):
        raise FlathubApiError("Solo se permiten solicitudes HTTPS a Flathub.")
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "JAJOGUA/0.1 (Otelax OS)"},
    )
    try:
        with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT_SECONDS) as resp:
            return resp.read().decode("utf-8")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise FlathubApiError(f"No se pudo consultar Flathub ({url}): {exc}") from exc


def discover_appstream_files() -> List[Path]:
    """Locate local Flathub AppStream XML(.gz) catalogs (user scope first, then system)."""
    candidates = [
        Path.home() / ".local" / "share" / "flatpak" / "appstream" / FLATHUB_REMOTE,
        Path("/var/lib/flatpak/appstream") / FLATHUB_REMOTE,
    ]
    found: List[Path] = []
    for base in candidates:
        if not base.exists():
            continue
        for pattern in ("**/appstream.xml.gz", "**/appstream.xml"):
            for path in sorted(base.glob(pattern)):
                if path.is_file():
                    found.append(path)
    return found


def _extract_appstream_icon(comp: ET.Element, appstream_dir: Path) -> str:
    """Resolve a local cached AppStream icon path or HTTPS remote icon URL."""
    cached_candidates: List[str] = []
    remote_url = ""
    for icon_elem in comp.findall("icon"):
        icon_type = icon_elem.attrib.get("type", "").strip()
        text = (icon_elem.text or "").strip()
        if not text:
            continue
        if icon_type == "cached" and "/" not in text and ".." not in text:
            cached_candidates.append(text)
        elif icon_type == "remote" and text.startswith("https://") and not remote_url:
            remote_url = text

    for filename in cached_candidates:
        for size in ("128x128", "64x64"):
            candidate = appstream_dir / "icons" / size / filename
            if candidate.is_file():
                return str(candidate)
    return remote_url


def resolve_icon_cache_path(app_id: str, cache_dir: Optional[Path] = None) -> Path:
    """Return a validated local cache file path for an app icon (no path traversal)."""
    valid_id = validate_app_id(app_id)
    base = (cache_dir or DEFAULT_ICON_CACHE_DIR).resolve()
    target = (base / f"{valid_id}.png").resolve()
    if target.parent != base:
        raise ValueError(f"Ruta de caché inválida para '{app_id}'")
    return target


def _default_bytes_get(url: str) -> bytes:
    if not url.startswith("https://"):
        raise FlathubApiError("Solo se permiten descargas HTTPS para iconos.")
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "JAJOGUA/0.1 (Otelax OS)"},
    )
    try:
        with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT_SECONDS) as resp:
            data = resp.read(MAX_ICON_BYTES + 1)
            if len(data) > MAX_ICON_BYTES:
                raise FlathubApiError("El icono excede el tamaño máximo permitido (2 MiB).")
            return data
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise FlathubApiError(f"No se pudo descargar el icono ({url}): {exc}") from exc


def download_icon_cached(
    app_id: str,
    icon_url: str,
    cache_dir: Optional[Path] = None,
    fetcher: Optional[BytesGet] = None,
) -> Optional[Path]:
    """Return a local cached icon path, downloading atomically via HTTPS if needed."""
    if not icon_url:
        return None
    if not icon_url.startswith("https://"):
        local = Path(icon_url)
        return local if local.is_file() else None

    target = resolve_icon_cache_path(app_id, cache_dir=cache_dir)
    if target.is_file() and target.stat().st_size > 0:
        return target

    bytes_fn = fetcher or _default_bytes_get
    try:
        data = bytes_fn(icon_url)
    except (FlathubApiError, OSError):
        return None
    if not data or len(data) > MAX_ICON_BYTES:
        return None

    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(target.parent), prefix=".icon-")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        os.replace(tmp_name, target)
    except OSError:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        return None
    return target


def load_appstream_file(path: Path) -> List[AppEntry]:
    """Parse a local AppStream XML or XML.gz file into AppEntry objects."""
    if path.suffix == ".gz":
        with gzip.open(path, "rb") as fh:
            root = ET.parse(fh).getroot()
    else:
        root = ET.parse(path).getroot()

    apps: List[AppEntry] = []
    seen: set[str] = set()
    appstream_dir = path.parent
    for comp in root.findall("component"):
        comp_type = comp.attrib.get("type", "")
        if comp_type not in ("desktop-application", "desktop"):
            continue
        app_id = (comp.findtext("id") or "").strip()
        if app_id.endswith(".desktop"):
            app_id = app_id[:-8]
        if not app_id or app_id in seen or not APP_ID_RE.match(app_id):
            continue
        name = (comp.findtext("name") or app_id).strip()
        summary = (comp.findtext("summary") or "").strip()
        desc_elem = comp.find("description")
        description = _strip_html(ET.tostring(desc_elem, encoding="unicode")) if desc_elem is not None else ""
        cats: List[str] = []
        cats_elem = comp.find("categories")
        if cats_elem is not None:
            for c in cats_elem.findall("category"):
                if c.text and c.text.strip():
                    cats.append(c.text.strip())
        icon_url = _extract_appstream_icon(comp, appstream_dir)
        seen.add(app_id)
        apps.append(
            AppEntry(
                app_id=app_id,
                name=name,
                summary=summary,
                categories=tuple(cats),
                description=description,
                icon_url=icon_url,
            )
        )
    apps.sort(key=lambda a: a.name.lower())
    return apps


def load_local_catalog() -> List[AppEntry]:
    """Load the first available local AppStream catalog, or return an empty list."""
    for path in discover_appstream_files():
        try:
            entries = load_appstream_file(path)
            if entries:
                return entries
        except (OSError, ET.ParseError):
            continue
    return []


def search_apps(catalog: Sequence[AppEntry], query: str) -> List[AppEntry]:
    """Case-insensitive offline search across name, summary, app_id, and categories."""
    q = query.strip().lower()
    if not q:
        return list(catalog)
    return [
        app
        for app in catalog
        if q in app.name.lower()
        or q in app.summary.lower()
        or q in app.app_id.lower()
        or any(q in cat.lower() for cat in app.categories)
    ]


def ensure_user_flathub(runner: Optional[Runner] = None) -> None:
    """Ensure the Flathub remote exists in user scope (no root required)."""
    proc = _run_flatpak(
        ["remote-add", "--user", "--if-not-exists", FLATHUB_REMOTE, FLATHUB_REPO_URL],
        runner=runner,
    )
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip() or f"exit code {proc.returncode}"
        raise FlatpakCommandError(f"No se pudo configurar el remoto Flathub (--user): {detail}")


def refresh_appstream(runner: Optional[Runner] = None) -> None:
    """Update local user AppStream metadata from Flathub."""
    ensure_user_flathub(runner=runner)
    proc = _run_flatpak(["update", "--user", "--appstream", "-y"], runner=runner)
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip() or f"exit code {proc.returncode}"
        raise FlatpakCommandError(f"Error al actualizar catálogo AppStream: {detail}")


def list_installed_apps(runner: Optional[Runner] = None) -> Dict[str, InstallScope]:
    """Return installed Flatpak app IDs mapped to InstallScope.USER or InstallScope.SYSTEM."""
    installed: Dict[str, InstallScope] = {}

    sys_proc = _run_flatpak(["list", "--system", "--app", "--columns=application"], runner=runner)
    if sys_proc.returncode == 0:
        for line in sys_proc.stdout.splitlines():
            app_id = line.strip()
            if app_id:
                installed[app_id] = InstallScope.SYSTEM

    usr_proc = _run_flatpak(["list", "--user", "--app", "--columns=application"], runner=runner)
    if usr_proc.returncode == 0:
        for line in usr_proc.stdout.splitlines():
            app_id = line.strip()
            if app_id:
                installed[app_id] = InstallScope.USER

    return installed


def install_app(app_id: str, runner: Optional[Runner] = None) -> None:
    """Install a Flathub application in user scope (no root required)."""
    valid_id = validate_app_id(app_id)
    ensure_user_flathub(runner=runner)
    proc = _run_flatpak(["install", "--user", "-y", FLATHUB_REMOTE, valid_id], runner=runner)
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip() or f"exit code {proc.returncode}"
        raise FlatpakCommandError(f"Error al instalar '{valid_id}': {detail}")


def uninstall_app(app_id: str, runner: Optional[Runner] = None) -> None:
    """Uninstall a user-scoped Flatpak application; blocks read-only system apps."""
    valid_id = validate_app_id(app_id)
    installed = list_installed_apps(runner=runner)
    if installed.get(valid_id) == InstallScope.SYSTEM:
        raise SystemAppReadOnlyError(
            f"'{valid_id}' es una aplicación de Sistema (solo lectura en JAJOGUA)."
        )
    proc = _run_flatpak(["uninstall", "--user", "-y", valid_id], runner=runner)
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip() or f"exit code {proc.returncode}"
        raise FlatpakCommandError(f"Error al desinstalar '{valid_id}': {detail}")


def fetch_flathub_details(app_id: str, http_get: Optional[HttpGet] = None) -> AppEntry:
    """Fetch rich application metadata (description, developer, icon, screenshots) from Flathub API v2."""
    valid_id = validate_app_id(app_id)
    url = f"{FLATHUB_API_BASE}/{valid_id}"
    fetcher = http_get or _default_http_get
    try:
        raw = fetcher(url)
        data = json.loads(raw)
    except FlathubApiError:
        raise
    except (OSError, ValueError) as exc:
        raise FlathubApiError(f"Error al obtener metadatos de '{valid_id}' en Flathub: {exc}") from exc

    screenshots: List[str] = []
    for shot in data.get("screenshots") or []:
        sizes = shot.get("sizes") or []
        if sizes and isinstance(sizes[0], dict) and sizes[0].get("src"):
            src = str(sizes[0]["src"])
            if src.startswith("https://"):
                screenshots.append(src)

    icon_url = str(data.get("icon") or "")
    if icon_url and not icon_url.startswith("https://"):
        icon_url = ""

    return AppEntry(
        app_id=valid_id,
        name=str(data.get("name") or valid_id),
        summary=str(data.get("summary") or ""),
        categories=tuple(str(c) for c in (data.get("categories") or [])),
        description=_strip_html(str(data.get("description") or "")),
        developer=str(data.get("developer_name") or ""),
        icon_url=icon_url,
        screenshots=tuple(screenshots),
    )


def fetch_flathub_collection(
    collection: str = "recently-updated",
    page: int = 1,
    per_page: int = 20,
    http_get: Optional[HttpGet] = None,
) -> List[AppEntry]:
    """Fetch a Flathub API v2 collection (`recently-updated`, `popular`, `trending`)."""
    if collection not in VALID_FLATHUB_COLLECTIONS:
        raise ValueError(f"Colección de Flathub inválida: '{collection}'")
    safe_page = max(1, int(page))
    safe_per_page = max(1, min(50, int(per_page)))
    url = f"{FLATHUB_COLLECTION_BASE}/{collection}?page={safe_page}&per_page={safe_per_page}"
    fetcher = http_get or _default_http_get
    try:
        raw = fetcher(url)
        data = json.loads(raw)
    except FlathubApiError:
        raise
    except (OSError, ValueError) as exc:
        raise FlathubApiError(f"Error al consultar la colección '{collection}' en Flathub: {exc}") from exc

    if not isinstance(data, dict):
        raise FlathubApiError(f"Respuesta inválida de Flathub para la colección '{collection}'.")

    hits = data.get("hits")
    if not isinstance(hits, list):
        raise FlathubApiError(f"La colección '{collection}' no contiene la lista 'hits'.")

    entries: List[AppEntry] = []
    seen: set[str] = set()
    for hit in hits:
        if not isinstance(hit, dict):
            continue
        app_id = str(hit.get("app_id") or "").strip()
        if not app_id or app_id in seen or not APP_ID_RE.match(app_id):
            continue
        raw_icon = str(hit.get("icon") or "")
        icon_url = raw_icon if raw_icon.startswith("https://") else ""
        main_cat = str(hit.get("main_categories") or "").strip()
        categories = (main_cat,) if main_cat else ()
        seen.add(app_id)
        entries.append(
            AppEntry(
                app_id=app_id,
                name=str(hit.get("name") or app_id).strip(),
                summary=str(hit.get("summary") or "").strip(),
                categories=categories,
                description=_strip_html(str(hit.get("description") or "")),
                developer=str(hit.get("developer_name") or "").strip(),
                icon_url=icon_url,
            )
        )
    return entries
