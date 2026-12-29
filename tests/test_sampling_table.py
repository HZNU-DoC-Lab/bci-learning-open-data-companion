import shutil
import tempfile
import unittest
from pathlib import Path

from scripts.check_sampling import SOURCE, check


class SamplingTable(unittest.TestCase):
    def test_group_gains(self):
        result = check()
        for label, expected in (("gain_first", 4.60), ("gain_recent", 2.53)):
            self.assertEqual(round(result[label]["mean"], 2), expected)
            self.assertEqual(result[label]["positive_draws"], 50)

    def test_invalid_draws(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / "sampling"
            shutil.copytree(SOURCE, data)
            path = data / "by_seed.csv"
            rows = path.read_text().splitlines()
            for bad in (rows[1].replace("20261208", "20261207"), rows[2],
                        rows[1].rsplit(",", 1)[0] + ",0"):
                path.write_text("\n".join([rows[0], bad, *rows[2:]]))
                with self.assertRaises(ValueError):
                    check(data)
