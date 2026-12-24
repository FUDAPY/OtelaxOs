"""Otelax Panel - Pure Python backend for PipeWire/wpctl, Hyprland monitors, and Bluetooth."""

from __future__ import annotations

import json
import math
import re
import subprocess
from dataclasses import dataclass
from typing import Callable, List, Optional, Sequence, Set, Tuple, Union

WPCTL_BIN = "wpctl"
HYPRCTL_BIN = "hyprctl"
BLUETOOTHCTL_BIN = "bluetoothctl"

MONITOR_NAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")
MAC_RE = re.compile(r"^[0-9A-Fa-f]{2}(:[0-9A-Fa-f]{2}){5}$")
WPCTL_NODE_RE = re.compile(
    r"^\s*(?P<default>\*)?\s*(?P<id>\d+)\.\s+(?P<name>[^\[]+?)\s*(?:\[vol:\s*(?P<vol>\d+(?:\.\d+)?)(?P<muted>\s+MUTED)?\s*\])?\s*$"
)
BT_DEVICE_RE = re.compile(r"^Device\s+(?P<mac>[0-9A-Fa-f]{2}(?::[0-9A-Fa-f]{2}){5})\s+(?P<name>.+?)\s*$")

Runner = Callable[[Sequence[str]], subprocess.CompletedProcess]


class DisplayAudioError(RuntimeError):
    """Base error for display, audio, and Bluetooth operations."""


class WpctlNotFoundError(DisplayAudioError):
    """Raised when wpctl is not installed."""


class HyprctlNotFoundError(DisplayAudioError):
    """Raised when hyprctl is not installed."""


class HyprlandUnavailableError(DisplayAudioError):
    """Raised when no active Hyprland session is reachable."""


class BluetoothctlNotFoundError(DisplayAudioError):
    """Raised when bluetoothctl is not installed."""


@dataclass(frozen=True)
class AudioNode:
    node_id: int
    name: str
    volume: float
    muted: bool
    is_default: bool
    kind: str  # "sink" or "source"


@dataclass(frozen=True)
class AudioStatus:
    sinks: Tuple[AudioNode, ...]
    sources: Tuple[AudioNode, ...]
    default_sink: Optional[AudioNode] = None
    default_source: Optional[AudioNode] = None


@dataclass(frozen=True)
class MonitorInfo:
    name: str
    width: int
    height: int
    refresh_rate: float
    scale: float
    x: int
    y: int
    focused: bool
    disabled: bool = False


@dataclass(frozen=True)
class BluetoothDevice:
    mac: str
    name: str
    connected: bool = False


@dataclass(frozen=True)
class BluetoothStatus:
    powered: bool
    devices: Tuple[BluetoothDevice, ...]


def _default_runner(cmd: Sequence[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        list(cmd),
        capture_output=True,
        text=True,
        check=False,
        timeout=15,
    )


def _validate_node_id(node_id: int) -> int:
    if not isinstance(node_id, int) or isinstance(node_id, bool) or node_id <= 0:
        raise ValueError(f"ID de nodo de audio inválido: {node_id!r}")
    return node_id


def _validate_volume(volume: float) -> float:
    if not isinstance(volume, (int, float)) or isinstance(volume, bool):
        raise ValueError(f"Volumen inválido: {volume!r}")
    val = float(volume)
    if not math.isfinite(val) or val < 0.0 or val > 1.5:
        raise ValueError(f"El volumen debe estar entre 0.0 y 1.5: {volume!r}")
    return val


def _validate_monitor_name(name: str) -> str:
    cleaned = (name or "").strip()
    if not cleaned or not MONITOR_NAME_RE.match(cleaned):
        raise ValueError(f"Nombre de monitor inválido: '{name}'")
    return cleaned


def _validate_mac(mac: str) -> str:
    cleaned = (mac or "").strip()
    if not MAC_RE.match(cleaned):
        raise ValueError(f"Dirección MAC Bluetooth inválida: '{mac}'")
    return cleaned.upper()


# ---------------------------------------------------------------------------
# Audio (wpctl)
# ---------------------------------------------------------------------------


def parse_wpctl_status(stdout: str) -> AudioStatus:
    """Parse `wpctl status` output to extract Audio sinks and sources."""
    section = ""
    subsection = ""
    sinks: List[AudioNode] = []
    sources: List[AudioNode] = []

    for raw_line in (stdout or "").splitlines():
        cleaned = raw_line.replace("│", " ").replace("├─", " ").replace("└─", " ").strip()
        if not cleaned:
            continue

        if cleaned in ("Audio", "Video", "Settings"):
            section = cleaned
            subsection = ""
            continue

        if section != "Audio":
            continue

        if cleaned.startswith("Sinks:"):
            subsection = "sink"
            continue
        if cleaned.startswith("Sources:"):
            subsection = "source"
            continue
        if cleaned.endswith(":"):
            subsection = ""
            continue

        if subsection not in ("sink", "source"):
            continue

        match = WPCTL_NODE_RE.match(cleaned)
        if not match:
            continue

        node_id = int(match.group("id"))
        name = match.group("name").strip()
        vol_str = match.group("vol")
        volume = float(vol_str) if vol_str is not None else 0.0
        muted = bool(match.group("muted"))
        is_default = bool(match.group("default"))

        node = AudioNode(
            node_id=node_id,
            name=name,
            volume=volume,
            muted=muted,
            is_default=is_default,
            kind=subsection,
        )
        if subsection == "sink":
            sinks.append(node)
        else:
            sources.append(node)

    default_sink = next((n for n in sinks if n.is_default), None)
    default_source = next((n for n in sources if n.is_default), None)
    return AudioStatus(
        sinks=tuple(sinks),
        sources=tuple(sources),
        default_sink=default_sink,
        default_source=default_source,
    )


def build_wpctl_set_volume_cmd(node_id: int, volume: float) -> List[str]:
    nid = _validate_node_id(node_id)
    val = _validate_volume(volume)
    return [WPCTL_BIN, "set-volume", str(nid), f"{val:.2f}"]


def build_wpctl_set_mute_cmd(node_id: int, muted: Union[bool, str]) -> List[str]:
    nid = _validate_node_id(node_id)
    if isinstance(muted, bool):
        arg = "1" if muted else "0"
    elif isinstance(muted, str) and muted in ("0", "1", "toggle"):
        arg = muted
    else:
        raise ValueError(f"Estado mute inválido: {muted!r}")
    return [WPCTL_BIN, "set-mute", str(nid), arg]


def build_wpctl_set_default_cmd(node_id: int) -> List[str]:
    nid = _validate_node_id(node_id)
    return [WPCTL_BIN, "set-default", str(nid)]


def _run_wpctl(cmd: Sequence[str], runner: Optional[Runner] = None) -> subprocess.CompletedProcess:
    exec_fn = runner or _default_runner
    try:
        proc = exec_fn(cmd)
    except FileNotFoundError as exc:
        raise WpctlNotFoundError("No se encontró 'wpctl' (WirePlumber) en el sistema.") from exc
    except OSError as exc:
        raise DisplayAudioError(f"Error al ejecutar wpctl: {exc}") from exc

    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()
        raise DisplayAudioError(f"wpctl falló (código {proc.returncode}): {detail or 'sin detalles'}")
    return proc


def get_audio_status(runner: Optional[Runner] = None) -> AudioStatus:
    proc = _run_wpctl([WPCTL_BIN, "status"], runner=runner)
    return parse_wpctl_status(proc.stdout)


def set_audio_volume(node_id: int, volume: float, runner: Optional[Runner] = None) -> None:
    _run_wpctl(build_wpctl_set_volume_cmd(node_id, volume), runner=runner)


def set_audio_mute(node_id: int, muted: Union[bool, str], runner: Optional[Runner] = None) -> None:
    _run_wpctl(build_wpctl_set_mute_cmd(node_id, muted), runner=runner)


def set_default_audio_node(node_id: int, runner: Optional[Runner] = None) -> None:
    _run_wpctl(build_wpctl_set_default_cmd(node_id), runner=runner)


# ---------------------------------------------------------------------------
# Display (hyprctl)
# ---------------------------------------------------------------------------


def parse_hyprctl_monitors_json(raw_json: str) -> List[MonitorInfo]:
    """Parse `hyprctl monitors -j` JSON output."""
    try:
        data = json.loads(raw_json)
    except json.JSONDecodeError as exc:
        raise DisplayAudioError(f"JSON inválido de hyprctl monitors: {exc}") from exc

    if not isinstance(data, list):
        raise DisplayAudioError("Respuesta inesperada de hyprctl monitors: se esperaba una lista.")

    monitors: List[MonitorInfo] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        name = item.get("name")
        if not isinstance(name, str) or not name.strip():
            continue
        monitors.append(
            MonitorInfo(
                name=name.strip(),
                width=int(item.get("width", 0)),
                height=int(item.get("height", 0)),
                refresh_rate=float(item.get("refreshRate", 0.0)),
                scale=float(item.get("scale", 1.0)),
                x=int(item.get("x", 0)),
                y=int(item.get("y", 0)),
                focused=bool(item.get("focused", False)),
                disabled=bool(item.get("disabled", False)),
            )
        )
    return monitors


def build_hyprctl_monitor_cmd(
    name: str,
    width: int,
    height: int,
    refresh_rate: float,
    x: int = 0,
    y: int = 0,
    scale: float = 1.0,
) -> List[str]:
    mon_name = _validate_monitor_name(name)
    if not isinstance(width, int) or isinstance(width, bool) or width <= 0:
        raise ValueError(f"Ancho de monitor inválido: {width!r}")
    if not isinstance(height, int) or isinstance(height, bool) or height <= 0:
        raise ValueError(f"Alto de monitor inválido: {height!r}")
    if not isinstance(refresh_rate, (int, float)) or isinstance(refresh_rate, bool):
        raise ValueError(f"Frecuencia de refresco inválida: {refresh_rate!r}")
    hz = float(refresh_rate)
    if not math.isfinite(hz) or hz <= 0.0:
        raise ValueError(f"Frecuencia de refresco inválida: {refresh_rate!r}")
    if not isinstance(x, int) or isinstance(x, bool) or not isinstance(y, int) or isinstance(y, bool):
        raise ValueError("La posición del monitor debe expresarse en enteros.")
    if not isinstance(scale, (int, float)) or isinstance(scale, bool):
        raise ValueError(f"Escala de monitor inválida: {scale!r}")
    sc = float(scale)
    if not math.isfinite(sc) or sc < 0.25 or sc > 4.0:
        raise ValueError(f"La escala del monitor debe estar entre 0.25 y 4.0: {scale!r}")

    spec = f"{mon_name},{width}x{height}@{hz:.2f},{x}x{y},{sc:.2f}"
    return [HYPRCTL_BIN, "keyword", "monitor", spec]


def _run_hyprctl(cmd: Sequence[str], runner: Optional[Runner] = None) -> subprocess.CompletedProcess:
    exec_fn = runner or _default_runner
    try:
        proc = exec_fn(cmd)
    except FileNotFoundError as exc:
        raise HyprctlNotFoundError("No se encontró 'hyprctl' en el sistema.") from exc
    except OSError as exc:
        raise DisplayAudioError(f"Error al ejecutar hyprctl: {exc}") from exc

    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()
        raise HyprlandUnavailableError(
            f"No hay una sesión de Hyprland activa: {detail or f'código {proc.returncode}'}"
        )
    return proc


def get_monitors(runner: Optional[Runner] = None) -> List[MonitorInfo]:
    proc = _run_hyprctl([HYPRCTL_BIN, "monitors", "-j"], runner=runner)
    return parse_hyprctl_monitors_json(proc.stdout)


def apply_monitor_config(
    name: str,
    width: int,
    height: int,
    refresh_rate: float,
    x: int = 0,
    y: int = 0,
    scale: float = 1.0,
    runner: Optional[Runner] = None,
) -> None:
    cmd = build_hyprctl_monitor_cmd(name, width, height, refresh_rate, x=x, y=y, scale=scale)
    _run_hyprctl(cmd, runner=runner)


# ---------------------------------------------------------------------------
# Bluetooth (bluetoothctl)
# ---------------------------------------------------------------------------


def parse_bluetoothctl_show(stdout: str) -> bool:
    """Return True if the Bluetooth controller reports `Powered: yes`."""
    for raw_line in (stdout or "").splitlines():
        line = raw_line.strip()
        if line.startswith("Powered:"):
            return line.split(":", 1)[1].strip().lower() == "yes"
    return False


def parse_bluetoothctl_devices(
    stdout: str,
    connected_macs: Optional[Set[str]] = None,
) -> List[BluetoothDevice]:
    connected_upper = {m.upper() for m in (connected_macs or set())}
    devices: List[BluetoothDevice] = []
    for raw_line in (stdout or "").splitlines():
        match = BT_DEVICE_RE.match(raw_line.strip())
        if not match:
            continue
        mac = match.group("mac").upper()
        name = match.group("name").strip()
        devices.append(BluetoothDevice(mac=mac, name=name, connected=mac in connected_upper))
    return devices


def build_bluetooth_power_cmd(enabled: bool) -> List[str]:
    return [BLUETOOTHCTL_BIN, "power", "on" if enabled else "off"]


def build_bluetooth_connect_cmd(mac: str, connect: bool = True) -> List[str]:
    clean_mac = _validate_mac(mac)
    return [BLUETOOTHCTL_BIN, "connect" if connect else "disconnect", clean_mac]


def _run_bluetoothctl(cmd: Sequence[str], runner: Optional[Runner] = None) -> subprocess.CompletedProcess:
    exec_fn = runner or _default_runner
    try:
        proc = exec_fn(cmd)
    except FileNotFoundError as exc:
        raise BluetoothctlNotFoundError("No se encontró 'bluetoothctl' (bluez) en el sistema.") from exc
    except OSError as exc:
        raise DisplayAudioError(f"Error al ejecutar bluetoothctl: {exc}") from exc

    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()
        raise DisplayAudioError(f"bluetoothctl falló (código {proc.returncode}): {detail or 'sin detalles'}")
    return proc


def get_bluetooth_status(runner: Optional[Runner] = None) -> BluetoothStatus:
    show_proc = _run_bluetoothctl([BLUETOOTHCTL_BIN, "show"], runner=runner)
    powered = parse_bluetoothctl_show(show_proc.stdout)
    paired_proc = _run_bluetoothctl([BLUETOOTHCTL_BIN, "devices", "Paired"], runner=runner)
    conn_proc = _run_bluetoothctl([BLUETOOTHCTL_BIN, "devices", "Connected"], runner=runner)
    connected_macs = {d.mac for d in parse_bluetoothctl_devices(conn_proc.stdout)}
    devices = parse_bluetoothctl_devices(paired_proc.stdout, connected_macs=connected_macs)
    return BluetoothStatus(powered=powered, devices=tuple(devices))


def set_bluetooth_power(enabled: bool, runner: Optional[Runner] = None) -> None:
    _run_bluetoothctl(build_bluetooth_power_cmd(enabled), runner=runner)


def set_bluetooth_device_connected(
    mac: str,
    connect: bool = True,
    runner: Optional[Runner] = None,
) -> None:
    _run_bluetoothctl(build_bluetooth_connect_cmd(mac, connect=connect), runner=runner)
