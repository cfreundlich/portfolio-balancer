"""Loads the CSV made by the "Portfolio Balancer" IBKR Flex Query.

The export holds two sections, one after the other, each with its own header:
unrealized gains per symbol (ending in a total row with a blank Symbol), and
open positions.  Sections are recognized by their columns, so the order of
sections and columns does not matter, and extra columns are ignored.
"""
import csv
import math
import sys


POSITION_COLUMNS = ["PositionValue", "MarkPrice"]
# profits are positive and losses are negative, so the net gain is the sum
SHORT_TERM_COLUMNS = ["UnrealizedSTProfit", "UnrealizedSTLoss"]
LONG_TERM_COLUMNS = ["UnrealizedLTProfit", "UnrealizedLTLoss"]
PNL_COLUMNS = SHORT_TERM_COLUMNS + LONG_TERM_COLUMNS


def _number(row, column):
    symbol = row["Symbol"]
    # rows shorter than the header do not have every column
    text = row.get(column, "")
    try:
        value = float(text.replace(",", ""))
    except ValueError:
        raise ValueError(f"{symbol}: {column} is not a number: {text!r}") from None
    if not math.isfinite(value):
        raise ValueError(f"{symbol}: {column} is not finite: {text!r}")
    return value


def _read_sections(fname):
    '''Returns (header, rows) pairs, where rows are (line number, dict) pairs.'''
    sections = []
    with open(fname, "r", encoding="utf-8-sig", newline="") as csvfile:
        reader = csv.reader(csvfile)
        for cells in reader:
            if "Symbol" in cells:
                sections.append((cells, []))
            elif cells and sections:
                header, rows = sections[-1]
                rows.append((reader.line_num, dict(zip(header, cells))))
    return sections


def _rows_with(sections, columns, fname):
    '''Returns the rows of every section that has all of the given columns.'''
    found = [rows for header, rows in sections if set(columns) <= set(header)]
    if not found:
        raise ValueError(
            f"{fname} has no section with the columns: {', '.join(['Symbol'] + columns)}"
        )
    return [row for rows in found for row in rows]


def _load_positions(rows, fname):
    positions = dict()
    merged = dict()  # used as an ordered set
    for line, row in rows:
        symbol = row.get("Symbol", "")
        if not symbol.strip():
            raise ValueError(f"{fname} line {line}: Symbol is blank")
        value, price = (_number(row, k) for k in POSITION_COLUMNS)
        if price <= 0:
            raise ValueError(f"{symbol}: MarkPrice must be positive, got {price}")

        if symbol in positions:
            positions[symbol]["PositionValue"] += value
            merged[symbol] = True
        else:
            positions[symbol] = {
                "Symbol": symbol,
                "PositionValue": value,
                "MarkPrice": price,
            }

    if not positions:
        raise ValueError(f"{fname} has no positions")
    for symbol in merged:
        print(f"Warning: merged duplicate rows for {symbol}", file=sys.stderr)
    return positions


def _load_gains(rows):
    gains = dict()
    for _, row in rows:
        symbol = row.get("Symbol", "")
        if not symbol.strip():
            continue  # the total row
        gain = gains.setdefault(symbol, {"ShortTermPnl": 0.0, "LongTermPnl": 0.0})
        gain["ShortTermPnl"] += sum(_number(row, k) for k in SHORT_TERM_COLUMNS)
        gain["LongTermPnl"] += sum(_number(row, k) for k in LONG_TERM_COLUMNS)
    return gains


def load(fname):
    '''Returns positions by symbol, for example
    {'FOO': {'Symbol': 'FOO', 'PositionValue': 100.6, 'MarkPrice': 100.4,
             'ShortTermPnl': 0.0, 'LongTermPnl': 30.28}}'''
    sections = _read_sections(fname)
    position_rows = _rows_with(sections, POSITION_COLUMNS, fname)
    gain_rows = _rows_with(sections, PNL_COLUMNS, fname)

    positions = _load_positions(position_rows, fname)
    gains = _load_gains(gain_rows)

    missing = [k for k in positions if k not in gains]
    if missing:
        raise ValueError(f"{fname} has no unrealized gains for: {', '.join(missing)}")
    # symbols that were sold off can still be listed, with no unrealized gain
    for symbol, gain in gains.items():
        if any(gain.values()) and symbol not in positions:
            print(f"Warning: ignored {symbol}, it has gains but no position", file=sys.stderr)

    for symbol, position in positions.items():
        position.update(gains[symbol])
    return positions
