#!/usr/bin/env python3
"""Offline unit tests for Otelax Settings Phase 1 core (config_store, sections, search)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PANEL_LIB = REPO_ROOT / "system_files" / "usr" / "lib" / "otelax-panel"
sys.path.insert(0, str(PANEL_LIB))

import config_store  # noqa: E402
import search_index  # noqa: E402
import sections  # noqa: E402


class TestSettingsCore(unittest.TestCase):
    def test_config_store_save_load_and_validation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            defaults = config_store.load_config(cfg_path, legacy_appearance_path=Path(tmp) / "no_app.json", legacy_input_path=Path(tmp) / "no_inp.json")
            self.assertEqual(defaults.appearance.theme_mode, "dark")
            self.assertEqual(defaults.appearance.window_buttons_side, "left")
            self.assertEqual(defaults.input.kb_layout, "latam")

            custom = config_store.OtelaxSettingsConfig(
                appearance=config_store.OtelaxAppearanceConfig(theme_mode="light", accent_preset="blue", rounding=12),
                input=config_store.OtelaxInputConfig(kb_layout="es", pointer_sensitivity=0.25),
                do_not_disturb=True,
            )
            config_store.save_config(custom, cfg_path)
            loaded = config_store.load_config(cfg_path)
            self.assertEqual(loaded, custom)

            bad = config_store.OtelaxSettingsConfig(
                appearance=config_store.OtelaxAppearanceConfig(theme_mode="neon-invalid")
            )
            with self.assertRaises(ValueError):
                config_store.save_config(bad, cfg_path)

    def test_config_store_migrates_legacy_files_with_input_precedence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            cfg_path = t / "settings" / "config.json"
            leg_app = t / "appearance.json"
            leg_inp = t / "input.json"
            leg_app.write_text(json.dumps({"theme_mode": "auto", "kb_layout": "us", "rounding": 12}), encoding="utf-8")
            leg_inp.write_text(json.dumps({"kb_layout": "es", "left_handed": True}), encoding="utf-8")

            migrated = config_store.load_config(
                cfg_path,
                legacy_appearance_path=leg_app,
                legacy_input_path=leg_inp,
                persist_migration=True,
            )
            self.assertEqual(migrated.appearance.theme_mode, "auto")
            self.assertEqual(migrated.appearance.rounding, 12)
            # input.json takes precedence over appearance.json for kb_layout
            self.assertEqual(migrated.input.kb_layout, "es")
            self.assertTrue(migrated.input.left_handed)
            self.assertTrue(cfg_path.is_file())

    def test_thirteen_settings_categories_registered(self) -> None:
        self.assertEqual(len(sections.SETTINGS_CATEGORIES), 13)
        ids = [s.section_id for s in sections.SETTINGS_CATEGORIES]
        self.assertEqual(len(ids), len(set(ids)))
        for expected in (
            "home", "system", "devices", "network", "personalization",
            "apps", "accounts", "datetime", "gaming", "accessibility",
            "security", "updates", "advanced",
        ):
            self.assertIn(expected, ids)

    def test_global_search_synonyms_and_accent_folding(self) -> None:
        cases = [
            ("Cambiar resolución", "system"),
            ("Activar Bluetooth", "devices"),
            ("Cambiar idioma", "datetime"),
            ("Instalar aplicaciones", "apps"),
            ("Cambiar contraseña", "accounts"),
            ("Actualizar Otelax OS", "updates"),
            ("Configurar GPU", "gaming"),
            ("firewall", "security"),
            ("journalctl", "advanced"),
        ]
        for query, expected_section in cases:
            hits = search_index.search_settings(query)
            self.assertTrue(hits, f"Expected results for '{query}'")
            self.assertEqual(hits[0].section_id, expected_section, f"Query '{query}' hit {hits[0].section_id}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
