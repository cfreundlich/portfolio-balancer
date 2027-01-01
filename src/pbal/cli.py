import argparse
import math
import sys
from tabulate import tabulate
from .strategy import NOISE
from .costs import Gains, added_interest, sale_gains, sale_tax
from .hard_rebal import HardRebal
from .try_avoid_sell import TryAvoidSell
from .tax_budget import TaxBudget
from .account import load_account
from .settings import load_settings


STRATEGIES = {"hard_rebalance": HardRebal, "try_avoid_sell": TryAvoidSell,
              "tax_budget": TaxBudget}
DEFAULT_ACCOUNT = "account.json"
DEFAULT_SETTINGS = "settings.json"


def finite_number(text):
    value = float(text)
    if not math.isfinite(value):
        raise argparse.ArgumentTypeError(f"must be a finite number, got {text!r}")
    return value


def _parser():
    parser = argparse.ArgumentParser(
        description="A script to help make trading decisions on a brokerage account."
    )

    # positional argument for the data file path with a default value

    parser.add_argument(
        "account",
        nargs="?",
        default=DEFAULT_ACCOUNT,
        help="The account file made from IBKR's connector. Default is %(default)s",
    )

    parser.add_argument(
        "--settings",
        default=DEFAULT_SETTINGS,
        help="Your private settings file. Default is %(default)s. See settings.example.json",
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

    parser.add_argument(
        "-b",
        "--benchmark",
        type=finite_number,
        metavar="PERCENT",
        help="IBKR's USD benchmark (BM) overnight rate. Needed to estimate margin interest. It is the rate charged minus the spread at https://www.interactivebrokers.com/en/trading/margin-rates.php",
    )
    parser.add_argument(
        "--gain-limit",
        type=finite_number,
        help="The most gains tax_budget may realize. Default is the losses you have left this year",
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

    try:
        settings = load_settings(args.settings)
        account = load_account(args.account, settings.targets)
        if account.trade_date.year != settings.tax_year:
            raise ValueError(
                f"Settings are for tax year {settings.tax_year}, but the trades are for "
                f"{account.trade_date.year}. Update the losses and gains in your settings"
            )
    except (OSError, ValueError) as e:
        sys.exit(str(e))

    # the connector does not say which term realized gains are, so assume long
    earlier = settings.earlier_gains
    earlier = Gains(earlier.short, earlier.long + account.realized)
    losses_left = max(-sum(earlier), 0.0)
    gain_limit = losses_left if args.gain_limit is None else args.gain_limit

    try:
        s = STRATEGIES[args.strategy](
            account.positions, args.cash, args.verbose, args.increment, settings.tax_rates,
            gain_limit,
        )
    except ValueError as e:
        sys.exit(str(e))

    table = s.table()
    print(tabulate(table[1:], headers=table[0], floatfmt=",.0f"))
    _print_summary(table, args.cash, args.increment)
    for symbol, p in account.unlisted.items():
        print(f"Left alone, not in targets: {symbol} {p['PositionValue']:,.0f}")
    _print_costs(s, args, settings, account.loan, earlier)
    if isinstance(s, TaxBudget):
        value, gain = s.remaining()
        if value:
            print(
                f"Still {round(value):,} above target. "
                f"Moving it would realize {round(gain):,} more in gains"
            )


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


def _print_costs(strategy, args, settings, loan, earlier):
    sales = strategy.sales()
    sold = sum(amount for _, amount in sales)
    # selling is weighed against borrowing the same amount
    borrowed = sold or max(args.cash, 0.0)
    if not borrowed:
        return

    print()
    if sales:
        tax = sale_tax(sales, strategy.tax_rates, earlier)
        print(
            f"Selling {round(sold):,} costs about {round(tax):,} in tax "
            f"({settings.tax_rates.short * 100:g}% short-term, {settings.tax_rates.long * 100:g}% long-term)"
        )
        gains, losses = sum(sale_gains(sales)), max(-sum(earlier), 0.0)
        print(
            f"It realizes {round(gains):,} in gains. Losses left to offset them: "
            f"{round(losses):,} before, {round(max(losses - gains, 0.0)):,} after"
        )
    if args.benchmark is None:
        print("Pass --benchmark to estimate margin interest")
        return

    interest = added_interest(borrowed, loan, args.benchmark / 100, settings.plan)
    print(
        f"Borrowing {round(borrowed):,} costs about {round(interest):,} a year in interest "
        f"({interest / borrowed:.2%}, IBKR {settings.plan}, on top of a "
        f"{round(loan):,} loan)"
    )
    if sales and tax > 0 and interest > 0:
        print(
            f"Borrowing instead of selling is cheaper if you repay it with new money "
            f"within {12 * tax / interest:.0f} months"
        )
