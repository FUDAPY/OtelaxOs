"""Otelax Settings - Pure Privacy & Security status backend (no GTK)."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import accounts_backend
import devices
import network
import polkit_runner

Runner = Callable[[Sequence[str]], subprocess.CompletedProcess]


@dataclass(frozen=True)
class SecuritySummary:
    firewall_state: str
    ssh_state: str
    admin_users: Tuple[str, ...]
    cameras_count: int
    audit_events: Tuple[Dict[str, object], ...] = ()


def _default_runner(cmd: Sequence[str]) -> subprocess.CompletedProcess:
    return subprocess.run(list(cmd), capture_output=True, text=True, check=False, timeout=10)


def get_ssh_state(runner: Optional[Runner] = None) -> str:
    exec_fn = runner or _default_runner
    try:
        proc = exec_fn(["systemctl", "is-active", "sshd.service"])
    except (FileNotFoundError, OSError, subprocess.SubprocessError):
        return "desconocido"
    val = (proc.stdout or "").strip()
    return val if val else "inactivo"


def collect_security_summary(
    runner: Optional[Runner] = None,
    audit_path: Optional[Path] = None,
) -> SecuritySummary:
    fw = network.get_firewall_state(runner=runner)
    ssh = get_ssh_state(runner=runner)
    admins = tuple(a.username for a in accounts_backend.list_local_accounts() if a.is_admin)
    cams = devices.list_cameras()
    events = tuple(polkit_runner.read_audit_events(limit=15, audit_path=audit_path))
    return SecuritySummary(
        firewall_state=fw,
        ssh_state=ssh,
        admin_users=admins,
        cameras_count=len(cams),
        audit_events=events,
    )
