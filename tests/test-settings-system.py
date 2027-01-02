#!/usr/bin/env python3
"""Offline unit tests for Otelax Settings Phase 2 (storage_power)."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PANEL_LIB = REPO_ROOT / "system_files" / "usr" / "lib" / "otelax-panel"
sys.path.insert(0, str(PANEL_LIB))

import storage_power  # noqa: E402


class TestSettingsSystem(unittest.TestCase):
    def test_parse_df_filters_virtual_and_reads_real_volumes(self) -> None:
        sample = (
            "Filesystem     Type      1024-blocks      Used Available Capacity Mounted on\n"
            "tmpfs          tmpfs        4096000000    1024  4095998976       1% /tmp\n"
            "/dev/nvme0n1p3 btrfs      253300000000 100000000000 153300000000 40% /home\n"
            "/dev/nvme0n1p1 vfat          629145600   52428800   576716800    9% /boot/efi\n"
        )
        vols = storage_power.parse_df_output(sample)
        self.assertEqual(len(vols), 2)
        self.assertEqual(vols[0].mountpoint, "/home")
        self.assertEqual(vols[0].use_percent, 40)
        self.assertEqual(vols[1].fstype, "vfat")

    def test_parse_upower_battery_and_desktop_fallback(self) -> None:
        bat = storage_power.parse_upower_battery("  state: discharging\n  percentage: 78%\n")
        self.assertTrue(bat.present)
        self.assertEqual(bat.percentage, 78)
        self.assertEqual(bat.state, "discharging")

        empty = storage_power.parse_upower_battery("")
        self.assertFalse(empty.present)
        self.assertEqual(empty.state, "desktop")

    def test_parse_hyprctl_workspaces_and_builders(self) -> None:
        raw = json.dumps([{"id": 2, "name": "2", "windows": 3}, {"id": 1, "name": "1", "windows": 1}])
        wss = storage_power.parse_hyprctl_workspaces(raw)
        self.assertEqual([w.workspace_id for w in wss], [1, 2])
        self.assertEqual(storage_power.parse_hyprctl_workspaces("invalid"), [])

        self.assertEqual(storage_power.build_mako_dnd_command(True), ["makoctl", "mode", "-a", "do-not-disturb"])
        self.assertEqual(storage_power.build_mako_dnd_command(False), ["makoctl", "mode", "-r", "do-not-disturb"])
        self.assertEqual(storage_power.build_power_profile_command("performance"), ["powerprofilesctl", "set", "performance"])
        with self.assertRaises(ValueError):
            storage_power.build_power_profile_command("turbo")


if __name__ == "__main__":
    unittest.main(verbosity=2)
