"""Otelax Settings - Centralized Polkit runner with allowlist and 0600 audit log (no GTK)."""

from __future__ import annotations

import datetime
import getpass
import json
import os
import subprocess
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence

ALLOWED_BINARIES = frozenset(
    {
        "bootc",
        "timedatectl",
        "localectl",
        "useradd",
        "usermod",
        "passwd",
        "firewall-cmd",
        "systemctl",
    }
)

DEFAULT_AUDIT_LOG = Path.home() / ".local" / "state" / "otelax-settings" / "audit.log"
Runner = Callable[[Sequence[str]], subprocess.CompletedProcess]


def _default_runner(cmd: Sequence[str]) -> subprocess.CompletedProcess:
    return subprocess.run(list(cmd), capture_output=True, text=True, check=False, timeout=600)


def validate_privileged_args(args: Sequence[str]) -> List[str]:
    clean = [str(a) for a in args]
    if not clean:
        raise ValueError("La lista de argumentos privilegiados no puede estar vacía.")
    binary = Path(clean[0]).name
    if binary not in ALLOWED_BINARIES:
        raise ValueError(f"Binario no permitido para ejecución Polkit: '{binary}'")
    if clean[0] != binary:
        raise ValueError(f"Use solo el nombre de binario permitido sin ruta: '{clean[0]}'")
    return clean


def append_audit_event(
    action_id: str,
    result: str,
    exit_code: int,
    summary: str,
    audit_path: Optional[Path] = None,
) -> None:
    """Append a sanitized JSONL entry to the 0600 user audit log (never log secrets)."""
    target = Path(audit_path) if audit_path is not None else DEFAULT_AUDIT_LOG
    target.parent.mkdir(parents=True, exist_ok=True)
    entry: Dict[str, object] = {
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "action_id": str(action_id)[:80],
        "user": getpass.getuser(),
        "result": str(result)[:32],
        "exit_code": int(exit_code),
        "summary": str(summary)[:200],
    }
    line = json.dumps(entry, ensure_ascii=False) + "\n"
    fd = os.open(str(target), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        os.write(fd, line.encode("utf-8"))
    finally:
        os.close(fd)


def read_audit_events(limit: int = 20, audit_path: Optional[Path] = None) -> List[Dict[str, object]]:
    target = Path(audit_path) if audit_path is not None else DEFAULT_AUDIT_LOG
    if not target.is_file():
        return []
    try:
        lines = target.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    events: List[Dict[str, object]] = []
    for raw in reversed(lines[-max(1, int(limit)):]):
        try:
            obj = json.loads(raw)
        except ValueError:
            continue
        if isinstance(obj, dict):
            events.append(obj)
    return events


def run_pkexec(
    action_id: str,
    args: Sequence[str],
    summary: str,
    *,
    runner: Optional[Runner] = None,
    audit_path: Optional[Path] = None,
) -> subprocess.CompletedProcess:
    """Execute an allowlisted command via pkexec and record a sanitized audit event."""
    valid_args = validate_privileged_args(args)
    cmd = ["pkexec", *valid_args]
    exec_fn = runner or _default_runner
    try:
        proc = exec_fn(cmd)
    except FileNotFoundError:
        append_audit_event(action_id, "error", 127, f"{summary} (pkexec no encontrado)", audit_path)
        raise
    except OSError as exc:
        append_audit_event(action_id, "error", 1, f"{summary}: {exc}", audit_path)
        raise

    if proc.returncode == 0:
        status = "ok"
    elif proc.returncode == 126:
        status = "cancelled"
    elif proc.returncode == 127:
        status = "denied"
    else:
        status = "error"
    append_audit_event(action_id, status, proc.returncode, summary, audit_path)
    return proc
