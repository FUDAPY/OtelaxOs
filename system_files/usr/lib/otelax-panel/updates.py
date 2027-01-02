"""Otelax Panel - Pure Python bootc updates & Antigravity Hub status backend (no GTK)."""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence

BOOTC_BIN = "bootc"
PKEXEC_BIN = "pkexec"

STABLE_IMAGE_REF = "ghcr.io/fudapy/otelaxos:stable"
TESTING_IMAGE_REF = "ghcr.io/fudapy/otelaxos:testing"

CHANNEL_REFS: Dict[str, str] = {
    "stable": STABLE_IMAGE_REF,
    "testing": TESTING_IMAGE_REF,
}

ANTIGRAVITY_BIN = Path("/usr/bin/antigravity-hub")
ANTIGRAVITY_VERSION_FILE = Path("/var/opt/antigravity/.version")

IMAGE_REF_RE = re.compile(r"^[A-Za-z0-9._/@:-]+$")

Runner = Callable[[Sequence[str]], subprocess.CompletedProcess]


class UpdatesError(RuntimeError):
    """Base error for system updates operations."""


class BootcNotFoundError(UpdatesError):
    """Raised when bootc or pkexec is missing."""


class BootcStatusError(UpdatesError):
    """Raised when bootc status JSON cannot be obtained or parsed."""


class BootcActionError(UpdatesError):
    """Raised when a privileged bootc switch/rollback operation fails."""


@dataclass(frozen=True)
class BootcStatus:
    booted_image: str
    booted_digest: str
    channel: str
    staged_image: Optional[str] = None
    rollback_image: Optional[str] = None


@dataclass(frozen=True)
class AntigravityStatus:
    installed: bool
    version: Optional[str]
    binary_path: str


def _extract_deployment_image(slot: object) -> Optional[str]:
    if not isinstance(slot, dict):
        return None
    image_obj = slot.get("image")
    if isinstance(image_obj, dict):
        inner = image_obj.get("image")
        if isinstance(inner, dict):
            ref = inner.get("image")
            if isinstance(ref, str) and ref.strip():
                return ref.strip()
        elif isinstance(inner, str) and inner.strip():
            return inner.strip()
    return None


def _extract_deployment_digest(slot: object) -> str:
    if not isinstance(slot, dict):
        return ""
    image_obj = slot.get("image")
    if isinstance(image_obj, dict):
        digest = image_obj.get("imageDigest")
        if isinstance(digest, str):
            return digest.strip()
    return ""


def _infer_channel(image_ref: str) -> str:
    lowered = image_ref.lower()
    if lowered.endswith(":stable"):
        return "stable"
    if lowered.endswith(":testing"):
        return "testing"
    return "custom"


def parse_bootc_status_json(raw_json: str) -> BootcStatus:
    """Parse `bootc status --json` output into a typed BootcStatus."""
    try:
        data = json.loads(raw_json)
    except json.JSONDecodeError as exc:
        raise BootcStatusError(f"JSON inválido en bootc status: {exc}") from exc

    if not isinstance(data, dict):
        raise BootcStatusError("Respuesta inesperada de bootc status: se esperaba un objeto JSON.")

    status = data.get("status")
    if not isinstance(status, dict) or not isinstance(status.get("booted"), dict):
        raise BootcStatusError("El sistema no reporta un despliegue activo en 'status.booted'.")

    booted = status["booted"]
    booted_image = _extract_deployment_image(booted)
    if not booted_image:
        spec = data.get("spec")
        if isinstance(spec, dict) and isinstance(spec.get("image"), dict):
            spec_ref = spec["image"].get("image")
            if isinstance(spec_ref, str) and spec_ref.strip():
                booted_image = spec_ref.strip()

    if not booted_image:
        raise BootcStatusError("No se pudo determinar la imagen activa en bootc status.")

    booted_digest = _extract_deployment_digest(booted)
    staged_image = _extract_deployment_image(status.get("staged"))
    rollback_image = _extract_deployment_image(status.get("rollback"))

    return BootcStatus(
        booted_image=booted_image,
        booted_digest=booted_digest,
        channel=_infer_channel(booted_image),
        staged_image=staged_image,
        rollback_image=rollback_image,
    )


def build_switch_command(channel_or_ref: str) -> List[str]:
    """Build a privileged `pkexec bootc switch <ref>` command."""
    target = CHANNEL_REFS.get(channel_or_ref.strip().lower(), channel_or_ref.strip())
    if not target or not IMAGE_REF_RE.match(target):
        raise ValueError(f"Referencia de imagen bootc inválida: '{channel_or_ref}'")
    return [PKEXEC_BIN, BOOTC_BIN, "switch", target]


def build_rollback_command() -> List[str]:
    """Build a privileged `pkexec bootc rollback` command."""
    return [PKEXEC_BIN, BOOTC_BIN, "rollback"]


def build_upgrade_command() -> List[str]:
    """Build a privileged `pkexec bootc upgrade` command."""
    return [PKEXEC_BIN, BOOTC_BIN, "upgrade"]


def run_bootc_upgrade(runner: Optional[Runner] = None) -> str:
    """Execute `pkexec bootc upgrade` (caller must confirm with user first)."""
    cmd = build_upgrade_command()
    exec_fn = runner or _default_runner
    try:
        proc = exec_fn(cmd)
    except FileNotFoundError as exc:
        raise BootcNotFoundError("No se encontró 'pkexec' o 'bootc' en el sistema.") from exc
    except OSError as exc:
        raise BootcActionError(f"Error al ejecutar actualización: {exc}") from exc

    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()
        raise BootcActionError(f"Error al actualizar el sistema: {detail or f'código {proc.returncode}'}")

    return (proc.stdout or "Actualización completada o sin cambios nuevos.").strip()


def _default_runner(cmd: Sequence[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        list(cmd),
        capture_output=True,
        text=True,
        check=False,
        timeout=600,
    )


def get_bootc_status(runner: Optional[Runner] = None) -> BootcStatus:
    """Query `bootc status --json` without root."""
    exec_fn = runner or _default_runner
    try:
        proc = exec_fn([BOOTC_BIN, "status", "--json"])
    except FileNotFoundError as exc:
        raise BootcNotFoundError("No se encontró el binario 'bootc' en el sistema.") from exc
    except OSError as exc:
        raise BootcStatusError(f"Error al ejecutar bootc status: {exc}") from exc

    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()
        raise BootcStatusError(f"bootc status falló (código {proc.returncode}): {detail or 'sin detalles'}")

    return parse_bootc_status_json(proc.stdout)


def run_bootc_switch(channel_or_ref: str, runner: Optional[Runner] = None) -> str:
    """Execute `pkexec bootc switch <ref>` (caller must confirm with user first)."""
    cmd = build_switch_command(channel_or_ref)
    exec_fn = runner or _default_runner
    try:
        proc = exec_fn(cmd)
    except FileNotFoundError as exc:
        raise BootcNotFoundError("No se encontró 'pkexec' o 'bootc' en el sistema.") from exc
    except OSError as exc:
        raise BootcActionError(f"Error al ejecutar cambio de imagen: {exc}") from exc

    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()
        raise BootcActionError(f"Error al cambiar de imagen: {detail or f'código {proc.returncode}'}")

    return (proc.stdout or "Cambio de imagen programado para el próximo reinicio.").strip()


def run_bootc_rollback(runner: Optional[Runner] = None) -> str:
    """Execute `pkexec bootc rollback` (caller must confirm with user first)."""
    cmd = build_rollback_command()
    exec_fn = runner or _default_runner
    try:
        proc = exec_fn(cmd)
    except FileNotFoundError as exc:
        raise BootcNotFoundError("No se encontró 'pkexec' o 'bootc' en el sistema.") from exc
    except OSError as exc:
        raise BootcActionError(f"Error al ejecutar rollback: {exc}") from exc

    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()
        raise BootcActionError(f"Error al ejecutar rollback: {detail or f'código {proc.returncode}'}")

    return (proc.stdout or "Rollback programado para el próximo reinicio.").strip()


def get_antigravity_status(
    bin_path: Path = ANTIGRAVITY_BIN,
    version_file: Path = ANTIGRAVITY_VERSION_FILE,
) -> AntigravityStatus:
    """Inspect local Antigravity Hub installation without root."""
    installed = bin_path.exists()
    version: Optional[str] = None
    if installed and version_file.is_file():
        try:
            text = version_file.read_text(encoding="utf-8").strip()
            if text:
                version = text
        except OSError:
            version = None

    return AntigravityStatus(
        installed=installed,
        version=version,
        binary_path=str(bin_path),
    )
