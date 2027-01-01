import argparse
import json
import math
import sys
from tabulate import tabulate
from .account import load_account
from .costs import Gains, sale_gains, sale_tax
from .hard_rebal import HardRebal
from .margin import Margin
from .orders import make_orders
from .settings import load_settings
from .strategy import NOISE
from .tax_budget import TaxBudget
from .try_avoid_sell import TryAvoidSell


STRATEGIES = {
    "hard_rebalance": HardRebal,
    "try_avoid_sell": TryAvoidSell,
    "tax_budget": TaxBudget,
}


def finite_number(text):
    value = float(text)
    if not math.isfinite(value):
        raise argparse.ArgumentTypeError(f"must be a finite number, got {text!r}")
    return value


def amount(text):
    value = finite_number(text)
    if value < 0:
        raise argparse.ArgumentTypeError(f"must not be negative, got {text!r}")
    return value


def _parse_args():
    parser = argparse.ArgumentParser(
        description="Suggests trades that move an IBKR account toward your targets."
    )
    parser.add_argument(
        "account",
        nargs="?",
        default="account.json",
        help="The account file made from IBKR's connector. Default is %(default)s",
    )
    parser.add_argument(
        "--settings",
        default="settings.json",
        help="Your private settings file. Default is %(default)s. See settings.example.json",
    )
    parser.add_argument(
        "-c",
        "--cash",
        type=finite_number,
        default=0.0,
        help="New cash to invest, or a negative number to free up cash. Default is 0",
    )
    parser.add_argument(
        "--borrow",
        type=amount,
        default=0.0,
        help="The amount to borrow on margin, on top of --cash. Default is 0",
    )
    parser.add_argument(
        "-i",
        "--increment",
        choices=range(1, 5),
        default=3,
        type=int,
        help="The minimal investment amount order of magnitude: 1, 2, 3 and 4 mean $10, $100, $1,000, $10,000. This avoids suggesting small transactions. When buying, cash below the increment is left uninvested. Default is 3",
    )
    parser.add_argument(
        "-s",
        "--strategy",
        choices=list(STRATEGIES),
        default="try_avoid_sell",
        help="try_avoid_sell only buys, unless you free up cash. tax_budget also sells, up to a limit on gains. hard_rebalance sells whatever it takes. Default is %(default)s",
    )
    parser.add_argument(
        "--gain-limit",
        type=finite_number,
        help="The most gains tax_budget may realize. Default is the losses you have left this year",
    )
    parser.add_argument(
        "-b",
        "--benchmark",
        type=finite_number,
        metavar="PERCENT",
        help="IBKR's USD benchmark (BM) overnight rate. Needed to estimate margin interest. It is the rate charged minus the spread at https://www.interactivebrokers.com/en/trading/margin-rates.php",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print orders to draft as JSON. Refuses if other orders or drafts are waiting",
    )
    return parser.parse_args()


def pbal():
    args = _parse_args()
    try:
        _run(args)
    except (OSError, ValueError) as e:
        sys.exit(str(e))


def _run(args):
    settings = load_settings(args.settings)
    account = load_account(args.account, settings.targets)
    if account.trade_date.year != settings.tax_year:
        raise ValueError(
            f"Settings are for tax year {settings.tax_year}, but the trades are for "
            f"{account.trade_date.year}. Update the losses and gains in your settings"
        )

    # the connector does not say which term realized gains are, so assume long
    earlier = settings.earlier_gains
    earlier = Gains(earlier.short, earlier.long + account.realized)
    losses_left = max(-sum(earlier), 0.0)

    requested = args.cash + args.borrow
    strategy = STRATEGIES[args.strategy](
        account.positions,
        requested,
        args.increment,
        settings.tax_rates,
        losses_left if args.gain_limit is None else args.gain_limit,
    )
    table = strategy.table()
    # each row ends with MarkPrice, BuyVal, BuyShares
    trades_total = sum(row[-1] * row[-3] for row in table[1:])
    margin = Margin(account, settings, trades_total, args.cash)
    margin.check()

    notes = [
        *_summary_notes(requested, trades_total, args.increment),
        *_tax_notes(strategy, settings, earlier),
        *_margin_notes(margin, settings, args.benchmark),
        *(
            f"Left alone, not in targets: {symbol} {p['PositionValue']:,.0f}"
            for symbol, p in account.unlisted.items()
        ),
    ]
    waiting = f"{account.waiting} orders or drafts are already waiting in IBKR"
    if args.json:
        if account.waiting:
            raise ValueError(f"{waiting}. Submit or delete them first")
        print(json.dumps({"orders": make_orders(strategy), "notes": notes}, indent=2))
        return
    if account.waiting:
        notes.append(waiting)
    print(tabulate(table[1:], headers=table[0], floatfmt=",.0f"))
    if notes:
        print("\n" + "\n".join(notes))


def _summary_notes(requested, trades_total, increment):
    # small differences are just rounding, so stay quiet about them
    if abs(requested - trades_total) < NOISE:
        return
    yield (
        f"Requested {round(requested):,}, trades total {round(trades_total):,}, "
        f"difference {round(requested - trades_total):,}"
    )
    if 0 < requested < 10**increment:
        smaller = [i for i in range(1, increment) if 10**i <= requested]
        if smaller:
            yield f"Cash is below the ${10**increment:,} increment. Try -i {max(smaller)}"


def _tax_notes(strategy, settings, earlier):
    sales = strategy.sales()
    if sales:
        rates = settings.tax_rates
        sold = sum(amount for _, amount in sales)
        yield (
            f"Selling {round(sold):,} costs about "
            f"{round(sale_tax(sales, rates, earlier)):,} in tax "
            f"({rates.short * 100:g}% short-term, {rates.long * 100:g}% long-term)"
        )
        gains, losses = sum(sale_gains(sales)), max(-sum(earlier), 0.0)
        yield (
            f"It realizes {round(gains):,} in gains. Losses left to offset them: "
            f"{round(losses):,} before, {round(max(losses - gains, 0.0)):,} after"
        )
        if gains > 0:
            yield (
                "This assumes average cost. IBKR sells your oldest shares first by default, "
                "which can realize more, so check the tax lot method before you submit"
            )
    if isinstance(strategy, TaxBudget):
        value, gain = strategy.remaining()
        if value:
            yield (
                f"Still {round(value):,} above target. "
                f"Moving it would realize {round(gain):,} more in gains"
            )


def _margin_notes(margin, settings, benchmark):
    if margin.loan or margin.loan_after:
        yield (
            f"Margin loan: {round(margin.loan):,} now, {round(margin.loan_after):,} after. "
            f"That is {margin.share_after:.1%} of your positions"
        )
    yield (
        f"Room to borrow: {round(margin.room):,}, up to your limit of "
        f"{settings.max_loan * 100:g}%"
    )
    if margin.added >= NOISE:
        if benchmark is None:
            yield "Pass --benchmark to estimate margin interest"
        else:
            before, after = margin.interest(benchmark / 100)
            yield (
                f"Borrowing {round(margin.added):,} more costs about {round(before):,} a year "
                f"in interest, or {round(after):,} after deductions"
            )
        fall = margin.fall_before_call()
        yield f"Prices could fall about {fall:.0%} before a margin call"
