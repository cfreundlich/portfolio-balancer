"""One validation class per GitHub issue (#1 - #13). All data here is made up."""
import ast
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from src.pbal.hard_rebal import HardRebal
from src.pbal.try_avoid_sell import TryAvoidSell
from tests import helpers

ROOT = Path(__file__).resolve().parent.parent
# each row is symbol, value, price, unrealized gain
README_EXAMPLE = [
    "FTEC,15000.00,128.62,3343.9673",
    "VAW,10000.00,180.51,893.3955",
    "VCR,6798.48,279.68,1700.9984",
    "VDC,8000,192.75,-1192.065125",
    "VHT,12000.43,242.65,18.5908",
    "VIS,9000,203.87,-2382.175",
    "VNQ,9500,83.1,-1745.915301",
    "VOX,9500.14,105.39,-2075.3452",
    "VPU,13000.99,140.63,4933.423",
    "VSMAX,20100.44,94.73,802.809999",
]


class IssueCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "account.json"
        self.settings = Path(tmp.name) / "settings.json"

    def write(self, *rows, settings=None, **account):
        """Write an account file, and settings that target every row equally."""
        rows = [helpers.parse(row) for row in rows]
        self.path.write_text(json.dumps(helpers.account(*rows, **account)))
        self.settings.write_text(json.dumps(
            {**helpers.SETTINGS, "targets": {row[0]: 1 for row in rows}, **(settings or {})}))

    def buys(self, strategy, rows, cash, increment=3):
        s = strategy(helpers.positions(*map(helpers.parse, rows)), cash, False, increment)
        return {k: v["BuyVal"] for k, v in s.proposal.items()}

    def cli(self, *args):
        """Run the CLI on self.path in a subprocess; a hang fails the test."""
        try:
            return subprocess.run(
                [sys.executable, "-c", "from src.pbal import pbal; pbal()",
                 str(self.path), "--settings", str(self.settings), *args],
                cwd=ROOT, capture_output=True, text=True, timeout=5,
            )
        except subprocess.TimeoutExpired:
            self.fail(f"CLI hung with args {args}")

    def rows(self, result):
        """Parse the printed table into {symbol: [value, price, buyval, shares]}."""
        self.assertEqual(result.returncode, 0, result.stderr)
        parsed = {}
        for line in result.stdout.splitlines()[2:]:
            cells = line.split()
            if len(cells) != 5:
                break
            parsed[cells[0]] = [float(c.replace(",", "")) for c in cells[1:]]
        return parsed

    def assertCleanError(self, result, *mentions):
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(result.stderr.strip(), "expected a message on stderr")
        self.assertNotIn("Traceback", result.stderr)
        for m in mentions:
            self.assertIn(m, result.stderr)


class Issue01DuplicateTestNames(unittest.TestCase):
    def test_no_shadowed_tests(self):
        for path in sorted((ROOT / "tests").glob("test_*.py")):
            for node in ast.parse(path.read_text()).body:
                if isinstance(node, ast.ClassDef):
                    names = [f.name for f in node.body if isinstance(f, ast.FunctionDef)]
                    self.assertEqual(len(names), len(set(names)), f"{path.name}:{node.name}")

    def test_all_three_tiebreakers_exist(self):
        text = (ROOT / "tests/test_try_avoid_sell.py").read_text()
        self.assertIn("class TryAvoidSellTestCase", text)
        for name in ("foo", "bar", "buz"):
            self.assertIn(f"def test_cap_loss_tiebreaker_{name}(", text)


class Issue04HardRebalanceTotals(IssueCase):
    TEN = [f"S{i},10000,10,0" for i in range(10)]

    def test_totals_match_cash(self):
        for cash in (6000, 4000, 0, -3000):
            with self.subTest(cash=cash):
                self.assertEqual(sum(self.buys(HardRebal, self.TEN, cash).values()), cash)

    def test_ties_follow_csv_order(self):
        buys = self.buys(HardRebal, self.TEN, 6000)
        self.assertEqual([k for k, v in buys.items() if v == 1000], [f"S{i}" for i in range(6)])

    def test_uneven_portfolio_never_overspends(self):
        for inc in (1, 2, 3):
            with self.subTest(increment=inc):
                total = sum(self.buys(HardRebal, README_EXAMPLE, 5000, inc).values())
                self.assertAlmostEqual(total, 5000)

    def test_no_positions(self):
        self.assertEqual(HardRebal({}, 1000).proposal, {})


class Issue05Tiebreaker(IssueCase):
    def test_loss_stays_preferred(self):
        rows = ["LOSS,52000,10,-100", "GAIN,50000,10,500"]
        self.assertEqual(self.buys(TryAvoidSell, rows, -3000), {"LOSS": -3000, "GAIN": 0})

    def test_zero_value_position(self):
        rows = ["NEW,0,10,0", "OLD,5000,10,0"]
        self.assertEqual(self.buys(TryAvoidSell, rows, 1000), {"NEW": 1000, "OLD": 0})


class Issue06Oversell(IssueCase):
    SMALL = ["AAA,600,10,0", "BBB,500,10,0"]

    def test_try_avoid_sell(self):
        self.assertEqual(self.buys(TryAvoidSell, self.SMALL, -1000), {"AAA": -600, "BBB": -400})
        self.assertEqual(self.buys(TryAvoidSell, self.SMALL, -1100), {"AAA": -600, "BBB": -500})

    def test_hard_rebalance(self):
        rows = ["AAA,1600,10,0", "BBB,100,10,0"]
        self.assertEqual(self.buys(HardRebal, rows, -1500), {"AAA": -1600, "BBB": 0})

    def test_withdrawing_more_than_everything(self):
        self.write(*self.SMALL)
        for strategy in (TryAvoidSell, HardRebal):
            with self.assertRaises(ValueError):
                strategy(helpers.positions(*map(helpers.parse, self.SMALL)), -5000)
        self.assertCleanError(self.cli("-c", "-5000"))


class Issue07ShareRounding(IssueCase):
    def test_readme_example(self):
        self.write(*README_EXAMPLE)
        rows = self.rows(self.cli("-i", "2", "-c", "5000"))
        bought = {k: v[3] for k, v in rows.items() if v[3]}
        self.assertEqual(bought, {"VCR": 10, "VDC": 8, "VIS": 3, "VNQ": 1})

    def test_full_sale_never_exceeds_holding(self):
        self.write("AAA,600,7,0")
        self.assertEqual(self.rows(self.cli("-c", "-600"))["AAA"][3], -85)

    def test_partial_sale_rounds_to_nearest(self):
        self.write("AAA,9000,7,0")
        self.assertEqual(self.rows(self.cli("-c", "-1000"))["AAA"][3], -143)


class Issue08UninvestedCash(IssueCase):
    def test_reports_leftover(self):
        self.write("AAA,5000,10,0", "BBB,12000,10,0")
        self.assertIn("Requested 1,900, trades total 1,000, difference 900",
                      self.cli("-c", "1900").stdout)

    def test_share_too_expensive(self):
        self.write("AAA,1000,2100,0")
        self.assertIn("difference 1,000", self.cli("-c", "1000").stdout)

    def test_quiet_below_100_dollars(self):
        self.write(*README_EXAMPLE)
        self.assertNotIn("difference", self.cli("-i", "2", "-c", "5000").stdout)
        self.assertNotIn("difference", self.cli("-c", "50").stdout)

    def test_suggests_smaller_increment(self):
        self.write("AAA,5000,10,0")
        self.assertIn("-i 2", self.cli("-c", "500").stdout)
        self.assertNotIn("-i ", self.cli("-c", "1900").stdout)
        self.assertNotIn("-i ", self.cli("-c", "0").stdout)
        self.assertNotIn("-i ", self.cli("-c", "5", "-i", "1").stdout)


class Issue09NumberFormat(IssueCase):
    def test_whole_dollars(self):
        self.write("AAA,1234567.89,10,0", "BBB,2000000,10,0")
        out = self.cli("-c", "-5000").stdout.split("\n\n")[0]  # only the table
        self.assertIn("1,234,568", out)
        self.assertNotIn(".", out)
        self.assertNotIn("e+", out)
        self.assertNotIn(" -0 ", out)
        line = next(l for l in out.splitlines() if l.startswith("BBB"))
        self.assertEqual(line.split()[-1], "-500")


class Issue11CleanErrors(IssueCase):
    def test_missing_file(self):
        self.assertCleanError(self.cli())

    def test_no_rows(self):
        self.write()
        self.assertCleanError(self.cli("-c", "1000"))

    def test_empty_file(self):
        self.path.write_text("")
        self.assertCleanError(self.cli("-c", "1000"))

    def test_bad_values(self):
        for row, field in (("AAA,1000,0,0", "market_price"), ("AAA,1000,-1,0", "market_price"),
                           ("AAA,nan,10,0", "position"), ("AAA,1000,10,inf", "unrealized_pnl")):
            with self.subTest(row=row):
                self.write(row)
                self.assertCleanError(self.cli(), "AAA", field)

    def test_bad_cash(self):
        self.write("AAA,1000,10,0")
        for cash in ("inf", "nan", "abc"):
            with self.subTest(cash=cash):
                self.assertCleanError(self.cli("-c", cash))
        self.assertCleanError(self.cli("--cash=-inf"))


class Issue12Packaging(unittest.TestCase):
    # The real `pip install` check is slow and needs network, so it is not run here.
    def test_layout_and_metadata(self):
        self.assertFalse((ROOT / "src/__init__.py").exists())
        text = (ROOT / "pyproject.toml").read_text()
        self.assertIn("[build-system]", text)
        self.assertIn("requires-python", text)


class Issue13Housekeeping(unittest.TestCase):
    def ignored(self, path):
        r = subprocess.run(["git", "check-ignore", "-q", "--no-index", path], cwd=ROOT)
        return r.returncode == 0

    @unittest.skipUnless((ROOT / ".git").exists(), "needs a git checkout")
    def test_gitignore(self):
        for path in (".DS_Store", "src/pbal/__pycache__/", ".venv/", "account.json", "settings.json",
                     "current_holdings.csv", "gains.xlsx"):
            self.assertTrue(self.ignored(path), path)
        self.assertFalse(self.ignored("settings.example.json"))

    def test_import_leaves_logging_alone(self):
        code = "import src.pbal, logging; assert not logging.getLogger().handlers"
        subprocess.run([sys.executable, "-c", code], cwd=ROOT, check=True, capture_output=True)

    def test_help_text(self):
        r = subprocess.run([sys.executable, "-c", "from src.pbal import pbal; pbal()", "--help"],
                           cwd=ROOT, capture_output=True, text=True, check=True,
                           env={**os.environ, "COLUMNS": "500"})
        self.assertNotIn("overinvesting", r.stdout)
        for amount in ("$10,", "$100,", "$1,000", "$10,000"):
            self.assertIn(amount, r.stdout)

    def test_typos(self):
        readme = (ROOT / "README.md").read_text()
        for typo in ("the the", "8 shared", "should not very", "Venrura"):
            self.assertNotIn(typo, readme)
        doc = (ROOT / "src/pbal/try_avoid_sell.py").read_text()
        self.assertNotIn("free up case", doc)
        self.assertNotIn("the case option", doc)


if __name__ == "__main__":
    unittest.main()
