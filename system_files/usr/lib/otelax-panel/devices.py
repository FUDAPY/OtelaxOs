"""Otelax Settings - Pure peripheral/hardware device discovery helpers (no GTK)."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, List, Optional, Sequence, Tuple

Runner = Callable[[Sequence[str]], subprocess.CompletedProcess]


@dataclass(frozen=True)
class UsbDevice:
    bus: str
    device: str
    usb_id: str
    description: str


@dataclass(frozen=True)
class ConnectedDevicesSummary:
    usb: Tuple[UsbDevice, ...] = ()
    thunderbolt: Tuple[str, ...] = ()
    cameras: Tuple[str, ...] = ()
    gamepads: Tuple[str, ...] = ()


def _default_runner(cmd: Sequence[str]) -> subprocess.CompletedProcess:
    return subprocess.run(list(cmd), capture_output=True, text=True, check=False, timeout=10)


def parse_lsusb_output(stdout: str) -> List[UsbDevice]:
    """Parse standard `lsusb` output lines."""
    devices: List[UsbDevice] = []
    for raw in (stdout or "").splitlines():
        parts = raw.strip().split(None, 6)
        if len(parts) < 7 or parts[0] != "Bus":
            continue
        bus = parts[1]
        dev = parts[3].rstrip(":")
        usb_id = parts[5]
        desc = parts[6].strip()
        if "root hub" in desc.lower():
            continue
        devices.append(UsbDevice(bus=bus, device=dev, usb_id=usb_id, description=desc))
    return devices


def parse_boltctl_list(stdout: str) -> List[str]:
    """Parse device names from `boltctl list` output."""
    names: List[str] = []
    for raw in (stdout or "").splitlines():
        s = raw.strip()
        if s.startswith("●") or s.startswith("o") or s.startswith("*"):
            parts = s.split(None, 1)
            if len(parts) == 2 and parts[1].strip():
                names.append(parts[1].strip())
    return names


def list_cameras(dev_dir: Path = Path("/dev")) -> Tuple[str, ...]:
    if not dev_dir.is_dir():
        return ()
    return tuple(sorted(p.name for p in dev_dir.glob("video*")))


def list_gamepads(input_dir: Path = Path("/dev/input")) -> Tuple[str, ...]:
    if not input_dir.is_dir():
        return ()
    return tuple(sorted(p.name for p in input_dir.glob("js*")))


def collect_connected_devices(
    runner: Optional[Runner] = None,
    dev_dir: Path = Path("/dev"),
    input_dir: Path = Path("/dev/input"),
) -> ConnectedDevicesSummary:
    exec_fn = runner or _default_runner
    usb: List[UsbDevice] = []
    try:
        proc = exec_fn(["lsusb"])
        if proc.returncode == 0:
            usb = parse_lsusb_output(proc.stdout)
    except (FileNotFoundError, OSError, subprocess.SubprocessError):
        pass

    tb: List[str] = []
    try:
        proc = exec_fn(["boltctl", "list"])
        if proc.returncode == 0:
            tb = parse_boltctl_list(proc.stdout)
    except (FileNotFoundError, OSError, subprocess.SubprocessError):
        pass

    return ConnectedDevicesSummary(
        usb=tuple(usb),
        thunderbolt=tuple(tb),
        cameras=list_cameras(dev_dir=dev_dir),
        gamepads=list_gamepads(input_dir=input_dir),
    )
