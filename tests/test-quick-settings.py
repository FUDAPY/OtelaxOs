#!/usr/bin/env python3
"""Offline unit tests for Otelax Quick Settings (Phase 8)."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PANEL_LIB = REPO_ROOT / "system_files" / "usr" / "lib" / "otelax-panel"
sys.path.insert(0, str(PANEL_LIB))

import quick_settings_model as qs  # noqa: E402


class TestQuickSettings(unittest.TestCase):
    def test_clean_env_and_command_builders(self) -> None:
        cleaned = qs.clean_subprocess_env(
            {"PATH": "/usr/bin", "LD_PRELOAD": "/usr/lib64/libgtk4-layer-shell.so.0"}
        )
        self.assertNotIn("LD_PRELOAD", cleaned)
        self.assertEqual(qs.build_rfkill_airplane_command(True), ["rfkill", "block", "all"])
        self.assertEqual(qs.build_wifi_radio_command(False), ["nmcli", "radio", "wifi", "off"])
        self.assertEqual(qs.build_brightness_command(80), ["brightnessctl", "set", "80%"])
        self.assertEqual(qs.build_volume_command(50), ["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", "0.50"])
        self.assertEqual(qs.build_mic_mute_command(), ["wpctl", "set-mute", "@DEFAULT_AUDIO_SOURCE@", "toggle"])

    def test_brightness_and_rfkill_parsers(self) -> None:
        self.assertEqual(qs.parse_brightness_output("intel_backlight,backlight,500,50%,1000"), 50)
        self.assertIsNone(qs.parse_brightness_output(""))
        self.assertTrue(qs.parse_rfkill_soft_blocked("0: phy0: Wireless LAN\n\tSoft blocked: yes\n"))
        self.assertFalse(qs.parse_rfkill_soft_blocked("0: phy0: Wireless LAN\n\tSoft blocked: no\n"))

    def test_waybar_and_containerfile_integration(self) -> None:
        wb = json.loads((REPO_ROOT / "system_files" / "etc" / "skel" / ".config" / "waybar" / "config.jsonc").read_text(encoding="utf-8"))
        self.assertEqual(wb["network"]["on-click"], "otelax-quick-settings")
        self.assertEqual(wb["bluetooth"]["on-click"], "otelax-quick-settings")
        self.assertEqual(wb["pulseaudio"]["on-click"], "otelax-quick-settings")
        self.assertEqual(wb["custom/panel"]["on-click"], "otelax-quick-settings")

        cf = (REPO_ROOT / "Containerfile").read_text(encoding="utf-8")
        self.assertIn("/usr/bin/otelax-quick-settings", cf)


if __name__ == "__main__":
    unittest.main(verbosity=2)
