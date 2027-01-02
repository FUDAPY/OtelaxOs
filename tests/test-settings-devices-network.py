#!/usr/bin/env python3
"""Offline unit tests for Otelax Settings Phase 4 (devices + extended network)."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Sequence

REPO_ROOT = Path(__file__).resolve().parent.parent
PANEL_LIB = REPO_ROOT / "system_files" / "usr" / "lib" / "otelax-panel"
sys.path.insert(0, str(PANEL_LIB))

import devices  # noqa: E402
import network  # noqa: E402


class TestSettingsDevicesNetwork(unittest.TestCase):
    def test_saved_connections_dns_hotspot_and_firewall(self) -> None:
        raw = "MiWiFi:802-11-wireless:wlp2s0\nTrabajoVPN:vpn:--\nCable:802-3-ethernet:eno1\n"
        conns = network.parse_saved_connections(raw)
        self.assertEqual(len(conns), 3)
        self.assertTrue(conns[1].is_vpn)
        self.assertEqual(conns[0].device, "wlp2s0")

        self.assertEqual(
            network.build_dns_command("MiWiFi", "1.1.1.1, 9.9.9.9"),
            ["nmcli", "connection", "modify", "MiWiFi", "ipv4.dns", "1.1.1.1 9.9.9.9"],
        )
        with self.assertRaises(ValueError):
            network.build_dns_command("MiWiFi", "1.1.1.1; rm -rf /")

        self.assertEqual(
            network.build_hotspot_command("wlp2s0", "OtelaxAP", "clave1234"),
            ["nmcli", "device", "wifi", "hotspot", "ifname", "wlp2s0", "ssid", "OtelaxAP", "password", "clave1234"],
        )
        with self.assertRaises(ValueError):
            network.build_hotspot_command("wlp2s0", "OtelaxAP", "123")

        def fw_runner(cmd: Sequence[str]) -> subprocess.CompletedProcess:
            return subprocess.CompletedProcess(list(cmd), 0, stdout="running\n", stderr="")

        self.assertEqual(network.get_firewall_state(runner=fw_runner), "running")

    def test_devices_usb_thunderbolt_cameras_and_gamepads(self) -> None:
        usb_out = (
            "Bus 001 Device 001: ID 1d6b:0002 Linux Foundation 2.0 root hub\n"
            "Bus 001 Device 003: ID 0781:5567 SanDisk Corp. Cruzer Blade\n"
        )
        usb = devices.parse_lsusb_output(usb_out)
        self.assertEqual(len(usb), 1)
        self.assertIn("Cruzer Blade", usb[0].description)

        tb_out = " ● HP Thunderbolt Dock G4\n"
        self.assertEqual(devices.parse_boltctl_list(tb_out), ["HP Thunderbolt Dock G4"])

        with tempfile.TemporaryDirectory() as tmp:
            dev_dir = Path(tmp) / "dev"
            inp_dir = dev_dir / "input"
            inp_dir.mkdir(parents=True)
            (dev_dir / "video0").touch()
            (inp_dir / "js0").touch()

            def runner(cmd: Sequence[str]) -> subprocess.CompletedProcess:
                if list(cmd) == ["lsusb"]:
                    return subprocess.CompletedProcess(list(cmd), 0, stdout=usb_out, stderr="")
                return subprocess.CompletedProcess(list(cmd), 0, stdout=tb_out, stderr="")

            summary = devices.collect_connected_devices(runner=runner, dev_dir=dev_dir, input_dir=inp_dir)
            self.assertEqual(len(summary.usb), 1)
            self.assertEqual(summary.thunderbolt, ("HP Thunderbolt Dock G4",))
            self.assertEqual(summary.cameras, ("video0",))
            self.assertEqual(summary.gamepads, ("js0",))


if __name__ == "__main__":
    unittest.main(verbosity=2)
