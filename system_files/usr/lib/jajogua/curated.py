"""JAJOGUA - Curated categories loader and validator (pure Python, no GTK)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import List, Set, Tuple, Union

DEFAULT_CURATED_PATH = Path("/usr/share/jajogua/curated.json")
REVERSE_DNS_RE = re.compile(r"^[A-Za-z0-9_-]+(\.[A-Za-z0-9_-]+){2,}$")


class CuratedCatalogError(ValueError):
    """Raised when curated.json is missing, malformed, or fails validation."""


@dataclass(frozen=True)
class CuratedApp:
    app_id: str
    name: str
    summary: str
    license: str
    verified: bool


@dataclass(frozen=True)
class CuratedCategory:
    name: str
    apps: Tuple[CuratedApp, ...]


VERIFIED_LABEL = "✅ Verificada en Flathub"
UNVERIFIED_LABEL = "⚠️ Sin verificación de Flathub"


def verification_label(verified: bool) -> str:
    """Return the user-facing Flathub verification badge text."""
    return VERIFIED_LABEL if verified else UNVERIFIED_LABEL


def _require_non_empty_str(obj: dict, key: str, context: str) -> str:
    val = obj.get(key)
    if not isinstance(val, str) or not val.strip():
        raise CuratedCatalogError(f"{context}: el campo '{key}' debe ser una cadena no vacía")
    return val.strip()


def load_curated(path: Union[str, Path] = DEFAULT_CURATED_PATH) -> List[CuratedCategory]:
    """Load and validate curated categories from a JSON file."""
    file_path = Path(path)
    try:
        raw_text = file_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise CuratedCatalogError(f"No se pudo leer el catálogo curado '{file_path}': {exc}") from exc

    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise CuratedCatalogError(f"JSON inválido en '{file_path}': {exc}") from exc

    if not isinstance(data, dict):
        raise CuratedCatalogError("El catálogo curado debe ser un objeto JSON en la raíz")

    raw_categories = data.get("categories")
    if not isinstance(raw_categories, list) or not raw_categories:
        raise CuratedCatalogError("El catálogo curado debe definir una lista no vacía en 'categories'")

    categories: List[CuratedCategory] = []
    seen_categories: Set[str] = set()
    seen_app_ids: Set[str] = set()

    for idx, raw_cat in enumerate(raw_categories):
        ctx = f"categories[{idx}]"
        if not isinstance(raw_cat, dict):
            raise CuratedCatalogError(f"{ctx}: cada categoría debe ser un objeto JSON")

        cat_name = _require_non_empty_str(raw_cat, "name", ctx)
        if cat_name in seen_categories:
            raise CuratedCatalogError(f"{ctx}: categoría duplicada '{cat_name}'")
        seen_categories.add(cat_name)

        raw_apps = raw_cat.get("apps")
        if not isinstance(raw_apps, list) or not raw_apps:
            raise CuratedCatalogError(f"Categoría '{cat_name}': 'apps' debe ser una lista no vacía")

        apps: List[CuratedApp] = []
        for app_idx, raw_app in enumerate(raw_apps):
            app_ctx = f"Categoría '{cat_name}' apps[{app_idx}]"
            if not isinstance(raw_app, dict):
                raise CuratedCatalogError(f"{app_ctx}: cada aplicación debe ser un objeto JSON")

            app_id = _require_non_empty_str(raw_app, "app_id", app_ctx)
            if not REVERSE_DNS_RE.match(app_id):
                raise CuratedCatalogError(
                    f"{app_ctx}: app_id '{app_id}' no cumple formato reverse DNS de Flathub"
                )
            if app_id in seen_app_ids:
                raise CuratedCatalogError(f"{app_ctx}: app_id duplicado '{app_id}'")
            seen_app_ids.add(app_id)

            name = _require_non_empty_str(raw_app, "name", app_ctx)
            summary = _require_non_empty_str(raw_app, "summary", app_ctx)
            license_str = _require_non_empty_str(raw_app, "license", app_ctx)

            verified = raw_app.get("verified")
            if not isinstance(verified, bool):
                raise CuratedCatalogError(f"{app_ctx}: el campo 'verified' debe ser booleano")

            apps.append(
                CuratedApp(
                    app_id=app_id,
                    name=name,
                    summary=summary,
                    license=license_str,
                    verified=verified,
                )
            )

        categories.append(CuratedCategory(name=cat_name, apps=tuple(apps)))

    return categories
