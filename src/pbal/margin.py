"""Checks a proposal against the borrowing limit and estimates its interest."""
from .costs import added_interest
from .strategy import NOISE


class Margin:
    def __init__(self, account, settings, trades_total, new_cash):
        '''trades_total is purchases minus sales.  new_cash is what the owner
        adds, or withdraws if negative.  The margin loan covers the rest.'''
        self._settings = settings
        self._gross = account.gross
        self._requirement = account.maintenance_margin / account.gross if account.gross else 0.0
        self._gross_after = account.gross + trades_total
        self.loan = max(-account.cash, 0.0)
        self.loan_after = max(trades_total - new_cash - account.cash, 0.0)
        self.added = self.loan_after - self.loan
        # interest is only deductible on money that went into investments
        invested = min(max(trades_total, 0.0), max(self.added, 0.0))
        self._invested_share = invested / self.added if self.added > 0 else 0.0

    @property
    def limit(self):
        '''Based on the smaller portfolio, so that borrowing to buy more does not
        raise its own limit.'''
        return self._settings.max_loan * min(self._gross, self._gross_after)

    @property
    def room(self):
        return max(self.limit - self.loan_after, 0.0)

    @property
    def share_after(self):
        return self.loan_after / self._gross_after if self._gross_after > 0 else 0.0

    def check(self):
        '''Raises if the proposal borrows more and ends up over the limit.'''
        # small amounts are just rounding to whole shares
        if self.added >= NOISE and self.loan_after > self.limit + NOISE:
            raise ValueError(
                f"The margin loan would be {self.loan_after:,.0f}, "
                f"over your limit of {self.limit:,.0f}"
            )

    def interest(self, benchmark):
        '''Yearly interest on the added loan, before and after the deduction.'''
        before = added_interest(self.added, self.loan, benchmark, self._settings.plan)
        return before, before * (1 - self._settings.interest_deduction * self._invested_share)

    def fall_before_call(self):
        '''How far prices can fall before a margin call, as a fraction.  Assumes
        IBKR keeps asking for the same share of the portfolio's value.'''
        if not self.loan_after or self._gross_after <= 0:
            return None
        return max(1 - self.loan_after / (self._gross_after * (1 - self._requirement)), 0.0)
