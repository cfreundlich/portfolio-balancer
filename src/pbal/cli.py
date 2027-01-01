import argparse
import math
import sys
from tabulate import tabulate
from .strategy import NOISE
from .costs import DEFAULT_TAX_RATES, MARGIN_TIERS, TaxRates, added_interest, sale_tax
from .hard_rebal import HardRebal
from .try_avoid_sell import TryAvoidSell
from .csv import load


STRATEGIES = {"hard_rebalance": HardRebal, "try_avoid_sell": TryAvoidSell}
DEFAULT_CSV = "current_holdings.csv"


def finite_number(text):
    value = float(text)
    if not math.isfinite(value):
        raise argparse.ArgumentTypeError(f"must be a finite number, got {text!r}")
    return value


def tax_rate(text):
    value = finite_number(text)
    if not 0 <= value <= 100:
        raise argparse.ArgumentTypeError(f"must be a percentage from 0 to 100, got {text!r}")
    return value


def loan_amount(text):
    value = finite_number(text)
    if value < 0:
        raise argparse.ArgumentTypeError(f"must not be negative, got {text!r}")
    return value


def _parser():
    parser = argparse.ArgumentParser(
        description="A script to help make trading decisions on a brokerage account."
    )

    # positional argument for the data file path with a default value

    parser.add_argument(
        "data",
        nargs="?",
        default=DEFAULT_CSV,
        help=f"The CSV from the Portfolio Balancer Flex Query. Default is {DEFAULT_CSV} in the current directory.",
    )

    # named argument for the cash to invest
    parser.add_argument(
        "-c",
        "--cash",
        type=finite_number,
        default=0.0,
        help="The amount of cash to invest. Default is 0.  Negative values mean you want to free up some cash.  Positive values mean you have some more cash or margin you want to invest",
    )

    # named argument for the minimum increment of cash to invest at a time
    parser.add_argument(
        "-i",
        "--increment",
        choices=range(1, 5),
        default=3,
        type=int,
        help="The minimal investment amount order of magnitude: 1, 2, 3 and 4 mean $10, $100, $1,000, $10,000. This avoids suggesting small transactions. When buying, cash below the increment is left uninvested. Default is 3",
    )

    # named argument for the strategy to employ
    parser.add_argument(
        "-s",
        "--strategy",
        choices=list(STRATEGIES.keys()),
        default="try_avoid_sell",
        help="Strategy to use to rebalance portfolio. Default is try_avoid_sell.  See https://github.com/cfreundlich/portfolio-balancer and look at code for details.",
    )

    # named arguments for taxes and margin interest, all rates in percent
    parser.add_argument(
        "--short-term-tax",
        type=tax_rate,
        default=DEFAULT_TAX_RATES.short * 100,
        metavar="PERCENT",
        help="Your tax rate on short-term gains, including state tax. Default is %(default)g",
    )
    parser.add_argument(
        "--long-term-tax",
        type=tax_rate,
        default=DEFAULT_TAX_RATES.long * 100,
        metavar="PERCENT",
        help="Your tax rate on long-term gains, including state tax. Default is %(default)g",
    )
    parser.add_argument(
        "-b",
        "--benchmark",
        type=finite_number,
        metavar="PERCENT",
        help="IBKR's USD benchmark (BM) overnight rate. Needed to estimate margin interest. It is the rate charged minus the spread at https://www.interactivebrokers.com/en/trading/margin-rates.php",
    )
    parser.add_argument(
        "--margin-loan",
        type=loan_amount,
        default=0.0,
        help="Your current USD margin loan, as a positive number. Default is 0",
    )
    parser.add_argument(
        "--plan",
        choices=list(MARGIN_TIERS),
        default="pro",
        help="Your IBKR plan, which sets the margin spread. Default is pro",
    )

    # named argument for verbosity
    parser.add_argument(
        "-v",
        "--verbose",
        action='store_true',
        help="Control printing",
    )

    return parser.parse_args()


def pbal():
    args = _parser()

    # use the arguments
    # assuming load function takes data file path as input
    try:
        initial_positions = load(args.data)
    except (OSError, ValueError) as e:
        sys.exit(str(e))

    # now Strategy is initialized with initial_positions and cash
    strategy = STRATEGIES[args.strategy]

    # pprint(strategy(initial_positions, args.cash).proposal)
    rates = TaxRates(args.short_term_tax / 100, args.long_term_tax / 100)
    try:
        s = strategy(initial_positions, args.cash, args.verbose, args.increment, rates)
    except ValueError as e:
        sys.exit(str(e))

    table = s.table()
    print(tabulate(table[1:], headers=table[0], floatfmt=",.0f"))
    _print_summary(table, args.cash, args.increment)
    _print_costs(s, args)


def _print_summary(table, cash, increment):
    # each row ends with MarkPrice, BuyVal, BuyShares
    cost = sum(row[-1] * row[-3] for row in table[1:])
    # small differences are just rounding, so stay quiet about them
    if abs(cash - cost) < NOISE:
        return
    print(
        f"\nRequested {round(cash):,}, trades total {round(cost):,}, "
        f"difference {round(cash - cost):,}"
    )

    if 0 < cash < 10**increment:
        smaller = [i for i in range(1, increment) if 10**i <= cash]
        if smaller:
            print(f"Cash is below the ${10**increment:,} increment. Try -i {max(smaller)}")


def _print_costs(strategy, args):
    sales = strategy.sales()
    sold = sum(amount for _, amount in sales)
    # selling is weighed against borrowing the same amount
    borrowed = sold or max(args.cash, 0.0)
    if not borrowed:
        return

    print()
    if sales:
        tax = sale_tax(sales, strategy.tax_rates)
        print(
            f"Selling {round(sold):,} costs about {round(tax):,} in tax "
            f"({args.short_term_tax:g}% short-term, {args.long_term_tax:g}% long-term)"
        )
    if args.benchmark is None:
        print("Pass --benchmark to estimate margin interest")
        return

    interest = added_interest(borrowed, args.margin_loan, args.benchmark / 100, args.plan)
    print(
        f"Borrowing {round(borrowed):,} costs about {round(interest):,} a year in interest "
        f"({interest / borrowed:.2%}, IBKR {args.plan}, on top of a "
        f"{round(args.margin_loan):,} loan)"
    )
    if sales and tax > 0 and interest > 0:
        print(
            f"Borrowing instead of selling is cheaper if you repay it with new money "
            f"within {12 * tax / interest:.0f} months"
        )
