#!/usr/bin/env python3
"""Unit tests for JAJOGUA store backend (system_files/usr/lib/jajogua/backend.py).

Runs fully offline using mocked flatpak CLI, synthetic AppStream XML(.gz),
and mocked Flathub API v2 responses.
"""

import gzip
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import List, Sequence

REPO_ROOT = Path(__file__).resolve().parent.parent
JAJOGUA_LIB = REPO_ROOT / "system_files" / "usr" / "lib" / "jajogua"
sys.path.insert(0, str(JAJOGUA_LIB))

import backend  # noqa: E402

SAMPLE_APPSTREAM_XML = """<?xml version="1.0" encoding="UTF-8"?>
<components version="0.14" origin="flathub">
  <component type="desktop-application">
    <id>net.davidotek.pupgui2</id>
    <name>ProtonUp-Qt</name>
    <summary>Install Wine- and Proton-based compatibility tools</summary>
    <description><p>Manage Proton-GE and Wine-GE for Steam and Lutris.</p></description>
    <categories>
      <category>Game</category>
      <category>Utility</category>
    </categories>
    <icon type="cached" width="128" height="128">net.davidotek.pupgui2.png</icon>
  </component>
  <component type="desktop-application">
    <id>com.heroicgameslauncher.hgl</id>
    <name>Heroic Games Launcher</name>
    <summary>Open source Epic, GOG and Amazon Games launcher</summary>
    <categories>
      <category>Game</category>
    </categories>
  </component>
  <component type="desktop-application">
    <id>io.podman_desktop.PodmanDesktop</id>
    <name>Podman Desktop</name>
    <summary>Graphical tool for developing on containers and Kubernetes</summary>
    <categories>
      <category>Development</category>
    </categories>
  </component>
  <component type="runtime">
    <id>org.freedesktop.Platform</id>
    <name>Freedesktop Platform</name>
  </component>
</components>
"""


def make_runner(responses: dict):
    calls: List[List[str]] = []

    def runner(cmd: Sequence[str]) -> subprocess.CompletedProcess:
        cmd_list = list(cmd)
        calls.append(cmd_list)
        key = tuple(cmd_list[1:])
        if key in responses:
            val = responses[key]
            if isinstance(val, Exception):
                raise val
            return val
        raise AssertionError(f"Unexpected flatpak command: {cmd_list}")

    return runner, calls


class TestJajoguaBackend(unittest.TestCase):
    def test_parse_appstream_xml_and_gzip(self):
        with tempfile.TemporaryDirectory() as tmp:
            xml_path = Path(tmp) / "appstream.xml"
            gz_path = Path(tmp) / "appstream.xml.gz"
            xml_path.write_text(SAMPLE_APPSTREAM_XML, encoding="utf-8")
            with gzip.open(gz_path, "wt", encoding="utf-8") as fh:
                fh.write(SAMPLE_APPSTREAM_XML)

            apps_plain = backend.load_appstream_file(xml_path)
            apps_gz = backend.load_appstream_file(gz_path)
            # Runtime component must be ignored; 3 desktop-application components remain
            self.assertEqual(len(apps_plain), 3)
            self.assertEqual(len(apps_gz), 3)
            ids = {a.app_id for a in apps_gz}
            self.assertEqual(
                ids,
                {
                    "net.davidotek.pupgui2",
                    "com.heroicgameslauncher.hgl",
                    "io.podman_desktop.PodmanDesktop",
                },
            )

    def test_search_offline_by_name_summary_and_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            xml_path = Path(tmp) / "appstream.xml"
            xml_path.write_text(SAMPLE_APPSTREAM_XML, encoding="utf-8")
            catalog = backend.load_appstream_file(xml_path)

            res_name = backend.search_apps(catalog, "heroic")
            self.assertEqual([a.app_id for a in res_name], ["com.heroicgameslauncher.hgl"])

            res_summary = backend.search_apps(catalog, "kubernetes")
            self.assertEqual([a.app_id for a in res_summary], ["io.podman_desktop.PodmanDesktop"])

            res_all = backend.search_apps(catalog, "")
            self.assertEqual(len(res_all), 3)

    def test_list_installed_separates_user_and_system_scope(self):
        runner, _ = make_runner(
            {
                ("list", "--user", "--app", "--columns=application"): subprocess.CompletedProcess(
                    args=[], returncode=0, stdout="com.heroicgameslauncher.hgl\n", stderr=""
                ),
                ("list", "--system", "--app", "--columns=application"): subprocess.CompletedProcess(
                    args=[], returncode=0, stdout="net.davidotek.pupgui2\n", stderr=""
                ),
            }
        )
        installed = backend.list_installed_apps(runner=runner)
        self.assertEqual(installed["com.heroicgameslauncher.hgl"], backend.InstallScope.USER)
        self.assertEqual(installed["net.davidotek.pupgui2"], backend.InstallScope.SYSTEM)

    def test_install_user_app_ensures_flathub_and_installs_without_root(self):
        runner, calls = make_runner(
            {
                (
                    "remote-add",
                    "--user",
                    "--if-not-exists",
                    "flathub",
                    backend.FLATHUB_REPO_URL,
                ): subprocess.CompletedProcess(args=[], returncode=0, stdout="", stderr=""),
                (
                    "install",
                    "--user",
                    "-y",
                    "flathub",
                    "com.heroicgameslauncher.hgl",
                ): subprocess.CompletedProcess(args=[], returncode=0, stdout="Installed.\n", stderr=""),
            }
        )
        backend.install_app("com.heroicgameslauncher.hgl", runner=runner)
        self.assertEqual(len(calls), 2)
        self.assertIn("--user", calls[1])

    def test_uninstall_user_app_succeeds_and_blocks_system_app(self):
        runner, calls = make_runner(
            {
                ("list", "--user", "--app", "--columns=application"): subprocess.CompletedProcess(
                    args=[], returncode=0, stdout="com.heroicgameslauncher.hgl\n", stderr=""
                ),
                ("list", "--system", "--app", "--columns=application"): subprocess.CompletedProcess(
                    args=[], returncode=0, stdout="net.davidotek.pupgui2\n", stderr=""
                ),
                ("uninstall", "--user", "-y", "com.heroicgameslauncher.hgl"): subprocess.CompletedProcess(
                    args=[], returncode=0, stdout="Uninstalled.\n", stderr=""
                ),
            }
        )
        # System app is read-only in JAJOGUA
        with self.assertRaises(backend.SystemAppReadOnlyError):
            backend.uninstall_app("net.davidotek.pupgui2", runner=runner)

        # User app can be uninstalled cleanly
        backend.uninstall_app("com.heroicgameslauncher.hgl", runner=runner)
        self.assertTrue(any("uninstall" in c and "--user" in c for c in calls))

    def test_fetch_flathub_details_parses_v2_json_and_handles_offline(self):
        payload = {
            "id": "com.heroicgameslauncher.hgl",
            "name": "Heroic Games Launcher",
            "summary": "Open source Epic, GOG and Amazon Games launcher",
            "description": "<p>Play your games on Linux.</p>",
            "developer_name": "Heroic Games Launcher",
            "icon": "https://dl.flathub.org/repo/appstream/x86_64/icons/128x128/com.heroicgameslauncher.hgl.png",
            "categories": ["Game"],
            "screenshots": [
                {"sizes": [{"width": "1280", "src": "https://dl.flathub.org/media/heroic1.png"}]}
            ],
        }

        def ok_fetcher(url: str) -> str:
            self.assertEqual(url, "https://flathub.org/api/v2/appstream/com.heroicgameslauncher.hgl")
            return json.dumps(payload)

        details = backend.fetch_flathub_details("com.heroicgameslauncher.hgl", http_get=ok_fetcher)
        self.assertEqual(details.name, "Heroic Games Launcher")
        self.assertEqual(details.developer, "Heroic Games Launcher")
        self.assertEqual(len(details.screenshots), 1)
        self.assertTrue(details.icon_url.startswith("https://"))

        def offline_fetcher(_url: str) -> str:
            raise OSError("Network unreachable")

        with self.assertRaises(backend.FlathubApiError):
            backend.fetch_flathub_details("com.heroicgameslauncher.hgl", http_get=offline_fetcher)

    def test_flatpak_missing_raises_typed_error(self):
        def missing_runner(_cmd: Sequence[str]):
            raise FileNotFoundError("flatpak not found")

        with self.assertRaises(backend.FlatpakNotFoundError):
            backend.list_installed_apps(runner=missing_runner)

    def test_rejects_invalid_app_id(self):
        with self.assertRaises(ValueError):
            backend.install_app("invalid id; rm -rf /")
        with self.assertRaises(ValueError):
            backend.fetch_flathub_details("../etc/passwd")

    def test_fetch_flathub_collection_parses_hits_and_validates(self):
        payload = {
            "hits": [
                {
                    "app_id": "org.example.RecentApp",
                    "name": "Recent App",
                    "summary": "Actualizada hoy",
                    "description": "<p>Novedades</p>",
                    "developer_name": "Example Dev",
                    "icon": "https://dl.flathub.org/media/recent.png",
                    "main_categories": "development",
                },
                {
                    "app_id": "bad id; rm -rf /",
                    "name": "Invalid",
                },
            ]
        }

        def ok_fetcher(url: str) -> str:
            self.assertEqual(
                url,
                "https://flathub.org/api/v2/collection/recently-updated?page=1&per_page=10",
            )
            return json.dumps(payload)

        items = backend.fetch_flathub_collection("recently-updated", page=1, per_page=10, http_get=ok_fetcher)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].app_id, "org.example.RecentApp")
        self.assertEqual(items[0].name, "Recent App")
        self.assertEqual(items[0].categories, ("development",))
        self.assertTrue(items[0].icon_url.startswith("https://"))

        with self.assertRaises(ValueError):
            backend.fetch_flathub_collection("unknown-collection")

        def offline_fetcher(_url: str) -> str:
            raise OSError("Network unreachable")

        with self.assertRaises(backend.FlathubApiError):
            backend.fetch_flathub_collection("recently-updated", http_get=offline_fetcher)

    def test_appstream_icon_resolution_and_icon_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            icon_dir = base / "icons" / "128x128"
            icon_dir.mkdir(parents=True)
            icon_file = icon_dir / "net.davidotek.pupgui2.png"
            icon_file.write_bytes(b"\x89PNG\r\n\x1a\n")

            xml_path = base / "appstream.xml"
            xml_path.write_text(SAMPLE_APPSTREAM_XML, encoding="utf-8")
            apps = backend.load_appstream_file(xml_path)
            pup = next(a for a in apps if a.app_id == "net.davidotek.pupgui2")
            self.assertEqual(pup.icon_url, str(icon_file))

            cache_dir = base / "cache"
            cache_path = backend.resolve_icon_cache_path("org.example.Demo", cache_dir=cache_dir)
            self.assertEqual(cache_path.parent, cache_dir.resolve())
            with self.assertRaises(ValueError):
                backend.resolve_icon_cache_path("../evil", cache_dir=cache_dir)

            calls = []

            def fake_bytes(url: str) -> bytes:
                calls.append(url)
                return b"\x89PNG\r\n\x1a\nDATA"

            url = "https://dl.flathub.org/media/demo.png"
            saved1 = backend.download_icon_cached("org.example.Demo", url, cache_dir=cache_dir, fetcher=fake_bytes)
            saved2 = backend.download_icon_cached("org.example.Demo", url, cache_dir=cache_dir, fetcher=fake_bytes)
            self.assertEqual(saved1, cache_path)
            self.assertEqual(saved2, cache_path)
            self.assertEqual(len(calls), 1)
            self.assertIsNone(
                backend.download_icon_cached("org.example.Demo", "http://insecure.example/a.png", cache_dir=cache_dir)
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
