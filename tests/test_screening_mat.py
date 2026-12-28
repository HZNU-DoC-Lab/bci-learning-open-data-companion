"""The external reader and actual source files are not needed for these tests."""

from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import h5py
import numpy as np

from bci_learning import screening_mat as mat


class TrialExport(unittest.TestCase):
    def test_digest_before_import(self):
        with TemporaryDirectory() as tmp:
            reader = Path(tmp) / "incorrect.py"
            reader.write_text("raise AssertionError('unexpected execution')")
            with self.assertRaisesRegex(ValueError, "Wrong external"):
                mat._reader(reader)

    def test_member_identity(self):
        group, person, day, run = mat._identity(
            "JointLearning/S999/S999_sess03_run04UD.mat"
        )
        self.assertEqual(
            (group, person, day, run),
            ("JointLearning", "JointLearning:S999", 3, "04UD"),
        )
        for name in [
            "JointLearning/S999/S998_sess03_run04.mat",
            "JointLearning/S999/S999_run0.mat",
        ]:
            with self.assertRaises(ValueError):
                mat._identity(name)

    def test_reference_and_size_limit(self):
        with h5py.File("test.h5", "w", driver="core", backing_store=False) as f:
            d = f.create_dataset("content", data=[ord(x) for x in "text"])
            d.attrs["MATLAB_class"] = "char"
            refs = f.create_dataset("refs", (1, 1), dtype=h5py.ref_dtype)
            refs[0, 0] = d.ref
            self.assertEqual(mat._read(refs, 10).item(), "text")
            with self.assertRaises(ValueError):
                mat._read(refs, 3)

    def test_string_object_mapping(self):
        data = "1D".encode("utf-16-le").ljust(8, b"\x00")
        header = np.array([1, 2, 1, 1, 2], dtype="<u8").tobytes()
        item = mat._strings(np.frombuffer(header + data, dtype="<u8"))
        marker = np.array([3707764736, 2, 1, 1, 1, 1], dtype="<u4")
        objs = np.array([[0] * 6, [1, 0, 0, 1, 0, 0]], dtype="<u4")
        self.assertEqual(mat._text(marker, objs, [item]), "1D")
        with self.assertRaises(ValueError):
            mat._text(marker, objs, [])

    def test_missing_accuracy_retains_trial(self):
        data = np.empty(2, dtype=object)
        data[:] = [np.array([1, 2]), np.array([1, 0])]
        properties = dict(nrows=2, varnames=["trial_index", "target_label"], data=data)
        stub = SimpleNamespace(
            _REQUIRED_PROPERTIES=set(properties),
            _read_object_properties=lambda _: {1: properties},
            _resolve=lambda field, *_: field,
            _to_scalar=lambda x: x,
        )
        t = mat._trials(stub, [], [])
        self.assertTrue(np.isnan(t["online_acc"]).all())
        np.testing.assert_array_equal(t["target_label"], [1, 0])
        properties["nrows"] = 3
        with self.assertRaises(ValueError):
            mat._trials(stub, [], [])

    def test_cli_discovery(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "JointLearning" / "S999"
            folder.mkdir(parents=True)
            for name in ["S999_run0.mat", "S999_sess01_run01.mat"]:
                (folder / name).touch()
            with (
                patch.object(mat, "RUN_COUNTS", {"JointLearning": 1}),
                patch.object(mat, "_reader", return_value=None),
                patch.object(mat, "_run", return_value=[]) as read,
                patch.object(mat, "_save", return_value=0),
            ):
                mat.run(root, root / "reader", root / "test.csv")
            self.assertEqual(
                read.call_args.args[0], "JointLearning/S999/S999_sess01_run01.mat"
            )
            self.assertEqual(read.call_count, 1)
