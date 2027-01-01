import heapq
from math import ceil
from .costs import tax_per_dollar
from .strategy import NOISE, Strategy


class TryAvoidSell(Strategy):
    """which will only buy assets to try to approach the target.  It raises the
    floor of your portfolio, buying low incrementally.  This avoids incurring
    capital gains taxes.  If you tell this strategy to free up cash (giving
    the cash option a negative sign), then it will only sell assets that are
    above the target, starting with the least capital gains tax per dollar.  It
    stops within one increment of the target, and never sells more of an asset
    than you hold.  An amount under $100 is added to another sale or skipped,
    not sold alone."""

    def _make_strategy(self, positions, cash_to_invest):
        final_vals = {k: v["PositionValue"] for k, v in positions.items()}
        if cash_to_invest < 0:
            self._sell(positions, final_vals, -cash_to_invest)
        else:
            self._buy(positions, final_vals, cash_to_invest)
        for k, v in positions.items():
            v["BuyVal"] = final_vals[k] - v["PositionValue"]
        return positions

    def _tax_per_dollar(self, position):
        return tax_per_dollar(position, self.tax_rates)

    def _buy(self, positions, final_vals, cash):
        delta = 10 ** self.increment
        heap = [
            (v["PositionValue"] / self._weight(v), self._tax_per_dollar(v), k)
            for k, v in positions.items()
        ]
        heapq.heapify(heap)
        while heap and cash >= delta:
            _, tax, k = heapq.heappop(heap)
            final_vals[k] += delta
            level = final_vals[k] / self._weight(positions[k])
            heapq.heappush(heap, (level, tax, k))
            cash -= delta

    def _sell(self, positions, final_vals, cash_needed):
        delta = 10 ** self.increment
        smallest = min(NOISE, delta)

        # What is held above the target always adds up to at least cash_needed
        def order(k):
            return self._tax_per_dollar(positions[k]), -final_vals[k]

        for k in sorted(positions, key=order):
            if cash_needed < smallest:
                break
            held = final_vals[k]
            # the tolerance absorbs floating point error just above a whole unit
            units = ceil((held - self._target(positions[k])) / delta - 1e-9)
            if held <= 0 or units <= 0:
                continue
            amount = min(units * delta, held, cash_needed)
            # take a small remainder now instead of as a tiny extra sale
            if cash_needed - amount < smallest:
                amount = min(cash_needed, held)
            final_vals[k] = held - amount
            cash_needed -= amount
