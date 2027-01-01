from math import floor
from pprint import pprint
from .costs import TaxRates


# dollar amounts below this are not worth trading or reporting
NOISE = 100


class Strategy:
    def __init__(
        self,
        positions,
        cash_to_invest=0.0,
        verbose=False,
        increment=3,
        tax_rates=TaxRates(short=0.0, long=0.0),
        gain_limit=0.0,
    ):
        self.increment = increment
        self.tax_rates = tax_rates
        self.gain_limit = gain_limit
        total = sum(v["PositionValue"] for v in positions.values())
        self._target_net_liquidity = cash_to_invest + total
        # the tolerance allows withdrawing exactly everything despite float error
        if cash_to_invest < 0 and self._target_net_liquidity < -1e-6:
            raise ValueError(
                f"Cannot withdraw {-cash_to_invest:,.2f}: "
                f"the portfolio is only worth {total:,.2f}"
            )
        self._total_weight = sum(self._weight(v) for v in positions.values())
        self.proposal = self._make_strategy(positions, cash_to_invest)
        if verbose:
            pprint(positions)
            

    @staticmethod
    def _weight(position):
        return position.get("Weight", 1.0)

    def _target(self, position):
        '''The value this position should have.  Weights are equal by default.'''
        return self._target_net_liquidity * self._weight(position) / self._total_weight

    def _make_strategy(self, positions, cash_to_invest):
        raise NotImplementedError

    def table(self):
        table = [["Symbol", "PositionValue", "MarkPrice", "BuyVal", "BuyShares"]]
        for val in self.proposal.values():
            # whole dollars; going through int means -0 is never printed
            buy_val = float(round(val["BuyVal"]))
            table.append(
                [
                    val["Symbol"],
                    val["PositionValue"],
                    val["MarkPrice"],
                    buy_val,
                    self._shares(val),
                ]
            )

        i = table[0].index("PositionValue")
        table[0][i] = "InitialValue"
        return table

    def sales(self):
        '''Returns (position, amount) pairs for everything sold, in whole shares.'''
        return [
            (p, -self._shares(p) * p["MarkPrice"])
            for p in self.proposal.values()
            if self._shares(p) < 0
        ]

    @staticmethod
    def _shares(val):
        # nearest whole share, but never sell more than you hold
        # (the 1e-9 keeps float error from dropping a whole share)
        shares = val["BuyVal"] / val["MarkPrice"]
        if shares >= 0:
            return round(shares)
        held = floor(val["PositionValue"] / val["MarkPrice"] + 1e-9)
        return max(round(shares), -held)
