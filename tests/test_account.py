import json
import tempfile
import unittest
from pathlib import Path
from src.pbal.account import load_account
from src.pbal.settings import load_settings
from src.pbal.try_avoid_sell import TryAvoidSell
from tests.helpers import SETTINGS, account, trade

ROOT = Path(__file__).resolve().parent.parent


class FileCase(unittest.TestCase):
    def load(self, data, loader, *args):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "data.json"
            path.write_text(json.dumps(data))
            return loader(str(path), *args)

    def account(self, data, *targets):
        return self.load(data, load_account, {k: 1.0 for k in targets or ("AAA",)})


class AccountTestCase(FileCase):
    def test_loan_is_negative_cash(self):
        self.assertEqual(self.account(account(("AAA", 1000, 10, 0), cash=-300)).loan, 300)
        self.assertEqual(self.account(account(("AAA", 1000, 10, 0), cash=300)).loan, 0)

    def test_fund_suffix(self):
        loaded = self.account(account(("VSMAX   FUND", 1000, 10, 0), ("BF B", 1000, 10, 0)),
                              "VSMAX", "BF B").positions
        self.assertTrue(loaded["VSMAX"]["Fund"])
        self.assertFalse(loaded["BF B"]["Fund"])

    def gains(self, *trades, **extra):
        # 100 shares now worth 10, with a total gain of 400
        p = self.account(account(("AAA", 1000, 10, 400), trades=trades, **extra)).positions["AAA"]
        return p["ShortTermPnl"], p["LongTermPnl"]

    def test_purchases_of_the_past_year_are_short_term(self):
        self.assertEqual(self.gains(trade("AAA", "2026-06-01", 20, 7)), (60, 340))
        self.assertEqual(self.gains(trade("AAA", "2026-06-01", 20, 12)), (-40, 440))
        self.assertEqual(self.gains(trade("BBB", "2026-06-01", 20, 7)), (0, 400))

    def test_long_term_after_more_than_a_year(self):
        self.assertEqual(self.gains(trade("AAA", "2026-01-04", 20, 7))[0], 60)
        self.assertEqual(self.gains(trade("AAA", "2026-01-03", 20, 7))[0], 0)
        self.assertEqual(
            self.gains(trade("AAA", "2027-02-28", 20, 7), trade_date="2028-02-29")[0], 60)

    def test_newest_purchases_are_the_ones_still_held(self):
        trades = trade("AAA", "2026-05-01", 90, 1), trade("AAA", "2026-06-01", 80, 9)
        self.assertEqual(self.gains(*trades), (80 * 1 + 20 * 9, 140))

    def test_trade_in_two_periods_counts_once(self):
        data = account(("AAA", 1000, 10, 400), trades=[trade("AAA", "2026-12-31", 20, 7)])
        data["trades"]["YEAR_TO_DATE"] = data["trades"]["LAST_QUARTER"]
        self.assertEqual(self.account(data).positions["AAA"]["ShortTermPnl"], 60)

    def test_realized_this_year(self):
        sales = (trade("AAA", "2027-01-02", 5, 10, "SELL", 70), trade("AAA", "2026-12-30", 5, 10, "SELL", 900))
        self.assertEqual(self.account(account(("AAA", 1000, 10, 0), trades=sales)).realized, 70)

    def test_fund_not_held_yet(self):
        data = account(("AAA", 1000, 10, 0), prices={"NEW": 50})
        loaded = self.account(data, "AAA", "NEW").positions
        self.assertEqual(TryAvoidSell(loaded, 1000).proposal["NEW"]["BuyVal"], 1000)
        with self.assertRaisesRegex(ValueError, "MISSING"):
            self.account(data, "AAA", "MISSING")

    def test_unlisted_holdings_are_left_alone(self):
        loaded = self.account(account(("AAA", 1000, 10, 0), ("ODD", 500, 10, 0)))
        self.assertEqual(list(loaded.positions), ["AAA"])
        self.assertEqual(list(loaded.unlisted), ["ODD"])

    def test_incomplete_data(self):
        data = account(("AAA", 1000, 10, 0), ("BBB", 1000, 10, 0))
        del data["positions"]["positions"][1]
        with self.assertRaisesRegex(ValueError, "add up to 1,000, but the account has 2,000"):
            self.account(data)

        data = account(("AAA", 1000, 10, 0))
        del data["trades"]["FOUR_QUARTERS_AGO"]
        with self.assertRaisesRegex(ValueError, "FOUR_QUARTERS_AGO"):
            self.account(data)

        data = account(("AAA", 1000, 10, 0))
        data["positions"]["positions"][0]["position"] = 90
        with self.assertRaisesRegex(ValueError, "AAA: position times"):
            self.account(data)

    def test_rejects_short_and_repeated_positions(self):
        for rows in ([("AAA", -1000, 10, 0)], [("AAA", 1000, 10, 0)] * 2):
            with self.assertRaisesRegex(ValueError, "AAA"):
                self.account(account(*rows))


class SettingsTestCase(FileCase):
    def settings(self, **changes):
        return self.load({**SETTINGS, **changes}, load_settings)

    def test_percentages_become_fractions(self):
        self.assertEqual(self.settings().tax_rates, (0.4, 0.2))

    def test_losses_and_gains_are_combined(self):
        settings = self.settings(losses_carried_over={"short": 10, "long": 500},
                                 gains_elsewhere={"short": -30, "long": 200})
        self.assertEqual(settings.earlier_gains, (-40, -300))

    def test_example_file(self):
        self.assertEqual(len(load_settings(str(ROOT / "settings.example.json")).targets), 10)

    def test_bad_values(self):
        for changes in ({"targets": {}}, {"targets": {"AAA": 0}}, {"plan": "gold"}, {"typo": 1},
                        {"long_term_tax": 101}, {"long_term_tax": "20"},
                        {"losses_carried_over": {"short": 0, "long": -5}},
                        {"gains_elsewhere": {"long": 5}}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.settings(**changes)

    def test_weights(self):
        data = account(("AAA", 1000, 10, 0), ("BBB", 1000, 10, 0))
        loaded = self.load(data, load_account, {"AAA": 3.0, "BBB": 1.0}).positions
        buys = TryAvoidSell(loaded, 4000, increment=2).proposal
        self.assertEqual((buys["AAA"]["BuyVal"], buys["BBB"]["BuyVal"]), (3500, 500))


if __name__ == "__main__":
    unittest.main()
