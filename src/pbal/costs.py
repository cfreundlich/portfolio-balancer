"""Estimates what a proposal costs: capital gains tax.

All rates are fractions, so 0.15 is 15%.
"""
from collections import namedtuple


TaxRates = namedtuple("TaxRates", ["short", "long"])
DEFAULT_TAX_RATES = TaxRates(short=0.24, long=0.15)


def tax_per_dollar(position, rates):
    '''Tax per dollar sold; negative for a loss.  The export has no tax lots, so
    this assumes a sale takes an even slice of the short and long-term gains.'''
    value = position["PositionValue"]
    if not value:
        return 0.0
    tax = position["ShortTermPnl"] * rates.short + position["LongTermPnl"] * rates.long
    return tax / value


def sale_tax(sales, rates):
    '''Tax on (position, amount sold) pairs.  Losses offset gains, first of the
    same kind and then of the other.  A net loss counts as no tax.'''
    short = long = 0.0
    for position, amount in sales:
        fraction = amount / position["PositionValue"]
        short += position["ShortTermPnl"] * fraction
        long += position["LongTermPnl"] * fraction
    if short < 0 or long < 0:
        net = max(short + long, 0.0)
        return net * (rates.short if short > long else rates.long)
    return short * rates.short + long * rates.long
