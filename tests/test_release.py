"""Read-only publication checks and negative tests using isolated files."""

import hashlib
import tempfile
import unittest
from pathlib import Path

from verify import verify_manifest, verify_panels


class ReleaseChecks(unittest.TestCase):
    def test_all_panel_sources(self):
        self.assertEqual(verify_panels(verify_manifest()), 25)

    def test_missing_panel_source(self):
        paths = verify_manifest()
        paths.remove("paper_figures/art/Fig1a.png")
        with self.assertRaisesRegex(ValueError, "Fig1a"):
            verify_panels(paths)

    def test_tamper_and_duplicate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            file = root / "example.txt"
            file.write_bytes(b"original")
            digest = hashlib.sha256(file.read_bytes()).hexdigest()
            manifest = root / "MANIFEST.csv"
            row = f"example.txt,{digest}\n"
            manifest.write_text("path,sha256\n" + row * 2)
            with self.assertRaisesRegex(ValueError, "repeated"):
                verify_manifest(root)
            manifest.write_text("path,sha256\n" + row)
            file.write_bytes(b"modified")
            with self.assertRaisesRegex(ValueError, "mismatch"):
                verify_manifest(root)
