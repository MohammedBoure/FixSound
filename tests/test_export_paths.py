from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.fixsound.core.media import AudioExportRequest, MediaError, default_audio_output_path
from src.fixsound.core.models import AudioSettings


class ExportPathTests(unittest.TestCase):
    def test_audio_output_path_adds_a_counter_without_overwriting(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            source = folder / "معلق test.wav"
            source.touch()
            first = default_audio_output_path(source, "wav")
            first.touch()
            second = default_audio_output_path(source, "wav")
            self.assertEqual(first.name, "معلق test_enhanced.wav")
            self.assertEqual(second.name, "معلق test_enhanced_2.wav")
            self.assertNotEqual(source.resolve(), second.resolve())

    def test_export_request_rejects_source_as_output(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "speech.wav"
            source.touch()
            with self.assertRaises(MediaError):
                AudioExportRequest(source, output_path=source, settings=AudioSettings()).validate()


if __name__ == "__main__":
    unittest.main()
