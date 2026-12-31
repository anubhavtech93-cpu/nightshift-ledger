import csv
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import nightshift as n


class Calculations(unittest.TestCase):
    def test_overnight(self):
        row = n.validate("2026-12-31T22:00", "2027-01-01T06:00", "30", "125.50")
        self.assertEqual(n.minutes(row), 450)
        self.assertEqual(n.pay_minor(row), 94125)

    def test_half_up(self):
        row = n.validate("2026-12-31T22:00", "2026-12-31T22:30", "0", "0.01")
        self.assertEqual(n.pay_minor(row), 1)

    def test_bad_times(self):
        for start, end in [("2026-12-31T22:00", "2026-12-31T06:00"),
                           ("2026-12-31T22:00", "2026-12-31T22:00"),
                           ("2026-12-31T22:00", "2027-01-02T00:00"),
                           ("2026-02-30T22:00", "2026-03-01T00:00")]:
            with self.subTest(start=start, end=end), self.assertRaises(ValueError):
                n.validate(start, end, "0", "10")

    def test_breaks(self):
        for pause in ("-1", "60", "61", "0.5", ""):
            with self.subTest(pause=pause), self.assertRaises(ValueError):
                n.validate("2026-01-01T10:00", "2026-01-01T11:00", pause, "10")

    def test_bad_rates(self):
        for rate in ("-1", "NaN", "Infinity", "0.001", "abc"):
            with self.subTest(rate=rate), self.assertRaises(ValueError):
                n.rate_minor(rate)


class Cli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.db = self.dir / "ledger.sqlite3"

    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(ROOT / "nightshift.py"), "--db", str(self.db), *map(str, args)],
                              capture_output=True, text=True)

    def test_add_summary_and_overlap(self):
        self.assertEqual(self.run_cli("add", "2026-12-31T22:00", "2027-01-01T06:00", "--break-minutes", "30", "--rate", "100").returncode, 0)
        self.assertIn("750.00", self.run_cli("summary").stdout)
        self.assertNotEqual(self.run_cli("add", "2027-01-01T05:00", "2027-01-01T07:00", "--rate", "100").returncode, 0)
        self.assertIn("Shifts: 1", self.run_cli("summary").stdout)

    def test_csv_roundtrip_and_no_overwrite(self):
        self.run_cli("add", "2026-12-31T22:00", "2027-01-01T06:00", "--rate", "100")
        file = self.dir / "shifts.csv"
        self.assertEqual(self.run_cli("export", file).returncode, 0)
        self.assertNotEqual(self.run_cli("export", file).returncode, 0)
        self.db = self.dir / "other.sqlite3"
        self.assertEqual(self.run_cli("import", file).returncode, 0)
        self.assertIn("800.00", self.run_cli("summary").stdout)

    def test_import_rolls_back(self):
        file = self.dir / "bad.csv"
        file.write_text("start,end,break_minutes,hourly_rate\n2026-01-01T10:00,2026-01-01T11:00,0,10\n2026-01-01T10:30,2026-01-01T12:00,0,10\n")
        self.assertNotEqual(self.run_cli("import", file).returncode, 0)
        self.assertIn("Shifts: 0", self.run_cli("summary").stdout)


if __name__ == "__main__":
    unittest.main()
