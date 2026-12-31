from math import floor
from .strategy import Strategy


class HardRebal(Strategy):
    '''Sell and buy in order to equalize the values all assets in 
    your portfolio, adding or freeing up cash depending on the user input for 
    cash.  Trades are rounded to the increment so that they never spend more
    than the cash given, and never sell more of an asset than you hold.'''
    def _target(self, positions):
        return self._target_net_liquidity / len(positions)

    def _make_strategy(self, positions, cash_to_invest):
        if not positions:
            return positions

        delta = 10 ** self.increment
        target = self._target(positions)
        units, remainders = {}, {}
        for k, p in positions.items():
            raw = (target - p["PositionValue"]) / delta
            # the tolerance absorbs floating point error just below a whole unit
            units[k] = floor(raw + 1e-9)
            remainders[k] = raw - units[k]

        def buy_val(k, units):
            return max(float(units * delta), -positions[k]["PositionValue"])

        for k, p in positions.items():
            p["BuyVal"] = buy_val(k, units[k])

        # Largest-remainder rounding: hand out the units lost by rounding down,
        # as long as the cash left covers them.  A sale clamped to the amount
        # held raises less than its units suggest, so count actual values.
        unspent = cash_to_invest - sum(p["BuyVal"] for p in positions.values())
        for k in sorted(positions, key=remainders.get, reverse=True):
            buy = buy_val(k, units[k] + 1)
            cost = buy - positions[k]["BuyVal"]
            if cost <= unspent + 1e-6:
                positions[k]["BuyVal"] = buy
                unspent -= cost
        return positions
