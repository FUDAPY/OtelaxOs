#!/usr/bin/env python3
"""Offline unit tests for Otelax Settings Phase 5 (apps_backend + accounts_backend)."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PANEL_LIB = REPO_ROOT / "system_files" / "usr" / "lib" / "otelax-panel"
sys.path.insert(0, str(PANEL_LIB))

import accounts_backend  # noqa: E402
import apps_backend  # noqa: E402


class TestSettingsAppsAccounts(unittest.TestCase):
    def test_apps_backend_parsers_and_autostart(self) -> None:
        fps = apps_backend.parse_flatpak_list_output("Heroic\tcom.heroicgameslauncher.hgl\n", "user")
        self.assertEqual(len(fps), 1)
        self.assertEqual(fps[0].scope, "user")
        self.assertEqual(apps_backend.parse_flatpak_permissions("[Context]\nshared=network;\n"), ("shared=network;",))

        with tempfile.TemporaryDirectory() as tmp:
            ad = Path(tmp)
            (ad / "example.desktop").write_text("[Desktop Entry]\nName=Ex\n", encoding="utf-8")
            self.assertEqual(apps_backend.list_autostart_entries(ad), ("example",))

    def test_accounts_backend_parsing_and_validation(self) -> None:
        passwd_txt = (
            "root:x:0:0:root:/root:/bin/bash\n"
            "giuliano:x:1000:1000:Giuliano:/var/home/giuliano:/bin/bash\n"
            "invitado:x:1001:1001::/var/home/invitado:/bin/bash\n"
            "nobody:x:65534:65534:Kernel Overflow User:/:/usr/sbin/nologin\n"
        )
        group_txt = "wheel:x:10:giuliano\n"
        accs = accounts_backend.parse_passwd_and_groups(passwd_txt, group_txt)
        self.assertEqual([a.username for a in accs], ["giuliano", "invitado"])
        self.assertTrue(accs[0].is_admin)
        self.assertFalse(accs[1].is_admin)

        self.assertEqual(accounts_backend.build_add_user_command("dev", True), ["pkexec", "useradd", "-m", "-G", "wheel", "dev"])
        self.assertEqual(accounts_backend.build_set_group_command("dev", "wheel"), ["pkexec", "usermod", "-aG", "wheel", "dev"])
        self.assertEqual(accounts_backend.build_change_password_terminal_command("dev"), ["foot", "-e", "pkexec", "passwd", "dev"])
        with self.assertRaises(ValueError):
            accounts_backend.build_add_user_command("bad;id")


if __name__ == "__main__":
    unittest.main(verbosity=2)
