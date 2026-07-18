from __future__ import annotations

import unittest
from pathlib import Path

from src.fixsound.core.engines import DeepFilterEngine, resolve_engine
from src.fixsound.core.models import AudioSettings


class EngineTests(unittest.TestCase):
    def test_bundled_deepfilter_reports_version(self) -> None:
        engine = DeepFilterEngine()
        self.assertTrue(engine.is_available())
        self.assertIn("0.5.6", engine.version())

    def test_missing_deepfilter_has_explicit_diagnostics(self) -> None:
        engine = DeepFilterEngine(Path("missing-deep-filter.exe"))
        status = engine.diagnostics()
        self.assertFalse(status.available)
        self.assertEqual(status.version, "unavailable")

    def test_auto_resolves_to_bundled_professional_engine(self) -> None:
        engine, warning = resolve_engine(AudioSettings())
        self.assertEqual(engine.name, "deepfilter")
        self.assertIsNone(warning)


if __name__ == "__main__":
    unittest.main()
