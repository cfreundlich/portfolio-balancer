from math import floor
from pprint import pprint


# dollar amounts below this are not worth trading or reporting
NOISE = 100


class Strategy:
    def __init__(self, positions, cash_to_invest=0.0, verbose=False, increment=3):
        self.increment = increment
        total = sum(v["PositionValue"] for v in positions.values())
        self._target_net_liquidity = cash_to_invest + total
        # the tolerance allows withdrawing exactly everything despite float error
        if cash_to_invest < 0 and self._target_net_liquidity < -1e-6:
            raise ValueError(
                f"Cannot withdraw {-cash_to_invest:,.2f}: "
                f"the portfolio is only worth {total:,.2f}"
            )
        self.proposal = self._make_strategy(positions, cash_to_invest)
        if verbose:
            pprint(positions)
            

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

    @staticmethod
    def _shares(val):
        # nearest whole share, but never sell more than you hold
        # (the 1e-9 keeps float error from dropping a whole share)
        shares = val["BuyVal"] / val["MarkPrice"]
        if shares >= 0:
            return round(shares)
        held = floor(val["PositionValue"] / val["MarkPrice"] + 1e-9)
        return max(round(shares), -held)
