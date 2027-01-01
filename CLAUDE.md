# Running pbal for the user
- Input is `current_holdings.csv` in the repo root, exported from the user's "Portfolio Balancer" IBKR Flex Query. Check its date and mention it if it is old.
- Before each run, look up the USD tiers at https://www.interactivebrokers.com/en/trading/margin-rates.php. The benchmark is the rate charged minus the "BM +" spread. Pass it with `--benchmark`. If the tiers or spreads changed, update `MARGIN_TIERS` in `src/pbal/costs.py`.
- Pass the user's own `--short-term-tax`, `--long-term-tax`, `--margin-loan` and `--plan`. If you do not know them, ask, or say which defaults you used. The loan balance changes, so do not reuse an old one without checking.
- Present results as estimates. The limits are listed in README.md under "Taxes and margin interest".

# Privacy
- This repo is public. Never commit holdings, account numbers, tax rates or loan balances. Use made-up numbers and account `U0000000` in tests and docs.

# Tests
- `.venv/bin/python -m unittest` from the repo root.
