import json
import unittest
from tests.test_issues import IssueCase


class MarginTestCase(IssueCase):
    def out(self, *args, cash=0.0, gain=0, **settings):
        self.write(f"AAA,100000,10,{gain}", cash=cash, settings=settings)
        result = self.cli("-b", "4.5", *args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_borrowing_to_buy(self):
        out = self.out("--borrow", "10000")
        self.assertIn("Margin loan: 0 now, 10,000 after. That is 9.1% of your positions", out)
        self.assertIn("Room to borrow: 20,000, up to your limit of 30%", out)
        self.assertIn("about 600 a year in interest, or 300 after deductions", out)
        # 110,000 * (1 - x) * 75% = 10,000
        self.assertIn("fall about 88% before a margin call", out)

    def test_borrowing_to_withdraw_is_not_deductible(self):
        out = self.out("--borrow", "10000", "-c", "-10000")
        self.assertIn("about 600 a year in interest, or 600 after deductions", out)
        self.assertNotIn("Selling", out)

    def test_new_cash_does_not_add_to_the_loan(self):
        out = self.out("-c", "10000", cash=-5000)
        self.assertIn("5,000 now, 5,000 after", out)
        self.assertNotIn("more costs", out)

    def test_uninvested_cash_lowers_the_loan(self):
        self.assertIn("5,000 now, 4,500 after", self.out("-c", "500", cash=-5000))

    def test_limit(self):
        self.out("--borrow", "30000")
        self.write("AAA,100000,10,0")
        self.assertCleanError(self.cli("--borrow", "31000"), "31,000", "30,000")
        self.write("AAA,100000,10,0", cash=-25000)
        self.assertCleanError(self.cli("--borrow", "6000"), "31,000", "30,000")

    def test_over_the_limit_can_still_add_cash(self):
        self.assertIn("Room to borrow: 0", self.out("-c", "1000", cash=-50000))

    def test_bad_amount(self):
        self.write("AAA,1000,10,0")
        self.assertCleanError(self.cli("--borrow=-5"))


class OrdersTestCase(IssueCase):
    # the target is 50,000
    ROWS = "LOW,20000,10,0", "HIGH,60000,10,0", "FUND   FUND,70000,20,0"

    def write_orders(self, **account):
        self.write(*self.ROWS, settings={"targets": {"LOW": 1, "HIGH": 1, "FUND": 1}}, **account)

    def test_orders(self):
        self.write_orders()
        result = self.cli("-s", "hard_rebalance", "--json")
        orders = {o["symbol"]: o for o in json.loads(result.stdout)["orders"]}
        self.assertEqual(list(orders), ["HIGH", "FUND", "LOW"])  # sales first
        self.assertEqual(orders["HIGH"], {
            "symbol": "HIGH", "contract_id_ex": "2", "side": "SELL", "quantity": 1000,
            "order_type": "LIMIT", "limit_price": 9.95, "time_in_force": "DAY",
            "enter_by_hand": False})
        self.assertEqual((orders["LOW"]["side"], orders["LOW"]["limit_price"]), ("BUY", 10.05))
        self.assertEqual((orders["FUND"]["enter_by_hand"], orders["FUND"]["limit_price"]), (True, None))

    def test_waiting_orders_block_new_drafts(self):
        for waiting in ({"orders": {"orders": [{}]}}, {"instructions": {"instructions": [{}]}}):
            self.write_orders(**waiting)
            self.assertCleanError(self.cli("-c", "1000", "--json"), "already waiting")
            self.assertIn("1 orders or drafts", self.cli("-c", "1000").stdout)

    def test_no_trades(self):
        self.write_orders()
        self.assertEqual(json.loads(self.cli("--json").stdout)["orders"], [])


if __name__ == "__main__":
    unittest.main()
