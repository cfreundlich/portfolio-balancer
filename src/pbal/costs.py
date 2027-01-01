"""Estimates what a proposal costs: capital gains tax, and margin interest.

All rates are fractions, so 0.15 is 15%.
"""
from collections import namedtuple


TaxRates = namedtuple("TaxRates", ["short", "long"])
# realized gains by term, negative for losses
Gains = namedtuple("Gains", ["short", "long"])

# IBKR charges each slice of a USD loan the benchmark rate plus a spread:
# (upper limit of the slice, spread).  Spreads as of December 2026, from
# https://www.interactivebrokers.com/en/trading/margin-rates.php
MARGIN_TIERS = {
    "pro": [
        (100_000, 0.015),
        (1_000_000, 0.01),
        (50_000_000, 0.0075),
        (float("inf"), 0.005),
    ],
    "lite": [(float("inf"), 0.025)],
}


def tax_per_dollar(position, rates):
    '''Tax per dollar sold; negative for a loss.  The export has no tax lots, so
    this assumes a sale takes an even slice of the short and long-term gains.'''
    value = position["PositionValue"]
    if not value:
        return 0.0
    tax = position["ShortTermPnl"] * rates.short + position["LongTermPnl"] * rates.long
    return tax / value


def sale_gains(sales):
    '''Gains realized by (position, amount sold) pairs.'''
    short = long = 0.0
    for position, amount in sales:
        fraction = amount / position["PositionValue"]
        short += position["ShortTermPnl"] * fraction
        long += position["LongTermPnl"] * fraction
    return Gains(short, long)


def _yearly_tax(short, long, rates):
    '''Losses offset gains of the other term.  A net loss counts as no tax.'''
    if short < 0 or long < 0:
        net = max(short + long, 0.0)
        return net * (rates.short if short > long else rates.long)
    return short * rates.short + long * rates.long


def sale_tax(sales, rates, earlier=Gains(0.0, 0.0)):
    '''Tax added by the sales, on top of earlier gains and losses this year.'''
    new = sale_gains(sales)
    return _yearly_tax(earlier.short + new.short, earlier.long + new.long, rates) - _yearly_tax(
        earlier.short, earlier.long, rates
    )


def yearly_interest(loan, benchmark, plan):
    total = lower = 0.0
    for upper, spread in MARGIN_TIERS[plan]:
        if loan <= lower:
            break
        total += (min(loan, upper) - lower) * (max(benchmark, 0.0) + spread)
        lower = upper
    return total


def added_interest(amount, loan, benchmark, plan):
    '''Yearly interest on borrowing amount on top of an existing loan.'''
    return yearly_interest(loan + amount, benchmark, plan) - yearly_interest(
        loan, benchmark, plan
    )
