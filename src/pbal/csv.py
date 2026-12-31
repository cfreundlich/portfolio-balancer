import csv
import math
import sys


NUMERIC_COLUMNS = ["PositionValue", "MarkPrice", "FifoPnlUnrealized"]


def _number(row, column):
    symbol = row["Symbol"]
    # rows shorter than the header give None
    text = row[column] or ""
    try:
        value = float(text.replace(",", ""))
    except ValueError:
        raise ValueError(f"{symbol}: {column} is not a number: {text!r}") from None
    if not math.isfinite(value):
        raise ValueError(f"{symbol}: {column} is not finite: {text!r}")
    return value


def load(fname):
    # {'Symbol': 'FOO', 'PositionValue': '100.6', 'MarkPrice': '100.4', 'FifoPnlUnrealized': '30.2873'}
    with open(fname, "r", encoding="utf-8-sig", newline="") as csvfile:
        reader = csv.DictReader(csvfile)

        if reader.fieldnames is None:
            raise ValueError(f"{fname} is empty")
        missing = [k for k in ["Symbol"] + NUMERIC_COLUMNS if k not in reader.fieldnames]
        if missing:
            raise ValueError(f"{fname} is missing column(s): {', '.join(missing)}")

        positions = dict()
        merged = dict()  # used as an ordered set
        for p in reader:
            symbol = p["Symbol"]
            if not (symbol or "").strip():
                raise ValueError(f"{fname} line {reader.line_num}: Symbol is blank")
            for k in NUMERIC_COLUMNS:
                p[k] = _number(p, k)
            if p["MarkPrice"] <= 0:
                raise ValueError(f"{symbol}: MarkPrice must be positive, got {p['MarkPrice']}")

            if symbol in positions:
                for k in ["PositionValue", "FifoPnlUnrealized"]:
                    positions[symbol][k] += p[k]
                merged[symbol] = True
            else:
                positions[symbol] = p

        if not positions:
            raise ValueError(f"{fname} has no positions")
        for symbol in merged:
            print(f"Warning: merged duplicate rows for {symbol}", file=sys.stderr)

        return positions
