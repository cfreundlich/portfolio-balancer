import contextlib
import csv
import io
import tempfile
import unittest
from pathlib import Path
from src.pbal.csv import load

PNL = "ClientAccountID,Symbol,UnrealizedSTProfit,UnrealizedSTLoss,UnrealizedLTProfit,UnrealizedLTLoss"
POSITIONS = "ClientAccountID,Symbol,PositionValue,MarkPrice"


class PositionTestCase(unittest.TestCase):
    def _load(self, *lines):
        '''Returns the positions and whatever was printed to stderr.'''
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "export.csv"
            path.write_text("\n".join(lines) + "\n")
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                return load(path), err.getvalue()

    def test_basic(self):
        positions = load("tests/data/basic.csv")
        self.assertEqual(list(positions), ["FOO", "BAR"])  # no total row
        self.assertEqual(positions["FOO"]["PositionValue"], 50000.0)
        self.assertEqual(positions["BAR"]["PositionValue"], 100000.0)
        self.assertEqual(positions["FOO"]["LongTermPnl"], -1000.0)
        self.assertEqual(positions["BAR"]["LongTermPnl"], 1000.0)

    def test_keeps_short_and_long_term_apart(self):
        positions, _ = self._load(PNL, "U0,FOO B,100,-30,2000,-500", POSITIONS, "U0,FOO B,5000,10")
        self.assertEqual(positions["FOO B"]["ShortTermPnl"], 70)
        self.assertEqual(positions["FOO B"]["LongTermPnl"], 1500)

    def test_gains_without_position(self):
        rows = [PNL, "U0,FOO,0,0,1,0", "U0,SOLD,0,0,0,0", "U0,ODD,0,0,5,0", POSITIONS, "U0,FOO,50,10"]
        positions, err = self._load(*rows)
        self.assertEqual(list(positions), ["FOO"])
        self.assertIn("ODD", err)
        self.assertNotIn("SOLD", err)

    def test_position_without_gains(self):
        with self.assertRaisesRegex(ValueError, "BAR"):
            self._load(PNL, "U0,FOO,0,0,1,0", POSITIONS, "U0,FOO,50,10", "U0,BAR,50,10")

    def test_blank_position_symbol(self):
        with self.assertRaisesRegex(ValueError, "line 4: Symbol is blank"):
            self._load(PNL, "U0,FOO,0,0,1,0", POSITIONS, "U0,,50,10")

    def test_fixtures_use_a_fake_account(self):
        '''tests/data is the only place git accepts CSVs, so catch real exports.'''
        for path in Path("tests/data").glob("*.csv"):
            with open(path, newline="") as f:
                accounts = {row[0] for row in csv.reader(f)}
            self.assertEqual(accounts, {"ClientAccountID", "U0000000"}, path)
