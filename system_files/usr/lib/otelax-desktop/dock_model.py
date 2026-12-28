"""Pure data model and loader for the Otelax OS bottom dock (no GTK)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

DEFAULT_PINNED_PATH = Path.home() / ".config" / "otelax-dock" / "pinned.json"


@dataclass(frozen=True)
class DockItem:
    item_id: str
    label: str
    icon: str
    command: tuple[str, ...]


DEFAULT_PINNED_ITEMS: tuple[DockItem, ...] = (
    DockItem("apps", "Aplicaciones", "view-app-grid-symbolic", ("fuzzel",)),
    DockItem("files", "Archivos", "system-file-manager", ("thunar",)),
    DockItem("terminal", "Terminal", "utilities-terminal", ("foot",)),
    DockItem("editor", "VSCodium", "vscodium", ("codium",)),
    DockItem("store", "JAJOGUA", "system-software-install", ("jajogua",)),
    DockItem("panel", "Otelax Panel", "preferences-system", ("otelax-panel",)),
    DockItem("steam", "Steam", "steam", ("steam",)),
)


def _validate_item(raw: object) -> DockItem | None:
    if not isinstance(raw, dict):
        return None
    item_id = raw.get("id")
    label = raw.get("label")
    icon = raw.get("icon")
    command = raw.get("command")
    if not all(isinstance(v, str) and v.strip() for v in (item_id, label, icon)):
        return None
    if not isinstance(command, list) or not command:
        return None
    if not all(isinstance(part, str) and part.strip() for part in command):
        return None
    return DockItem(
        item_id=item_id.strip(),
        label=label.strip(),
        icon=icon.strip(),
        command=tuple(command),
    )


def parse_pinned_items(raw_items: Iterable[object]) -> tuple[DockItem, ...]:
    items: list[DockItem] = []
    seen_ids: set[str] = set()
    for entry in raw_items:
        item = _validate_item(entry)
        if item is None or item.item_id in seen_ids:
            continue
        seen_ids.add(item.item_id)
        items.append(item)
    return tuple(items)


def load_pinned_items(path: Path | str | None = None) -> tuple[DockItem, ...]:
    target = Path(path) if path is not None else DEFAULT_PINNED_PATH
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return DEFAULT_PINNED_ITEMS
    if not isinstance(data, list):
        return DEFAULT_PINNED_ITEMS
    items = parse_pinned_items(data)
    return items if items else DEFAULT_PINNED_ITEMS
