"""Otelax Panel - Pure Python parser and runner for /usr/bin/gpu-run (no GTK)."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from typing import Callable, Optional, Sequence

GPU_RUN_BIN = "/usr/bin/gpu-run"

Runner = Callable[[Sequence[str]], subprocess.CompletedProcess]


class GpuDetectError(RuntimeError):
    """Raised when gpu-run cannot be executed or returns unexpected output."""


@dataclass(frozen=True)
class GpuInfo:
    mode: str
    offload: str
    strategy: str
    summary: str
    is_hybrid: bool


MODE_SUMMARIES = {
    "intel": "GPU integrada Intel (única GPU)",
    "amd": "GPU AMD (única GPU)",
    "nvidia": "GPU NVIDIA (única GPU)",
    "hybrid-intel-nvidia": "Híbrido Intel + NVIDIA (descarga vía prime-run)",
    "hybrid-amd-nvidia": "Híbrido AMD + NVIDIA (descarga vía prime-run)",
    "hybrid-multi-nvidia": "Multi-GPU Intel/AMD + NVIDIA (descarga vía prime-run)",
    "hybrid-amd-intel": "Híbrido AMD + Intel (descarga vía DRI_PRIME)",
    "multi-amd": "Múltiples GPUs AMD (descarga vía DRI_PRIME)",
    "multi-intel": "Múltiples GPUs Intel (descarga vía DRI_PRIME)",
    "none": "No se detectó ninguna GPU compatible",
    "unknown": "GPU detectada (modo genérico)",
}


def parse_gpu_run_output(stdout: str) -> GpuInfo:
    """Parse stdout from `gpu-run` invoked without arguments."""
    mode = ""
    offload = ""
    for raw_line in (stdout or "").splitlines():
        line = raw_line.strip()
        if line.startswith("GPU mode:"):
            mode = line.split(":", 1)[1].strip()
        elif line.startswith("Offload:"):
            offload = line.split(":", 1)[1].strip()

    if not mode or not offload:
        raise GpuDetectError("Salida inesperada de gpu-run: faltan campos 'GPU mode' u 'Offload'.")

    if "prime-run" in offload:
        strategy = "prime-run"
    elif "DRI_PRIME=" in offload:
        strategy = "dri-prime"
    else:
        strategy = "passthrough"

    is_hybrid = mode.startswith("hybrid-") or mode.startswith("multi-")
    summary = MODE_SUMMARIES.get(mode, f"Modo detectado: {mode}")

    return GpuInfo(
        mode=mode,
        offload=offload,
        strategy=strategy,
        summary=summary,
        is_hybrid=is_hybrid,
    )


def _default_runner(cmd: Sequence[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        list(cmd),
        capture_output=True,
        text=True,
        check=False,
        timeout=15,
    )


def detect_gpu(
    runner: Optional[Runner] = None,
    gpu_run_bin: str = GPU_RUN_BIN,
) -> GpuInfo:
    """Execute gpu-run without arguments (unprivileged) and parse its output."""
    exec_fn = runner or _default_runner
    try:
        proc = exec_fn([gpu_run_bin])
    except FileNotFoundError as exc:
        raise GpuDetectError(f"No se encontró el binario {gpu_run_bin}.") from exc
    except OSError as exc:
        raise GpuDetectError(f"Error al ejecutar {gpu_run_bin}: {exc}") from exc

    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()
        raise GpuDetectError(f"gpu-run falló (código {proc.returncode}): {detail or 'sin detalles'}")

    return parse_gpu_run_output(proc.stdout)
