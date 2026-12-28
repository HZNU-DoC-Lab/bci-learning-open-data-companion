"""Plot dependencies, aggregate integrity and output isolation."""

import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from plot import output_directory
from verify import FIGURES, INDEX, ROOT, plot_inputs, verify_manifest, verify_panels


class FigureChecks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def fixture(self, names):
        manifest = self.root / "MANIFEST.csv"
        lines = ["path,sha256"]
        for name in sorted(names):
            content = name.encode("utf-8")
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
            lines.append(f"{name},{hashlib.sha256(content).hexdigest()}")
        manifest.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def test_exact_supplement_inputs(self):
        required = plot_inputs(["FigS2"])
        self.assertEqual(required, {
            "paper_figures/render.R", "paper_figures/lib/tables.R",
            "paper_figures/lib/common.R", "paper_figures/by_figure/FigS2.R",
            "data/figures/policy.csv",
        })
        self.fixture(required)
        self.assertEqual(verify_manifest(self.root, required=required), required)
        with self.assertRaisesRegex(ValueError, "Missing manifest entries"):
            verify_manifest(self.root, required=plot_inputs(["FigS2", "Fig1"]))

    def test_archive_and_plot_are_independent(self):
        required = plot_inputs(FIGURES)
        self.fixture(required | {"README.md", "figures/Fig1.png"})
        (self.root / "README.md").write_text("Edited", encoding="utf-8")
        (self.root / "figures/Fig1.png").unlink()
        self.assertEqual(verify_manifest(self.root, required=required), required)
        with self.assertRaisesRegex(ValueError, "README.md"):
            verify_manifest(self.root)

    def test_corrupt_required_inputs(self):
        self.fixture(plot_inputs(FIGURES))
        for target, path in (("FigS2", "data/figures/policy.csv"),
                             ("Fig2", "paper_figures/art/Fig2b.png"),
                             ("Fig1", "paper_figures/by_figure/Fig1.R")):
            with self.subTest(target=target):
                (self.root / path).write_bytes(b"modified")
                with self.assertRaisesRegex(ValueError, path):
                    verify_manifest(self.root, required=plot_inputs([target]))
        verify_manifest(self.root, required=plot_inputs(["Fig3"]))

    def test_wrong_source_for_valid_panel(self):
        index = self.root / INDEX
        index.parent.mkdir()
        index.write_text((ROOT / INDEX).read_text(encoding="utf-8").replace(
            "data/figures/sample.csv", "data/figures/visits.csv", 1), encoding="utf-8")
        paths = {INDEX, "figures/Fig1.png", "paper_figures/Figures/Fig1.pdf",
                 "paper_figures/Figures/Fig1.svg"} | plot_inputs(FIGURES)
        with self.assertRaisesRegex(ValueError, "Fig1b"):
            verify_panels(paths, self.root)

    def test_output_locations(self):
        for out in (self.root, self.root / "paper_figures", self.root / "figures",
                    self.root / "build/../data"):
            with self.assertRaises(ValueError):
                output_directory(out, self.root)
        self.assertEqual(output_directory(self.root / "build/out", self.root),
                         self.root / "build/out")

    def test_linked_output_rejected(self):
        out = self.root / "build"
        # No OS-specific symlink privileges are needed to test the guard.
        linked = out / "figures"
        with patch.object(Path, "is_symlink", autospec=True,
                          side_effect=lambda path: path == linked):
            with self.assertRaisesRegex(ValueError, "linked"):
                output_directory(out, self.root)


if __name__ == "__main__":
    unittest.main()
