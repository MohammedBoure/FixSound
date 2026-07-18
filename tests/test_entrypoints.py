from __future__ import annotations

import os
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ENTRYPOINT_DIR = ROOT / "src" / "fixsound"


class EntryPointTests(unittest.TestCase):
    def test_app_py_can_be_imported_as_a_direct_file(self) -> None:
        environment = os.environ.copy()
        environment["QT_QPA_PLATFORM"] = "offscreen"
        result = subprocess.run(
            [sys.executable, "-c", "import app; print(app.MainWindow.__name__)"],
            cwd=ENTRYPOINT_DIR,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "MainWindow")

    def test_dunder_main_can_be_imported_as_a_direct_file(self) -> None:
        environment = os.environ.copy()
        environment["QT_QPA_PLATFORM"] = "offscreen"
        result = subprocess.run(
            [sys.executable, "-c", "import runpy; runpy.run_path('__main__.py', run_name='not_main')"],
            cwd=ENTRYPOINT_DIR,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()

