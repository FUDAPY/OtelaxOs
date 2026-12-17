#!/usr/bin/env python3
"""Offline unit tests for JAJOGUA curated catalog (no GTK, no network)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
JAJOGUA_LIB = REPO_ROOT / "system_files" / "usr" / "lib" / "jajogua"
CURATED_JSON = REPO_ROOT / "system_files" / "usr" / "share" / "jajogua" / "curated.json"

sys.path.insert(0, str(JAJOGUA_LIB))

import curated  # noqa: E402

EXCLUDED_EXACT_IDS = {
    "com.valvesoftware.Steam",
    "net.davidotek.pupgui2",
    "com.vscodium.codium",
    "io.github.vscodium",
}
EXCLUDED_PREFIXES = (
    "com.microsoft.",
    "com.jetbrains.",
)


class TestJajoguaCurated(unittest.TestCase):
    def test_curated_json_loads_with_two_expected_categories(self) -> None:
        categories = curated.load_curated(CURATED_JSON)
        self.assertEqual(len(categories), 2)
        names = [c.name for c in categories]
        self.assertEqual(names, ["Programación", "Gaming"])
        for category in categories:
            self.assertGreater(len(category.apps), 0)

    def test_all_app_ids_match_reverse_dns_pattern(self) -> None:
        categories = curated.load_curated(CURATED_JSON)
        for category in categories:
            for app in category.apps:
                self.assertRegex(app.app_id, curated.REVERSE_DNS_RE)
                self.assertIsInstance(app.verified, bool)
                self.assertTrue(app.name)
                self.assertTrue(app.summary)
                self.assertTrue(app.license)

    def test_no_duplicate_app_ids(self) -> None:
        categories = curated.load_curated(CURATED_JSON)
        all_ids = [app.app_id for c in categories for app in c.apps]
        self.assertEqual(len(all_ids), len(set(all_ids)))

    def test_excluded_apps_are_absent(self) -> None:
        categories = curated.load_curated(CURATED_JSON)
        for category in categories:
            for app in category.apps:
                self.assertNotIn(app.app_id, EXCLUDED_EXACT_IDS)
                for prefix in EXCLUDED_PREFIXES:
                    self.assertFalse(
                        app.app_id.lower().startswith(prefix),
                        f"App excluida detectada: {app.app_id}",
                    )

    def test_invalid_json_raises_clear_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad_file = Path(tmp) / "broken.json"
            bad_file.write_text("{not-valid-json", encoding="utf-8")
            with self.assertRaises(curated.CuratedCatalogError) as ctx:
                curated.load_curated(bad_file)
            self.assertIn("JSON inválido", str(ctx.exception))

    def test_empty_category_raises_clear_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            empty_cat = Path(tmp) / "empty.json"
            empty_cat.write_text(
                json.dumps({"categories": [{"name": "Programación", "apps": []}]}),
                encoding="utf-8",
            )
            with self.assertRaises(curated.CuratedCatalogError) as ctx:
                curated.load_curated(empty_cat)
            self.assertIn("lista no vacía", str(ctx.exception))

    def test_duplicate_app_id_rejected(self) -> None:
        payload = {
            "categories": [
                {
                    "name": "Programación",
                    "apps": [
                        {
                            "app_id": "org.gnome.meld",
                            "name": "Meld",
                            "summary": "Diff",
                            "license": "GPL-2.0+",
                            "verified": False,
                        }
                    ],
                },
                {
                    "name": "Gaming",
                    "apps": [
                        {
                            "app_id": "org.gnome.meld",
                            "name": "Meld duplicado",
                            "summary": "Diff",
                            "license": "GPL-2.0+",
                            "verified": False,
                        }
                    ],
                },
            ]
        }
        with tempfile.TemporaryDirectory() as tmp:
            dup_file = Path(tmp) / "dup.json"
            dup_file.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaises(curated.CuratedCatalogError) as ctx:
                curated.load_curated(dup_file)
            self.assertIn("duplicado", str(ctx.exception))

    def test_invalid_app_id_and_non_bool_verified_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad_id = Path(tmp) / "bad_id.json"
            bad_id.write_text(
                json.dumps(
                    {
                        "categories": [
                            {
                                "name": "Gaming",
                                "apps": [
                                    {
                                        "app_id": "lutris",
                                        "name": "Lutris",
                                        "summary": "Juegos",
                                        "license": "GPL-3.0",
                                        "verified": True,
                                    }
                                ],
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaises(curated.CuratedCatalogError) as ctx:
                curated.load_curated(bad_id)
            self.assertIn("reverse DNS", str(ctx.exception))

            bad_verified = Path(tmp) / "bad_verified.json"
            bad_verified.write_text(
                json.dumps(
                    {
                        "categories": [
                            {
                                "name": "Gaming",
                                "apps": [
                                    {
                                        "app_id": "net.lutris.Lutris",
                                        "name": "Lutris",
                                        "summary": "Juegos",
                                        "license": "GPL-3.0",
                                        "verified": "yes",
                                    }
                                ],
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaises(curated.CuratedCatalogError) as ctx2:
                curated.load_curated(bad_verified)
            self.assertIn("booleano", str(ctx2.exception))

    def test_verification_label_for_verified_and_unverified_entries(self) -> None:
        self.assertEqual(curated.verification_label(True), "✅ Verificada en Flathub")
        self.assertEqual(curated.verification_label(False), "⚠️ Sin verificación de Flathub")

        categories = curated.load_curated(CURATED_JSON)
        unverified_count = 0
        verified_count = 0
        for category in categories:
            for app in category.apps:
                label = curated.verification_label(app.verified)
                if app.verified:
                    verified_count += 1
                    self.assertEqual(label, "✅ Verificada en Flathub")
                else:
                    unverified_count += 1
                    self.assertEqual(label, "⚠️ Sin verificación de Flathub")
        self.assertGreater(unverified_count, 0)
        self.assertGreater(verified_count, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
