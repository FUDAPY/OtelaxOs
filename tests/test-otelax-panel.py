#!/usr/bin/env python3
"""Offline unit tests for Otelax Panel (no GTK, no hardware, no root)."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import List, Sequence

REPO_ROOT = Path(__file__).resolve().parent.parent
PANEL_LIB = REPO_ROOT / "system_files" / "usr" / "lib" / "otelax-panel"

sys.path.insert(0, str(PANEL_LIB))

import appearance  # noqa: E402
import gpu_parse  # noqa: E402
import sections  # noqa: E402
import system_info  # noqa: E402
import updates  # noqa: E402


def _make_bootc_json(
    booted_image: str,
    digest: str = "sha256:abcdef0123456789",
    staged_image: str | None = None,
    rollback_image: str | None = None,
) -> str:
    payload: dict = {
        "apiVersion": "org.containers.bootc/v1",
        "kind": "BootcHost",
        "spec": {
            "image": {
                "image": booted_image,
                "transport": "registry",
            }
        },
        "status": {
            "booted": {
                "image": {
                    "image": {
                        "image": booted_image,
                        "transport": "registry",
                    },
                    "imageDigest": digest,
                }
            },
            "staged": None,
            "rollback": None,
        },
    }
    if staged_image is not None:
        payload["status"]["staged"] = {
            "image": {"image": {"image": staged_image, "transport": "registry"}}
        }
    if rollback_image is not None:
        payload["status"]["rollback"] = {
            "image": {"image": {"image": rollback_image, "transport": "registry"}}
        }
    return json.dumps(payload)


class TestOtelaxPanelUpdates(unittest.TestCase):
    def test_parse_bootc_status_stable_without_testing(self) -> None:
        raw = _make_bootc_json("ghcr.io/fudapy/otelaxos:stable")
        status = updates.parse_bootc_status_json(raw)
        self.assertEqual(status.booted_image, "ghcr.io/fudapy/otelaxos:stable")
        self.assertEqual(status.booted_digest, "sha256:abcdef0123456789")
        self.assertEqual(status.channel, "stable")
        self.assertIsNone(status.staged_image)
        self.assertIsNone(status.rollback_image)

    def test_parse_bootc_status_testing_with_staged_and_rollback(self) -> None:
        raw = _make_bootc_json(
            booted_image="ghcr.io/fudapy/otelaxos:testing",
            staged_image="ghcr.io/fudapy/otelaxos:stable",
            rollback_image="ghcr.io/fudapy/otelaxos:stable",
        )
        status = updates.parse_bootc_status_json(raw)
        self.assertEqual(status.booted_image, "ghcr.io/fudapy/otelaxos:testing")
        self.assertEqual(status.channel, "testing")
        self.assertEqual(status.staged_image, "ghcr.io/fudapy/otelaxos:stable")
        self.assertEqual(status.rollback_image, "ghcr.io/fudapy/otelaxos:stable")

    def test_parse_bootc_status_invalid_json_or_missing_booted(self) -> None:
        with self.assertRaises(updates.BootcStatusError):
            updates.parse_bootc_status_json("{invalid")
        with self.assertRaises(updates.BootcStatusError):
            updates.parse_bootc_status_json(json.dumps({"status": {"booted": None}}))

    def test_bootc_actions_always_use_pkexec(self) -> None:
        cmd_stable = updates.build_switch_command("stable")
        self.assertEqual(cmd_stable, ["pkexec", "bootc", "switch", "ghcr.io/fudapy/otelaxos:stable"])
        self.assertEqual(cmd_stable[0], "pkexec")

        cmd_testing = updates.build_switch_command("testing")
        self.assertEqual(cmd_testing, ["pkexec", "bootc", "switch", "ghcr.io/fudapy/otelaxos:testing"])
        self.assertEqual(cmd_testing[0], "pkexec")

        cmd_rollback = updates.build_rollback_command()
        self.assertEqual(cmd_rollback, ["pkexec", "bootc", "rollback"])
        self.assertEqual(cmd_rollback[0], "pkexec")

        executed: List[List[str]] = []

        def fake_runner(cmd: Sequence[str]) -> subprocess.CompletedProcess:
            executed.append(list(cmd))
            return subprocess.CompletedProcess(list(cmd), 0, stdout="ok\n", stderr="")

        updates.run_bootc_switch("stable", runner=fake_runner)
        updates.run_bootc_rollback(runner=fake_runner)
        self.assertEqual(len(executed), 2)
        for cmd in executed:
            self.assertEqual(cmd[0], "pkexec")
            self.assertEqual(cmd[1], "bootc")

    def test_switch_rejects_invalid_ref(self) -> None:
        with self.assertRaises(ValueError):
            updates.build_switch_command("ghcr.io/foo; rm -rf /")

    def test_antigravity_status_detection_without_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            missing_bin = tmp_dir / "antigravity-hub"
            ver_file = tmp_dir / ".version"

            st_missing = updates.get_antigravity_status(missing_bin, ver_file)
            self.assertFalse(st_missing.installed)
            self.assertIsNone(st_missing.version)

            missing_bin.write_text("#!/bin/sh\n", encoding="utf-8")
            ver_file.write_text("1.2.3\n", encoding="utf-8")
            st_installed = updates.get_antigravity_status(missing_bin, ver_file)
            self.assertTrue(st_installed.installed)
            self.assertEqual(st_installed.version, "1.2.3")


class TestOtelaxPanelGpuParse(unittest.TestCase):
    def test_parse_gpu_modes_single_hybrid_and_none(self) -> None:
        cases = [
            ("intel", "none (direct execution)", "passthrough", False),
            ("amd", "none (direct execution)", "passthrough", False),
            ("nvidia", "none (direct execution)", "passthrough", False),
            (
                "hybrid-intel-nvidia",
                "/usr/bin/prime-run (__NV_PRIME_RENDER_OFFLOAD=1 __VK_LAYER_NV_optimus=NVIDIA_only __GLX_VENDOR_LIBRARY_NAME=nvidia)",
                "prime-run",
                True,
            ),
            (
                "hybrid-amd-intel",
                "DRI_PRIME=1002:73df!",
                "dri-prime",
                True,
            ),
            ("none", "none (direct execution)", "passthrough", False),
        ]
        for mode, offload, expected_strategy, expected_hybrid in cases:
            out = f"GPU mode: {mode}\nOffload: {offload}\n"
            info = gpu_parse.parse_gpu_run_output(out)
            self.assertEqual(info.mode, mode)
            self.assertEqual(info.offload, offload)
            self.assertEqual(info.strategy, expected_strategy)
            self.assertEqual(info.is_hybrid, expected_hybrid)
            self.assertTrue(info.summary)

    def test_detect_gpu_handles_failure_and_malformed_output(self) -> None:
        def failing_runner(cmd: Sequence[str]) -> subprocess.CompletedProcess:
            return subprocess.CompletedProcess(list(cmd), 1, stdout="", stderr="lspci error")

        with self.assertRaises(gpu_parse.GpuDetectError):
            gpu_parse.detect_gpu(runner=failing_runner)

        with self.assertRaises(gpu_parse.GpuDetectError):
            gpu_parse.parse_gpu_run_output("unexpected output")


class TestOtelaxPanelSections(unittest.TestCase):
    def test_all_sections_are_enabled(self) -> None:
        by_title = {s.title: s for s in sections.PANEL_SECTIONS}
        expected_titles = (
            "Ajustes rápidos",
            "Ratón y teclado",
            "Red y Wi-Fi",
            "Pantalla y audio",
            "GPU",
            "Fecha y hora",
            "Actualizaciones y sistema",
            "Acerca de este sistema",
        )
        for title in expected_titles:
            self.assertIn(title, by_title)
            self.assertTrue(by_title[title].enabled)
            self.assertTrue(by_title[title].category)

        disp = by_title["Pantalla y audio"]
        self.assertEqual(disp.badge, "")


class TestOtelaxPanelSystemInfo(unittest.TestCase):
    def test_input_settings_persistence_and_commands(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "input.json"
            defaults = system_info.load_input_settings(cfg)
            self.assertEqual(defaults.kb_layout, "latam")
            self.assertEqual(defaults.accel_profile, "adaptive")

            custom = system_info.InputSettings(
                kb_layout="es",
                pointer_sensitivity=0.35,
                accel_profile="flat",
                natural_scroll=False,
                left_handed=True,
            )
            system_info.save_input_settings(custom, cfg)
            self.assertEqual(system_info.load_input_settings(cfg), custom)

            recorded: List[List[str]] = []

            def fake_runner(cmd: Sequence[str]) -> subprocess.CompletedProcess:
                recorded.append(list(cmd))
                return subprocess.CompletedProcess(list(cmd), 0, stdout="", stderr="")

            system_info.apply_saved_input_settings(cfg, runner=fake_runner)
            self.assertIn(["hyprctl", "keyword", "input:kb_layout", "es"], recorded)
            self.assertIn(["hyprctl", "keyword", "input:sensitivity", "0.35"], recorded)
            self.assertIn(["hyprctl", "keyword", "input:accel_profile", "flat"], recorded)
            self.assertIn(["hyprctl", "keyword", "input:touchpad:natural_scroll", "false"], recorded)
            self.assertIn(["hyprctl", "keyword", "input:left_handed", "true"], recorded)

        with self.assertRaises(ValueError):
            system_info.build_sensitivity_command(5.0)
        with self.assertRaises(ValueError):
            system_info.build_accel_profile_command("turbo")
        with self.assertRaises(ValueError):
            system_info.build_kb_layout_command("bad;id")

    def test_timedatectl_parse_and_pkexec_commands(self) -> None:
        sample = "Timezone=America/Asuncion\nNTP=yes\nTimeUSec=Wed 2026-12-30 15:30:00 -03\n"
        st = system_info.parse_timedatectl_show(sample)
        self.assertEqual(st.timezone, "America/Asuncion")
        self.assertTrue(st.ntp_enabled)
        self.assertIn("2026-12-30", st.local_time)

        self.assertEqual(
            system_info.build_set_timezone_command("America/Asuncion"),
            ["pkexec", "timedatectl", "set-timezone", "America/Asuncion"],
        )
        self.assertEqual(
            system_info.build_set_ntp_command(False),
            ["pkexec", "timedatectl", "set-ntp", "false"],
        )
        with self.assertRaises(ValueError):
            system_info.build_set_timezone_command("../bad tz; rm -rf /")

    def test_collect_system_info_reads_files_and_printers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            os_rel = t / "os-release"
            os_rel.write_text('PRETTY_NAME="Otelax OS 45"\n', encoding="utf-8")
            cpu = t / "cpuinfo"
            cpu.write_text("processor : 0\nmodel name : AMD Ryzen 5 Test\n", encoding="utf-8")
            mem = t / "meminfo"
            mem.write_text("MemTotal:       16777216 kB\n", encoding="utf-8")

            def fake_lpstat(cmd: Sequence[str]) -> subprocess.CompletedProcess:
                self.assertEqual(list(cmd), ["lpstat", "-p"])
                return subprocess.CompletedProcess(
                    list(cmd), 0, stdout="printer EPSON_L4160 is idle.\n", stderr=""
                )

            info = system_info.collect_system_info(
                os_release_path=os_rel,
                cpuinfo_path=cpu,
                meminfo_path=mem,
                runner=fake_lpstat,
            )
            self.assertEqual(info.os_name, "Otelax OS 45")
            self.assertEqual(info.cpu_model, "AMD Ryzen 5 Test")
            self.assertEqual(info.ram_total_gib, 16.0)
            self.assertEqual(info.printers, ("EPSON_L4160",))


class TestOtelaxPanelAppearance(unittest.TestCase):
    def test_load_and_save_appearance_with_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "appearance.json"
            default_settings = appearance.load_appearance(cfg)
            self.assertEqual(default_settings.theme_mode, "dark")
            self.assertTrue(default_settings.animations_enabled)

            custom = appearance.AppearanceSettings(
                theme_mode="light",
                animations_enabled=False,
                wallpaper_path="/tmp/bg.png",
                kb_layout="es",
                rounding=12,
                gaps_preset="wide",
                accent_preset="violet",
            )
            appearance.save_appearance(custom, cfg)
            loaded = appearance.load_appearance(cfg)
            self.assertEqual(loaded, custom)

            cfg.write_text("{invalid json", encoding="utf-8")
            self.assertEqual(appearance.load_appearance(cfg).theme_mode, "dark")

    def test_appearance_command_builders_and_validation(self) -> None:
        self.assertEqual(
            appearance.build_hyprland_animations_command(True),
            ["hyprctl", "keyword", "animations:enabled", "1"],
        )
        self.assertEqual(
            appearance.build_hyprland_animations_command(False),
            ["hyprctl", "keyword", "animations:enabled", "0"],
        )
        self.assertEqual(
            appearance.build_hyprland_kb_layout_command("latam"),
            ["hyprctl", "keyword", "input:kb_layout", "latam"],
        )
        self.assertEqual(
            appearance.build_hyprland_rounding_command(12),
            ["hyprctl", "keyword", "decoration:rounding", "12"],
        )
        self.assertEqual(
            appearance.build_hyprland_gaps_commands("compact"),
            [
                ["hyprctl", "keyword", "general:gaps_in", "2"],
                ["hyprctl", "keyword", "general:gaps_out", "4"],
            ],
        )
        self.assertEqual(
            appearance.build_hyprland_accent_command("otelax"),
            ["hyprctl", "keyword", "general:col.active_border", "rgba(33ccffee) rgba(00ff99ee) 45deg"],
        )
        self.assertEqual(
            appearance.build_gsettings_color_scheme_command("dark"),
            ["gsettings", "set", "org.gnome.desktop.interface", "color-scheme", "prefer-dark"],
        )
        self.assertEqual(
            appearance.build_gsettings_color_scheme_command("light"),
            ["gsettings", "set", "org.gnome.desktop.interface", "color-scheme", "prefer-light"],
        )
        with self.assertRaises(ValueError):
            appearance.build_gsettings_color_scheme_command("neon")
        with self.assertRaises(ValueError):
            appearance.build_hyprland_kb_layout_command("jp; rm -rf /")
        with self.assertRaises(ValueError):
            appearance.build_hyprland_rounding_command(99)
        with self.assertRaises(ValueError):
            appearance.build_hyprland_gaps_commands("huge")
        with self.assertRaises(ValueError):
            appearance.build_hyprland_accent_command("rainbow")

    def test_apply_all_saved_appearance_runs_expected_commands(self) -> None:
        recorded: List[List[str]] = []

        def fake_runner(cmd: Sequence[str]) -> subprocess.CompletedProcess:
            recorded.append(list(cmd))
            return subprocess.CompletedProcess(list(cmd), 0, stdout="", stderr="")

        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "appearance.json"
            appearance.save_appearance(appearance.AppearanceSettings(kb_layout="es", rounding=0), cfg)
            appearance.apply_all_saved_appearance(cfg, runner=fake_runner)

        self.assertIn(["hyprctl", "keyword", "input:kb_layout", "es"], recorded)
        self.assertIn(["hyprctl", "keyword", "decoration:rounding", "0"], recorded)
        self.assertIn(["hyprctl", "keyword", "general:gaps_in", "4"], recorded)
        self.assertIn(["hyprctl", "keyword", "general:gaps_out", "8"], recorded)

    def test_update_pcmanfm_wallpaper_replaces_existing_entry(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            conf = Path(tmp) / "settings.conf"
            conf.write_text(
                "[Behavior]\nSingleClick=false\n\n[Desktop]\nWallpaper=/old.png\nBgColor=#1e293c\n",
                encoding="utf-8",
            )
            appearance.update_pcmanfm_wallpaper(conf, "/usr/share/backgrounds/new.png")
            content = conf.read_text(encoding="utf-8")
            self.assertIn("Wallpaper=/usr/share/backgrounds/new.png", content)
            self.assertNotIn("/old.png", content)
            self.assertIn("BgColor=#1e293c", content)

    def test_phase3_window_buttons_icons_cursor_and_opacity(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ini = Path(tmp) / "settings.ini"
            ini.write_text("[Settings]\ngtk-icon-theme-name=Papirus-Dark\n", encoding="utf-8")
            appearance.update_gtk_decoration_layout(ini, "left")
            self.assertIn("gtk-decoration-layout=minimize,maximize,close:", ini.read_text(encoding="utf-8"))
            appearance.update_gtk_decoration_layout(ini, "right")
            self.assertIn("gtk-decoration-layout=:minimize,maximize,close", ini.read_text(encoding="utf-8"))

        self.assertEqual(
            appearance.build_gsettings_icon_theme_command("Papirus-Dark"),
            ["gsettings", "set", "org.gnome.desktop.interface", "icon-theme", "Papirus-Dark"],
        )
        self.assertEqual(
            appearance.build_hyprland_cursor_command(24),
            ["hyprctl", "setcursor", "default", "24"],
        )
        cmds = appearance.build_hyprland_opacity_commands(1.0, 0.90)
        self.assertEqual(cmds[0], ["hyprctl", "keyword", "decoration:active_opacity", "1.00"])
        self.assertEqual(cmds[1], ["hyprctl", "keyword", "decoration:inactive_opacity", "0.90"])
        with self.assertRaises(ValueError):
            appearance.update_gtk_decoration_layout(Path("/tmp/unused"), "center")


if __name__ == "__main__":
    unittest.main(verbosity=2)
