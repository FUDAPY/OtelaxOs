#!/usr/bin/env python3
"""Offline unit tests for Otelax Panel Display, Audio, and Bluetooth backend."""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path
from typing import List, Sequence

REPO_ROOT = Path(__file__).resolve().parent.parent
PANEL_LIB = REPO_ROOT / "system_files" / "usr" / "lib" / "otelax-panel"

sys.path.insert(0, str(PANEL_LIB))

import display_audio  # noqa: E402

SAMPLE_WPCTL_STATUS = """PipeWire 'pipewire-0' [1.6.12, user@otelax]
Audio
 ├─ Devices:
 │      44. Built-in Audio [alsa]
 │
 ├─ Sinks:
 │  *   48. Built-in Audio Analog Stereo        [vol: 0.65]
 │      52. HDMI / DisplayPort Output           [vol: 1.00 MUTED]
 │
 ├─ Sources:
 │  *   49. Built-in Audio Analog Stereo        [vol: 0.80]
 │      55. USB Microphone                      [vol: 0.40 MUTED]
 │
 └─ Streams:

Video
 ├─ Sinks:
 │      61. Dummy video node
"""


class TestDisplayAudioWpctl(unittest.TestCase):
    def test_parse_wpctl_status_extracts_sinks_sources_and_defaults(self) -> None:
        status = display_audio.parse_wpctl_status(SAMPLE_WPCTL_STATUS)
        self.assertEqual(len(status.sinks), 2)
        self.assertEqual(len(status.sources), 2)

        self.assertIsNotNone(status.default_sink)
        assert status.default_sink is not None
        self.assertEqual(status.default_sink.node_id, 48)
        self.assertAlmostEqual(status.default_sink.volume, 0.65)
        self.assertFalse(status.default_sink.muted)

        hdmi = status.sinks[1]
        self.assertEqual(hdmi.node_id, 52)
        self.assertTrue(hdmi.muted)
        self.assertFalse(hdmi.is_default)

        self.assertIsNotNone(status.default_source)
        assert status.default_source is not None
        self.assertEqual(status.default_source.node_id, 49)
        self.assertEqual(status.sources[1].node_id, 55)
        self.assertTrue(status.sources[1].muted)

    def test_wpctl_command_builders_and_validation(self) -> None:
        self.assertEqual(
            display_audio.build_wpctl_set_volume_cmd(48, 0.75),
            ["wpctl", "set-volume", "48", "0.75"],
        )
        self.assertEqual(
            display_audio.build_wpctl_set_mute_cmd(48, True),
            ["wpctl", "set-mute", "48", "1"],
        )
        self.assertEqual(
            display_audio.build_wpctl_set_mute_cmd(48, "toggle"),
            ["wpctl", "set-mute", "48", "toggle"],
        )
        self.assertEqual(
            display_audio.build_wpctl_set_default_cmd(52),
            ["wpctl", "set-default", "52"],
        )

        with self.assertRaises(ValueError):
            display_audio.build_wpctl_set_volume_cmd(48, 2.0)
        with self.assertRaises(ValueError):
            display_audio.build_wpctl_set_volume_cmd(0, 0.5)
        with self.assertRaises(ValueError):
            display_audio.build_wpctl_set_mute_cmd(48, "invalid")

    def test_wpctl_missing_binary_raises_typed_error(self) -> None:
        def missing_runner(_cmd: Sequence[str]) -> subprocess.CompletedProcess:
            raise FileNotFoundError("wpctl")

        with self.assertRaises(display_audio.WpctlNotFoundError):
            display_audio.get_audio_status(runner=missing_runner)


class TestDisplayAudioHyprctl(unittest.TestCase):
    def test_parse_hyprctl_monitors_json(self) -> None:
        payload = [
            {
                "name": "eDP-1",
                "width": 1920,
                "height": 1080,
                "refreshRate": 60.0,
                "scale": 1.0,
                "x": 0,
                "y": 0,
                "focused": True,
                "disabled": False,
            },
            {
                "name": "HDMI-A-1",
                "width": 2560,
                "height": 1440,
                "refreshRate": 144.0,
                "scale": 1.25,
                "x": 1920,
                "y": 0,
                "focused": False,
                "disabled": False,
            },
        ]
        monitors = display_audio.parse_hyprctl_monitors_json(json.dumps(payload))
        self.assertEqual(len(monitors), 2)
        self.assertEqual(monitors[0].name, "eDP-1")
        self.assertTrue(monitors[0].focused)
        self.assertEqual(monitors[1].width, 2560)
        self.assertAlmostEqual(monitors[1].refresh_rate, 144.0)
        self.assertAlmostEqual(monitors[1].scale, 1.25)

    def test_hyprctl_unavailable_and_invalid_json(self) -> None:
        def unavailable_runner(cmd: Sequence[str]) -> subprocess.CompletedProcess:
            return subprocess.CompletedProcess(list(cmd), 1, stdout="", stderr="HYPRLAND_INSTANCE_SIGNATURE not set")

        with self.assertRaises(display_audio.HyprlandUnavailableError):
            display_audio.get_monitors(runner=unavailable_runner)

        with self.assertRaises(display_audio.DisplayAudioError):
            display_audio.parse_hyprctl_monitors_json("{broken")

    def test_build_hyprctl_monitor_cmd_and_validation(self) -> None:
        cmd = display_audio.build_hyprctl_monitor_cmd("HDMI-A-1", 2560, 1440, 144, x=1920, y=0, scale=1.25)
        self.assertEqual(cmd, ["hyprctl", "keyword", "monitor", "HDMI-A-1,2560x1440@144.00,1920x0,1.25"])

        with self.assertRaises(ValueError):
            display_audio.build_hyprctl_monitor_cmd("bad name;rm", 1920, 1080, 60)
        with self.assertRaises(ValueError):
            display_audio.build_hyprctl_monitor_cmd("eDP-1", 0, 1080, 60)
        with self.assertRaises(ValueError):
            display_audio.build_hyprctl_monitor_cmd("eDP-1", 1920, 1080, 60, scale=5.0)


class TestDisplayAudioBluetooth(unittest.TestCase):
    def test_parse_bluetoothctl_status_and_devices(self) -> None:
        def fake_runner(cmd: Sequence[str]) -> subprocess.CompletedProcess:
            if list(cmd) == ["bluetoothctl", "show"]:
                return subprocess.CompletedProcess(list(cmd), 0, stdout="Controller AA:BB:CC:DD:EE:FF\n\tPowered: yes\n", stderr="")
            if list(cmd) == ["bluetoothctl", "devices", "Paired"]:
                return subprocess.CompletedProcess(
                    list(cmd),
                    0,
                    stdout="Device 11:22:33:44:55:66 Auriculares Pro\nDevice AA:BB:11:22:33:44 Gamepad\n",
                    stderr="",
                )
            if list(cmd) == ["bluetoothctl", "devices", "Connected"]:
                return subprocess.CompletedProcess(list(cmd), 0, stdout="Device 11:22:33:44:55:66 Auriculares Pro\n", stderr="")
            return subprocess.CompletedProcess(list(cmd), 1, stdout="", stderr="unexpected")

        st = display_audio.get_bluetooth_status(runner=fake_runner)
        self.assertTrue(st.powered)
        self.assertEqual(len(st.devices), 2)
        self.assertTrue(st.devices[0].connected)
        self.assertFalse(st.devices[1].connected)

    def test_bluetooth_commands_and_mac_validation(self) -> None:
        self.assertEqual(display_audio.build_bluetooth_power_cmd(True), ["bluetoothctl", "power", "on"])
        self.assertEqual(display_audio.build_bluetooth_power_cmd(False), ["bluetoothctl", "power", "off"])
        self.assertEqual(
            display_audio.build_bluetooth_connect_cmd("aa:bb:cc:dd:ee:ff", connect=True),
            ["bluetoothctl", "connect", "AA:BB:CC:DD:EE:FF"],
        )
        self.assertEqual(
            display_audio.build_bluetooth_connect_cmd("11:22:33:44:55:66", connect=False),
            ["bluetoothctl", "disconnect", "11:22:33:44:55:66"],
        )

        with self.assertRaises(ValueError):
            display_audio.build_bluetooth_connect_cmd("not-a-mac")

        calls: List[List[str]] = []

        def ok_runner(cmd: Sequence[str]) -> subprocess.CompletedProcess:
            calls.append(list(cmd))
            return subprocess.CompletedProcess(list(cmd), 0, stdout="", stderr="")

        display_audio.set_bluetooth_power(False, runner=ok_runner)
        display_audio.set_bluetooth_device_connected("11:22:33:44:55:66", connect=True, runner=ok_runner)
        self.assertEqual(
            calls,
            [
                ["bluetoothctl", "power", "off"],
                ["bluetoothctl", "connect", "11:22:33:44:55:66"],
            ],
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
