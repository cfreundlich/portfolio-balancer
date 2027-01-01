from math import floor
from .try_avoid_sell import TryAvoidSell


class TaxBudget(TryAvoidSell):
    """which will move money from assets above the target to those furthest below
    it, until the gains realized reach a limit.  It sells the assets with the
    least tax per dollar first, which moves the most money for the same tax.
    Nothing is sold below its target.  The limit is meant to be the capital
    losses you have left, so that the sales cost little or no tax."""

    def _make_strategy(self, positions, cash_to_invest):
        if cash_to_invest < 0:
            raise ValueError("tax_budget cannot free up cash. Use try_avoid_sell")
        if not positions:
            return positions

        delta = 10 ** self.increment
        final_vals = {k: v["PositionValue"] for k, v in positions.items()}
        gains_left = self.gain_limit
        for k in sorted(positions, key=lambda k: (self._tax_per_dollar(positions[k]), k)):
            p = positions[k]
            # the tolerance absorbs floating point error just below a whole unit
            units = floor((p["PositionValue"] - self._target(p)) / delta + 1e-9)
            if units <= 0:
                continue
            gain = delta * self._gain_per_dollar(p)
            if gain > 0:
                units = min(units, floor(max(gains_left, 0.0) / gain + 1e-9))
            final_vals[k] -= units * delta
            gains_left -= units * gain

        sold = sum(p["PositionValue"] - final_vals[k] for k, p in positions.items())
        self._buy(positions, final_vals, cash_to_invest + sold)
        for k, p in positions.items():
            p["BuyVal"] = final_vals[k] - p["PositionValue"]
        return positions

    @staticmethod
    def _gain_per_dollar(position):
        # only called for positions above their target, so the value is not 0
        return (position["ShortTermPnl"] + position["LongTermPnl"]) / position["PositionValue"]

    def remaining(self):
        '''Returns what is still above target, and the gain from selling it.'''
        value = gain = 0.0
        for p in self.proposal.values():
            excess = max(p["PositionValue"] + p["BuyVal"] - self._target(p), 0.0)
            # new money can lift an asset past its target by part of an increment
            if p["BuyVal"] <= 0 and excess >= 10 ** self.increment:
                value += excess
                gain += excess * self._gain_per_dollar(p)
        return value, gain
