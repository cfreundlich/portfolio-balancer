"""Loads the account file: unedited replies from IBKR's MCP connector.

{
  "trade_date": "2027-01-04",       the day the trades would be placed
  "summary": get_account_summary,
  "positions": get_account_positions,
  "trades": {period: get_account_trades, for every period in TRADE_PERIODS},
  "orders": get_account_orders,
  "instructions": get_order_instructions,
  "prices": {"VPU": 180.5}          only for target funds that are not held
}

The connector gives one unrealized gain per position, not split by term.  The
short-term part comes from the purchases of the past year.  IBKR sells the
oldest shares first by default, so the newest purchases are the ones still held.
"""
from collections import namedtuple
from datetime import date
from .settings import check_keys, number, read_json


# together these always reach back more than a year
TRADE_PERIODS = {
    "YEAR_TO_DATE",
    "LAST_QUARTER",
    "TWO_QUARTERS_AGO",
    "THREE_QUARTERS_AGO",
    "FOUR_QUARTERS_AGO",
}
KEYS = {"trade_date", "summary", "positions", "trades", "orders", "instructions", "prices"}

Account = namedtuple("Account", ["trade_date", "positions", "unlisted", "cash", "gross", "maintenance_margin", "realized",
                "waiting"])


def _field(row, key, name):
    if not isinstance(row, dict) or key not in row:
        raise ValueError(f"{name} is missing {key}")
    return row[key]


def _date(text, name):
    try:
        return date.fromisoformat(str(text)[:10])
    except ValueError:
        raise ValueError(f"{name} is not a date: {text!r}") from None


def _year_before(day):
    # February 29 becomes February 28
    return day.replace(year=day.year - 1, day=28 if (day.month, day.day) == (2, 29) else day.day)


def _load_position(row):
    description = str(_field(row, "contract_description", "a position")).strip()
    # funds are described as "VSMAX   FUND"
    fund = description.endswith(" FUND")
    symbol = description[: -len(" FUND")].strip() if fund else description
    shares, price, value, gain = (
        number(_field(row, k, symbol), f"{symbol}: {k}")
        for k in ("position", "market_price", "market_value", "unrealized_pnl")
    )
    if price <= 0:
        raise ValueError(f"{symbol}: market_price must be positive, got {price:g}")
    if shares < 0:
        raise ValueError(f"{symbol}: short positions are not supported")
    if abs(shares * price - value) > max(1.0, 0.001 * abs(value)):
        raise ValueError(f"{symbol}: position times market_price is not market_value")
    return {
        "Symbol": symbol,
        "ContractId": _field(row, "contract_id", symbol),
        "Fund": fund,
        "Shares": shares,
        "PositionValue": value,
        "MarkPrice": price,
        "ShortTermPnl": 0.0,
        "LongTermPnl": gain,
    }


def _load_trades(data):
    check_keys(data, TRADE_PERIODS, "trades")
    trades = {}
    for period, reply in data.items():
        for trade in _field(reply, "trades", f"trades: {period}"):
            # a trade can be in two periods, for example around New Year in UTC
            trades[_field(trade, "trade_id", "a trade")] = trade
    return list(trades.values())


def _split_gains(positions, trades, trade_date):
    '''Moves the gain on shares bought in the past year to ShortTermPnl.'''
    start = _year_before(trade_date)
    purchases = sorted(
        (
            (_date(_field(t, "trade_time", "a trade"), "trade_time"), t)
            for t in trades
            if _field(t, "side", "a trade") == "BUY" and t.get("symbol") in positions
        ),
        key=lambda purchase: purchase[0],
        reverse=True,
    )
    unmatched = {k: p["Shares"] for k, p in positions.items()}
    for day, trade in purchases:
        symbol = trade["symbol"]
        # gains are long-term once shares are held for more than a year
        if day < start:
            continue
        shares = min(number(_field(trade, "size", symbol), f"{symbol}: size"), unmatched[symbol])
        unmatched[symbol] -= shares
        gain = shares * (
            positions[symbol]["MarkPrice"]
            - number(_field(trade, "price", symbol), f"{symbol}: price")
        )
        positions[symbol]["ShortTermPnl"] += gain
        positions[symbol]["LongTermPnl"] -= gain


def _realized(trades, year):
    '''Gain on everything sold in the given year.  The term is not reported.'''
    return sum(
        number(_field(t, "realized_pnl", "a trade"), "realized_pnl")
        for t in trades
        if _field(t, "side", "a trade") == "SELL"
        and _date(_field(t, "trade_time", "a trade"), "trade_time").year == year
    )


def load_account(fname, targets):
    data = read_json(fname)
    check_keys(data, KEYS, fname)
    trade_date = _date(data["trade_date"], "trade_date")

    held = {}
    for row in _field(data["positions"], "positions", "positions"):
        position = _load_position(row)
        if position["Symbol"] in held:
            raise ValueError(f"{position['Symbol']} is listed twice")
        held[position["Symbol"]] = position

    # catches a position that got lost on the way from the connector
    gross = number(_field(data["summary"], "gross_position_value", "summary"), "gross_position_value")
    total = sum(p["PositionValue"] for p in held.values())
    if abs(total - gross) > max(1.0, 0.005 * gross):
        raise ValueError(f"Positions add up to {total:,.0f}, but the account has {gross:,.0f}")

    trades = _load_trades(data["trades"])
    _split_gains(held, trades, trade_date)

    positions = {}
    for symbol, weight in targets.items():
        if symbol in held:
            positions[symbol] = held[symbol]
        elif symbol in data["prices"]:
            positions[symbol] = {
                "Symbol": symbol,
                "ContractId": None,
                "Fund": False,
                "Shares": 0.0,
                "PositionValue": 0.0,
                "MarkPrice": number(data["prices"][symbol], f"prices: {symbol}", 0.01),
                "ShortTermPnl": 0.0,
                "LongTermPnl": 0.0,
            }
        else:
            raise ValueError(f"{symbol} is not held. Add its price to prices")
        positions[symbol]["Weight"] = weight

    cash, maintenance_margin = (
        number(_field(data["summary"], k, "summary"), k)
        for k in ("total_cash_value", "maintenance_margin")
    )
    waiting = _field(data["orders"], "orders", "orders") + _field(
        data["instructions"], "instructions", "instructions"
    )
    return Account(
        trade_date=trade_date,
        positions=positions,
        unlisted={k: p for k, p in held.items() if k not in targets},
        cash=cash,  # negative for a margin loan
        gross=gross,
        maintenance_margin=maintenance_margin,
        waiting=len(waiting),
        realized=_realized(trades, trade_date.year),
    )
