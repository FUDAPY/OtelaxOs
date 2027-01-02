#!/usr/bin/env python3
"""Offline unit tests for Otelax Settings Phase 6 (polkit_runner, security_backend, bootc upgrade)."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Sequence

REPO_ROOT = Path(__file__).resolve().parent.parent
PANEL_LIB = REPO_ROOT / "system_files" / "usr" / "lib" / "otelax-panel"
sys.path.insert(0, str(PANEL_LIB))

import polkit_runner  # noqa: E402
import security_backend  # noqa: E402
import updates  # noqa: E402


class TestSettingsSecurity(unittest.TestCase):
    def test_polkit_runner_allowlist_and_audit_log_permissions(self) -> None:
        self.assertEqual(polkit_runner.validate_privileged_args(["bootc", "upgrade"]), ["bootc", "upgrade"])
        with self.assertRaises(ValueError):
            polkit_runner.validate_privileged_args(["/usr/bin/rm", "-rf", "/"])
        with self.assertRaises(ValueError):
            polkit_runner.validate_privileged_args(["bash", "-c", "id"])

        with tempfile.TemporaryDirectory() as tmp:
            audit_file = Path(tmp) / "audit.log"

            def ok_runner(cmd: Sequence[str]) -> subprocess.CompletedProcess:
                self.assertEqual(list(cmd), ["pkexec", "bootc", "upgrade"])
                return subprocess.CompletedProcess(list(cmd), 0, stdout="ok", stderr="")

            def cancel_runner(cmd: Sequence[str]) -> subprocess.CompletedProcess:
                return subprocess.CompletedProcess(list(cmd), 126, stdout="", stderr="cancelled")

            polkit_runner.run_pkexec("bootc.upgrade", ["bootc", "upgrade"], "Upgrade test", runner=ok_runner, audit_path=audit_file)
            polkit_runner.run_pkexec("bootc.upgrade", ["bootc", "upgrade"], "Upgrade cancel", runner=cancel_runner, audit_path=audit_file)

            mode = os.stat(audit_file).st_mode & 0o777
            self.assertEqual(mode, 0o600)
            events = polkit_runner.read_audit_events(limit=10, audit_path=audit_file)
            self.assertEqual(len(events), 2)
            self.assertEqual(events[0]["result"], "cancelled")
            self.assertEqual(events[1]["result"], "ok")

    def test_security_summary_and_bootc_upgrade(self) -> None:
        def runner(cmd: Sequence[str]) -> subprocess.CompletedProcess:
            if cmd[0] == "firewall-cmd":
                return subprocess.CompletedProcess(list(cmd), 0, stdout="running\n", stderr="")
            return subprocess.CompletedProcess(list(cmd), 0, stdout="inactive\n", stderr="")

        summary = security_backend.collect_security_summary(runner=runner, audit_path=Path("/tmp/nonexistent-otelax-audit.log"))
        self.assertEqual(summary.firewall_state, "running")
        self.assertEqual(summary.ssh_state, "inactive")

        self.assertEqual(updates.build_upgrade_command(), ["pkexec", "bootc", "upgrade"])
        called = []

        def fake_upg(cmd: Sequence[str]) -> subprocess.CompletedProcess:
            called.append(list(cmd))
            return subprocess.CompletedProcess(list(cmd), 0, stdout="No changes in:\n", stderr="")

        msg = updates.run_bootc_upgrade(runner=fake_upg)
        self.assertIn("No changes", msg)
        self.assertEqual(called, [["pkexec", "bootc", "upgrade"]])


if __name__ == "__main__":
    unittest.main(verbosity=2)
