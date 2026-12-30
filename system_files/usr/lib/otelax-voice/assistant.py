"""Pure Spanish intent engine, recording/TTS command builders, and local STT adapter (no GTK)."""

from __future__ import annotations

import shutil
import subprocess
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional, Sequence, Tuple

SPANISH_WEEKDAYS: Tuple[str, ...] = (
    "lunes",
    "martes",
    "miércoles",
    "jueves",
    "viernes",
    "sábado",
    "domingo",
)

SPANISH_MONTHS: Tuple[str, ...] = (
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
)

Runner = Callable[[Sequence[str]], subprocess.CompletedProcess]


@dataclass(frozen=True)
class IntentResult:
    kind: str
    reply: str
    command: Tuple[str, ...] = ()
    requires_confirmation: bool = False


_APP_TRIGGERS: Tuple[Tuple[Tuple[str, ...], str, Tuple[str, ...]], ...] = (
    (("firefox", "navegador", "internet"), "Firefox", ("firefox",)),
    (("writer", "documento", "word"), "LibreOffice Writer", ("libreoffice", "--writer")),
    (("calc", "hoja de calculo", "excel"), "LibreOffice Calc", ("libreoffice", "--calc")),
    (("impress", "presentacion", "powerpoint"), "LibreOffice Impress", ("libreoffice", "--impress")),
    (("libreoffice", "oficina"), "LibreOffice", ("libreoffice",)),
    (("jajogua", "tienda", "flathub"), "JAJOGUA", ("jajogua",)),
    (("otelax panel", "ajustes", "configuracion", "panel"), "Otelax Panel", ("otelax-panel",)),
    (("terminal", "consola", "foot"), "Terminal", ("foot",)),
    (("archivos", "carpetas", "explorador", "thunar"), "Archivos", ("thunar",)),
    (("vscodium", "codium", "codigo", "editor"), "VSCodium", ("codium",)),
    (("steam", "juegos"), "Steam", ("steam",)),
    (("impresora", "impresoras"), "Impresoras", ("system-config-printer",)),
    (("menu", "aplicaciones"), "el menú de inicio", ("otelax-menu",)),
)


def _normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.strip().lower())
    ascii_text = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    cleaned = "".join(ch if ch.isalnum() or ch.isspace() else " " for ch in ascii_text)
    return " ".join(cleaned.split())


def parse_intent(text: str, now: Optional[datetime] = None) -> IntentResult:
    """Map a Spanish voice or text command to a safe whitelisted action."""
    norm = _normalize(text)
    if not norm:
        return IntentResult(
            kind="help",
            reply="No escuché ningún comando. ¿Qué aplicación deseas abrir o qué necesitas?",
        )

    # Greetings / help
    if norm in ("hola", "buenas", "ayuda", "que puedes hacer", "opciones"):
        return IntentResult(
            kind="help",
            reply="Hola, soy Otelax Voz. Puedo abrir Firefox, LibreOffice, JAJOGUA, Otelax Panel, Terminal, Steam, Impresoras, ajustar volumen o brillo y decirte la hora.",
        )

    # Power actions ALWAYS require explicit confirmation
    if any(w in norm for w in ("apagar", "apaga", "apagues")):
        return IntentResult(
            kind="power",
            reply="¿Confirmas que deseas apagar el equipo?",
            command=("systemctl", "poweroff"),
            requires_confirmation=True,
        )
    if any(w in norm for w in ("reiniciar", "reinicia", "reinicies")):
        return IntentResult(
            kind="power",
            reply="¿Confirmas que deseas reiniciar el equipo?",
            command=("systemctl", "reboot"),
            requires_confirmation=True,
        )
    if any(w in norm for w in ("suspender", "suspende", "dormir")):
        return IntentResult(
            kind="power",
            reply="¿Confirmas que deseas suspender el equipo?",
            command=("systemctl", "suspend"),
            requires_confirmation=True,
        )

    # Lock screen
    if any(w in norm for w in ("bloquear", "bloquea", "pantalla")):
        if "bloque" in norm:
            return IntentResult(
                kind="system",
                reply="Bloqueando la pantalla.",
                command=("hyprlock",),
            )

    # Time & Date
    current = now or datetime.now()
    if "hora" in norm:
        return IntentResult(
            kind="info",
            reply=f"Son las {current.hour:02d}:{current.minute:02d}.",
        )
    if "fecha" in norm or "que dia" in norm:
        day_name = SPANISH_WEEKDAYS[current.weekday()]
        month_name = SPANISH_MONTHS[current.month - 1]
        return IntentResult(
            kind="info",
            reply=f"Hoy es {day_name} {current.day} de {month_name} de {current.year}.",
        )

    # Volume controls
    if "volumen" in norm or "sonido" in norm or "silenci" in norm:
        if "silenci" in norm or "mute" in norm:
            return IntentResult(
                kind="volume",
                reply="Alternando silencio del audio.",
                command=("wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"),
            )
        if any(w in norm for w in ("subir", "sube", "mas", "aumentar", "alto")):
            return IntentResult(
                kind="volume",
                reply="Subiendo el volumen.",
                command=("wpctl", "set-volume", "-l", "1.5", "@DEFAULT_AUDIO_SINK@", "10%+"),
            )
        if any(w in norm for w in ("bajar", "baja", "menos", "reducir")):
            return IntentResult(
                kind="volume",
                reply="Bajando el volumen.",
                command=("wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", "10%-"),
            )

    # Brightness controls
    if "brillo" in norm:
        if any(w in norm for w in ("subir", "sube", "mas", "aumentar")):
            return IntentResult(
                kind="brightness",
                reply="Subiendo el brillo de la pantalla.",
                command=("brightnessctl", "set", "+10%"),
            )
        if any(w in norm for w in ("bajar", "baja", "menos", "reducir")):
            return IntentResult(
                kind="brightness",
                reply="Bajando el brillo de la pantalla.",
                command=("brightnessctl", "set", "10%-"),
            )

    # Open whitelisted applications
    open_verbs = ("abre", "abrir", "inicia", "iniciar", "lanza", "lanzar", "muestra", "ver", "quiero", "pon", "ir")
    wants_open = any(f" {v} " in f" {norm} " for v in open_verbs) or len(norm.split()) <= 2
    if wants_open:
        for keywords, display_name, cmd in _APP_TRIGGERS:
            if any(k in norm for k in keywords):
                return IntentResult(
                    kind="open_app",
                    reply=f"Abriendo {display_name}.",
                    command=cmd,
                )

    return IntentResult(
        kind="unknown",
        reply="No entendí esa orden. Prueba diciendo: 'abre Firefox', 'sube el volumen' o 'qué hora es'.",
    )


def build_record_command(out_wav: Path | str, seconds: int = 5) -> list[str]:
    safe_sec = max(1, min(30, int(seconds)))
    return [
        "timeout",
        f"{safe_sec}s",
        "pw-record",
        "--format=s16",
        "--rate=16000",
        "--channels=1",
        str(out_wav),
    ]


def build_tts_command(text: str) -> list[str]:
    clean = " ".join(text.split())
    return ["espeak-ng", "-v", "es-419", "-s", "160", clean]


def detect_local_stt_engine(which: Callable[[str], Optional[str]] = shutil.which) -> Optional[str]:
    for binary in ("whisper-cli", "whisper", "hex"):
        if which(binary):
            return binary
    return None


def transcribe_wav(
    wav_path: Path | str,
    runner: Optional[Runner] = None,
    which: Callable[[str], Optional[str]] = shutil.which,
) -> tuple[bool, str]:
    engine = detect_local_stt_engine(which=which)
    if engine is None:
        return (
            False,
            "No hay motor de transcripción local instalado (whisper-cli, whisper o hex). "
            "Puedes escribir tu orden aquí o instalar Whisper/Hex local.",
        )

    exec_fn = runner or (
        lambda cmd: subprocess.run(list(cmd), capture_output=True, text=True, check=False, timeout=60)
    )
    if engine == "whisper-cli":
        cmd = [engine, "-l", "es", "-nt", "-f", str(wav_path)]
    elif engine == "whisper":
        cmd = [engine, "--language", "es", "--output_format", "txt", str(wav_path)]
    else:
        cmd = [engine, "transcribe", str(wav_path)]

    try:
        proc = exec_fn(cmd)
    except (OSError, subprocess.SubprocessError) as exc:
        return (False, f"Error al ejecutar {engine}: {exc}")

    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip() or f"exit {proc.returncode}"
        return (False, f"Error en {engine}: {detail}")

    transcript = proc.stdout.strip()
    if not transcript:
        return (False, "No se detectó voz clara en la grabación.")
    return (True, transcript)
