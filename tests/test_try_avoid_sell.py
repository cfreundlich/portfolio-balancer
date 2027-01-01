import unittest
from src.pbal.costs import TaxRates
from src.pbal.try_avoid_sell import TryAvoidSell
from tests.helpers import positions as make_positions


class TryAvoidSellTestCase(unittest.TestCase):
    @staticmethod
    def _tied(**gains):
        return make_positions(*((k, 50000, 10, gain) for k, gain in gains.items()))

    @staticmethod
    def _basic(cash):
        positions = make_positions(("FOO", 50000, 10, -1000), ("BAR", 100000, 5, 1000))
        return TryAvoidSell(positions, cash)

    def test_basic_0_new_investment(self):
        s = self._basic(0.0)
        self.assertEqual(s.proposal["FOO"]["BuyVal"], 0.0)
        self.assertEqual(s.proposal["BAR"]["BuyVal"], 0.0)

    def test_basic_equalizing_new_investment(self):
        s = self._basic(50000.0)
        self.assertEqual(s.proposal["FOO"]["BuyVal"], 50000.0)
        self.assertEqual(s.proposal["BAR"]["BuyVal"], 0.0)

    def test_basic_new_money_investment(self):
        s = self._basic(100000.0)
        self.assertEqual(s.proposal["FOO"]["BuyVal"], 75000.0)
        self.assertEqual(s.proposal["BAR"]["BuyVal"], 25000.0)

    def test_basic_pull_money_out(self):
        s = self._basic(-10000.0)
        self.assertEqual(s.proposal["FOO"]["BuyVal"], 0.0)
        self.assertEqual(s.proposal["BAR"]["BuyVal"], -10000.0)

    def test_cap_loss_tiebreaker_foo(self):
        positions = self._tied(FOO=-2000, BAR=-1000, BUZ=0)
        s = TryAvoidSell(positions, -1000, tax_rates=TaxRates(0.3, 0.2))
        self.assertEqual(s.proposal["FOO"]["BuyVal"], -1000.0)
        self.assertEqual(s.proposal["BAR"]["BuyVal"], 0)
        self.assertEqual(s.proposal["BUZ"]["BuyVal"], 0)

    def test_cap_loss_tiebreaker_bar(self):
        positions = self._tied(FOO=0, BAR=-1000, BUZ=0)
        s = TryAvoidSell(positions, -1000, tax_rates=TaxRates(0.3, 0.2))
        self.assertEqual(s.proposal["FOO"]["BuyVal"], 0)
        self.assertEqual(s.proposal["BAR"]["BuyVal"], -1000.0)
        self.assertEqual(s.proposal["BUZ"]["BuyVal"], 0)

    def test_cap_loss_tiebreaker_buz(self):
        positions = self._tied(FOO=0, BAR=0, BUZ=-1000)
        s = TryAvoidSell(positions, -1000, tax_rates=TaxRates(0.3, 0.2))
        self.assertEqual(s.proposal["FOO"]["BuyVal"], 0)
        self.assertEqual(s.proposal["BAR"]["BuyVal"], 0)
        self.assertEqual(s.proposal["BUZ"]["BuyVal"], -1000.0)

    @staticmethod
    def _buys(rows, cash):
        positions = {
            k: {"Symbol": k, "PositionValue": v, "MarkPrice": 10.0, "ShortTermPnl": 0.0, "LongTermPnl": pnl}
            for k, v, pnl in rows
        }
        s = TryAvoidSell(positions, cash, tax_rates=TaxRates(0.3, 0.2))
        return {k: v["BuyVal"] for k, v in s.proposal.items()}

    def test_tiebreaker_is_constant_while_selling(self):
        rows = [("LOSS", 52000.0, -100.0), ("GAIN", 50000.0, 500.0)]
        self.assertEqual(self._buys(rows, -3000), {"LOSS": -3000, "GAIN": 0})

    def test_never_sells_more_than_held(self):
        rows = [("AAA", 600.0, 0.0), ("BBB", 500.0, 0.0)]
        self.assertEqual(self._buys(rows, -1000), {"AAA": -600, "BBB": -400})
        self.assertEqual(self._buys(rows, -1100), {"AAA": -600, "BBB": -500})

    def test_zero_value_position(self):
        rows = [("NEW", 0.0, 0.0), ("OLD", 5000.0, 0.0)]
        self.assertEqual(self._buys(rows, 1000), {"NEW": 1000, "OLD": 0})
        self.assertEqual(self._buys(rows, -5000), {"NEW": 0, "OLD": -5000})

    def test_no_tiny_sales(self):
        rows = [("AAA", 9000.0, 0.0), ("BBB", 8500.0, 0.0)]
        self.assertEqual(self._buys(rows, -1050), {"AAA": -1050, "BBB": 0})
        self.assertEqual(self._buys(rows, -50), {"AAA": 0, "BBB": 0})
        rows = [("AAA", 600.0, 0.0), ("BBB", 500.0, 0.0)]
        self.assertEqual(self._buys(rows, -650), {"AAA": -600, "BBB": 0})

    def test_withdraw_everything_in_cents(self):
        rows = [("AAA", 600.1, 0.0), ("BBB", 300.2, 0.0), ("CCC", 1234.57, 0.0)]
        buys = self._buys(rows, -sum(v for _, v, _ in rows))
        for k, v, _ in rows:
            self.assertAlmostEqual(buys[k], -v)

    def test_no_positions(self):
        self.assertEqual(self._buys([], 1000), {})
