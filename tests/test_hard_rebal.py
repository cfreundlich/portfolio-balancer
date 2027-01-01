import unittest
from src.pbal.hard_rebal import HardRebal
from tests.helpers import positions as make_positions


class HardRebalTestCase(unittest.TestCase):
    @staticmethod
    def _basic(cash):
        positions = make_positions(("FOO", 50000, 10, -1000), ("BAR", 100000, 5, 1000))
        return HardRebal(positions, cash)

    def test_basic_0_new_investment(self):
        s = self._basic(0.0)
        self.assertEqual(s.proposal["FOO"]["BuyVal"], 25000.0)
        self.assertEqual(s.proposal["BAR"]["BuyVal"], -25000.0)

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
        self.assertEqual(s.proposal["FOO"]["BuyVal"], 20000.0)
        self.assertEqual(s.proposal["BAR"]["BuyVal"], -30000.0)

    def test_table(self):
        s = self._basic(50000.0)
        table = s.table()
        self.assertListEqual(
            ["Symbol", "InitialValue", "MarkPrice", "BuyVal", "BuyShares"], table[0]
        )
        self.assertListEqual(["FOO", 50000.0, 10.0], table[1][:-2])
        self.assertListEqual(["BAR", 100000.0, 5.0], table[2][:-2])

        self.assertListEqual([50000.0, 5000], table[1][-2:])
        self.assertListEqual([0.0, 0], table[2][-2:])

    @staticmethod
    def _buys(values, cash):
        positions = {
            k: {"Symbol": k, "PositionValue": v, "MarkPrice": 10.0, "ShortTermPnl": 0.0, "LongTermPnl": 0.0}
            for k, v in values.items()
        }
        s = HardRebal(positions, cash)
        return {k: v["BuyVal"] for k, v in s.proposal.items()}

    def test_total_matches_cash(self):
        ten = {f"S{i}": 10000.0 for i in range(10)}
        buys = self._buys(ten, 6000)
        self.assertEqual(list(buys.values()), [1000.0] * 6 + [0.0] * 4)
        self.assertEqual(sum(self._buys(ten, 4000).values()), 4000)
        self.assertEqual(sum(self._buys(ten, 0).values()), 0)

    def test_never_sells_more_than_held(self):
        buys = self._buys({"AAA": 1600.0, "BBB": 100.0}, -1500)
        self.assertEqual(buys, {"AAA": -1600, "BBB": 0})

    def test_clamped_sale_still_covers_withdrawal(self):
        # AAA is rounded to -2000 but only 1950 is held
        values = {"AAA": 1950.0, "BBB": 100.0, "CCC": 100.0, "DDD": 100.0}
        buys = self._buys(values, -2000)
        self.assertEqual(buys, {"AAA": -1950, "BBB": 0, "CCC": 0, "DDD": -100})

    def test_no_positions(self):
        self.assertEqual(self._buys({}, 1000), {})
