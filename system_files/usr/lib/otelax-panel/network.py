"""Otelax OS Control Panel - Network & Wi-Fi backend over nmcli (no GTK dependency)."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from typing import Callable, List, Optional, Sequence

NMCLI_BIN = "nmcli"
SUPPORTED_DEVICE_TYPES = frozenset({"ethernet", "wifi"})

Runner = Callable[[Sequence[str]], subprocess.CompletedProcess]


class NetworkError(Exception):
    """Base error for network operations."""


class NmcliNotFoundError(NetworkError):
    """Raised when the nmcli binary is not installed or not in PATH."""


class NoWifiAdapterError(NetworkError):
    """Raised when no Wi-Fi adapter is present on the system."""


class InvalidPasswordError(NetworkError):
    """Raised when Wi-Fi authentication fails due to an invalid or missing password."""


class NetworkConnectionError(NetworkError):
    """Raised when a connection or disconnection operation fails."""


@dataclass(frozen=True)
class WifiNetwork:
    ssid: str
    signal: int
    security: str
    in_use: bool

    @property
    def is_secured(self) -> bool:
        sec = self.security.strip()
        return bool(sec) and sec != "--"


@dataclass(frozen=True)
class NetworkDevice:
    device: str
    device_type: str
    state: str
    connection: str


def _default_runner(cmd: Sequence[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        list(cmd),
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )


def _run_nmcli(args: Sequence[str], runner: Optional[Runner] = None) -> subprocess.CompletedProcess:
    exec_fn = runner or _default_runner
    try:
        return exec_fn([NMCLI_BIN, *args])
    except FileNotFoundError as exc:
        raise NmcliNotFoundError(
            "No se encontró 'nmcli'. Verifica que NetworkManager esté instalado."
        ) from exc


def split_terse_line(line: str) -> List[str]:
    """Split an nmcli --terse line on unescaped ':' preserving '\\:' and '\\\\'."""
    fields: List[str] = []
    buf: List[str] = []
    escaped = False
    for ch in line:
        if escaped:
            buf.append(ch)
            escaped = False
        elif ch == "\\":
            escaped = True
        elif ch == ":":
            fields.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    if escaped:
        buf.append("\\")
    fields.append("".join(buf))
    return fields


def parse_device_status(output: str) -> List[NetworkDevice]:
    """Parse output of `nmcli -t -f DEVICE,TYPE,STATE,CONNECTION device status`."""
    devices: List[NetworkDevice] = []
    for raw_line in output.splitlines():
        if not raw_line.strip():
            continue
        parts = split_terse_line(raw_line)
        if len(parts) < 4:
            continue
        device, dev_type, state, connection = parts[0], parts[1], parts[2], parts[3]
        if dev_type not in SUPPORTED_DEVICE_TYPES:
            continue
        devices.append(
            NetworkDevice(
                device=device.strip(),
                device_type=dev_type.strip(),
                state=state.strip(),
                connection="" if connection.strip() == "--" else connection.strip(),
            )
        )
    return devices


def parse_wifi_list(output: str) -> List[WifiNetwork]:
    """Parse output of `nmcli -t -f IN-USE,SSID,SIGNAL,SECURITY device wifi list`."""
    networks: List[WifiNetwork] = []
    for raw_line in output.splitlines():
        if not raw_line.strip():
            continue
        parts = split_terse_line(raw_line)
        if len(parts) < 4:
            continue
        in_use_raw, ssid, signal_raw, security_raw = parts[0], parts[1], parts[2], parts[3]
        if not ssid or ssid == "--":
            continue
        try:
            signal = max(0, min(100, int(signal_raw.strip())))
        except ValueError:
            continue
        security = "" if security_raw.strip() == "--" else security_raw.strip()
        networks.append(
            WifiNetwork(
                ssid=ssid,
                signal=signal,
                security=security,
                in_use=(in_use_raw.strip() == "*"),
            )
        )
    return networks


def get_device_status(runner: Optional[Runner] = None) -> List[NetworkDevice]:
    """Return Ethernet and Wi-Fi device statuses managed by NetworkManager."""
    proc = _run_nmcli(["-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "device", "status"], runner=runner)
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip() or f"exit code {proc.returncode}"
        raise NetworkConnectionError(f"Error al consultar dispositivos de red: {detail}")
    return parse_device_status(proc.stdout)


def _ensure_wifi_adapter(runner: Optional[Runner] = None) -> None:
    devices = get_device_status(runner=runner)
    if not any(dev.device_type == "wifi" for dev in devices):
        raise NoWifiAdapterError("No se detectó ningún adaptador Wi-Fi disponible.")


def list_wifi_networks(rescan: bool = False, runner: Optional[Runner] = None) -> List[WifiNetwork]:
    """List visible Wi-Fi networks after confirming a Wi-Fi adapter exists."""
    _ensure_wifi_adapter(runner=runner)
    args = ["-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY", "device", "wifi", "list"]
    if rescan:
        args.extend(["--rescan", "yes"])
    proc = _run_nmcli(args, runner=runner)
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip() or f"exit code {proc.returncode}"
        raise NetworkConnectionError(f"Error al listar redes Wi-Fi: {detail}")
    return parse_wifi_list(proc.stdout)


def _is_password_error(message: str) -> bool:
    lower = message.lower()
    patterns = (
        "secrets were required",
        "no secrets",
        "invalid password",
        "authentication",
        "wrong password",
        "802-11-wireless-security.psk",
        "property is invalid",
    )
    return any(p in lower for p in patterns)


def connect_wifi(
    ssid: str,
    password: Optional[str] = None,
    runner: Optional[Runner] = None,
) -> None:
    """Connect to a Wi-Fi network by SSID (open or protected)."""
    if not ssid or not ssid.strip():
        raise NetworkConnectionError("El SSID no puede estar vacío.")
    _ensure_wifi_adapter(runner=runner)

    args = ["device", "wifi", "connect", ssid]
    if password is not None and password != "":
        args.extend(["password", password])

    proc = _run_nmcli(args, runner=runner)
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip() or f"exit code {proc.returncode}"
        if _is_password_error(detail):
            raise InvalidPasswordError(f"Contraseña incorrecta o requerida para '{ssid}': {detail}")
        raise NetworkConnectionError(f"No se pudo conectar a '{ssid}': {detail}")


def disconnect_device(device: str, runner: Optional[Runner] = None) -> None:
    """Disconnect an active network device (Ethernet or Wi-Fi)."""
    if not device or not device.strip():
        raise NetworkConnectionError("El nombre de dispositivo no puede estar vacío.")
    proc = _run_nmcli(["device", "disconnect", device], runner=runner)
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip() or f"exit code {proc.returncode}"
        raise NetworkConnectionError(f"No se pudo desconectar '{device}': {detail}")
