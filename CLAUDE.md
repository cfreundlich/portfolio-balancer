# Running pbal for the user
- Build `account.json` from the `ibkr` connector. Copy its replies without editing numbers. The format is at the top of `src/pbal/account.py`. Fetch it fresh for every run.
- The connector's periods are in UTC, so `YEAR_TO_DATE` can be nearly empty around New Year. Always fetch all five trade periods.
- Settings are in `settings.json`. If it is missing, copy `settings.example.json` and ask the user for their values.
- Look up the USD tiers at https://www.interactivebrokers.com/en/trading/margin-rates.php. The benchmark is the rate charged minus the "BM +" spread. Pass it with `--benchmark`. If the tiers or spreads changed, update `MARGIN_TIERS` in `src/pbal/costs.py`.
- Present results as estimates. The limits are listed in README.md under "Taxes and margin interest".

# Plan
- See ROADMAP.md for planned work and its order.

# Privacy
- This repo is public. Never commit holdings, account numbers, tax rates or loan balances, in files, commit messages, issues or pull requests. Use made-up numbers in tests and docs.

# Tests
- `.venv/bin/python -m unittest` from the repo root.
