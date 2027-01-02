"""Otelax Settings - Pure storage, battery/power, DND, and workspace helpers (no GTK)."""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from typing import Callable, List, Optional, Sequence, Tuple

Runner = Callable[[Sequence[str]], subprocess.CompletedProcess]


@dataclass(frozen=True)
class StorageVolume:
    name: str
    mountpoint: str
    size_gib: float
    used_gib: float
    use_percent: int
    fstype: str = ""


@dataclass(frozen=True)
class BatteryStatus:
    present: bool
    percentage: int = 0
    state: str = "desktop"


@dataclass(frozen=True)
class WorkspaceInfo:
    workspace_id: int
    name: str
    windows: int


def _default_runner(cmd: Sequence[str]) -> subprocess.CompletedProcess:
    return subprocess.run(list(cmd), capture_output=True, text=True, check=False, timeout=10)


def parse_df_output(stdout: str) -> List[StorageVolume]:
    """Parse `df -B1 -P -T` output skipping virtual/tiny filesystems."""
    volumes: List[StorageVolume] = []
    seen_mounts: set[str] = set()
    skip_fs = {"tmpfs", "devtmpfs", "squashfs", "overlay", "efivarfs", "proc", "sysfs", "cgroup2"}
    for line in (stdout or "").splitlines()[1:]:
        parts = line.split()
        if len(parts) < 7:
            continue
        dev, fstype, total_s, used_s, _avail_s, pct_s, mount = parts[:7]
        if fstype.lower() in skip_fs or mount in seen_mounts:
            continue
        try:
            total = int(total_s)
            used = int(used_s)
            pct = int(pct_s.rstrip("%"))
        except ValueError:
            continue
        if total < 100 * 1024 * 1024:
            continue
        seen_mounts.add(mount)
        volumes.append(
            StorageVolume(
                name=dev,
                mountpoint=mount,
                size_gib=round(total / (1024**3), 1),
                used_gib=round(used / (1024**3), 1),
                use_percent=max(0, min(100, pct)),
                fstype=fstype,
            )
        )
    return volumes


def get_storage_volumes(runner: Optional[Runner] = None) -> Tuple[StorageVolume, ...]:
    exec_fn = runner or _default_runner
    try:
        proc = exec_fn(["df", "-B1", "-P", "-T"])
    except (FileNotFoundError, OSError, subprocess.SubprocessError):
        return ()
    if proc.returncode != 0:
        return ()
    return tuple(parse_df_output(proc.stdout))


def parse_upower_battery(stdout: str) -> BatteryStatus:
    """Parse `upower -i <battery>` output."""
    if not (stdout or "").strip():
        return BatteryStatus(present=False)
    pct = 0
    state = "unknown"
    has_battery = False
    for line in stdout.splitlines():
        s = line.strip().lower()
        if s.startswith("percentage:"):
            raw = s.split(":", 1)[1].strip().rstrip("%")
            try:
                pct = max(0, min(100, int(round(float(raw)))))
                has_battery = True
            except ValueError:
                pass
        elif s.startswith("state:"):
            state = s.split(":", 1)[1].strip()
    return BatteryStatus(present=has_battery, percentage=pct, state=state if has_battery else "desktop")


def get_battery_status(runner: Optional[Runner] = None) -> BatteryStatus:
    exec_fn = runner or _default_runner
    try:
        enum_proc = exec_fn(["upower", "-e"])
    except (FileNotFoundError, OSError, subprocess.SubprocessError):
        return BatteryStatus(present=False)
    if enum_proc.returncode != 0:
        return BatteryStatus(present=False)
    bat_dev = next((ln.strip() for ln in enum_proc.stdout.splitlines() if "BAT" in ln or "battery" in ln.lower()), "")
    if not bat_dev:
        return BatteryStatus(present=False)
    try:
        info_proc = exec_fn(["upower", "-i", bat_dev])
    except (FileNotFoundError, OSError, subprocess.SubprocessError):
        return BatteryStatus(present=False)
    if info_proc.returncode != 0:
        return BatteryStatus(present=False)
    return parse_upower_battery(info_proc.stdout)


def parse_hyprctl_workspaces(stdout: str) -> List[WorkspaceInfo]:
    """Parse `hyprctl workspaces -j` output."""
    try:
        data = json.loads(stdout)
    except (TypeError, ValueError):
        return []
    if not isinstance(data, list):
        return []
    workspaces: List[WorkspaceInfo] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        try:
            ws_id = int(item.get("id", 0))
            windows = int(item.get("windows", 0))
        except (TypeError, ValueError):
            continue
        name = str(item.get("name", ws_id))
        workspaces.append(WorkspaceInfo(workspace_id=ws_id, name=name, windows=max(0, windows)))
    workspaces.sort(key=lambda w: w.workspace_id)
    return workspaces


def get_workspaces(runner: Optional[Runner] = None) -> Tuple[WorkspaceInfo, ...]:
    exec_fn = runner or _default_runner
    try:
        proc = exec_fn(["hyprctl", "workspaces", "-j"])
    except (FileNotFoundError, OSError, subprocess.SubprocessError):
        return ()
    if proc.returncode != 0:
        return ()
    return tuple(parse_hyprctl_workspaces(proc.stdout))


def build_mako_dnd_command(enabled: bool) -> List[str]:
    return ["makoctl", "mode", "-a" if enabled else "-r", "do-not-disturb"]


def set_do_not_disturb(enabled: bool, runner: Optional[Runner] = None) -> bool:
    exec_fn = runner or _default_runner
    try:
        proc = exec_fn(build_mako_dnd_command(enabled))
        return proc.returncode == 0
    except (FileNotFoundError, OSError, subprocess.SubprocessError):
        return False


def build_power_profile_command(profile: str) -> List[str]:
    if profile not in ("power-saver", "balanced", "performance"):
        raise ValueError(f"Perfil de energía inválido: '{profile}'")
    return ["powerprofilesctl", "set", profile]


def set_power_profile(profile: str, runner: Optional[Runner] = None) -> bool:
    cmd = build_power_profile_command(profile)
    exec_fn = runner or _default_runner
    try:
        proc = exec_fn(cmd)
        return proc.returncode == 0
    except (FileNotFoundError, OSError, subprocess.SubprocessError):
        return False
