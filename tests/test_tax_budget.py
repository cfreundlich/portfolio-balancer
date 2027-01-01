import unittest
from src.pbal.costs import TaxRates
from src.pbal.tax_budget import TaxBudget
from tests.helpers import positions, trade
from tests.test_issues import IssueCase

# the target is 50,000
ROWS = ("LOW", 20_000, 10, 0), ("CHEAP", 60_000, 10, 6_000), ("BIG", 70_000, 10, 35_000)


class TaxBudgetTestCase(unittest.TestCase):
    def strategy(self, limit, cash=0, rows=ROWS, increment=3):
        return TaxBudget(positions(*rows), cash, False, increment, TaxRates(0.4, 0.2), limit)

    def buys(self, *args, **kwargs):
        s = self.strategy(*args, **kwargs)
        return {k: p["BuyVal"] for k, p in s.proposal.items() if p["BuyVal"]}

    def test_stops_at_the_gain_limit(self):
        self.assertEqual(self.buys(500), {"LOW": 5_000, "CHEAP": -5_000})
        # 1,000 of gains from CHEAP, and 4,000 from BIG
        self.assertEqual(self.buys(5_000), {"LOW": 18_000, "CHEAP": -10_000, "BIG": -8_000})

    def test_reaches_the_target_and_no_further(self):
        self.assertEqual(self.buys(1e6), {"LOW": 30_000, "CHEAP": -10_000, "BIG": -20_000})

    def test_no_budget_means_no_sales(self):
        self.assertEqual(self.buys(0), {})
        self.assertEqual(self.buys(-100), {})
        self.assertEqual(self.buys(0, cash=3_000), {"LOW": 3_000})

    def test_losses_add_to_the_budget(self):
        rows = ("LOW", 20_000, 10, 0), ("LOSS", 60_000, 10, -6_000), ("BIG", 70_000, 10, 35_000)
        self.assertEqual(self.buys(0, rows=rows), {"LOW": 12_000, "LOSS": -10_000, "BIG": -2_000})

    def test_trades_add_up_to_cash(self):
        rows = ("A", 20_123, 10, 5), ("B", 61_456, 10, 6_789), ("C", 70_987, 10, 35_000)
        for increment in (1, 2, 3):
            s = self.strategy(4_000, 7_000, rows, increment)
            self.assertAlmostEqual(sum(p["BuyVal"] for p in s.proposal.values()), 7_000)

    def test_remaining(self):
        self.assertEqual(self.strategy(5_000).remaining(), (12_000, 6_000))
        self.assertEqual(self.strategy(1e6).remaining(), (0, 0))

    def test_cannot_free_up_cash(self):
        with self.assertRaises(ValueError):
            self.strategy(0, cash=-1_000)


class TaxBudgetOutputTestCase(IssueCase):
    def run_with(self, *args, losses=5_000, **account):
        self.write(*(",".join(map(str, row)) for row in ROWS), **account,
                   settings={"losses_carried_over": {"short": 0, "long": losses}})
        return self.cli("-s", "tax_budget", *args)

    def test_uses_losses_by_default(self):
        out = self.run_with().stdout
        self.assertIn("about 0 in tax", out)
        self.assertIn("5,000 before, 0 after", out)
        self.assertIn("Still 12,000 above target. Moving it would realize 6,000 more", out)

    def test_gain_limit_option(self):
        self.assertIn("5,000 before, 4,500 after", self.run_with("--gain-limit", "500").stdout)

    def test_gains_realized_this_year_use_up_losses(self):
        sale = trade("BIG", "2027-01-02", 5, 10, "SELL", 4_500)
        self.assertIn("500 before, 0 after", self.run_with(trades=[sale]).stdout)

    def test_wrong_tax_year(self):
        self.assertCleanError(self.run_with(trade_date="2028-01-04"), "2027", "2028")


if __name__ == "__main__":
    unittest.main()
