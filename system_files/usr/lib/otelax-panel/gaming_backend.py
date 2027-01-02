"""Otelax Settings - Pure Gaming & GPU stack status helper (no GTK)."""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from typing import Optional, Tuple

import devices
import gpu_parse


@dataclass(frozen=True)
class GamingStatus:
    steam_installed: bool
    gamemode_installed: bool
    mangohud_installed: bool
    gpu_summary: str
    gpu_strategy: str
    gamepads: Tuple[str, ...] = ()


def collect_gaming_status(
    which_fn=shutil.which,
    gpu_runner=None,
) -> GamingStatus:
    steam_ok = bool(which_fn("steam"))
    gamemode_ok = bool(which_fn("gamemoderun"))
    mangohud_ok = bool(which_fn("mangohud"))
    gpu_summary = "No disponible"
    gpu_strategy = "passthrough"
    try:
        gpu: Optional[gpu_parse.GpuInfo] = gpu_parse.detect_gpu(runner=gpu_runner)
        if gpu is not None:
            gpu_summary = gpu.summary
            gpu_strategy = gpu.strategy
    except gpu_parse.GpuDetectError as exc:
        gpu_summary = str(exc)

    return GamingStatus(
        steam_installed=steam_ok,
        gamemode_installed=gamemode_ok,
        mangohud_installed=mangohud_ok,
        gpu_summary=gpu_summary,
        gpu_strategy=gpu_strategy,
        gamepads=devices.list_gamepads(),
    )
