import heapq
from .strategy import NOISE, Strategy


class TryAvoidSell(Strategy):
    """which will only buy assets to try to approach the target.  It raises the
    floor of your portfolio, buying low incrementally.  This avoids incurring
    capital gains taxes.  If you tell this strategy to free up cash (giving
    the cash option a negative sign), then it will sell your highest value
    assets first, using capital gains tax exposure (unrealized gain per dollar
    held) as a tie-breaker.  It never sells more of an asset than you hold.  An
    amount under $100 is added to another sale or skipped, not sold alone."""

    def _make_strategy(self, positions, cash_to_invest):
        final_vals = {k: v["PositionValue"] for k, v in positions.items()}
        if cash_to_invest < 0:
            self._sell(positions, final_vals, -cash_to_invest)
        else:
            self._buy(positions, final_vals, cash_to_invest)
        for k, v in positions.items():
            v["BuyVal"] = final_vals[k] - v["PositionValue"]
        return positions

    @staticmethod
    def _gain_per_dollar(position):
        value = position["PositionValue"]
        return (position["ShortTermPnl"] + position["LongTermPnl"]) / value if value else 0.0

    def _buy(self, positions, final_vals, cash):
        delta = 10 ** self.increment
        heap = [
            (v["PositionValue"], self._gain_per_dollar(v), k)
            for k, v in positions.items()
        ]
        heapq.heapify(heap)
        while heap and cash >= delta:
            value, gain, k = heapq.heappop(heap)
            final_vals[k] = value + delta
            heapq.heappush(heap, (final_vals[k], gain, k))
            cash -= delta

    def _sell(self, positions, final_vals, cash_needed):
        delta = 10 ** self.increment
        heap = [
            (-v["PositionValue"], self._gain_per_dollar(v), k)
            for k, v in positions.items()
            if v["PositionValue"] > 0
        ]
        heapq.heapify(heap)
        smallest = min(NOISE, delta)
        while heap and cash_needed >= smallest:
            neg_value, gain, k = heapq.heappop(heap)
            # take a small remainder now instead of as a tiny extra sale
            wanted = cash_needed if cash_needed < delta + smallest else delta
            amount = min(wanted, -neg_value)
            final_vals[k] = -neg_value - amount
            if final_vals[k] > 0:
                heapq.heappush(heap, (-final_vals[k], gain, k))
            cash_needed -= amount
