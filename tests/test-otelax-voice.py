#!/usr/bin/env python3
"""Offline unit tests for Otelax Voz assistant logic (no GTK, no mic)."""

from __future__ import annotations

import subprocess
import sys
import unittest
from datetime import datetime
from pathlib import Path
from typing import Sequence

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "system_files" / "usr" / "lib" / "otelax-voice"))

import assistant  # noqa: E402


class TestOtelaxVoice(unittest.TestCase):
    def test_open_app_intents_in_spanish(self) -> None:
        cases = (
            ("Abre Firefox", ("firefox",)),
            ("por favor abrir LibreOffice Writer", ("libreoffice", "--writer")),
            ("iniciar calc", ("libreoffice", "--calc")),
            ("abre jajogua", ("jajogua",)),
            ("abre otelax panel", ("otelax-panel",)),
            ("abre la terminal", ("foot",)),
            ("quiero abrir steam", ("steam",)),
            ("abre impresoras", ("system-config-printer",)),
        )
        for text, expected_cmd in cases:
            res = assistant.parse_intent(text)
            self.assertEqual(res.kind, "open_app", msg=text)
            self.assertEqual(res.command, expected_cmd, msg=text)
            self.assertFalse(res.requires_confirmation)

    def test_volume_brightness_time_and_date(self) -> None:
        vol_up = assistant.parse_intent("sube el volumen")
        self.assertEqual(vol_up.command, ("wpctl", "set-volume", "-l", "1.5", "@DEFAULT_AUDIO_SINK@", "10%+"))

        vol_mute = assistant.parse_intent("silenciar audio")
        self.assertEqual(vol_mute.command, ("wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"))

        bright_down = assistant.parse_intent("baja el brillo")
        self.assertEqual(bright_down.command, ("brightnessctl", "set", "10%-"))

        sample_dt = datetime(2026, 12, 30, 15, 45)
        self.assertIn("15:45", assistant.parse_intent("qué hora es", now=sample_dt).reply)
        self.assertIn("miércoles 30 de diciembre de 2026", assistant.parse_intent("qué fecha es hoy", now=sample_dt).reply)

    def test_power_actions_require_confirmation(self) -> None:
        for text, expected in (
            ("apagar el equipo", ("systemctl", "poweroff")),
            ("reiniciar ahora", ("systemctl", "reboot")),
            ("suspender", ("systemctl", "suspend")),
        ):
            res = assistant.parse_intent(text)
            self.assertEqual(res.kind, "power")
            self.assertEqual(res.command, expected)
            self.assertTrue(res.requires_confirmation)

    def test_unknown_and_shell_injection_do_not_execute(self) -> None:
        res = assistant.parse_intent("ejecuta rm -rf / ; echo pwn")
        self.assertEqual(res.kind, "unknown")
        self.assertEqual(res.command, ())

    def test_record_tts_and_stt_helpers(self) -> None:
        rec = assistant.build_record_command("/tmp/a.wav", seconds=5)
        self.assertEqual(rec[0], "timeout")
        self.assertIn("pw-record", rec)

        tts = assistant.build_tts_command("Hola mundo")
        self.assertEqual(tts[:4], ["espeak-ng", "-v", "es-419", "-s"])

        ok_missing, msg_missing = assistant.transcribe_wav("/tmp/a.wav", which=lambda _b: None)
        self.assertFalse(ok_missing)
        self.assertIn("whisper", msg_missing.lower())

        def fake_runner(cmd: Sequence[str]) -> subprocess.CompletedProcess:
            self.assertEqual(cmd[0], "whisper-cli")
            return subprocess.CompletedProcess(list(cmd), 0, stdout="abre firefox\n", stderr="")

        ok, transcript = assistant.transcribe_wav(
            "/tmp/a.wav",
            runner=fake_runner,
            which=lambda b: "/usr/bin/whisper-cli" if b == "whisper-cli" else None,
        )
        self.assertTrue(ok)
        self.assertEqual(transcript, "abre firefox")


if __name__ == "__main__":
    unittest.main(verbosity=2)
