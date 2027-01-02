"""Otelax Quick Settings - Pure state, command builders, and LD_PRELOAD cleanup (no GTK)."""

from __future__ import annotations

import os
import re
import subprocess
from dataclasses import dataclass
from typing import Callable, Dict, List, Mapping, Optional, Sequence

Runner = Callable[[Sequence[str]], subprocess.CompletedProcess]


@dataclass(frozen=True)
class QuickSettingsState:
    wifi_connected: bool = False
    wifi_label: str = "Desconectado"
    bluetooth_powered: bool = False
    dark_mode: bool = True
    do_not_disturb: bool = False
    volume_percent: int = 50
    muted: bool = False
    brightness_percent: Optional[int] = None
    battery_text: str = ""
    vpn_active: bool = False
    airplane_mode: bool = False


def clean_subprocess_env(base_env: Optional[Mapping[str, str]] = None) -> Dict[str, str]:
    """Remove libgtk4-layer-shell from LD_PRELOAD before launching child apps."""
    env = dict(os.environ if base_env is None else base_env)
    raw = env.get("LD_PRELOAD", "")
    if not raw:
        return env
    tokens = [tok for tok in re.split(r"[:\s]+", raw.strip()) if tok]
    filtered = [tok for tok in tokens if "libgtk4-layer-shell" not in tok]
    if filtered:
        env["LD_PRELOAD"] = ":".join(filtered)
    else:
        env.pop("LD_PRELOAD", None)
    return env


def build_rfkill_airplane_command(enabled: bool) -> List[str]:
    return ["rfkill", "block" if enabled else "unblock", "all"]


def build_wifi_radio_command(enabled: bool) -> List[str]:
    return ["nmcli", "radio", "wifi", "on" if enabled else "off"]


def build_brightness_command(percent: int) -> List[str]:
    safe = max(5, min(100, int(percent)))
    return ["brightnessctl", "set", f"{safe}%"]


def build_volume_command(percent: int) -> List[str]:
    safe = max(0, min(150, int(percent)))
    return ["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{safe / 100.0:.2f}"]


def build_mic_mute_command() -> List[str]:
    return ["wpctl", "set-mute", "@DEFAULT_AUDIO_SOURCE@", "toggle"]


def build_sink_mute_command() -> List[str]:
    return ["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"]


def parse_brightness_output(stdout: str) -> Optional[int]:
    """Parse `brightnessctl -m` CSV output to extract brightness percentage."""
    line = (stdout or "").strip().splitlines()
    if not line:
        return None
    parts = line[0].split(",")
    if len(parts) < 4:
        return None
    raw = parts[3].strip().rstrip("%")
    try:
        return max(0, min(100, int(raw)))
    except ValueError:
        return None


def get_brightness_percent(runner: Optional[Runner] = None) -> Optional[int]:
    exec_fn = runner or (
        lambda cmd: subprocess.run(list(cmd), capture_output=True, text=True, check=False, timeout=5)
    )
    try:
        proc = exec_fn(["brightnessctl", "-m"])
    except (FileNotFoundError, OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    return parse_brightness_output(proc.stdout)


def parse_rfkill_soft_blocked(stdout: str) -> bool:
    """Return True if all listed radios are soft-blocked."""
    saw_radio = False
    for raw in (stdout or "").splitlines():
        s = raw.strip().lower()
        if "soft blocked:" in s:
            saw_radio = True
            if "soft blocked: no" in s:
                return False
    return saw_radio
