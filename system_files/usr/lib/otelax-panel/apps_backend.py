"""Otelax Settings - Pure Applications, defaults, autostart, and Flatpak backend (no GTK)."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

Runner = Callable[[Sequence[str]], subprocess.CompletedProcess]

DEFAULT_MIMES: Tuple[Tuple[str, str], ...] = (
    ("Navegador web", "x-scheme-handler/https"),
    ("Administrador de archivos", "inode/directory"),
    ("Visor de imágenes", "image/png"),
    ("Editor de texto", "text/plain"),
)


@dataclass(frozen=True)
class FlatpakAppInfo:
    app_id: str
    name: str
    scope: str  # "user" or "system"


def _default_runner(cmd: Sequence[str]) -> subprocess.CompletedProcess:
    return subprocess.run(list(cmd), capture_output=True, text=True, check=False, timeout=15)


def parse_flatpak_list_output(stdout: str, scope: str) -> List[FlatpakAppInfo]:
    items: List[FlatpakAppInfo] = []
    for raw in (stdout or "").splitlines():
        parts = raw.split("\t")
        if len(parts) < 2:
            continue
        name, app_id = parts[0].strip(), parts[1].strip()
        if app_id:
            items.append(FlatpakAppInfo(app_id=app_id, name=name or app_id, scope=scope))
    return items


def list_flatpak_apps(runner: Optional[Runner] = None) -> Tuple[FlatpakAppInfo, ...]:
    exec_fn = runner or _default_runner
    results: List[FlatpakAppInfo] = []
    for scope in ("user", "system"):
        try:
            proc = exec_fn(["flatpak", "list", f"--{scope}", "--app", "--columns=name,application"])
        except (FileNotFoundError, OSError, subprocess.SubprocessError):
            continue
        if proc.returncode == 0:
            results.extend(parse_flatpak_list_output(proc.stdout, scope))
    results.sort(key=lambda a: a.name.lower())
    return tuple(results)


def get_default_apps(runner: Optional[Runner] = None) -> Dict[str, str]:
    exec_fn = runner or _default_runner
    defaults: Dict[str, str] = {}
    for label, mime in DEFAULT_MIMES:
        try:
            proc = exec_fn(["xdg-mime", "query", "default", mime])
        except (FileNotFoundError, OSError, subprocess.SubprocessError):
            defaults[label] = "No configurado"
            continue
        val = (proc.stdout or "").strip() if proc.returncode == 0 else ""
        defaults[label] = val[:-8] if val.endswith(".desktop") else (val or "No configurado")
    return defaults


def list_autostart_entries(autostart_dir: Optional[Path] = None) -> Tuple[str, ...]:
    target = autostart_dir or (Path.home() / ".config" / "autostart")
    if not target.is_dir():
        return ()
    return tuple(sorted(p.stem for p in target.glob("*.desktop") if p.is_file()))


def parse_flatpak_permissions(stdout: str) -> Tuple[str, ...]:
    perms: List[str] = []
    for raw in (stdout or "").splitlines():
        s = raw.strip()
        if s and not s.startswith("["):
            perms.append(s)
    return tuple(perms[:20])
