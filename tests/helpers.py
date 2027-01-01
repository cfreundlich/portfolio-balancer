"""Made-up accounts in the format of IBKR's connector."""
from src.pbal.account import TRADE_PERIODS

SETTINGS = {
    "targets": {"AAA": 1},
    "short_term_tax": 40,
    "long_term_tax": 20,
    "plan": "pro",
    "tax_year": 2027,
    "losses_carried_over": {"short": 0, "long": 0},
    "gains_elsewhere": {"short": 0, "long": 0},
    "max_loan_percent": 30,
    "interest_deduction_percent": 50,
}


def parse(row):
    symbol, *numbers = row.split(",")
    return (symbol, *map(float, numbers))


def positions(*rows):
    '''Loaded positions from (symbol, value, price, long-term gain) rows.'''
    return {
        symbol: {"Symbol": symbol, "PositionValue": float(value), "MarkPrice": float(price),
                 "ShortTermPnl": 0.0, "LongTermPnl": float(gain)}
        for symbol, value, price, gain in rows
    }


def trade(symbol, day, size, price, side="BUY", pnl=0):
    return {"trade_id": f"{symbol}{day}{size}{side}", "symbol": symbol, "side": side, "size": size,
            "price": price, "trade_time": f"{day}T14:30:00Z", "realized_pnl": pnl}


def account(*rows, cash=0.0, trades=(), trade_date="2027-01-04", **extra):
    '''An account file from (symbol, value, price, unrealized gain) rows.'''
    held = [
        {"contract_id": i, "contract_description": symbol, "position": value / price if price else 0,
         "market_price": price, "market_value": value, "unrealized_pnl": gain}
        for i, (symbol, value, price, gain) in enumerate(rows, 1)
    ]
    replies = {period: {"trades": []} for period in TRADE_PERIODS}
    replies["LAST_QUARTER"]["trades"] = list(trades)
    total = sum(row[1] for row in rows)
    return {
        "trade_date": trade_date,
        "summary": {"gross_position_value": total, "total_cash_value": cash,
                    "maintenance_margin": 0.25 * total},
        "positions": {"positions": held},
        "trades": replies,
        "orders": {"orders": []},
        "instructions": {"instructions": []},
        "prices": {},
        **extra,
    }
