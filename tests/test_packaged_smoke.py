from __future__ import annotations

import os
import subprocess
import time
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PACKAGED_EXE = ROOT / "dist" / "FixSound" / "FixSound.exe"


@unittest.skipUnless(PACKAGED_EXE.is_file(), "Packaged EXE has not been built")
class PackagedSmokeTests(unittest.TestCase):
    def test_packaged_exe_starts_without_python_or_ffmpeg_on_path(self) -> None:
        environment = os.environ.copy()
        environment["QT_QPA_PLATFORM"] = "offscreen"
        process = subprocess.Popen(
            [str(PACKAGED_EXE)],
            cwd=PACKAGED_EXE.parent,
            env=environment,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        try:
            time.sleep(3)
            return_code = process.poll()
            if return_code is not None:
                output = process.stdout.read() if process.stdout else ""
                self.fail(f"Packaged application exited with {return_code}: {output}")
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
            if process.stdout:
                process.stdout.close()


if __name__ == "__main__":
    unittest.main()

