#!/usr/bin/env python3
"""Offline validation tests for Otelax OS Live ISO configuration (Titanoboa)."""

from __future__ import annotations

import tomllib
import unittest
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
ISO_YAML = REPO_ROOT / "live" / "iso.yaml"
GREETD_LIVE = REPO_ROOT / "live" / "greetd-live.toml"
CONTAINERFILE_LIVE = REPO_ROOT / "live" / "Containerfile.live"
WORKFLOW_LIVE = REPO_ROOT / ".github" / "workflows" / "iso-live.yml"

PINNED_TITANOBOA_REF = "ublue-os/titanoboa@cb43b4bd9a015fa70dd12a92668fb8d928128416"


class TestLiveIsoConfig(unittest.TestCase):
    def test_iso_yaml_has_consistent_label_and_nomodeset_entry(self) -> None:
        data = yaml.safe_load(ISO_YAML.read_text(encoding="utf-8"))
        label = data["label"]
        self.assertEqual(label, "OtelaxOS-Live")
        entries = data["grub2"]["entries"]
        self.assertGreaterEqual(len(entries), 2)
        for entry in entries:
            self.assertIn(f"CDLABEL={label}", entry["linux"])
            self.assertIn("rd.live.image", entry["linux"])
            self.assertEqual(entry["initrd"], "/images/pxeboot/initrd.img")
        self.assertTrue(any("nomodeset" in e["linux"] for e in entries))

    def test_greetd_live_autologins_liveuser_and_uses_greetd_fallback(self) -> None:
        cfg = tomllib.loads(GREETD_LIVE.read_text(encoding="utf-8"))
        self.assertEqual(cfg["terminal"]["vt"], 1)
        self.assertEqual(cfg["initial_session"]["user"], "liveuser")
        self.assertEqual(cfg["initial_session"]["command"], "start-hyprland")
        self.assertEqual(cfg["default_session"]["user"], "greetd")
        self.assertIn("tuigreet", cfg["default_session"]["command"])

    def test_containerfile_live_masks_firstboot_and_rebuilds_live_initramfs(self) -> None:
        content = CONTAINERFILE_LIVE.read_text(encoding="utf-8")
        self.assertIn("FROM ${BASE_IMAGE}", content)
        self.assertIn("dracut-live", content)
        self.assertIn("dmsquash-live", content)
        self.assertIn("ln -s /dev/null /etc/systemd/system/otelax-firstboot.service", content)
        self.assertIn("shimx64.efi", content)
        self.assertIn("mmx64.efi", content)
        self.assertIn("grubx64.efi", content)
        self.assertIn("gcdx64.efi", content)
        self.assertIn("BOOTX64.EFI", content)
        self.assertIn("cp -f /boot/efi/EFI/fedora/gcdx64.efi /boot/efi/EFI/BOOT/grubx64.efi", content)
        self.assertIn("cp -f /boot/efi/EFI/fedora/mmx64.efi /boot/efi/EFI/BOOT/mmx64.efi", content)
        self.assertIn("Z /home/liveuser - liveuser liveuser -", content)
        self.assertNotIn("/usr/lib/efi/shim -maxdepth 3", content)
        self.assertIn("/usr/lib/bootc-image-builder/iso.yaml", content)
        self.assertIn("/var/opt/antigravity", content)

    def test_workflow_pins_titanoboa_sha_and_uses_root_podman(self) -> None:
        wf = yaml.safe_load(WORKFLOW_LIVE.read_text(encoding="utf-8"))
        raw = WORKFLOW_LIVE.read_text(encoding="utf-8")
        self.assertIn(PINNED_TITANOBOA_REF, raw)
        self.assertIn("sudo podman build", raw)
        self.assertIn("/EFI/BOOT/grubx64.efi", raw)
        self.assertIn("/EFI/BOOT/mmx64.efi", raw)
        self.assertIn("workflow_dispatch", wf.get("on") or wf.get(True))
        steps = wf["jobs"]["build-live-iso"]["steps"]
        step_names = [s.get("name", "") for s in steps]
        self.assertTrue(any("Titanoboa" in n for n in step_names))
        self.assertTrue(any("artifact" in n.lower() for n in step_names))


if __name__ == "__main__":
    unittest.main(verbosity=2)
