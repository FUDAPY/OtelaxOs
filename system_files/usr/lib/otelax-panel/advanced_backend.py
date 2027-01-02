"""Otelax Settings - Pure Advanced Tools backend (services, logs, dev tools; no GTK)."""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from typing import Callable, List, Optional, Sequence, Tuple

Runner = Callable[[Sequence[str]], subprocess.CompletedProcess]


@dataclass(frozen=True)
class ServiceUnit:
    unit: str
    active: str
    sub: str
    description: str


def _default_runner(cmd: Sequence[str]) -> subprocess.CompletedProcess:
    return subprocess.run(list(cmd), capture_output=True, text=True, check=False, timeout=10)


def parse_systemctl_units(stdout: str) -> List[ServiceUnit]:
    units: List[ServiceUnit] = []
    for raw in (stdout or "").splitlines():
        parts = raw.strip().split(None, 4)
        if len(parts) < 4:
            continue
        unit, _load, active, sub = parts[:4]
        desc = parts[4] if len(parts) >= 5 else ""
        if not unit.endswith(".service"):
            continue
        units.append(ServiceUnit(unit=unit, active=active, sub=sub, description=desc))
    return units


def list_key_services(runner: Optional[Runner] = None) -> Tuple[ServiceUnit, ...]:
    exec_fn = runner or _default_runner
    try:
        proc = exec_fn(
            [
                "systemctl",
                "list-units",
                "--type=service",
                "--no-pager",
                "--no-legend",
                "NetworkManager.service",
                "bluetooth.service",
                "cups.service",
                "greetd.service",
                "podman.socket",
                "avahi-daemon.service",
            ]
        )
    except (FileNotFoundError, OSError, subprocess.SubprocessError):
        return ()
    if proc.returncode != 0 and not proc.stdout:
        return ()
    return tuple(parse_systemctl_units(proc.stdout))


def get_recent_journal_lines(lines: int = 30, runner: Optional[Runner] = None) -> Tuple[str, ...]:
    safe_n = max(1, min(100, int(lines)))
    exec_fn = runner or _default_runner
    try:
        proc = exec_fn(["journalctl", "-n", str(safe_n), "--no-pager", "-p", "warning"])
    except (FileNotFoundError, OSError, subprocess.SubprocessError):
        return ()
    if proc.returncode != 0:
        return ()
    return tuple(ln for ln in (proc.stdout or "").splitlines() if ln.strip())


def detect_dev_tools(which_fn=shutil.which) -> Tuple[Tuple[str, bool], ...]:
    tools = ("git", "podman", "codium", "python3", "node", "rustc", "go", "gcc")
    return tuple((tool, bool(which_fn(tool))) for tool in tools)
