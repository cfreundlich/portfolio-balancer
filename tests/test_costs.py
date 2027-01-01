import unittest
from src.pbal.costs import Gains, TaxRates, added_interest, sale_tax, tax_per_dollar, yearly_interest
from src.pbal.try_avoid_sell import TryAvoidSell
from tests.test_issues import IssueCase

RATES = TaxRates(short=0.40, long=0.20)


def position(value, short=0.0, long=0.0, symbol="AAA"):
    return {"Symbol": symbol, "PositionValue": value, "MarkPrice": 10.0,
            "ShortTermPnl": short, "LongTermPnl": long}


class TaxTestCase(unittest.TestCase):
    def test_per_dollar(self):
        self.assertAlmostEqual(tax_per_dollar(position(1000, 100, 200), RATES), 0.08)
        self.assertAlmostEqual(tax_per_dollar(position(1000, 0, -200), RATES), -0.04)
        self.assertEqual(tax_per_dollar(position(0), RATES), 0)

    def test_sale_is_proportional(self):
        self.assertAlmostEqual(sale_tax([(position(1000, 100, 200), 500)], RATES), 40)

    def test_losses_offset_gains(self):
        for short, long, tax in ((-100, 300, 40), (300, -100, 80), (100, -300, 0), (-1, -1, 0)):
            with self.subTest(short=short, long=long):
                sales = [(position(1000, short), 1000), (position(1000, 0, long), 1000)]
                self.assertAlmostEqual(sale_tax(sales, RATES), tax)


    def test_earlier_losses_and_gains(self):
        sale = [(position(1000, 0, 500), 1000)]
        for earlier, tax in ((Gains(0, -500), 0), (Gains(-500, 0), 0), (Gains(0, -200), 60),
                             (Gains(900, 0), 100), (Gains(0, 900), 100)):
            with self.subTest(earlier=earlier):
                self.assertAlmostEqual(sale_tax(sale, RATES, earlier), tax)


class InterestTestCase(unittest.TestCase):
    def test_tiers_are_blended(self):
        self.assertAlmostEqual(yearly_interest(100_000, 0.04, "pro"), 5500)
        self.assertAlmostEqual(yearly_interest(200_000, 0.04, "pro"), 5500 + 5000)
        self.assertAlmostEqual(yearly_interest(200_000, 0.04, "lite"), 13000)

    def test_added_to_existing_loan(self):
        self.assertAlmostEqual(added_interest(20_000, 90_000, 0.04, "pro"), 550 + 500)

    def test_negative_benchmark_counts_as_zero(self):
        self.assertAlmostEqual(yearly_interest(1000, -0.01, "pro"), 15)


class SellOrderTestCase(unittest.TestCase):
    def sells(self, cash, rates=RATES, **positions):
        s = TryAvoidSell(positions, cash, tax_rates=rates)
        return {k: v["BuyVal"] for k, v in s.proposal.items() if v["BuyVal"]}

    def test_least_tax_first_among_overweight(self):
        sells = self.sells(
            -10_000,
            BIG=position(90_000, long=60_000),
            CHEAP=position(80_000, long=8_000),
            SMALL=position(20_000, long=-5_000),  # a loss, but below the target
        )
        self.assertEqual(sells, {"CHEAP": -10_000})

    def test_moves_on_at_the_target(self):
        # the target is 50,000
        sells = self.sells(
            -30_000,
            CHEAP=position(60_000, long=6_000),
            BIG=position(90_000, long=60_000),
            SMALL=position(30_000),
        )
        self.assertEqual(sells, {"CHEAP": -10_000, "BIG": -20_000})

    def test_short_term_costs_more(self):
        held = lambda: dict(ST=position(50_000, short=9_000), LT=position(50_000, long=10_000))
        self.assertEqual(self.sells(-1000, **held()), {"LT": -1000})
        self.assertEqual(self.sells(-1000, TaxRates(0.2, 0.2), **held()), {"ST": -1000})


class CostOutputTestCase(IssueCase):
    def test_sell_versus_borrow(self):
        self.write("AAA,20000,10,10000")
        out = self.cli("-c", "-10000", "-b", "4.5").stdout
        self.assertIn("Selling 10,000 costs about 1,000 in tax", out)
        self.assertIn("Borrowing 10,000 costs about 600 a year in interest (6.00%", out)
        self.assertIn("within 20 months", out)

    def test_buying_shows_interest_only(self):
        self.write("AAA,20000,10,10000")
        out = self.cli("-c", "10000", "-b", "4.5").stdout
        self.assertIn("about 600 a year", out)
        self.assertNotIn("tax", out)

    def test_without_benchmark(self):
        self.write("AAA,20000,10,10000")
        self.assertIn("Pass --benchmark", self.cli("-c", "-1000").stdout)

    def test_uses_loan_from_account(self):
        self.write("AAA,200000,10,0", cash=-100000)
        self.assertIn("(5.50%, IBKR pro, on top of a 100,000 loan)",
                      self.cli("-c", "10000", "-b", "4.5").stdout)


if __name__ == "__main__":
    unittest.main()
