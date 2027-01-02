#!/usr/bin/env python3
"""Offline unit tests for Phase 12 Otelax OS desktop components (no GTK)."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DESKTOP_LIB = REPO_ROOT / "system_files" / "usr" / "lib" / "otelax-desktop"
SKEL_CONFIG = REPO_ROOT / "system_files" / "etc" / "skel" / ".config"

sys.path.insert(0, str(DESKTOP_LIB))

from clock_format import SPANISH_MONTHS, SPANISH_WEEKDAYS, format_spanish_clock  # noqa: E402
from dock_model import DEFAULT_PINNED_ITEMS, load_pinned_items  # noqa: E402
from menu_model import (  # noqa: E402
    build_power_command,
    discover_applications,
    get_recent_applications,
    parse_desktop_file,
    search_applications,
)


class TestOtelaxDesktop(unittest.TestCase):
    def test_spanish_clock_all_weekdays(self) -> None:
        # 2026-12-21 is a Monday; iterate through Sunday 2026-12-27
        for offset, expected in enumerate(SPANISH_WEEKDAYS):
            dt = datetime(2026, 12, 21 + offset, 9, 5)
            out = format_spanish_clock(dt)
            self.assertEqual(out["weekday"], expected)
            self.assertEqual(out["time"], "— 09:05 —")

    def test_spanish_clock_all_months(self) -> None:
        for month_idx, expected_month in enumerate(SPANISH_MONTHS, start=1):
            dt = datetime(2026, month_idx, 3, 23, 40)
            out = format_spanish_clock(dt)
            self.assertEqual(out["date"], f"03 {expected_month} 2026")
            self.assertEqual(out["time"], "— 23:40 —")

    def test_pinned_json_loads_valid_defaults(self) -> None:
        pinned_path = SKEL_CONFIG / "otelax-dock" / "pinned.json"
        items = load_pinned_items(pinned_path)
        self.assertGreaterEqual(len(items), 6)
        ids = [item.item_id for item in items]
        self.assertEqual(len(ids), len(set(ids)))
        for required in ("apps", "files", "terminal", "editor", "store", "panel"):
            self.assertIn(required, ids)
        for item in items:
            self.assertTrue(item.command)

    def test_pinned_loader_falls_back_on_invalid_or_missing_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "missing.json"
            self.assertEqual(load_pinned_items(missing), DEFAULT_PINNED_ITEMS)

            broken = Path(tmp) / "broken.json"
            broken.write_text("{not valid json", encoding="utf-8")
            self.assertEqual(load_pinned_items(broken), DEFAULT_PINNED_ITEMS)

            bad_schema = Path(tmp) / "bad.json"
            bad_schema.write_text(json.dumps([{"id": "x"}]), encoding="utf-8")
            self.assertEqual(load_pinned_items(bad_schema), DEFAULT_PINNED_ITEMS)

    def test_waybar_config_contains_required_modules(self) -> None:
        cfg_path = SKEL_CONFIG / "waybar" / "config.jsonc"
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        right = cfg["modules-right"]
        for mod in ("network", "bluetooth", "pulseaudio", "tray", "custom/panel"):
            self.assertIn(mod, right)
        self.assertEqual(cfg["network"]["on-click"], "otelax-quick-settings")
        self.assertEqual(cfg["bluetooth"]["on-click"], "otelax-quick-settings")
        self.assertEqual(cfg["pulseaudio"]["on-click"], "otelax-quick-settings")
        self.assertEqual(cfg["custom/panel"]["on-click"], "otelax-quick-settings")

    def test_pcmanfm_qt_config_uses_otelax_wallpaper(self) -> None:
        conf_path = SKEL_CONFIG / "pcmanfm-qt" / "default" / "settings.conf"
        content = conf_path.read_text(encoding="utf-8")
        self.assertIn("Wallpaper=/usr/share/backgrounds/otelax/wallpaper.png", content)
        self.assertIn("IconThemeName=Papirus-Dark", content)

    def test_hyprland_lua_autostarts_phase12_components(self) -> None:
        lua_path = SKEL_CONFIG / "hypr" / "hyprland.lua"
        content = lua_path.read_text(encoding="utf-8")
        for expected in (
            "xdg-user-dirs-update",
            "waybar",
            "pcmanfm-qt --desktop",
            "otelax-desktop-clock",
            "otelax-dock",
        ):
            self.assertIn(expected, content)

    def test_phase12b_dock_exclusive_zone_waybar_bt_and_dark_theme(self) -> None:
        dock_ui = (DESKTOP_LIB / "dock_ui.py").read_text(encoding="utf-8")
        self.assertIn("LayerShell.auto_exclusive_zone_enable(win)", dock_ui)
        self.assertIn("gtk-application-prefer-dark-theme", dock_ui)

        waybar_cfg = json.loads((SKEL_CONFIG / "waybar" / "config.jsonc").read_text(encoding="utf-8"))
        self.assertEqual(waybar_cfg["bluetooth"].get("format-no-controller"), "")

        panel_py = (REPO_ROOT / "system_files" / "usr" / "lib" / "otelax-panel" / "ui_appearance.py").read_text(
            encoding="utf-8"
        )
        self.assertIn("Adw.ColorScheme.PREFER_DARK", panel_py)

        jajogua_py = (REPO_ROOT / "system_files" / "usr" / "lib" / "jajogua" / "app.py").read_text(
            encoding="utf-8"
        )
        self.assertIn("Adw.ColorScheme.PREFER_DARK", jajogua_py)

    def test_menu_model_parses_filters_recent_and_power_commands(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            app_dir = Path(tmp)
            visible_a = app_dir / "alpha.desktop"
            visible_a.write_text(
                "[Desktop Entry]\n"
                "Type=Application\n"
                "Name=Alpha Editor\n"
                "Comment=Code editor\n"
                "Icon=alpha-icon\n"
                "Exec=/usr/bin/alpha %U --flag\n"
                "Categories=Development;IDE;\n",
                encoding="utf-8",
            )
            visible_b = app_dir / "beta.desktop"
            visible_b.write_text(
                "[Desktop Entry]\n"
                "Type=Application\n"
                "Name=Beta Player\n"
                "Comment=Music player\n"
                "Exec=beta-player %f\n"
                "Categories=AudioVideo;\n",
                encoding="utf-8",
            )
            hidden = app_dir / "hidden.desktop"
            hidden.write_text(
                "[Desktop Entry]\nType=Application\nName=Hidden\nExec=true\nNoDisplay=true\n",
                encoding="utf-8",
            )
            os.utime(visible_a, (1000, 1000))
            os.utime(visible_b, (2000, 2000))

            parsed = parse_desktop_file(visible_a)
            self.assertIsNotNone(parsed)
            assert parsed is not None
            self.assertEqual(parsed.exec_cmd, ("/usr/bin/alpha", "--flag"))
            self.assertIsNone(parse_desktop_file(hidden))

            apps = discover_applications(search_dirs=[app_dir])
            self.assertEqual([a.app_id for a in apps], ["alpha", "beta"])

            recent = get_recent_applications(apps, limit=1)
            self.assertEqual([a.app_id for a in recent], ["beta"])

            self.assertEqual([a.app_id for a in search_applications(apps, "editor")], ["alpha"])
            self.assertEqual([a.app_id for a in search_applications(apps, "music")], ["beta"])

        self.assertEqual(build_power_command("suspend"), ["systemctl", "suspend"])
        self.assertEqual(build_power_command("reboot"), ["systemctl", "reboot"])
        self.assertEqual(build_power_command("poweroff"), ["systemctl", "poweroff"])
        with self.assertRaises(ValueError):
            build_power_command("format-disk")

    def test_phase12c_menu_window_buttons_foot_and_ci_timeout(self) -> None:
        pinned = json.loads((SKEL_CONFIG / "otelax-dock" / "pinned.json").read_text(encoding="utf-8"))
        apps_entry = next(item for item in pinned if item["id"] == "apps")
        self.assertEqual(apps_entry["command"], ["otelax-menu"])

        lua = (SKEL_CONFIG / "hypr" / "hyprland.lua").read_text(encoding="utf-8")
        self.assertIn('local menu        = "otelax-menu"', lua)
        self.assertNotIn("QT_WAYLAND_DISABLE_WINDOWDECORATION", lua)
        self.assertIn("special:minimized", lua)

        foot_ini = (SKEL_CONFIG / "foot" / "foot.ini").read_text(encoding="utf-8")
        self.assertIn("background=11141c", foot_ini)
        self.assertIn("[colors-dark]", foot_ini)
        self.assertNotIn("\n[colors]\n", foot_ini)
        self.assertIn("[csd]", foot_ini)

        for gtk_dir in ("gtk-3.0", "gtk-4.0"):
            ini = (SKEL_CONFIG / gtk_dir / "settings.ini").read_text(encoding="utf-8")
            self.assertIn("gtk-decoration-layout=minimize,maximize,close:", ini)

        waybar_cfg = json.loads((SKEL_CONFIG / "waybar" / "config.jsonc").read_text(encoding="utf-8"))
        self.assertIn("wlr/taskbar", waybar_cfg["modules-left"])

        containerfile = (REPO_ROOT / "Containerfile").read_text(encoding="utf-8")
        self.assertIn("/usr/bin/otelax-menu", containerfile)

        iso_live = (REPO_ROOT / ".github" / "workflows" / "iso-live.yml").read_text(encoding="utf-8")
        self.assertIn("timeout -k 5s 15s qemu-system-x86_64", iso_live)

    def test_phase13a_packages_firefox_latam_and_appearance_hook(self) -> None:
        pkgs = (REPO_ROOT / "build_files" / "02-packages.sh").read_text(encoding="utf-8")
        for pkg in (
            "firefox",
            "unar",
            "7zip",
            "file-roller",
            "thunar-archive-plugin",
            "thunar-volman",
            "gvfs",
            "loupe",
            "libreoffice-writer",
            "libreoffice-calc",
            "libreoffice-impress",
            "libreoffice-draw",
            "libreoffice-langpack-es",
        ):
            self.assertIn(pkg, pkgs)

        pinned = json.loads((SKEL_CONFIG / "otelax-dock" / "pinned.json").read_text(encoding="utf-8"))
        ids = {item["id"] for item in pinned}
        self.assertIn("browser", ids)

        lua = (SKEL_CONFIG / "hypr" / "hyprland.lua").read_text(encoding="utf-8")
        self.assertIn('kb_layout    = "latam"', lua)
        self.assertIn("otelax-apply-appearance", lua)

        containerfile = (REPO_ROOT / "Containerfile").read_text(encoding="utf-8")
        self.assertIn("/usr/bin/otelax-apply-appearance", containerfile)

    def test_phase13b_hardware_printers_and_voice_integration(self) -> None:
        pkgs = (REPO_ROOT / "build_files" / "02-packages.sh").read_text(encoding="utf-8")
        for pkg in ("bolt", "gvfs-gphoto2", "gvfs-afc", "cups-browsed", "system-config-printer", "steam-devices"):
            self.assertIn(pkg, pkgs)

        services = (REPO_ROOT / "build_files" / "03-services.sh").read_text(encoding="utf-8")
        self.assertIn("cups.service", services)
        self.assertIn("avahi-daemon.service", services)

        containerfile = (REPO_ROOT / "Containerfile").read_text(encoding="utf-8")
        self.assertIn("/usr/bin/otelax-voice", containerfile)

        pinned = json.loads((SKEL_CONFIG / "otelax-dock" / "pinned.json").read_text(encoding="utf-8"))
        self.assertIn("voice", {item["id"] for item in pinned})

        lua = (SKEL_CONFIG / "hypr" / "hyprland.lua").read_text(encoding="utf-8")
        self.assertIn("otelax-voice", lua)

    def test_phase05_ld_preload_sanitization_menu_geometry_buttons_and_binds(self) -> None:
        from menu_model import clean_subprocess_env, compute_menu_geometry

        cleaned_only = clean_subprocess_env(
            {"PATH": "/usr/bin", "LD_PRELOAD": "/usr/lib64/libgtk4-layer-shell.so.0"}
        )
        self.assertNotIn("LD_PRELOAD", cleaned_only)
        self.assertEqual(cleaned_only["PATH"], "/usr/bin")

        cleaned_mixed = clean_subprocess_env(
            {"LD_PRELOAD": "/usr/lib64/libgtk4-layer-shell.so.0:/usr/lib64/libcustom.so"}
        )
        self.assertEqual(cleaned_mixed["LD_PRELOAD"], "/usr/lib64/libcustom.so")

        for w, h in ((1280, 720), (1366, 768), (1920, 1080), (2560, 1440)):
            mw, mh = compute_menu_geometry(w, h)
            self.assertLessEqual(mw, 640)
            self.assertLessEqual(mw, w)
            self.assertLessEqual(mh, h - 50 - 82)
            self.assertGreaterEqual(mh, 320)

        dock_src = (DESKTOP_LIB / "dock_ui.py").read_text(encoding="utf-8")
        menu_src = (DESKTOP_LIB / "menu_ui.py").read_text(encoding="utf-8")
        self.assertIn("env=clean_subprocess_env()", dock_src)
        self.assertIn("env=clean_subprocess_env()", menu_src)

        panel_src = (REPO_ROOT / "system_files" / "usr" / "lib" / "otelax-panel" / "panel.py").read_text(
            encoding="utf-8"
        )
        jajogua_src = (REPO_ROOT / "system_files" / "usr" / "lib" / "jajogua" / "app.py").read_text(
            encoding="utf-8"
        )
        self.assertIn('decoration_layout="minimize,maximize,close:"', panel_src)
        self.assertIn('decoration_layout="minimize,maximize,close:"', jajogua_src)
        self.assertIn("Gtk.FlowBox", jajogua_src)
        self.assertIn("jajogua-icon-frame", jajogua_src)

        lua = (SKEL_CONFIG / "hypr" / "hyprland.lua").read_text(encoding="utf-8")
        binds = []
        for line in lua.splitlines():
            s = line.strip()
            if s.startswith("hl.bind("):
                key_expr = s.split(",", 1)[0].replace("hl.bind(", "").strip()
                binds.append(key_expr)
        self.assertEqual(len(binds), len(set(binds)), f"Duplicate keybinds found: {binds}")
        for expected in (
            'mainMod .. " + I"',
            'mainMod .. " + A"',
            'mainMod .. " + SHIFT + A"',
            'mainMod .. " + L"',
            'mainMod .. " + D"',
            'mainMod .. " + space"',
            'mainMod .. " + S"',
            'mainMod .. " + E"',
            '"ALT + Tab"',
            '"CTRL + ALT + T"',
        ):
            self.assertIn(expected, binds)


if __name__ == "__main__":
    unittest.main(verbosity=2)
