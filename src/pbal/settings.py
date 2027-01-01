"""Loads the private settings file.  See settings.example.json."""
import json
import math
from collections import namedtuple
from .costs import MARGIN_TIERS, Gains, TaxRates


Settings = namedtuple("Settings", ["targets", "tax_rates", "plan", "tax_year", "earlier_gains",
                                   "max_loan", "interest_deduction"])
KEYS = {
    "targets",
    "short_term_tax",
    "long_term_tax",
    "plan",
    "tax_year",
    "losses_carried_over",
    "gains_elsewhere",
    "max_loan_percent",
    "interest_deduction_percent",
}


def read_json(fname):
    with open(fname, encoding="utf-8") as f:
        try:
            data = json.load(f)
        except ValueError as e:
            raise ValueError(f"{fname} is not valid JSON: {e}") from None
    if not isinstance(data, dict):
        raise ValueError(f"{fname} must hold a JSON object")
    return data


def number(value, name, low=-math.inf, high=math.inf):
    '''Returns value as a float, or raises if it is not a number in the range.'''
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} is not a number: {value!r}")
    if not math.isfinite(value):
        raise ValueError(f"{name} is not finite: {value!r}")
    if not low <= value <= high:
        raise ValueError(f"{name} must be from {low:g} to {high:g}, got {value:g}")
    return float(value)


def check_keys(data, expected, name):
    '''Raises on missing keys, and on unknown ones since they are often typos.'''
    if not isinstance(data, dict):
        raise ValueError(f"{name} must be a JSON object")
    missing, unknown = sorted(expected - set(data)), sorted(set(data) - expected)
    if missing:
        raise ValueError(f"{name} is missing: {', '.join(missing)}")
    if unknown:
        raise ValueError(f"{name} has unknown entries: {', '.join(unknown)}")


def percent(data, key):
    return number(data[key], key, 0, 100) / 100


def by_term(data, key, low=-math.inf):
    check_keys(data[key], {"short", "long"}, key)
    return Gains(*(number(data[key][k], f"{key}: {k}", low) for k in Gains._fields))


def load_settings(fname):
    data = read_json(fname)
    check_keys(data, KEYS, fname)

    targets = data["targets"]
    if not isinstance(targets, dict) or not targets:
        raise ValueError("targets must list at least one fund")
    targets = {k: number(v, f"targets: {k}", 0) for k, v in targets.items()}
    for symbol, weight in targets.items():
        if not weight:
            raise ValueError(f"targets: {symbol} must be above 0")

    if data["plan"] not in MARGIN_TIERS:
        raise ValueError(f"plan must be one of: {', '.join(MARGIN_TIERS)}")
    losses = by_term(data, "losses_carried_over", low=0)
    elsewhere = by_term(data, "gains_elsewhere")
    return Settings(
        targets=targets,
        tax_rates=TaxRates(percent(data, "short_term_tax"), percent(data, "long_term_tax")),
        plan=data["plan"],
        tax_year=int(number(data["tax_year"], "tax_year", 2000, 2200)),
        max_loan=percent(data, "max_loan_percent"),
        interest_deduction=percent(data, "interest_deduction_percent"),
        earlier_gains=Gains(elsewhere.short - losses.short, elsewhere.long - losses.long),
    )
