#!/usr/bin/env python3
"""Offline unit tests for Otelax Settings Phase 7 (locale, gaming, advanced)."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path
from typing import Sequence

REPO_ROOT = Path(__file__).resolve().parent.parent
PANEL_LIB = REPO_ROOT / "system_files" / "usr" / "lib" / "otelax-panel"
sys.path.insert(0, str(PANEL_LIB))

import advanced_backend  # noqa: E402
import gaming_backend  # noqa: E402
import system_info  # noqa: E402


class TestSettingsGamingAdvanced(unittest.TestCase):
    def test_locale_parsing_and_pkexec_command(self) -> None:
        raw = "System Locale: LANG=es_PY.UTF-8\n    VC Keymap: latam\n"
        self.assertEqual(system_info.parse_localectl_status(raw), "es_PY.UTF-8")
        self.assertEqual(
            system_info.build_set_locale_command("es_AR.UTF-8"),
            ["pkexec", "localectl", "set-locale", "LANG=es_AR.UTF-8"],
        )
        with self.assertRaises(ValueError):
            system_info.build_set_locale_command("es_PY;rm -rf /")

    def test_gaming_status_collection(self) -> None:
        def fake_which(name: str) -> str | None:
            return f"/usr/bin/{name}" if name in ("steam", "gamemoderun") else None

        def fake_gpu(cmd: Sequence[str]) -> subprocess.CompletedProcess:
            return subprocess.CompletedProcess(
                list(cmd), 0, stdout="GPU mode: hybrid-amd-nvidia\nOffload: /usr/bin/prime-run\n", stderr=""
            )

        st = gaming_backend.collect_gaming_status(which_fn=fake_which, gpu_runner=fake_gpu)
        self.assertTrue(st.steam_installed)
        self.assertTrue(st.gamemode_installed)
        self.assertFalse(st.mangohud_installed)
        self.assertEqual(st.gpu_strategy, "prime-run")

    def test_advanced_backend_services_and_dev_tools(self) -> None:
        out = (
            "NetworkManager.service loaded active running Network Manager\n"
            "cups.service loaded active running CUPS Scheduler\n"
        )
        units = advanced_backend.parse_systemctl_units(out)
        self.assertEqual(len(units), 2)
        self.assertEqual(units[0].unit, "NetworkManager.service")
        self.assertEqual(units[0].active, "active")

        devs = dict(advanced_backend.detect_dev_tools(lambda name: "/usr/bin/" + name if name == "git" else None))
        self.assertTrue(devs["git"])
        self.assertFalse(devs["go"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
