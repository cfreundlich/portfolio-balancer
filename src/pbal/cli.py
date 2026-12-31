import argparse
import math
import sys
from pathlib import Path
from tabulate import tabulate
from .strategy import NOISE
from .hard_rebal import HardRebal
from .try_avoid_sell import TryAvoidSell
from .csv import load


STRATEGIES = {"hard_rebalance": HardRebal, "try_avoid_sell": TryAvoidSell}
DEFAULT_CSV = f"{Path.home()}/Downloads/positions-custom.csv"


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
        "data",
        nargs="?",
        default=DEFAULT_CSV,
        help=f"The file containing portfolio data. Default is {DEFAULT_CSV}.",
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
    try:
        s = strategy(initial_positions, args.cash, args.verbose, args.increment)
    except ValueError as e:
        sys.exit(str(e))

    table = s.table()
    print(tabulate(table[1:], headers=table[0], floatfmt=",.0f"))
    _print_summary(table, args.cash, args.increment)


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
