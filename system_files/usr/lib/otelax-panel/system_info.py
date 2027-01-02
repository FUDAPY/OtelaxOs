"""Otelax Panel - Pure input settings, date/time, and system-info helpers (no GTK)."""

from __future__ import annotations

import getpass
import grp
import json
import os
import platform
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, List, Optional, Sequence, Tuple

DEFAULT_INPUT_PATH = Path.home() / ".config" / "otelax-panel" / "input.json"
VALID_KB_LAYOUTS = ("latam", "es", "us")
VALID_ACCEL_PROFILES = ("adaptive", "flat")
TIMEZONE_RE = re.compile(r"^[A-Za-z0-9_+-]+(?:/[A-Za-z0-9_+-]+)*$")

COMMON_TIMEZONES: Tuple[str, ...] = (
    "America/Asuncion",
    "America/Argentina/Buenos_Aires",
    "America/Sao_Paulo",
    "America/Santiago",
    "America/Bogota",
    "America/Mexico_City",
    "Europe/Madrid",
    "UTC",
)

Runner = Callable[[Sequence[str]], subprocess.CompletedProcess]


@dataclass(frozen=True)
class InputSettings:
    kb_layout: str = "latam"
    pointer_sensitivity: float = 0.0
    accel_profile: str = "adaptive"
    natural_scroll: bool = True
    left_handed: bool = False


@dataclass(frozen=True)
class DateTimeStatus:
    timezone: str
    ntp_enabled: bool
    local_time: str = ""


@dataclass(frozen=True)
class SystemInfo:
    os_name: str
    kernel: str
    cpu_model: str
    ram_total_gib: float
    username: str
    has_sudo: bool
    printers: Tuple[str, ...] = ()


def _clamp_sensitivity(value: float) -> float:
    return round(max(-1.0, min(1.0, float(value))), 2)


def load_input_settings(path: Optional[Path | str] = None) -> InputSettings:
    target = Path(path) if path is not None else DEFAULT_INPUT_PATH
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return InputSettings()
    if not isinstance(data, dict):
        return InputSettings()

    kb_layout = data.get("kb_layout", "latam")
    if kb_layout not in VALID_KB_LAYOUTS:
        kb_layout = "latam"

    raw_sens = data.get("pointer_sensitivity", 0.0)
    try:
        pointer_sensitivity = _clamp_sensitivity(raw_sens) if not isinstance(raw_sens, bool) else 0.0
    except (TypeError, ValueError):
        pointer_sensitivity = 0.0

    accel_profile = data.get("accel_profile", "adaptive")
    if accel_profile not in VALID_ACCEL_PROFILES:
        accel_profile = "adaptive"

    natural_scroll = data.get("natural_scroll", True)
    if not isinstance(natural_scroll, bool):
        natural_scroll = True

    left_handed = data.get("left_handed", False)
    if not isinstance(left_handed, bool):
        left_handed = False

    return InputSettings(
        kb_layout=kb_layout,
        pointer_sensitivity=pointer_sensitivity,
        accel_profile=accel_profile,
        natural_scroll=natural_scroll,
        left_handed=left_handed,
    )


def save_input_settings(settings: InputSettings, path: Optional[Path | str] = None) -> None:
    if settings.kb_layout not in VALID_KB_LAYOUTS:
        raise ValueError(f"Distribución de teclado inválida: '{settings.kb_layout}'")
    if settings.accel_profile not in VALID_ACCEL_PROFILES:
        raise ValueError(f"Perfil de aceleración inválido: '{settings.accel_profile}'")
    sens = _clamp_sensitivity(settings.pointer_sensitivity)
    target = Path(path) if path is not None else DEFAULT_INPUT_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "kb_layout": settings.kb_layout,
        "pointer_sensitivity": sens,
        "accel_profile": settings.accel_profile,
        "natural_scroll": bool(settings.natural_scroll),
        "left_handed": bool(settings.left_handed),
    }
    target.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def build_kb_layout_command(layout: str) -> List[str]:
    if layout not in VALID_KB_LAYOUTS:
        raise ValueError(f"Distribución de teclado inválida: '{layout}'")
    return ["hyprctl", "keyword", "input:kb_layout", layout]


def build_sensitivity_command(value: float) -> List[str]:
    if isinstance(value, bool):
        raise ValueError("La sensibilidad del puntero debe ser numérica.")
    fval = float(value)
    if fval < -1.0 or fval > 1.0:
        raise ValueError(f"Sensibilidad fuera de rango (-1.0 a 1.0): {fval}")
    return ["hyprctl", "keyword", "input:sensitivity", f"{fval:.2f}"]


def build_accel_profile_command(profile: str) -> List[str]:
    if profile not in VALID_ACCEL_PROFILES:
        raise ValueError(f"Perfil de aceleración inválido: '{profile}'")
    return ["hyprctl", "keyword", "input:accel_profile", profile]


def build_natural_scroll_command(enabled: bool) -> List[str]:
    return ["hyprctl", "keyword", "input:touchpad:natural_scroll", "true" if enabled else "false"]


def build_left_handed_command(enabled: bool) -> List[str]:
    return ["hyprctl", "keyword", "input:left_handed", "true" if enabled else "false"]


def _default_runner(cmd: Sequence[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        list(cmd),
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )


def _safe_run(cmd: Sequence[str], runner: Optional[Runner] = None) -> None:
    exec_fn = runner or _default_runner
    try:
        exec_fn(cmd)
    except (FileNotFoundError, OSError, subprocess.SubprocessError):
        pass


def apply_saved_input_settings(
    path: Optional[Path | str] = None,
    runner: Optional[Runner] = None,
) -> InputSettings:
    settings = load_input_settings(path)
    _safe_run(build_kb_layout_command(settings.kb_layout), runner=runner)
    _safe_run(build_sensitivity_command(settings.pointer_sensitivity), runner=runner)
    _safe_run(build_accel_profile_command(settings.accel_profile), runner=runner)
    _safe_run(build_natural_scroll_command(settings.natural_scroll), runner=runner)
    _safe_run(build_left_handed_command(settings.left_handed), runner=runner)
    return settings


def parse_timedatectl_show(output: str) -> DateTimeStatus:
    values: dict[str, str] = {}
    for line in output.splitlines():
        if "=" in line:
            key, val = line.split("=", 1)
            values[key.strip()] = val.strip()
    tz = values.get("Timezone", "") or "UTC"
    ntp_raw = values.get("NTP", "").lower()
    ntp_enabled = ntp_raw in ("yes", "true", "1")
    local_time = values.get("TimeUSec", "") or values.get("LocalTime", "")
    return DateTimeStatus(timezone=tz, ntp_enabled=ntp_enabled, local_time=local_time)


def get_datetime_status(runner: Optional[Runner] = None) -> DateTimeStatus:
    exec_fn = runner or _default_runner
    try:
        proc = exec_fn(
            [
                "timedatectl",
                "show",
                "--property=Timezone",
                "--property=NTP",
                "--property=TimeUSec",
            ]
        )
    except (FileNotFoundError, OSError, subprocess.SubprocessError):
        return DateTimeStatus(timezone="UTC", ntp_enabled=False, local_time="")
    if proc.returncode != 0:
        return DateTimeStatus(timezone="UTC", ntp_enabled=False, local_time="")
    return parse_timedatectl_show(proc.stdout)


def build_set_timezone_command(timezone: str) -> List[str]:
    clean_tz = timezone.strip()
    if not clean_tz or not TIMEZONE_RE.match(clean_tz) or ".." in clean_tz:
        raise ValueError(f"Zona horaria inválida: '{timezone}'")
    return ["pkexec", "timedatectl", "set-timezone", clean_tz]


def build_set_ntp_command(enabled: bool) -> List[str]:
    return ["pkexec", "timedatectl", "set-ntp", "true" if enabled else "false"]


def run_set_timezone(timezone: str, runner: Optional[Runner] = None) -> subprocess.CompletedProcess:
    exec_fn = runner or _default_runner
    return exec_fn(build_set_timezone_command(timezone))


def run_set_ntp(enabled: bool, runner: Optional[Runner] = None) -> subprocess.CompletedProcess:
    exec_fn = runner or _default_runner
    return exec_fn(build_set_ntp_command(enabled))


COMMON_LOCALES: Tuple[str, ...] = (
    "es_PY.UTF-8",
    "es_AR.UTF-8",
    "es_ES.UTF-8",
    "es_MX.UTF-8",
    "en_US.UTF-8",
)
LOCALE_RE = re.compile(r"^[a-z]{2}_[A-Z]{2}\.UTF-8$")


def parse_localectl_status(stdout: str) -> str:
    for raw in (stdout or "").splitlines():
        s = raw.strip()
        if "LANG=" in s:
            for token in s.split():
                if token.startswith("LANG="):
                    return token.split("=", 1)[1].strip()
    return "es_PY.UTF-8"


def get_locale_status(runner: Optional[Runner] = None) -> str:
    exec_fn = runner or _default_runner
    try:
        proc = exec_fn(["localectl", "status"])
    except (FileNotFoundError, OSError, subprocess.SubprocessError):
        return "es_PY.UTF-8"
    if proc.returncode != 0:
        return "es_PY.UTF-8"
    return parse_localectl_status(proc.stdout)


def build_set_locale_command(locale: str) -> List[str]:
    clean = locale.strip()
    if not LOCALE_RE.match(clean):
        raise ValueError(f"Idioma/región inválido: '{locale}'")
    return ["pkexec", "localectl", "set-locale", f"LANG={clean}"]


def _read_os_pretty_name(os_release_path: Path) -> str:
    try:
        for line in os_release_path.read_text(encoding="utf-8").splitlines():
            if line.startswith("PRETTY_NAME="):
                return line.split("=", 1)[1].strip().strip('"')
    except OSError:
        pass
    return "Otelax OS"


def _read_cpu_model(cpuinfo_path: Path) -> str:
    try:
        for line in cpuinfo_path.read_text(encoding="utf-8").splitlines():
            if line.lower().startswith("model name") and ":" in line:
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or "Desconocido"


def _read_ram_gib(meminfo_path: Path) -> float:
    try:
        for line in meminfo_path.read_text(encoding="utf-8").splitlines():
            if line.startswith("MemTotal:"):
                parts = line.split()
                if len(parts) >= 2:
                    kb = int(parts[1])
                    return round(kb / (1024 * 1024), 1)
    except (OSError, ValueError):
        pass
    return 0.0


def _detect_user_has_sudo(username: str) -> bool:
    try:
        if os.geteuid() == 0:
            return True
    except AttributeError:
        pass
    try:
        user_groups = {g.gr_name for g in grp.getgrall() if username in g.gr_mem}
        return "wheel" in user_groups or "sudo" in user_groups
    except (OSError, KeyError):
        return False


def _list_printers(runner: Optional[Runner] = None) -> Tuple[str, ...]:
    exec_fn = runner or _default_runner
    try:
        proc = exec_fn(["lpstat", "-p"])
    except (FileNotFoundError, OSError, subprocess.SubprocessError):
        return ()
    if proc.returncode != 0:
        return ()
    printers: List[str] = []
    for line in proc.stdout.splitlines():
        parts = line.strip().split()
        if len(parts) >= 2 and parts[0].lower() in ("printer", "impresora"):
            printers.append(parts[1])
    return tuple(printers)


def collect_system_info(
    os_release_path: Path = Path("/etc/os-release"),
    cpuinfo_path: Path = Path("/proc/cpuinfo"),
    meminfo_path: Path = Path("/proc/meminfo"),
    runner: Optional[Runner] = None,
) -> SystemInfo:
    username = getpass.getuser()
    return SystemInfo(
        os_name=_read_os_pretty_name(os_release_path),
        kernel=platform.release(),
        cpu_model=_read_cpu_model(cpuinfo_path),
        ram_total_gib=_read_ram_gib(meminfo_path),
        username=username,
        has_sudo=_detect_user_has_sudo(username),
        printers=_list_printers(runner=runner),
    )
